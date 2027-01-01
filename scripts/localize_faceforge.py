#!/usr/bin/env python3
import argparse, base64, json, pathlib, re
import torch
from transformers import AutoTokenizer, AutoModelForSeq2SeqLM

LANGS = ("bg", "en", "es")
MODEL_IDS = {
    "ru-en": "Helsinki-NLP/opus-mt-ru-en",
    "en-bg": "Helsinki-NLP/opus-mt-en-bg",
    "en-es": "Helsinki-NLP/opus-mt-en-es",
}
MARKER = re.compile(r"FFLOC(\\d{5})\\s*[:：]?\\s*")
LITERAL = re.compile(r'const-string(?:/jumbo)?\\s+([vp]\\d+),\\s*("(?:\\\\.|[^"\\\\])*")')
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
PLACEHOLDER = re.compile(r'%(?:\\d+\\$)?[-#+ 0,(]*\\d*(?:\\.\\d+)?[a-zA-Z]|\\{[A-Za-z0-9_.-]+\\}|\\\\[nrt]')
_MODELS = {}

def smali_unquote(s):
    return json.loads(s)

def protect(s):
    saved = []
    def repl(m):
        token = f"FFPH{len(saved):04d}X"
        saved.append((token, m.group(0)))
        return token
    return PLACEHOLDER.sub(repl, s), saved

def unprotect(s, saved):
    for token, value in saved:
        s = s.replace(token, value)
    return s

def get_model(pair):
    if pair not in _MODELS:
        model_id = MODEL_IDS[pair]
        print(f"Loading OPUS-MT {model_id}", flush=True)
        tokenizer = AutoTokenizer.from_pretrained(model_id)
        model = AutoModelForSeq2SeqLM.from_pretrained(model_id)
        model.eval()
        if torch.cuda.is_available():
            model = model.to("cuda")
        _MODELS[pair] = (tokenizer, model)
    return _MODELS[pair]

def split_for_opus(text, tokenizer, max_tokens=420):
    # Preserve paragraph and sentence boundaries wherever possible.
    pieces = re.split(r"(?<=[.!?。！？])\\s+|(?<=\\n)", text)
    chunks, current = [], ""
    for piece in pieces:
        if not piece:
            continue
        candidate = piece if not current else current + " " + piece
        if len(tokenizer.encode(candidate, add_special_tokens=True)) <= max_tokens:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        ids = tokenizer.encode(piece, add_special_tokens=False)
        if len(ids) > max_tokens:
            for i in range(0, len(ids), max_tokens):
                chunks.append(tokenizer.decode(ids[i:i+max_tokens], skip_special_tokens=True))
        else:
            current = piece
    if current:
        chunks.append(current)
    return chunks or [text]

def opus_batch(texts, pair, batch_size=24):
    tokenizer, model = get_model(pair)
    device = next(model.parameters()).device
    output = []
    for offset in range(0, len(texts), batch_size):
        batch = texts[offset:offset+batch_size]
        encoded = tokenizer(batch, return_tensors="pt", padding=True,
                            truncation=True, max_length=448)
        encoded = {k: v.to(device) for k, v in encoded.items()}
        with torch.inference_mode():
            generated = model.generate(**encoded, max_new_tokens=512,
                                       num_beams=1, do_sample=False)
        output.extend(tokenizer.batch_decode(generated, skip_special_tokens=True))
    return output

def opus_translate_text(text, pair):
    tokenizer, _ = get_model(pair)
    chunks = split_for_opus(text, tokenizer)
    translated = []
    for offset in range(0, len(chunks), 24):
        translated.extend(opus_batch(chunks[offset:offset+24], pair))
    return " ".join(x.strip() for x in translated if x.strip())

