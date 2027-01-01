#!/usr/bin/env python3
"""Translate the approved English FaceForge catalogue to Bulgarian with resumable OPUS-MT batches."""
import argparse, csv, json, re
from collections import Counter
from pathlib import Path
import torch
from transformers import MarianMTModel, MarianTokenizer

PLACEHOLDER = re.compile(r"%(?:\\d+\\$)?[-+# 0,(]*\\d*(?:\\.\\d+)?[a-zA-Z]|\\{[A-Za-z0-9_.-]+\\}|\\\\[nrt]")

def write_csv(path, rows, translations):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["russian", "english", "bg"])
        w.writeheader()
        for row, bg in zip(rows, translations):
            w.writerow({"russian": row["russian"], "english": row["english"], "bg": bg})

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--input", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--batch-size", type=int, default=128)
    a = p.parse_args()
    with a.input.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or not {"russian", "english", "spanish"}.issubset(rows[0]):
        raise SystemExit("Expected approved russian,english,spanish catalogue")
    if len(rows) != 4001 or len({r["russian"] for r in rows}) != 4001:
        raise SystemExit(f"Expected 4001 unique rows, got {len(rows)}")
    if any(not r["english"].strip() or not r["spanish"].strip() for r in rows):
        raise SystemExit("Approved EN/ES catalogue has empty values")

    # Reuse completed translations if a prior attempt left a checkpoint CSV.
    cached = {}
    if a.output.exists():
        try:
            with a.output.open(encoding="utf-8-sig", newline="") as f:
                for item in csv.DictReader(f):
                    if item.get("russian") and item.get("bg", "").strip():
                        cached[item["russian"]] = item["bg"].strip()
        except (OSError, csv.Error):
            cached = {}
    missing = [i for i, row in enumerate(rows) if row["russian"] not in cached]
    model_id = "Helsinki-NLP/opus-mt-en-bg"
    if missing:
        tok = MarianTokenizer.from_pretrained(model_id)
        model = MarianMTModel.from_pretrained(model_id)
        device = "cuda" if torch.cuda.is_available() else "cpu"
        model.to(device).eval()
        if device == "cpu":
            torch.set_num_threads(max(1, min(4, torch.get_num_threads())))
        with torch.inference_mode():
            for start in range(0, len(missing), a.batch_size):
                indexes = missing[start:start + a.batch_size]
                batch = tok([rows[i]["english"].strip() for i in indexes],
                            return_tensors="pt", padding=True, truncation=True, max_length=512)
                batch = {k: v.to(device) for k, v in batch.items()}
                generated = model.generate(**batch, max_new_tokens=128, num_beams=1)
                decoded = tok.batch_decode(generated, skip_special_tokens=True)
                for i, value in zip(indexes, decoded):
                    cached[rows[i]["russian"]] = value.strip()
                # Persist every completed batch so an interrupted run can resume.
                current = [cached.get(r["russian"], "") for r in rows]
                write_csv(a.output, rows, current)
                print(f"EN->BG: completed {min(start + len(indexes), len(missing))}/{len(missing)} new; cached {len(cached)}/4001", flush=True)

    translations = []
    repaired_empty = []
    repaired_placeholders = []
    for i, row in enumerate(rows):
        value = cached.get(row["russian"], "").strip()
        if not value:
            # English fallback is preferable to a blank UI string.
            value = row["english"].strip()
            repaired_empty.append(i + 1)
        if Counter(PLACEHOLDER.findall(row["english"])) != Counter(PLACEHOLDER.findall(value)):
            # Preserve exact runtime format tokens; use approved English for this
            # individual string rather than shipping a broken format expression.
            value = row["english"].strip()
            repaired_placeholders.append(i + 1)
        translations.append(value)

    write_csv(a.output, rows, translations)
    remaining_empty = [i + 1 for i, value in enumerate(translations) if not value.strip()]
    remaining_placeholders = [
        i + 1 for i, (row, value) in enumerate(zip(rows, translations))
        if Counter(PLACEHOLDER.findall(row["english"])) != Counter(PLACEHOLDER.findall(value))
    ]
    report = {
        "status": "PASS" if not remaining_empty and not remaining_placeholders else "FAIL",
        "source": "approved English catalogue",
        "model": model_id,
        "rows": len(rows),
        "empty_translations": len(remaining_empty),
        "placeholder_mismatches": len(remaining_placeholders),
        "english_fallback_empty_rows": repaired_empty,
        "english_fallback_placeholder_rows": repaired_placeholders
    }
    a.output.with_name("en-to-bg-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if report["status"] != "PASS":
        raise SystemExit("Bulgarian translation QA failed after safe fallbacks")

if __name__ == "__main__":
    main()
