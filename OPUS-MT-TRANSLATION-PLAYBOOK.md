# OPUS-MT Translation Playbook

Reusable translation method established and validated on FaceForge. Keep this guide with the working OPUS-MT implementation so future application-localization projects can reuse the process instead of starting from zero.

## Verified baseline

- Repository: `ReksWatchfaces/FaceForge-Localization`
- Working branch: `opus-mt-full-test` (do not copy this work to `main automatically).
- FaceForge source language: Russian.
- Models used:
  - Bulgarian: `Helsinki-NLP/opus-mt-ru-bg`
  - English: `Helsinki-NLP/opus-mt-ru-en`
  - Spanish: `Helsinki-NLP/opus-mt-ru-es`
- Runtime: Python 3.11, PyTorch, Hugging Face Transformers, SentencePiece and Sacremoses.
- Successful final Bulgarian QA: GitHub Actions Run #9, run ID `53032723735`, commit `fef82c8ed5cf2313ce3173dec03750765ffcb46b`.
- Verified final report: 4,001 rows; 2 of 2 second-pass rows accepted; 0 remaining flagged rows; 0 empty translations; 0 placeholder mismatches; status `PASS`.
- Artifact: `FaceForge-Bulgarian-Final-QA`, artifact ID `18357107881`.

## Translation principles

1. Translate complete user-facing strings in context, not isolated word fragments whenever context is available.
2. Keep the source-to-target mapping deterministic. Deduplicate identical source strings before inference, then map the translated value back to every original occurrence.
3. Preserve all runtime tokens exactly: printf formats (for example `%1$s`), brace variables (for example `{kcal}`), escaped sequences (for example `\\n`), bracket variables (for example `[DAY_OF_WEEK]`), markup, and application-specific identifiers.
4. Protect placeholders before model inference and restore the exact original tokens afterwards. Never ask the model to invent or translate a placeholder.
5. Keep code, expressions, API keys, file extensions, model/device names, brand names and technical identifiers intact where they are identifiers rather than natural-language prose.
6. Use natural, concise UI language. Prefer consistent terminology across menus, dialogs, labels, errors and help text. Use a project glossary for approved terms.
7. Do not silently accept empty, corrupted, repeated, mostly untranslated or structurally damaged output.
8. Treat machine output as a draft. Human-reviewed glossary entries and row-specific overrides take precedence over model output.

## Proven pipeline

### 1. Extract the UI corpus

- Decode or unpack the application using the appropriate tool for its format.
- Extract only user-visible strings from the relevant resource/code locations.
- Include strings in all relevant resource areas; FaceForge required scanning Smali string literals, including its additional Compose-related file.
- Decode escaped string literals correctly.
- Deduplicate the corpus.
- Record source identifiers/locations and stable row numbers so corrections can be traced.
- Validate the expected corpus size or minimum coverage before calling a run complete. FaceForge's validated corpus contains 4,001 unique strings.

The FaceForge-specific extractor is in `tests/opus_mt_full_test.py`. For another app, replace its extraction selector and APK decoding assumptions; do not blindly reuse FaceForge package paths.

### 2. Run OPUS-MT inference

- Load the relevant Helsinki-NLP OPUS-MT model for the requested language pair.
- Process strings in batches; the FaceForge full test used batch size 12.
- Use deterministic inference settings and run without gradient calculation.
- Use CPU thread limits appropriate to the runner.
- Load and release one language model at a time to control memory.
- Save UTF-8 CSV output and metrics for every language.
- The full FaceForge workflow tested Russian to Bulgarian, English and Spanish independently.

### 3. Protect placeholders

Before inference, replace each recognized placeholder with a unique opaque token, then restore it after decoding. Validate placeholder multisets before accepting the result. The patterns must be adapted to the target application's actual token syntax; do not assume every app uses the same placeholder format.

### 4. Run automated QA

Flag at least:
- empty translations;
- missing, duplicated or changed placeholders;
- leaked protection tokens or visibly corrupted marker sequences;
- repeated words and pathological repetition;
- implausibly long output;
- unexpected source-language residue;
- suspicious symbol corruption;
- likely untranslated text, while allowing known technical identifiers and brand names.

A QA flag is a request for review, not automatic proof that a translation is wrong. Maintain an allowlist for legitimate code terms, brand names and product identifiers, and review false positives.

### 5. Repair only flagged rows

Do not retranslate the entire corpus when only a small subset fails QA.

- Preserve the verified baseline CSV.
- Select only flagged rows.
- Retry complete strings first when context is important.
- If placeholders disrupt inference, split the source around protected placeholders, translate only the natural-language segments, and reassemble the exact original tokens.
- Apply reviewed glossary entries and explicit human corrections.
- Accept a candidate only when it is non-empty and passes the structural QA checks.
- Keep rejected candidates and reasons in a separate report.

FaceForge implementations:
- `tests/repair_opus_mt_bg.py`: selective Bulgarian repair, including segment-based placeholder protection.
- `tests/finalize_opus_mt_bg.py`: final full-string retry, placeholder protection, reviewed glossary and human-approved row overrides.

### 6. Final acceptance criteria

A final translation is accepted only when:
- every expected source row is present;
- no translation is empty;
- placeholder mismatches are zero;
- no unresolved QA flags remain, or every exception is explicitly reviewed and documented;
- the final CSV and machine-readable QA report are uploaded as workflow artifacts.

For FaceForge Run #9 the final report was:

```json
{
  "rows": 4001,
  "second_pass_attempted": 2,
  "second_pass_accepted": 2,
  "remaining_flagged": 0,
  "empty_translations": 0,
  "placeholder_mismatches": 0,
  "status": "PASS"
}
```

## Reusable project files

| Purpose | File |
|---|---|
| Full corpus extraction, 3-language translation and benchmark | `tests/opus_mt_full_test.py` |
| Full benchmark workflow | `.github/workflows/opus-mt-full-test.yml` |
| Bulgarian selective repair | `tests/repair_opus_mt_bg.py` |
| Selective repair workflow | `.github/workflows/repair-opus-mt-bg.yml` |
| Bulgarian final pass, glossary and reviewed overrides | `tests/finalize_opus_mt_bg.py` |
| Final QA workflow | `.github/workflows/finalize-opus-mt-bg.yml` |

## Reusing this method for another application

1. Create a separate project branch and preserve the original source files.
2. Identify the source language, target languages, UI resource format and extraction locations.
3. Adapt only the extractor/parser and placeholder patterns to the new application's formats.
4. Select the matching OPUS-MT language-pair checkpoint. The three checkpoints listed above are Russian-to-Bulgarian/English/Spanish; they are not universal models for every source language.
5. Build a project-specific glossary and technical-identifier allowlist.
6. Run a small representative pilot, then the full deduplicated corpus.
7. Review QA flags and correct only the flagged strings.
8. Keep the original baseline, repaired output, QA JSON and workflow artifacts for traceability.

## Important implementation note

The Transformers compatibility shim in the FaceForge scripts temporarily sets `weights_only=False` for the allowlisted official `Helsinki-NLP/opus-mt-*` checkpoints and immediately restores `torch.load`. This exists for the legacy serialization format of those trusted checkpoints. Do not broaden this exception to arbitrary or user-supplied model repositories.

## FaceForge run history note

The finalization workflow must consume the latest verified repair artifact, not an old run artifact. Run #8 was not a valid final verification because it consumed stale Run #4 input. Run #9 corrected the input reference to Run #7's verified artifact and produced the passing report listed above. Always pin and verify the exact upstream run/artifact ID used by a repair workflow.
