# EHR Nexus branding

The app uses a transparent full-wordmark version of the logo supplied on October 9, 2026. Its lavender-to-pink background was removed using the built-in imagegen tool. Web and Android components preserve the output's 2170:725 aspect ratio. Avoid CSS filters, text overlays, cropping, or stretching the full wordmark. The unmodified source remains at `frontend-web/public/brand/ehr-nexus-logo-original.png`.

- Web: `frontend-web/public/brand/ehr-nexus-logo.png` and `frontend-web/src/components/ui/BrandLogo.jsx`.
- Browser and touch icon: `frontend-web/public/brand/ehr-nexus-mark.png`.
- Prescription PDF: `backend-api/assets/brand/ehr-nexus-logo.png`; included in the backend Docker image.
- Android: `android-app/app/src/main/res/drawable-nodpi/ehr_nexus_logo.png` and `ehr_nexus_mark.png`; shared `EhrNexusLogo` composable and launcher XML resources.
- The existing public `/logo.png` path also serves the supplied logo for compatibility.

The compact emblem is a derivative made with the built-in imagegen tool; it is used where the full wordmark would be unreadable. The transparent full logo is also a generated derivative, rather than a pixel-identical copy of the source. Android changes take effect in a rebuilt and installed APK; browser changes may require refreshing cached tabs. The web logo has a neutral white surface in dark mode so its navy lettering remains readable.

## Checking the update

Run the web production build and review the login screen at desktop and mobile widths. Generate a synthetic prescription PDF to check the letterhead. Build Android with `:app:assembleDebug`; the output is `android-app/app/build/outputs/apk/debug/app-debug.apk`.

If the Android Java process runs out of native memory, use one worker and compile Kotlin in the Gradle process: `--max-workers=1 "-Dorg.gradle.jvmargs=-Xmx768m -XX:+UseSerialGC -Dfile.encoding=UTF-8" -Pkotlin.compiler.execution.strategy=in-process`. These are temporary build options; they do not change the app's runtime settings.

## Transparent full-wordmark generation prompt

Use case: background-extraction. Asset: existing EHR Nexus full wordmark for web, Android and PDF headers. Input image 1 is the edit target. Remove ONLY the lavender-to-pink rectangular background, replacing it with genuine alpha transparency. Preserve the complete original logo precisely: red stylized E with white cap and red cross and document inset, red H and R, dark navy Nexus lettering, red swoosh, red digital square particles and trailing red punctuation. Exact text: EHR Nexus. Preserve all original lettering shapes, proportions, arrangement, colors, outlines, shading and white interior details. Do not redesign or retype. Keep the entire logo uncropped on a wide landscape transparent canvas, with modest clear margins. No background color, no plate, no new shadow, no new text. This must be a clean transparent cutout of the supplied full logo.

## Compact emblem generation prompt

Use case: background-extraction. Asset type: compact app icon derived from supplied EHR Nexus logo. Input image 1 is the edit target. Extract ONLY the leftmost red stylized E emblem, including its white nurse cap with small red medical cross, white document inset with red lines, and red digital square particles on its left. Remove the H, R, Nexus lettering, trailing punctuation, swoosh over Nexus, and the lavender-to-pink background completely. Preserve the selected E emblem's exact shapes, proportions, colors, shading, cap, tiny red cross and original orientation; do not redraw or invent a different logo. Center this isolated emblem on a square fully transparent canvas with 12 percent clear padding around it. No text or extra symbols. This will be the small favicon and Android launcher mark; the full wordmark remains the user's unmodified original image.