def translate_all(strings, target, on_batch=None):
    result = {}
    batch_size = 48
    total = len(strings)
    if target == "en":
        pair = "ru-en"
        for offset in range(0, total, batch_size):
            batch = strings[offset:offset+batch_size]
            values = opus_batch(batch, pair)
            for i, value in enumerate(values):
                result[offset+i] = value.strip()
            if on_batch:
                on_batch({offset+i: value.strip() for i, value in enumerate(values)})
            print(f"OPUS ru->en: completed {min(offset+len(batch), total)}/{total}", flush=True)
    else:
        pair = "en-bg" if target == "bg" else "en-es"
        # Translate through the approved English catalogue, using OPUS only.
        en_values = translate_all(strings, "en")
        tokenizer, _ = get_model(pair)
        expanded = []
        owners = []
        for idx, source in enumerate(strings):
            chunks = split_for_opus(en_values[idx], tokenizer)
            expanded.extend(chunks)
            owners.extend([idx] * len(chunks))
        translated_chunks = []
        for offset in range(0, len(expanded), batch_size):
            translated_chunks.extend(opus_batch(expanded[offset:offset+batch_size], pair))
            print(f"OPUS en->{target}: completed {min(offset+batch_size, len(expanded))}/{len(expanded)} chunks", flush=True)
        grouped = {i: [] for i in range(total)}
        for owner, value in zip(owners, translated_chunks):
            grouped[owner].append(value.strip())
        for idx in range(total):
            result[idx] = " ".join(x for x in grouped[idx] if x)
            if not result[idx]:
                raise RuntimeError(f"OPUS returned an empty {target} translation at index {idx}")
        if on_batch:
            for offset in range(0, total, batch_size):
                on_batch({i: result[i] for i in range(offset, min(offset+batch_size, total))})
    if len(result) != total or any(not v for v in result.values()):
        raise RuntimeError(f"Incomplete OPUS {target} translation: {len(result)}/{total}")
    return result

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decoded", type=pathlib.Path)
    args = ap.parse_args()
    root = args.decoded
    # Replace the old profile link everywhere it is stored as plain text.
    old_link = b"https://4pda.to/forum/index.php?showuser=2456369"
    new_link = b"https://t.me/SamsungGalaxywatchBulgaria"
    changed_links = 0
    for candidate in root.rglob("*"):
        if not candidate.is_file():
            continue
        try:
            raw = candidate.read_bytes()
            if old_link in raw:
                candidate.write_bytes(raw.replace(old_link, new_link))
                changed_links += 1
        except OSError:
            pass
    print(f"Updated community link in {changed_links} decoded files.", flush=True)

    package_root = root / "smali_classes2/ru/sheriff79/faceforge/ui"
    if not package_root.exists():
        candidates = list(root.glob("smali*/ru/sheriff79/faceforge/ui"))
        if not candidates:
            raise SystemExit("FaceForge UI Smali directory not found")
    # Search the complete FaceForge application namespace, not just the main
    # Compose UI package. Dialogs, settings and secondary screens live elsewhere.
    targets = []
    for base in root.glob("smali*/ru/sheriff79/faceforge"):
        targets.extend(base.rglob("*.smali"))
    # A small number of Russian UI labels are emitted by Compose support code.
    for p in root.glob("smali*/androidx/compose/ui/spatial/RectList.smali"):
        targets.append(p)
    targets = sorted(set(targets))
    occurrences = []
    unique = set()
    for path in targets:
        for line_no, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            m = LITERAL.search(line)
            if not m:
                continue
            try:
                value = smali_unquote(m.group(2))
            except Exception:
                continue
            if CYRILLIC.search(value) or value in {
                "About App", "About application", "My Number",
                "О.Приложение", "О приложение", "О приложении",
                "von", "Superfat", "С sheriff's", "Fatty", "Стрелба", "Стрелци.", "Стрелци",
                "Стрелки", "Стрелки.", "Digital", "Analog", "Цифров", "Цифровой",
                "Night", "Squares", "Glowing", "Капката", "Капля"
            }:
                occurrences.append((path, line_no, m.group(1), value))
                unique.add(value)
    strings = sorted(unique)
    print(f"UI Russian occurrences: {len(occurrences)}; unique strings: {len(strings)}", flush=True)
    cache_path = root.parent / "faceforge-translations-cache.json"
    try:
        cache = json.loads(cache_path.read_text(encoding="utf-8")) if cache_path.exists() else {}
    except Exception:
        cache = {}
    translations = {}
    for lang in LANGS:
        known = cache.get(lang, {})
        # Refresh Bulgarian only: previous cached translations need correction.
        missing = [source for source in strings if not known.get(source)]
        if missing:
            print(f"Translating {len(missing)} uncached strings to {lang}...", flush=True)
            def save_completed_batch(batch_values):
                # Persist every completed batch so an interrupted Actions run
                # never discards hours of already translated strings.
                known.update({missing[i]: value for i, value in batch_values.items()})
                cache[lang] = known
                temporary_cache = cache_path.with_suffix(".tmp")
                temporary_cache.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                temporary_cache.replace(cache_path)
            new_values = translate_all(missing, lang, on_batch=save_completed_batch)
            known.update({source: new_values[i] for i, source in enumerate(missing)})
            cache[lang] = known
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        else:
            print(f"Using cached {lang} translations for all {len(strings)} strings.", flush=True)
        translations[lang] = {i: known[source] for i, source in enumerate(strings)}
    # Runtime lookup uses ASCII-only Java Properties: base64(Russian)=base64(BG),base64(EN),base64(ES)
    assets = root / "assets"
    assets.mkdir(exist_ok=True)
    with (assets / "faceforge-localization.properties").open("w", encoding="ascii", newline="\n") as f:
        for i, source in enumerate(strings):
            key = base64.b64encode(source.encode("utf-8")).decode("ascii").rstrip("=")
            vals = [base64.b64encode(translations[lang][i].encode("utf-8")).decode("ascii") for lang in LANGS]
            f.write(key + "=" + ",".join(vals) + "\n")
    # Patch only user-interface string constants. Internal model/data strings are left untouched.
    by_path = {}
    for path, line_no, register, value in occurrences:
        by_path.setdefault(path, set()).add(line_no)
    for path, line_numbers in by_path.items():
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        output = []
        for n, line in enumerate(lines, 1):
            output.append(line)
            if n in line_numbers:
                m = LITERAL.search(line)
                reg = m.group(1)
                output.append(f"    invoke-static/range {{{reg} .. {reg}}}, Lru/sheriff79/faceforge/LocaleTranslator;->translate(Ljava/lang/String;)Ljava/lang/String;")
                output.append(f"    move-result-object {reg}")
        path.write_text("\n".join(output) + "\n", encoding="utf-8")
    print(f"Patched {len(occurrences)} UI string occurrences across {len(by_path)} Smali files.", flush=True)
    # Replace only the existing home-screen credit subtitle; the first-launch dialog stays untouched.
    home_screen = root / "smali_classes2/ru/sheriff79/faceforge/ui/AiScreenKt.smali"
    if not home_screen.exists():
        raise SystemExit("AiScreenKt.smali not found; cannot replace home-screen author credit")
    home_text = home_screen.read_text(encoding="utf-8", errors="replace")
    old_credit = '    const-string v1, "by Sheriff79"'
    new_credit = ('    invoke-static {}, Lru/sheriff79/faceforge/LocaleTranslator;->authorCredit()Ljava/lang/String;\n'
                  '    move-result-object v1')
    if old_credit in home_text:
        if home_text.count(old_credit) != 1:
            raise SystemExit(f"Expected one by Sheriff79 label, found {home_text.count(old_credit)}")
        home_text = home_text.replace(old_credit, new_credit, 1)
        home_screen.write_text(home_text, encoding="utf-8")
    elif "LocaleTranslator;->authorCredit()Ljava/lang/String;" not in home_text:
        raise SystemExit("Original home-screen author credit was not found")
    # Initialize the translator before any Activity/Compose UI is created.
    app_files = list(root.glob("smali*/ru/sheriff79/faceforge/App.smali"))
    if not app_files:
        raise SystemExit("FaceForge Application class not found")
    for app_file in app_files:
        app_text = app_file.read_text(encoding="utf-8", errors="replace")
        anchor = "    invoke-super {p0}, Landroid/app/Application;->onCreate()V"
        if anchor not in app_text:
            raise SystemExit(f"Could not locate Application.onCreate in {app_file}")
        init = anchor + "\n\n    invoke-static {p0}, Lru/sheriff79/faceforge/LocaleTranslator;->initialize(Landroid/content/Context;)V"
        app_file.write_text(app_text.replace(anchor, init, 1), encoding="utf-8")
    # Show a one-time welcome dialog on the first Activity launch after install.
    activity_files = list(root.glob("smali*/ru/sheriff79/faceforge/MainActivity.smali"))
    if not activity_files:
        raise SystemExit("FaceForge MainActivity Smali file not found")
    for activity_file in activity_files:
        activity_text = activity_file.read_text(encoding="utf-8", errors="replace")
        method_start = re.search(r"(?m)^\.method[^\n]* onCreate\(Landroid/os/Bundle;\)V\n", activity_text)
        if not method_start:
            raise SystemExit(f"MainActivity.onCreate(Bundle) not found in {activity_file}")
        method_end = activity_text.find(".end method", method_start.end())
        method = activity_text[method_start.start():method_end]
        if "LocaleTranslator;->showWelcome" not in method:
            super_call = re.search(r"(?m)^\s*invoke-super \{p0, p1\}, [^\n]*->onCreate\(Landroid/os/Bundle;\)V\s*$", method)
            if not super_call:
                raise SystemExit(f"Could not locate Activity onCreate super call in {activity_file}")
            insert_at = method_start.start() + super_call.end()
            calls = (
                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->installHomeFlagFrame(Landroid/app/Activity;)V"
                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->installWorkshopTileFrame(Landroid/app/Activity;)V"\n                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->installTelegramPromoBanner(Landroid/app/Activity;)V"
                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->showWelcome(Landroid/app/Activity;)V"
            )
            activity_text = activity_text[:insert_at] + calls + activity_text[insert_at:]
            activity_file.write_text(activity_text, encoding="utf-8")
        elif "LocaleTranslator;->installHomeFlagFrame" not in activity_text:
            raise SystemExit("Welcome dialog is already injected but home flag frame call is missing; refusing ambiguous patch")

    # Report all source/target strings for human review.
    with (root.parent / "faceforge-localization-review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        import csv
        w = csv.writer(f)
        w.writerow(["russian","bulgarian","english","spanish"])
        for i, source in enumerate(strings):
            w.writerow([source, translations["bg"][i], translations["en"][i], translations["es"][i]])

if __name__ == "__main__":
    main()
