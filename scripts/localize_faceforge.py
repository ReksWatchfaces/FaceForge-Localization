#!/usr/bin/env python3
# Reviewed terminology is enforced for every full BG/EN/ES build.
# Rebuild trigger: verify complete FaceForge GZ localization package.
import argparse, base64, json, os, pathlib, re, time, urllib.error, urllib.request, xml.etree.ElementTree as ET
import argostranslate.translate
# Argos/Stanza legacy tokenizer checkpoints use the pre-2.6 PyTorch serialization format.
# The models are fetched from the official Argos model index.
import torch
_torch_load = torch.load
def _argos_legacy_torch_load(*args, **kwargs):
    kwargs["weights_only"] = False
    return _torch_load(*args, **kwargs)
torch.load = _argos_legacy_torch_load

LIBRE_ENDPOINTS = ("https://translate.lotigara.ru/translate", "https://lt.vern.cc/translate", "https://lt.psf.lt/translate", "https://translate.foxhaven.cyou/translate", "https://libretranslate.pussthecat.org/translate", "https://libretranslate.esmailelbob.xyz/translate", "https://translate.mentality.rip/translate", "https://translate.argosopentech.com/translate", "https://translate.terraprint.co/translate")
LANGS = ("bg", "en", "es")
MARKER = re.compile(r"FFLOC(\d{5})\s*[:：]?\s*")
LITERAL = re.compile(r'const-string(?:/jumbo)?\s+([vp]\d+),\s*("(?:\\.|[^"\\])*")')
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
PLACEHOLDER = re.compile(r"%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]")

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

