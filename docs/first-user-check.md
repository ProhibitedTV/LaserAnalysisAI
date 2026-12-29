# Your first five minutes in LaserLab

Use the [latest stable release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). The screen names below were checked against the v0.9.9 source. Older wiki walkthroughs are historical; match steps to the build you opened.

1. In **Assets**, download the native ZIP for your computer. The automatically generated **Source code** downloads do not contain the desktop app. Extract the whole ZIP into a new folder. On Windows open **LaserLab.exe**, not **LaserLabCLI.exe**. Keep the extracted contents together. No Python install, account, or API key is needed to try the bundled demo.
2. Choose **How it works** on the start screen, or reopen it through **Help > First-time walkthrough**.
3. Choose **Run bundled demo** and wait for **Review**. The practice label means you are looking at supplied sample clips, not your own recording. Review starts blinded so you can inspect patterns before the app shows which source they came from.
4. Want to try the reference fonts? Open **Help > System Check** to check availability, then choose them under **Appearance > OCR reference fonts…** before starting a new run. Changing the wordmark or opening an old result does not rerun OCR. English Tesseract and the reference-font attempts are separate.
5. If you get stuck, note the step and what you expected to see. Add the build and source revision from **Help > System Check**, or use the extracted archive's `BUILD-INFO.json` if the app cannot open. Read the [support guide](../SUPPORT.md) without signing in. Do not include recordings or review ZIPs; if you export a local Support Bundle, inspect it before sharing.

A shape match is not decoding, and a practice demo is not a matched experiment. For a version-specific check with public synthetic images, see [native OCR field checks](field-test/README.md).
