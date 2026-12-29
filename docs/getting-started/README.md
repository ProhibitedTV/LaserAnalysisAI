# LaserLab: getting started

**English** · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [العربية](README.ar.md)

LaserLab analyzes images and recordings on your own computer. It compares patterns in laser-light footage with matched controls. Start with the bundled demo: you don't need a laser, private recordings, a cloud account, or Tesseract.

## Download and verify

1. Open the [latest stable release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Under **Assets**, download the ZIP for your platform and the matching `.zip.sha256` file.
2. In a terminal in the download folder, replace `<zip-file>` below with the name of your ZIP. Compare the printed SHA-256 with the one in `.zip.sha256`. If they differ, do not open the archive; download it again from the release page.
3. Extract the entire ZIP into a new folder. Keep your previous install and experiment folders. Leave `sample_media/` next to the application. You don't need to install Python for a native download.

| Platform | ZIP suffix | App to open |
| --- | --- | --- |
| Windows 64-bit | `windows-x86_64.zip` | `LaserLab.exe` |
| Linux 64-bit | `linux-x86_64.zip` | `LaserLab` |
| Intel Mac | `macos-x86_64.zip` | `LaserLab.app` |
| Apple Silicon Mac | `macos-arm64.zip` | `LaserLab.app` |

| Platform | SHA-256 command |
| --- | --- |
| Windows PowerShell | `Get-FileHash -Algorithm SHA256 "<zip-file>"` |
| Linux terminal | `sha256sum "<zip-file>"` |
| macOS terminal | `shasum -a 256 "<zip-file>"` |

## Run your first scan

Choose **Accessibility > Language** to preview the interface in another language. This changes labels and guidance only. The OCR engines keep their own settings.

1. Choose **Setup > Run bundled demo**. The app creates a separate practice project automatically. For folder and recording controls, choose **Show experiment setup**.
2. For your own experiment, add existing footage and matched controls under **Setup**, then choose an **Analysis Plan**. Use independent matched recordings for comparisons; extra frames from the same recording are not independent samples.
3. In **Run**, check protocol quality and analyze the sealed samples. In **Review**, inspect the highlighted regions, original and processed images, and any OCR attempts before revealing which captures were controls.
4. When review is complete and you're ready to reveal the source roles, choose **Unblind and compare**. Use **Compare** for control statistics and **Export** for reports. Review exports before sharing, especially after unblinding: they can disclose attribution and may include original recordings.

## Check OCR and get help

- Open **Help > System Check** to check the exact installed version and see whether optional Tesseract and the CodeOfReality reference fonts are available. **Appearance > Wordmark font** changes the logo only. It doesn't change the OCR language or turn on reference comparisons.
- To check OCR installation without private footage, use the [synthetic OCR field test (English)](../field-test/README.md). It checks that the software runs; it does not measure recognition accuracy on laser footage.
- A visual match or OCR result is not evidence of a message, a language, or an external source. A null result means this run didn't exceed its control baseline, not that the broader idea is disproven.
- If the app won't open, start with [Troubleshooting (English)](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Troubleshooting). If you need to share diagnostics, use **Help > Export Support Bundle** and review the redacted files before sending them. Keep private recordings and research exports out of public issues.

[Full researcher workflow (English)](../researcher_workflow.md) · [Project README (English)](../../README.md) · [Support (English)](../../SUPPORT.md)
