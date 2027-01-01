#!/usr/bin/env python3
import argparse, base64, csv, json, os, pathlib, re, time
import torch
from transformers import MarianMTModel, MarianTokenizer

LANGS = ("bg", "en", "es")
MODELS = {
    "ru-bg": "Helsinki-NLP/opus-mt-ru-bg",
    "ru-en": "Helsinki-NLP/opus-mt-ru-en",
    "en-es": "Helsinki-NLP/opus-mt-en-es",
}
MARKER = re.compile(r"FFLOC(\d{5})\s*[:：]?\s*")
LITERAL = re.compile(r'const-string(?:/jumbo)?\s+([vp]\d+),\s*("(?:\\.|[^"\\])*")')
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
PLACEHOLDER = re.compile(r'%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]')
MAX_SOURCE_TOKENS = 220
INFERENCE_BATCH_SIZE = 128
MODEL_CACHE = {}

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
    if pair in MODEL_CACHE:
        return MODEL_CACHE[pair]
    model_name = MODELS[pair]
    print(f"Loading OPUS-MT {pair}: {model_name}", flush=True)
    tokenizer = MarianTokenizer.from_pretrained(model_name, use_fast=True)
    model = MarianMTModel.from_pretrained(model_name)
    model.eval()
    if torch.cuda.is_available():
        model = model.to("cuda")
    else:
        torch.set_num_threads(min(4, max(1, os.cpu_count() or 2)))
    MODEL_CACHE[pair] = (tokenizer, model)
    return tokenizer, model

def split_long_text(text, tokenizer, max_tokens=MAX_SOURCE_TOKENS):
    """Split long strings at sentence/word boundaries before OPUS tokenization."""
    if len(tokenizer.encode(text, add_special_tokens=True)) <= max_tokens:
        return [text]
    sentences = re.split(r'(?<=[.!?。！？])\s+', text)
    chunks, current = [], ""
    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue
        candidate = (current + " " + sentence).strip()
        if len(tokenizer.encode(candidate, add_special_tokens=True)) <= max_tokens:
            current = candidate
            continue
        if current:
            chunks.append(current)
            current = ""
        words = sentence.split()
        piece = ""
        for word in words:
            candidate = (piece + " " + word).strip()
            if len(tokenizer.encode(candidate, add_special_tokens=True)) <= max_tokens:
                piece = candidate
            else:
                if piece:
                    chunks.append(piece)
                piece = word
                if len(tokenizer.encode(piece, add_special_tokens=True)) > max_tokens:
                    # Extremely long unbroken token: tokenizer truncation is avoided
                    # by splitting the raw text into bounded character windows.
                    for offset in range(0, len(piece), 300):
                        chunks.append(piece[offset:offset+300])
                    piece = ""
        current = piece
    if current:
        chunks.append(current)
    return chunks or [text[:1000]]

def opus_translate_texts(texts, pair):
    tokenizer, model = get_model(pair)
    # Keep chunks from similarly sized inputs together. This avoids wasting CPU
    # time padding every batch to its longest, unrelated string.
    chunks = []
    for owner, source in enumerate(texts):
        for part_index, part in enumerate(split_long_text(source, tokenizer)):
            token_count = len(tokenizer.encode(part, add_special_tokens=True))
            chunks.append((token_count, owner, part_index, part))
    chunks.sort(key=lambda item: item[0])
    translated_chunks = [[] for _ in texts]
    device = "cuda" if torch.cuda.is_available() else "cpu"
    total_batches = (len(chunks) + INFERENCE_BATCH_SIZE - 1) // INFERENCE_BATCH_SIZE
    started = time.monotonic()
    for offset in range(0, len(chunks), INFERENCE_BATCH_SIZE):
        batch_no = offset // INFERENCE_BATCH_SIZE + 1
        batch = chunks[offset:offset+INFERENCE_BATCH_SIZE]
        source_texts = [item[3] for item in batch]
        encoded = tokenizer(source_texts, return_tensors="pt", padding=True, truncation=False)
        if device == "cuda":
            encoded = {k: v.to(device) for k, v in encoded.items()}
        input_max_tokens = int(encoded["input_ids"].shape[1])
        with torch.inference_mode():
            generated = model.generate(**encoded, num_beams=1, do_sample=False, max_new_tokens=288)
        decoded = tokenizer.batch_decode(generated, skip_special_tokens=True)
        output_max_tokens = int(generated.shape[1])
        print(f"OPUS-MT {pair}: input_max={input_max_tokens} tokens; generated_max={output_max_tokens} tokens", flush=True)
        for (_, owner, part_index, _), value in zip(batch, decoded):
            translated_chunks[owner].append((part_index, value))
        elapsed = max(time.monotonic() - started, 0.001)
        print(f"OPUS-MT {pair}: {batch_no}/{total_batches} batches; {offset + len(batch)}/{len(chunks)} chunks; {elapsed:.1f}s elapsed", flush=True)
    return [" ".join(value for _, value in sorted(parts)).strip() for parts in translated_chunks]

