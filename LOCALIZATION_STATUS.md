# FaceForge 2.29 localization status

## Source APK
- Input: `FaceForge_2.29_unprotected.apk`
- Android package: `ru.sheriff79.faceforge`
- Decode: Apktool 2.11.1
- DEX inspection: JADX 1.5.2

## Verified findings
- GitHub Actions decode workflow succeeds.
- The APK contains Android resource translations in `values-bg` and `values-es` for Android/library resources.
- The app's own UI also contains Russian literals embedded in DEX/Smali.
- Latest Smali scan: 6,545 Russian literal occurrences and 4,236 unique printable strings.
- The extraction template is generated as the `russian-translation-template.csv` workflow artifact.

## Not yet complete
- The 4,236 app strings have not yet been translated and reviewed in Bulgarian, English, and Spanish.
- A runtime locale-aware lookup/patch has not yet been implemented.
- No rebuilt or signed localized APK has been produced.
- Device/emulator installation and launch testing are intentionally deferred to the user; the delivered APK is not device-tested by CI.

## Required completion gates
1. Translate and review the actual app strings, preserving format placeholders and technical tokens.
2. Implement runtime selection using the Android device language (Bulgarian, English, Spanish; sensible fallback).
3. Rebuild with Apktool and verify resource/DEX integrity.
4. Sign the APK and verify its signature.
5. Provide the signed APK for the user to install and test; CI does not run emulator installation tests.

Do not publish an APK until all applicable gates pass.