def libre_batch(items, target):
    prepared = []
    saved = {}
    for idx, source in items:
        safe, tokens = protect(source)
        prepared.append(safe)
        saved[idx] = tokens
    last_error = None
    for endpoint in LIBRE_ENDPOINTS:
        try:
            body = json.dumps({"q": prepared, "source": "ru", "target": target, "format": "text"}).encode("utf-8")
            req = urllib.request.Request(endpoint, data=body, headers={"Content-Type":"application/json","User-Agent":"FaceForge-Localization/1.0"})
            with urllib.request.urlopen(req, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8"))
            translated = payload.get("translatedText")
            if not isinstance(translated, list) or len(translated) != len(items):
                raise RuntimeError(f"Unexpected batch response from {endpoint}: {str(payload)[:300]}")
            return {idx: unprotect(value, saved[idx]) for (idx, _), value in zip(items, translated)}
        except Exception as exc:
            last_error = exc
            print(f"Translation mirror {endpoint} unavailable: {exc}", flush=True)
    raise RuntimeError(f"All LibreTranslate mirrors failed for {target}: {last_error}")

def gemini_batch(items, target):
    """Translate a small batch with Gemini; return None only when no key is configured."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None
    language_names = {"bg": "Bulgarian", "en": "English", "es": "Spanish"}
    protected = {}
    indexed = []
    for i, source in items:
        safe, tokens = protect(source)
        protected[i] = tokens
        indexed.append({"id": i, "text": safe})
    prompt = (
        "You are a professional software UI localization translator for a watch-face designer app. "
        f"Translate each Russian source string into {language_names[target]}. "
        "Use natural, concise UI terminology appropriate to watch faces, watch complications, "
        "design tools and settings. Do not translate product names, code identifiers, file names, "
        "API names or technical tokens. Preserve every placeholder/token exactly. "
        "Do not add explanations. Return ONLY a valid JSON array of objects with keys id and text, "
        "one output for every input id, in the same order.\n"
        "Approved terminology: Стрелба (when it labels the watch-face type) = Analog / Аналогов; "
        "Digital = Цифров; Hybrid = Хибриден; von in the model/background section = Фон.\n"
        "Input JSON:\n" + json.dumps(indexed, ensure_ascii=False)
    )
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
            "maxOutputTokens": 4096
        }
    }
    request = urllib.request.Request(
        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent",
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": api_key},
        method="POST"
    )
    last_error = None
    for attempt in range(10):
        try:
            with urllib.request.urlopen(request, timeout=90) as response:
                payload = json.loads(response.read().decode("utf-8"))
            text = payload["candidates"][0]["content"]["parts"][0]["text"].strip()
            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
            decoded = json.loads(text)
            by_id = {int(row["id"]): unprotect(str(row["text"]).strip(), protected[int(row["id"])]) for row in decoded}
            expected = {i for i, _ in items}
            if set(by_id) != expected or any(not by_id[i] for i in expected):
                raise RuntimeError("Gemini returned missing, duplicate or empty translation rows")
            # Stay below the Gemini free-tier request-per-minute ceiling.
            time.sleep(5)
            return by_id
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:1200]
            last_error = RuntimeError(f"Gemini HTTP {exc.code}: {detail}")
            if exc.code not in (429, 500, 502, 503, 504):
                break
            retry_after = exc.headers.get("Retry-After", "")
            wait_seconds = None
            if retry_after:
                try:
                    wait_seconds = float(retry_after)
                except ValueError:
                    pass
            if wait_seconds is None:
                match = re.search(r"retry in\s+([0-9.]+)\s*s", detail, flags=re.I)
                if match:
                    wait_seconds = float(match.group(1))
            if wait_seconds is None:
                wait_seconds = min(60, 2 ** (attempt + 1))
            if attempt < 9:
                time.sleep(min(300, max(5, wait_seconds + 1)))
                continue
        except Exception as exc:
            last_error = exc
            if attempt < 9:
                time.sleep(min(30, 2 ** (attempt + 1)))
                continue
        break
    raise RuntimeError(f"Gemini translation failed for {target}: {last_error}")

def translate_all(strings, target, on_batch=None):
    result = {}
    batch_size = 24
    batches = [list(enumerate(strings))[i:i+batch_size] for i in range(0, len(strings), batch_size)]
    # Once every direct mirror has failed, stop retrying the same dead endpoints
    # for all remaining batches and continue with the installed offline models.
    libre_unavailable = False
    for completed, batch in enumerate(batches, 1):
        protected = {}
        parts = []
        for idx, source in batch:
            safe, tokens = protect(source)
            protected[idx] = tokens
            parts.append(f"FFLOC{idx:05d} {safe}")
        combined = "\n".join(parts)
        # Prefer Gemini for new/missing strings; preserve cache entries and reviewed overrides.
        if os.environ.get("GEMINI_API_KEY", "").strip():
            try:
                result.update(gemini_batch(batch, target))
                if on_batch:
                    on_batch({idx: result[idx] for idx, _ in batch})
                if completed % 5 == 0:
                    print(f"{target}: Gemini completed {completed}/{len(batches)} batches", flush=True)
                continue
            except Exception as exc:
                # Do not silently downgrade translation quality after Gemini rate limits.
                # Stop the run; successful batches have already been checkpointed to cache.
                if "Gemini HTTP 429" in str(exc):
                    raise RuntimeError(
                        f"Gemini rate limit persisted for {target} batch {completed}; "
                        "stopping safely so the next run can resume from cached batches."
                    ) from exc
                print(f"Gemini batch {completed} failed; using existing fallback translators: {exc}", flush=True)
        if target == "bg" and not libre_unavailable:
            try:
                result.update(libre_batch(batch, target))
                if completed % 5 == 0:
                    print(f"{target}: direct translation completed {completed}/{len(batches)} batches", flush=True)
                if on_batch:
                    on_batch({idx: result[idx] for idx, _ in batch})
                continue
            except Exception as exc:
                libre_unavailable = True
                print(f"Direct RU->BG batch {completed} unavailable; disabling failed mirrors for remaining batches and using offline fallback: {exc}", flush=True)
        # The installed models are ru->en and en->(bg|es), so translate in two hops.
        intermediate = argostranslate.translate.translate(combined, "ru", "en")
        translated = intermediate if target == "en" else argostranslate.translate.translate(intermediate, "en", target)
        marker = re.compile(r"FFLOC(\d{5})")
        matches = list(marker.finditer(translated))
        expected = {idx for idx, _ in batch}
        observed = [int(match.group(1)) for match in matches]
        # Argos can occasionally rewrite marker digits. Accept a batch only if
        # every marker is unique and belongs to this exact batch; otherwise
        # retry each phrase independently instead of indexing an unknown key.
        valid_markers = (len(matches) == len(batch)
                         and len(set(observed)) == len(batch)
                         and set(observed) == expected)
        if valid_markers:
            for pos, match in enumerate(matches):
                finish = matches[pos+1].start() if pos+1 < len(matches) else len(translated)
                value = translated[match.end():finish].strip()
                idx = int(match.group(1))
                if value:
                    result[idx] = unprotect(value, protected[idx])
        # If the tokenizer altered a marker, retry only this batch phrase by phrase.
        if any(idx not in result for idx, _ in batch):
            for idx, source in batch:
                if idx in result:
                    continue
                safe, tokens = protect(source)
                intermediate = argostranslate.translate.translate(safe, "ru", "en")
                value = intermediate if target == "en" else argostranslate.translate.translate(intermediate, "en", target)
                result[idx] = unprotect(value, tokens)
        if on_batch:
            on_batch({idx: result[idx] for idx, _ in batch if idx in result})
        if completed % 5 == 0:
            print(f"{target}: completed {completed}/{len(batches)} batches", flush=True)
    if len(result) != len(strings) or any(not v for v in result.values()):
        raise RuntimeError(f"Incomplete {target} translation: {len(result)}/{len(strings)}")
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
                "Night", "Squares", "Glowing", "Капката", "Капля",
                "Sperfat", "Superfat", "Fatty", "Antique Brass", "Antique Brass Finish",
                "Serifs", "S Serifs", "Glowing Power", "Neez", "Neon",
                "Counter-odmeter", "Counter-odometer", "Counter Odometer",
                "Drop", "Стрелба", "Analog", "Digital", "Hybrid"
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
    # Human-reviewed FaceForge terminology overrides. These are applied after
    # machine translation so known UI terms remain consistent in all locales.
    reviewed = {
        "Стрелба": ("Аналогов", "Analog", "Analógico"),
        "Analog": ("Аналогов", "Analog", "Analógico"),
        "Digital": ("Цифров", "Digital", "Digital"),
        "Hybrid": ("Хибриден", "Hybrid", "Híbrido"),
        "von": ("Фон", "Background", "Fondo"),
        "Superfat": ("Суперплосък", "Superflat", "Superplano"),
        "Sperfat": ("Суперплосък", "Superflat", "Superplano"),
        "Fatty": ("Плътен", "Bold", "Grueso"),
        "Antique Brass": ("Античен месинг", "Antique Brass", "Latón antiguo"),
        "Antique Brass Finish": ("Покритие от античен месинг", "Antique Brass Finish", "Acabado de latón antiguo"),
        "Serifs": ("Серифи", "Serifs", "Serifas"),
        "S Serifs": ("Серифи", "Serifs", "Serifas"),
        "Glowing Power": ("Светеща мощност", "Glowing Power", "Potencia luminosa"),
        "Neez": ("Неон", "Neon", "Neón"),
        "Neon": ("Неон", "Neon", "Neón"),
        "Counter-odmeter": ("Брояч на изминатото разстояние", "Odometer Counter", "Contador de distancia"),
        "Counter-odometer": ("Брояч на изминатото разстояние", "Odometer Counter", "Contador de distancia"),
        "Counter Odometer": ("Брояч на изминатото разстояние", "Odometer Counter", "Contador de distancia"),
        "Drop": ("Капка", "Drop", "Gota"),
        "Капката": ("Капка", "Drop", "Gota"),
    }
    for source, values in reviewed.items():
        if source in strings:
            for column, lang in enumerate(LANGS):
                translations[lang][strings.index(source)] = values[column]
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
                "\n    invoke-static/range {p0 .. p0}, Lru/sheriff79/faceforge/LocaleTranslator;->installHomePromoBanner(Landroid/app/Activity;)V"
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
