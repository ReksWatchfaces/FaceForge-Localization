#!/usr/bin/env python3
# Reviewed terminology is enforced for every full BG/EN/ES build.
# Rebuild trigger: verify complete FaceForge GZ localization package.
import argparse, base64, json, pathlib, re, xml.etree.ElementTree as ET

LANGS = ("bg", "en", "es")
MARKER = re.compile(r"FFLOC(\d{5})\s*[:：]?\s*")
LITERAL = re.compile(r'const-string(?:/jumbo)?\s+([vp]\d+),\s*("(?:\\.|[^"\\])*")')
CYRILLIC = re.compile(r"[А-Яа-яЁё]")
PLACEHOLDER = re.compile(r"%(?:\d+\$)?[-#+ 0,(]*\d*(?:\.\d+)?[a-zA-Z]|\{[A-Za-z0-9_.-]+\}|\\[nrt]")

def smali_unquote(s):
    return json.loads(s)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("decoded", type=pathlib.Path)
    ap.add_argument("--bg-final-csv", type=pathlib.Path,
                    help="QA-passed Bulgarian translation CSV (russian,bg)")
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
    # Generate EN first so it is available as the fallback for any missing BG row.
    for lang in ("en", "bg", "es"):
        if lang == "bg" and args.bg_final_csv:
            import csv
            if not args.bg_final_csv.is_file():
                raise SystemExit(f"QA-passed Bulgarian CSV not found: {args.bg_final_csv}")
            with args.bg_final_csv.open("r", encoding="utf-8-sig", newline="") as source_file:
                reader = csv.DictReader(source_file)
                if not {"russian", "bg"}.issubset(set(reader.fieldnames or [])):
                    raise SystemExit("Bulgarian CSV must contain russian and bg columns")
                bg_map = {}
                for row in reader:
                    source = row.get("russian", "")
                    value = row.get("bg", "").strip()
                    if source and value:
                        bg_map[source] = value
            missing_bg = [source for source in strings if not bg_map.get(source)]
            translations["bg"] = {
                i: bg_map.get(source) or translations["en"][i]
                for i, source in enumerate(strings)
            }
            print(
                f"Loaded QA-passed Bulgarian CSV: {len(bg_map)} rows; "
                f"{len(missing_bg)} missing UI strings use English fallback.",
                flush=True
            )
            continue
        known = cache.get(lang, {})
        # Refresh Bulgarian only when no QA-final CSV was supplied.
        missing = [source for source in strings if not known.get(source)]
        if missing:
            raise SystemExit(
                f"Missing {len(missing)} existing {lang.upper()} translations in the saved cache. "
                "Machine translation is disabled; restore the approved existing locale catalogue/cache "
                "before building. No EN/ES strings were regenerated."
            )
        print(f"Preserving existing {lang.upper()} translations from cache: {len(strings)} strings.", flush=True)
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
                # The QA-final CSV is authoritative for Bulgarian; keep the
                # existing reviewed overrides for EN/ES only.
                if lang == "bg" and args.bg_final_csv:
                    continue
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
