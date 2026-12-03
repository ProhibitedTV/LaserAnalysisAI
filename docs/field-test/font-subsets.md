# Compare specific CodeOfReality reference fonts

Use this check with a build that includes the font picker from [PR #110](https://github.com/ProhibitedTV/LaserAnalysisAI/pull/110). The stable v0.9.8 release can run the [all-font field check](README.md), but it does not have this picker or accept a comma-separated subset.

For a known candidate, [Actions run 47063239334](https://github.com/ProhibitedTV/LaserAnalysisAI/actions/runs/47063239334) passed native checks on Windows x86-64, Linux x86-64, and both Mac architectures. The native ZIP name includes candidate revision prefix **cd45aaa4c53f**. Verify the ZIP against its SHA-256 sidecar and check `BUILD-INFO.json` before launching. Extract into a separate folder so the stable app and existing experiments stay intact. Actions artifacts can expire; if using a newer candidate, check that it includes PR #110 rather than relying on the version number alone.

## Desktop

1. Open the candidate and check **Help > System Check**. It lists local font verification separately from Tesseract, whose default language is English. Newer builds also show **Build** and **Source revision** for the executable that actually opened. If the identity is unavailable, use the archive's `BUILD-INFO.json` and confirm which executable you launched.
2. Open **Appearance > OCR reference fonts…**. Choose **Oracle** and **Classic OTF**, leave the other boxes unchecked, and click **OK**. This opts in for the next analysis in this session without changing the wordmark or Tesseract. Newer candidates show each reference’s local readiness before you choose. To turn off comparisons, clear every box.
3. Use **Run Analysis** on a new test experiment with only synthetic inputs. In **Review**, select a candidate. The saved selection should list just the two references, even if you later change the picker. **Abstained** means the reference ran but found no unambiguous match; **unavailable** means the comparison could not run; **selected, no attempt recorded** means there is no attempt for that font on the selected candidate.
4. Source roles stay sealed in Review. Only after **Unblind and compare** does the HTML report show exploratory counts by source class. Newer candidates also show these counts under **Review > Font comparison summary**. Generated null probes remain separate from empirical matched controls. Counts are attempts, not independent trials.

## Command line

Save the raw [blank.pgm](blank.pgm) and [geometric.pgm](geometric.pgm) fixtures beside the extracted CLI. These are synthetic images with no validated text label.

Windows PowerShell:

```powershell
.\LaserLabCLI.exe font-ocr --image blank.pgm --variant "oracle,classic"
.\LaserLabCLI.exe font-ocr --image geometric.pgm --variant "oracle,classic"
```

Linux or macOS:

```sh
./LaserLabCLI font-ocr --image blank.pgm --variant oracle,classic
./LaserLabCLI font-ocr --image geometric.pgm --variant oracle,classic
```

Each command should return `codeofreality-template:oracle` followed by `codeofreality-template:classic`, with no Tesseract attempt. A completed blank test has `available: true`, null `failure_reason`, null language and script, and no text or glyph boxes. The geometric input may match or abstain. Exit 0 means the requested comparisons completed, not that they matched; exit 2 means the selection was invalid or one or more comparisons could not complete. Use `all` by itself, never mixed into the list.

Newer builds include `selected_references` in all three comparison commands. The expected SHA-256 identifies the reviewed font, even if it was unavailable. Check the attempt status separately to learn whether it ran.

If you see English OCR instead, capture the exact executable/version, which command or menu you used, and the sanitized engine IDs or error. Follow the [reporting instructions](README.md#4-record-results) without sending private media or experiment archives. A passing field check verifies the software path, not recognition accuracy on real footage.
