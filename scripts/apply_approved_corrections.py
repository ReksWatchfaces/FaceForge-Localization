#!/usr/bin/env python3
"""Overlay human-reviewed BG/EN/ES strings onto an existing FaceForge localization asset.

This script does not invoke machine translation. Run it against an extracted,
already-translated APK directory to preserve the existing translation catalogue.
"""
import argparse
import base64
import csv
from pathlib import Path

LANGS = ("bulgarian", "english", "spanish")

def decode(value):
    value += "=" * ((4 - len(value) % 4) % 4)
    return base64.b64decode(value).decode("utf-8")

def encode(value):
    return base64.b64encode(value.encode("utf-8")).decode("ascii")

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("decoded_apk", type=Path, help="Extracted existing APK directory")
    parser.add_argument("--corrections", type=Path,
                        default=Path(__file__).resolve().parents[1] / "localization/approved-corrections.csv")
    args = parser.parse_args()
    asset = args.decoded_apk / "assets/faceforge-localization.properties"
    if not asset.is_file():
        raise SystemExit(f"Existing localization asset not found: {asset}")

    corrections = {}
    with args.corrections.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            source = row["russian"].strip()
            corrections[source] = [row[name] for name in LANGS]

    updated = []
    applied = set()
    for line in asset.read_text(encoding="ascii").splitlines():
        if not line or "=" not in line:
            updated.append(line)
            continue
        key, raw_values = line.split("=", 1)
        source = decode(key).strip()
        if source in corrections:
            values = corrections[source]
            updated.append(key + "=" + ",".join(encode(value) for value in values))
            applied.add(source)
        else:
            updated.append(line)

    missing = sorted(set(corrections) - applied)
    if missing:
        raise SystemExit("Correction keys missing from existing APK asset: " + repr(missing))
    asset.write_text("\\n".join(updated) + "\\n", encoding="ascii")
    print(f"Applied {len(applied)} reviewed corrections; no translation model was run.")

if __name__ == "__main__":
    main()
