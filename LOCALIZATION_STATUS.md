# FaceForge 2.29 GZ localization status

## Source APK
- Input: `FaceForge_2.29_unprotected.apk`
- Android package: `ru.sheriff79.faceforge`
- Decode: Apktool 2.11.1
- DEX inspection: JADX 1.5.2

## Completed localization
- The application UI translation corpus contains 4,001 unique strings.
- Bulgarian was reused from the verified OPUS-MT final QA artifact, Run #9 (`53032723735`); no Bulgarian retranslation was performed.
- English and Spanish were reused from the latest FaceForge GZ localization review artifact, Run #44 (`52944187984`).
- Three damaged code-expression translations were corrected in English and Spanish, preserving `[YEAR]`, `[AMPM_STATE]`, and `[DAY_OF_WEEK]` identifiers and expression structure.
- The runtime helper selects Bulgarian or Spanish from the device locale and uses English as the fallback.
- The final review CSV contains 4,001 rows with no empty Bulgarian, English, or Spanish entries.
- The APK contains 4,001 runtime localization property entries with three language values per source string.

## Signed build
- GitHub Actions build: Run #129 (`53035305923`), conclusion `success`.
- Artifact: `FaceForge`, artifact ID `18359325535`.
- APK SHA-256: `c98feb96fedaf28c8d374e18d3eeb77e346c5b5527b117eee23e190d09684356`.
- APK alignment and signature verification passed in CI.

## Remaining device check
- CI does not install or launch the APK on a physical device or emulator.
- Install the signed APK and verify the UI under Bulgarian, English, and Spanish device locales.
