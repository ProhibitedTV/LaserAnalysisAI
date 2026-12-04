# Native OCR field test (synthetic images only)

Use these two artificial images to check that the installed executable can run
CodeOfReality template comparisons without Tesseract or private research media.
Neither file has a known encoded-text label. This is a software field check,
not an independent scientific experiment.

## 1. Choose the build you are checking

Start with the [official v0.9.9 release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/tag/v0.9.9) for both the all-font baseline and the **OCR reference fonts…** picker. The [v0.9.8 release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/tag/v0.9.8) supports the all-font baseline but not the picker or a comma-separated subset. Download a native ZIP from the release page, not a GitHub Actions artifact. The [specific-font guide](https://github.com/ProhibitedTV/LaserAnalysisAI/blob/088960ad1a9e0f4b4182fed46e457c9e6812cffc/docs/field-test/font-subsets.md#desktop) has additional desktop steps; its candidate download is historical and is not needed.

Download the native ZIP for your platform and its matching `.zip.sha256`
file. GitHub's automatically generated **Source code** archives do not contain
the native GUI or CLI.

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

Open [blank.pgm](blank.pgm) and [geometric.pgm](geometric.pgm) and use
GitHub's raw-file download, not **Save page as** on the preview. Save them
with their exact `.pgm` filenames (without an added `.txt` suffix) in the
extracted release folder. Both files should begin with `P2` and describe a
64 × 64 image. If the file starts with HTML or is not found, fix the
download or filename before diagnosing OCR. Use a terminal opened in the
same folder. If you cannot write there, keep the images in a separate folder.
Pass the full path to the bundled executable and the full path to the image.
Quote paths with spaces; in PowerShell, put `&` before a quoted executable
path. For example, with the named files in these example folders:

```powershell
& "C:\LaserLab 0.9.9\LaserLabCLI.exe" font-ocr --image "C:\Field fixtures\blank.pgm" --variant all
```

```sh
"$HOME/LaserLab 0.9.9/LaserLabCLI" font-ocr --image "$HOME/Field fixtures/blank.pgm" --variant all
```

Use your own folder paths. Keep the whole extracted package together; don't
copy just the executable. Calling it by its full path also avoids accidentally
testing an older CLI from your PATH.

For images saved next to the executable, use these shorter commands.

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

For both releases, use the exit code and JSON **together**. To
record the code, run `$LASTEXITCODE` (PowerShell) or `echo $?` (Linux/macOS)
immediately after the command.

| Command and result | What to check |
| --- | --- |
| `font-verify --require-all`, exit 0 | `all_verified: true` and `verified_variants: 7`. This verifies resources, not the accuracy of any OCR result. |
| `font-verify --require-all`, exit 2 with JSON | Check the individual `fonts` rows for the variant and status. A missing or rejected font is not a glyph mismatch. |
| `font-ocr`, exit 0 | `comparison_complete: true` and seven distinct `codeofreality-template:<variant>` attempts. On the blank image each attempt should have null text, no glyph boxes, and null language and script. The geometric image can match or abstain; there is no validated target label. |
| `font-ocr`, exit 2 with JSON attempts | `comparison_complete: false`. At least one font was unavailable or an attempt failed; use `available` and `failure_reason` to tell which. Do not count those rows as abstentions. |
| `font-ocr`, exit 2 without JSON, with “Cannot read font OCR input image” | Fix the input file or folder first. The program did not reach font comparisons. Report a sanitized error, not the raw console line, which may include a local path. |

### Optional: check just two fonts in v0.9.9

Save [blank.png](https://github.com/ProhibitedTV/LaserAnalysisAI/blob/088960ad1a9e0f4b4182fed46e457c9e6812cffc/docs/field-test/blank.png) and [geometric.png](https://github.com/ProhibitedTV/LaserAnalysisAI/blob/088960ad1a9e0f4b4182fed46e457c9e6812cffc/docs/field-test/geometric.png) next to the extracted CLI. Download the actual files, not the GitHub preview pages.

Windows PowerShell:

```powershell
.\LaserLabCLI.exe font-ocr --image blank.png --variant "oracle,classic"
.\LaserLabCLI.exe font-ocr --image geometric.png --variant "oracle,classic"
```

Linux/macOS terminal:

```sh
./LaserLabCLI font-ocr --image blank.png --variant oracle,classic
./LaserLabCLI font-ocr --image geometric.png --variant oracle,classic
```

Each command should show exactly two template attempts, Oracle then Classic, with no Tesseract attempt. The blank file should produce two abstentions, not two missing references. The geometric file has no expected text. In the desktop app, the **Appearance > OCR reference fonts…** picker lets you choose those same two fonts before a new run.

## 4. Interpret an English-only result

| What you see | What it tells you |
| --- | --- |
| System Check lists English / `eng` only under Tesseract | That is the general OCR baseline, not a template-font fallback. Changing the wordmark does not enable template comparisons. |
| `font-verify --require-all` verifies fewer than seven references | Check which reference is missing or rejected before testing recognition. This is not a failed glyph match. |
| The blank CLI result has seven available template attempts, null text, and `comparison_complete: true` | The template path ran and abstained as expected. This does not reproduce an English-only misroute. |
| The blank CLI result has an unavailable attempt or an execution error | Keep the exit status, engine ID and sanitized reason. A failed or unavailable attempt is different from an abstention. |
| The bundled CLI passes, but the desktop or a bot shows only English | Record which executable or tool produced the output. In the desktop, enable template comparisons and start a **new** run; older saved results are not rerun. A separate bot is not verified by the bundled CLI. |

If only **Classic OTF** is unavailable with `unexpected_fingerprint`, and you
previously set `LASERLAB_BRAND_FONT_PATH`, the override may be pointing at
the wrong file. It affects Classic OTF only. Don't replace the bundled fonts.
On Linux, from the extracted v0.9.9 folder, repeat the check without the
override for that command only:

```sh
env -u LASERLAB_BRAND_FONT_PATH ./LaserLabCLI font-verify --require-all
env -u LASERLAB_BRAND_FONT_PATH ./LaserLabCLI font-ocr --image blank.pgm --variant oracle,classic
```

If all seven fonts now verify, the override explains that reference failure.
It does not explain a separate tool showing English. When reporting the
result, share the variant and status, not the override's value or local path.

Keep results from v0.9.8, newer releases, and development candidates separate.

## 5. Record results

### Start with these two details

Open **Help > System Check** in the copy of LaserLab you actually ran. Share
the **Build** and **Source revision**, and say whether the result came from
LaserLab Desktop, the bundled CLI, or a separate bot. If the app does not show
both values, use the `BUILD-INFO.json` from that copy's extracted folder, not
the version number on a download page. If your build offers **Copy build
details**, it copies only the version and build identity. Review the text
before sharing; the button doesn't send anything. If a newer report has an
**Analysis build** line, use it to identify that run. If it says the revision
was not recorded, don't substitute the build that merely opened the report.

If you already have a report open, look at **Experimental font comparisons by
source class**. Rows with attempts, including abstentions, show that the
template matcher ran. **Unavailable**, **Failed**, and **Rows without an
attempt** mean different things. No footage or report attachment is needed
for this first check.

The **Practice image check** is separate from the font attempts. If a newer
report says **synthetic calibration unavailable**, the selected setting could
not score the practice image. **Synthetic calibration failed** means it was
scored but missed the expected result. Older reports can use the failure
label for both cases. A pass is a check on the included practice image, not
proof that LaserLab reads text accurately in your recordings.

### Details for a reproducible software issue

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
