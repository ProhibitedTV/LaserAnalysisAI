# Native OCR field test (synthetic images only)

Use these two artificial images to check that the installed executable can run
CodeOfReality template comparisons without Tesseract or private research media.
Neither file has a known encoded-text label. This is a software field check,
not an independent scientific experiment.

## 1. Start with the official stable build

Download the ZIP for your platform and its matching `.zip.sha256` file from
the [latest stable release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest).
To reproduce the v0.9.8 baseline specifically, use the
[v0.9.8 release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/tag/v0.9.8).

Verify the native ZIP's SHA-256 against the sidecar before extracting it.
On Windows, use `Get-FileHash -Algorithm SHA256 <zip-file>` in PowerShell.
On Linux, use `sha256sum <zip-file>`; on macOS, use `shasum -a 256 <zip-file>`.
Extract into a new folder without overwriting your prior install or experiment
folders. Record the version, `source_revision`, target and `build_channel` from
the extracted `BUILD-INFO.json`.

If you're checking an upgrade or an English-only result, launch the executable
directly from the new folder, not from a shortcut or a terminal on your PATH
that might still point to the older version. Record whether the result came
from the desktop app, the bundled CLI, or a separate tool. Use a development
candidate only when testing that specific build, and record its exact revision.

## 2. Desktop check

Open the extracted LaserLab GUI (the app bundle on macOS). Record whether
the window opens and whether Help > System Check lists the seven verified
CodeOfReality fonts separately from optional Tesseract. Record whether
Appearance > Compare CodeOfReality glyphs (experimental) can be enabled.
A missing Tesseract installation is not a missing reference font.

## 3. Optional CLI check

Save the raw [blank.pgm](blank.pgm) and [geometric.pgm](geometric.pgm)
files in the extracted release folder (or the candidate folder if explicitly testing a candidate). They are plain-text portable graymap
images, not captures. Use a terminal opened in the extracted candidate folder.

Windows PowerShell:

```powershell
.\LaserLabCLI.exe font-verify --require-all
.\LaserLabCLI.exe font-ocr --image blank.pgm --variant all
.\LaserLabCLI.exe font-ocr --image geometric.pgm --variant all
```

Linux/macOS terminal:

```sh
./LaserLabCLI font-verify --require-all
./LaserLabCLI font-ocr --image blank.pgm --variant all
./LaserLabCLI font-ocr --image geometric.pgm --variant all
```

Expected: seven verified fonts and seven distinct
`codeofreality-template:<variant>` attempts for each image. The blank image
should abstain with no text and no glyph boxes. The geometric image can produce
either a match or abstention; it has no validated target label. Check
`available` and `failure_reason` independently of text. Older candidate
revisions can still echo English in shared settings; newer builds containing
#100 should report null language and script for template attempts.

## 4. Record results

- OS and architecture:
- Native ZIP filename and SHA-256 verification result:
- BUILD-INFO version, source_revision, target, build_channel:
- GUI opens / System Check / experimental toggle:
- Verified fonts count:
- Blank: available attempts, failures, unexpected text:
- Geometric: available attempts, failures, matches or abstentions:
- Old install still present, if applicable:
- Exact steps and sanitized error message:

Report software issues to [#96](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/96)
or the [first-user issue #48](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/48).
If additional support data is needed, review the redacted Help > Export Support
Bundle before sharing. Do not attach private recordings, participant details,
or research/review ZIPs. A completed field check does not validate OCR accuracy
on laser footage.
