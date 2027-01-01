#!/usr/bin/env python3
"""Translate the approved English catalogue to Bulgarian with resumable, length-aware OPUS-MT batches.

OPUS-MT/Marian is not a long-document translator. Long UI instructions are split
at paragraph/sentence boundaries into model-safe chunks, translated, then joined
back in their original order. Similar-length chunks are batched together to avoid
padding every short string to the length of the longest string in a batch.
"""
import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

import torch
from transformers import MarianMTModel, MarianTokenizer

PLACEHOLDER = re.compile(r"%(?:\\d+\\$)?[-+# 0,(]*\\d*(?:\\.\\d+)?[a-zA-Z]|\\{[A-Za-z0-9_.-]+\\}|\\\\[nrt]")
SENTENCE_END = re.compile(r"(?<=[.!?。！？])\\s+")
WORD = re.compile(r"\\S+")


def split_long_text(text, tokenizer, max_tokens):
    """Split without dropping content; prefer paragraphs, then sentences, then words."""
    text = (text or "").strip()
    if not text:
        return [""]
    paragraphs = re.split(r"(\\n\\s*\\n)", text)
    units = []
    for para in paragraphs:
        if not para.strip():
            units.append(para)
            continue
        sentences = SENTENCE_END.split(para)
        for sentence in sentences:
            if len(tokenizer(sentence, add_special_tokens=True)["input_ids"]) <= max_tokens:
                units.append(sentence)
                continue
            # A single unusually long sentence: split by whitespace, keeping every word.
            words = WORD.findall(sentence)
            current = []
            for word in words:
                candidate = " ".join(current + [word])
                if current and len(tokenizer(candidate, add_special_tokens=True)["input_ids"]) > max_tokens:
                    units.append(" ".join(current))
                    current = [word]
                else:
                    current.append(word)
            if current:
                units.append(" ".join(current))
    # Merge adjacent small units back together while remaining under the model limit.
    chunks, current = [], ""
    for unit in units:
        candidate = current + unit if (not current or unit.startswith("\\n")) else current + " " + unit
        if current and len(tokenizer(candidate, add_special_tokens=True)["input_ids"]) > max_tokens:
            chunks.append(current.strip())
            current = unit
        else:
            current = candidate
    if current.strip():
        chunks.append(current.strip())
    return chunks or [text]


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
    p.add_argument("--batch-size", type=int, default=192)
    p.add_argument("--max-input-tokens", type=int, default=420)
    p.add_argument("--threads", type=int, default=0, help="0 = use available CPU cores (max 8)")
    a = p.parse_args()
    if a.batch_size < 1 or a.max_input_tokens < 64:
        raise SystemExit("batch-size must be positive and max-input-tokens must be >= 64")

    with a.input.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows or not {"russian", "english", "spanish"}.issubset(rows[0]):
        raise SystemExit("Expected approved russian,english,spanish catalogue")
    if len(rows) != 4001 or len({r["russian"] for r in rows}) != 4001:
        raise SystemExit(f"Expected 4001 unique rows, got {len(rows)}")
    if any(not r["english"].strip() or not r["spanish"].strip() for r in rows):
        raise SystemExit("Approved EN/ES catalogue has empty values")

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
            thread_count = a.threads or min(8, max(1, __import__("os").cpu_count() or 1))
            torch.set_num_threads(thread_count)
            print(f"OPUS device=CPU, torch threads={thread_count}", flush=True)
        else:
            print(f"OPUS device={device}", flush=True)

        # Split every long source string before tokenization; retain chunk order.
        chunk_jobs = []
        chunks_by_row = {}
        for row_index in missing:
            chunks = split_long_text(rows[row_index]["english"], tok, a.max_input_tokens)
            chunks_by_row[row_index] = [""] * len(chunks)
            for part_index, chunk in enumerate(chunks):
                chunk_jobs.append((row_index, part_index, chunk,
                                   len(tok(chunk, add_special_tokens=True)["input_ids"])))
        # Length bucketing drastically reduces padding and wasted CPU attention work.
        chunk_jobs.sort(key=lambda item: item[3])
        total_chunks = len(chunk_jobs)
        completed_chunks = 0
        completed_rows = 0
        with torch.inference_mode():
            for start in range(0, total_chunks, a.batch_size):
                jobs = chunk_jobs[start:start + a.batch_size]
                batch = tok([job[2] for job in jobs], return_tensors="pt",
                            padding=True, truncation=False)
                batch = {k: v.to(device) for k, v in batch.items()}
                generated = model.generate(**batch, max_new_tokens=192, num_beams=1,
                                            use_cache=True)
                decoded = tok.batch_decode(generated, skip_special_tokens=True)
                for job, value in zip(jobs, decoded):
                    row_index, part_index = job[0], job[1]
                    chunks_by_row[row_index][part_index] = value.strip()
                completed_chunks += len(jobs)

                # Commit complete source rows only, so interruption never stores a partial paragraph.
                for row_index in list(chunks_by_row):
                    parts = chunks_by_row[row_index]
                    if all(parts) and row_index not in cached:
                        cached[rows[row_index]["russian"]] = " ".join(parts)
                        completed_rows += 1
                current = [cached.get(r["russian"], "") for r in rows]
                write_csv(a.output, rows, current)
                print(
                    f"EN->BG: completed {completed_chunks}/{total_chunks} chunks; "
                    f"{completed_rows}/{len(missing)} new strings; cached {len(cached)}/4001",
                    flush=True
                )

    translations = []
    repaired_empty = []
    repaired_placeholders = []
    for i, row in enumerate(rows):
        value = cached.get(row["russian"], "").strip()
        if not value:
            value = row["english"].strip()
            repaired_empty.append(i + 1)
        if Counter(PLACEHOLDER.findall(row["english"])) != Counter(PLACEHOLDER.findall(value)):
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
        "long_text_strategy": "paragraph-sentence-word chunking; length-bucketed batches",
        "batch_size": a.batch_size,
        "max_input_tokens_per_chunk": a.max_input_tokens,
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
