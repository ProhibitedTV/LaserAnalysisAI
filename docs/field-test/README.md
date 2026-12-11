# Native OCR field test (synthetic images only)

**English** · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

[Compare specific reference fonts](font-subsets.md)

Use these two artificial images to check that the installed executable can run
CodeOfReality template comparisons without Tesseract or private research media.
Neither file has a known encoded-text label. This is a software field check,
not an independent scientific experiment.

## 1. Download and identify your build

Start with the [latest stable release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Choose the native ZIP and matching `.zip.sha256` for your platform. Follow the [download and checksum instructions](../getting-started/README.md#download-and-verify) before opening it. Extract the ZIP into a new folder; keep existing installations and experiment folders intact.

Check `BUILD-INFO.json` for `version`, `source_revision`, `target`, and `build_channel`. If testing a development candidate instead, use its own matching ZIP and checksum and record the build identity rather than relying on the version number. GitHub Actions artifacts may require signing in and expire.

## 2. Desktop check

Open the extracted LaserLab GUI (the app bundle on macOS). Record whether
the window opens and whether Help > System Check lists the seven verified
CodeOfReality fonts separately from optional Tesseract. Record whether
Appearance > Compare CodeOfReality glyphs (experimental) can be enabled.
A missing Tesseract installation is not a missing reference font.

## 3. Optional CLI check

Save the raw [blank.pgm](blank.pgm) and [geometric.pgm](geometric.pgm)
files in the extracted application folder. They are plain-text portable graymap
images, not captures. Use a terminal opened in the extracted application folder.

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
`available` and `failure_reason` independently of text. The reference matcher should report null language and script. It is separate from Tesseract; its blank-image abstention is not a failure.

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

[Report software issues](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/new/choose). If additional support data is needed, review the redacted **Help > Export Support Bundle** before sharing. Do not attach private recordings, participant details,
or research/review ZIPs. A completed field check does not validate OCR accuracy
on laser footage.

## Optional time-based OCR control clips

In the desktop app, select **Setup → Try OCR controls** to generate and analyze
both clips in a new local practice project. No personal footage is needed or
uploaded. In **Review**, inspect the original and processed frames, then choose
**Mark review complete** and **Unblind and compare**. Choose **Compare OCR controls**
to inspect both original and processed frames at the same time and settings.
The known text appears at 1 second in one clip. An OCR hit on the blank clip
is a false positive; a blank result does not establish accuracy on other footage.
Use **Try your own footage** to create a separate project for real recordings.

From a source checkout, you can also generate the video probes without opening the app:

```sh
python -m laserlab.cli review-controls --output review-controls
```

Use a new output directory and a separate scratch experiment, not an
empirical study. Import the files as **synthetic positive** and **synthetic
negative**, respectively, using the same capture and analysis settings. Select
all 24 frames and turn off near-duplicate filtering for this check. Synthetic
positive calibration frames are omitted from the ranked candidate list by
design; inspect their recorded results after unblinding. The known-text clip contains **TEST 472** only at zero-based frames
8–15 (1.000 through 1.875 seconds). Its matched speckle clip has no text.
The recipe and ground truth are written to `ground-truth.json`. Any OCR text
in the no-text clip is a false positive for this probe. The pair checks
import, timing, and review; it does not measure accuracy on real recordings.
No footage is uploaded or downloaded.
