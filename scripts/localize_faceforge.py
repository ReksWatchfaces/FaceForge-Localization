#!/usr/bin/env python3
import argparse, base64, concurrent.futures, json, pathlib, re, time, urllib.error, urllib.parse, urllib.request, xml.etree.ElementTree as ET

ENDPOINT = "https://translate.googleapis.com/translate_a/single"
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

def google_batch(items, target):
    lines = []
    protected = {}
    for idx, source in items:
        safe, saved = protect(source)
        protected[idx] = saved
        lines.append(f"FFLOC{idx:05d}: {safe}")
    q = "\n".join(lines)
    params = urllib.parse.urlencode({"client":"gtx","sl":"ru","tl":target,"dt":"t","q":q})
    req = urllib.request.Request(ENDPOINT+"?"+params, headers={"User-Agent":"Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as response:
        payload = json.loads(response.read().decode("utf-8"))
    translated = "".join(part[0] for part in payload[0] if part and part[0])
    matches = list(MARKER.finditer(translated))
    out = {}
    for pos, m in enumerate(matches):
        end = matches[pos+1].start() if pos+1 < len(matches) else len(translated)
        value = translated[m.end():end].strip()
        idx = int(m.group(1))
        if idx in protected and value:
            out[idx] = unprotect(value, protected[idx])
    if len(out) != len(items):
        # Retry individually; never silently ship untranslated entries.
        for idx, source in items:
            if idx in out:
                continue
            safe, saved = protect(source)
            p = urllib.parse.urlencode({"client":"gtx","sl":"ru","tl":target,"dt":"t","q":safe})
            req = urllib.request.Request(ENDPOINT+"?"+p, headers={"User-Agent":"Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=25) as response:
                data = json.loads(response.read().decode("utf-8"))
            value = "".join(part[0] for part in data[0] if part and part[0]).strip()
            out[idx] = unprotect(value, saved)
    return out

def translate_all(strings, target):
    result = {}
    indexed = list(enumerate(strings))
    batches = [indexed[i:i+12] for i in range(0, len(indexed), 12)]
    for completed, batch in enumerate(batches, 1):
        for attempt in range(5):
            try:
                result.update(google_batch(batch, target))
                break
            except urllib.error.HTTPError as exc:
                if exc.code == 429 and attempt < 4:
                    delay = 15 * (attempt + 1)
                    print(f"{target}: translation rate limited; waiting {delay}s", flush=True)
                    time.sleep(delay)
                elif attempt == 4:
                    raise
                else:
                    time.sleep(3 * (attempt + 1))
            except Exception:
                if attempt == 4:
                    raise
                time.sleep(3 * (attempt + 1))
        if completed % 10 == 0:
            print(f"{target}: completed {completed}/{len(batches)} batches", flush=True)
        time.sleep(0.5)
    if len(result) != len(strings) or any(not v for v in result.values()):
        raise RuntimeError(f"Incomplete {target} translation: {len(result)}/{len(strings)}")
    return result

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decoded", type=pathlib.Path)
    args = ap.parse_args()
    root = args.decoded
    package_root = root / "smali_classes2/ru/sheriff79/faceforge/ui"
    if not package_root.exists():
        candidates = list(root.glob("smali*/ru/sheriff79/faceforge/ui"))
        if not candidates:
            raise SystemExit("FaceForge UI Smali directory not found")
    targets = []
    for base in root.glob("smali*/ru/sheriff79/faceforge/ui"):
        targets.extend(base.rglob("*.smali"))
    for pattern in ("smali*/ru/sheriff79/faceforge/MainActivity.smali",
                    "smali*/androidx/compose/ui/spatial/RectList.smali"):
        for p in root.glob(pattern):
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
            if CYRILLIC.search(value):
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
        missing = [source for source in strings if not known.get(source)]
        if missing:
            print(f"Translating {len(missing)} uncached strings to {lang}...", flush=True)
            new_values = translate_all(missing, lang)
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
            key = base64.b64encode(source.encode("utf-8")).decode("ascii")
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
    # Report all source/target strings for human review.
    with (root.parent / "faceforge-localization-review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        import csv
        w = csv.writer(f)
        w.writerow(["russian","bulgarian","english","spanish"])
        for i, source in enumerate(strings):
            w.writerow([source, translations["bg"][i], translations["en"][i], translations["es"][i]])

if __name__ == "__main__":
    main()