def translate_all(strings, target, on_batch=None):
    """Translate Russian UI strings directly to Bulgarian, English or Spanish."""
    if target not in ("bg", "en", "es"):
        raise ValueError(f"Unsupported target language: {target}")
    result = {}
    pending = list(enumerate(strings))
    batch_count = (len(pending) + INFERENCE_BATCH_SIZE - 1) // INFERENCE_BATCH_SIZE
    translation_started = time.monotonic()
    for batch_no, offset in enumerate(range(0, len(pending), INFERENCE_BATCH_SIZE), 1):
        batch = pending[offset:offset+INFERENCE_BATCH_SIZE]
        safe_texts, saved_tokens = [], []
        for _, source in batch:
            safe, tokens = protect(source)
            safe_texts.append(safe)
            saved_tokens.append(tokens)
        if target == "bg":
            # The ru-bg model supports both Cyrillic and Latin Bulgarian;
            # explicitly request the standard Cyrillic target.
            bulgarian_inputs = [">>bul<< " + text for text in safe_texts]
            translated = opus_translate_texts(bulgarian_inputs, "ru-bg")
        else:
            english = opus_translate_texts(safe_texts, "ru-en")
            translated = english if target == "en" else opus_translate_texts(english, "en-es")
        for (idx, _), value, tokens in zip(batch, translated, saved_tokens):
            result[idx] = unprotect(value, tokens)
        if on_batch:
            on_batch({idx: result[idx] for idx, _ in batch})
        elapsed = max(time.monotonic() - translation_started, 0.001)
        rate = len(result) / elapsed * 60
        print(f"OPUS-MT {target}: {batch_no}/{batch_count} batches ({len(result)}/{len(strings)} strings); {rate:.1f} strings/min", flush=True)
    for idx, value in list(result.items()):
        if not value.strip():
            source = strings[idx]
            safe, saved = protect(source)
            recovered = ""
            for attempt in range(1, 4):
                english_one = opus_translate_texts([safe], "ru-en")[0].strip()
                recovered = english_one if target == "en" else (
                    opus_translate_texts([english_one], "en-es")[0].strip() if english_one else "")
                if recovered:
                    result[idx] = unprotect(recovered, saved)
                    break
            if not result[idx].strip():
                raise RuntimeError(f"OPUS-MT returned an empty {target} translation after 3 retries; source={source!r}")
    if len(result) != len(strings):
        raise RuntimeError(f"Incomplete OPUS-MT {target} translation: {len(result)}/{len(strings)}")
    return result

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decoded", type=pathlib.Path)
    args = ap.parse_args()
    root = args.decoded
    # Redirect legacy 4PDA links in the About section to the requested Telegram community.
    # This is deliberately separate from LocaleTranslator's draggable floating button.
    legacy_link = re.compile(r'(?i)(?:https?://)?(?:www\\.)?4pda\\.[A-Za-z0-9.-]+(?:/[^\\s"\\\\]*)?')
    link_files = (".smali", ".xml", ".json", ".properties", ".txt", ".html")
    replaced_links = 0
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in link_files:
            continue
        try:
            original = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        updated, count = legacy_link.subn("https://t.me/SamsungGalaxywatchBulgaria", original)
        if count:
            path.write_text(updated, encoding="utf-8")
            replaced_links += count
            print(f"Redirected {count} legacy 4PDA link(s) in {path}")
    print(f"Total legacy 4PDA links redirected: {replaced_links}")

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
    # The complete 120-topic Help/Instructions catalogue is compiled into this
    # synthetic callback outside the FaceForge package; include it explicitly.
    help_files = list(root.glob("smali*/com/google/a/a/a/a/A*ExternalSyntheticLambda0.smali"))
    if not help_files:
        raise SystemExit("Instructions help content class A$ExternalSyntheticLambda0.smali not found")
    targets.extend(help_files)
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
            if not value.strip():
                continue
            # Tiny uppercase Cyrillic fragments can be split out of compiled Compose
            # text and are not standalone UI labels. "ЖМ" is one such fragment in
            # this APK; sending it to OPUS-MT repeatedly produces an empty sequence.
            if value.strip() == "ЖМ":
                continue
            if len(value.strip()) == 1 and CYRILLIC.fullmatch(value.strip()):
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
    if not isinstance(cache, dict):
        cache = {}
    # Version each target-language cache independently. Bulgarian is generated
    # directly from Russian; English and Spanish retain their established pipeline.
    ENGINE_VERSIONS = {
        "bg": "opus-mt-ru-bg-v2-bul",
        "en": "opus-mt-ru-en-v6-clean",
    }
    for lang, engine in ENGINE_VERSIONS.items():
        cache_key = "_engine_" + lang
        if cache.get(cache_key) != engine:
            print(f"Invalidating stale {lang.upper()} translation cache; rebuilding.", flush=True)
            cache[lang] = {}
            cache[cache_key] = engine
            temporary_cache = cache_path.with_suffix(".tmp")
            temporary_cache.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            temporary_cache.replace(cache_path)

    translations = {}
    for lang in LANGS:
        known = cache.get(lang, {})
        # Keep the existing Spanish catalogue; rebuild only English when its engine version changes.
        missing = [source for source in strings if not known.get(source)]
        if missing:
            print(f"Translating {len(missing)} uncached strings to {lang}...", flush=True)
            def save_completed_batch(batch_values):
                # Persist every completed batch so an interrupted Actions run
                # never discards hours of already translated strings.
                known.update({missing[i]: value for i, value in batch_values.items()})
                cache[lang] = known
                if lang in ENGINE_VERSIONS:
                    cache["_engine_" + lang] = ENGINE_VERSIONS[lang]
                temporary_cache = cache_path.with_suffix(".tmp")
                temporary_cache.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                temporary_cache.replace(cache_path)
            new_values = translate_all(missing, lang, on_batch=save_completed_batch)
            known.update({source: new_values[i] for i, source in enumerate(missing)})
            cache[lang] = known
            if lang in ENGINE_VERSIONS:
                cache["_engine_" + lang] = ENGINE_VERSIONS[lang]
            cache_path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        else:
            print(f"Using cached {lang} translations for all {len(strings)} strings.", flush=True)
        translations[lang] = {i: known[source] for i, source in enumerate(strings)}
    # Runtime lookup: base64(Russian)=base64(BG),base64(EN),base64(ES)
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
    # Replace the original author's 4PDA profile action with the community Telegram group.
    author_link_files = list(root.glob("smali*/ru/sheriff79/faceforge/ui/CityScreenKt*ExternalSyntheticLambda13.smali"))
    if not author_link_files:
        raise SystemExit("Author profile link class CityScreenKt$ExternalSyntheticLambda13.smali not found")
    old_author_url = "https://4pda.to/forum/index.php?showuser=2456369"
    new_author_url = "https://t.me/SamsungGalaxywatchBulgaria"
    for author_link_file in author_link_files:
        author_link_text = author_link_file.read_text(encoding="utf-8", errors="replace")
        if old_author_url in author_link_text:
            if author_link_text.count(old_author_url) != 1:
                raise SystemExit(f"Expected one 4PDA author URL in {author_link_file}")
            author_link_file.write_text(author_link_text.replace(old_author_url, new_author_url, 1), encoding="utf-8")
        elif new_author_url not in author_link_text:
            raise SystemExit(f"Neither the original 4PDA nor the Telegram author URL was found in {author_link_file}")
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
                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->installWorkshopTileFrame(Landroid/app/Activity;)V"
                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->installControls(Landroid/app/Activity;)V"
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
        w.writerow(["russian", "bulgarian", "english", "spanish"])
        for i, source in enumerate(strings):
            w.writerow([source, translations["bg"][i], translations["en"][i], translations["es"][i]])

if __name__ == "__main__":
    main()
