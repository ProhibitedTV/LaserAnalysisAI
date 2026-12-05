# Compare specific CodeOfReality reference fonts

**English** · [Español](font-subsets.es.md) · [Português (Brasil)](font-subsets.pt-BR.md)

Use the [stable v0.9.9 release](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/tag/v0.9.9) or a later published build that includes the v0.9.9 font picker. Stable v0.9.8 can run the [all-font field check](README.md), but it does not have this picker or accept a comma-separated subset.

## Verify your installation

Download the native ZIP for your platform and verify its SHA-256 before extracting to a new folder. See the [checksum instructions](../getting-started/README.md#download-and-verify). Launch the executable from that folder and confirm its version and build identity in **Help > System Check** or the bundled `BUILD-INFO.json`. An Actions artifact with the same version label is not the published release.

## Desktop

1. Open LaserLab and check **Help > System Check**. It lists local font verification separately from Tesseract, whose default language is English. Newer builds also show **Build** and **Source revision** for the executable that actually opened. If the identity is unavailable, use the archive's `BUILD-INFO.json` and confirm which executable you launched.
2. Open **Appearance > OCR reference fonts…**. Choose **Oracle** and **Classic OTF**, leave the other boxes unchecked, and click **OK**. This opts in for the next analysis in this session without changing the wordmark or Tesseract. Check the local readiness shown for each reference before you choose. To turn off comparisons, clear every box.
3. Make a new test experiment with these two local synthetic PNGs: [geometric.png](geometric.png) in one folder and [blank.png](blank.png) in another. Under **Add Capture**, use **Image Set** to add the geometric folder as the laser input and the blank folder as its declared matched-control input. These labels exercise the software, not the research claim. Run the analysis; if asked, proceed as exploratory. In **Review**, select a candidate. The saved selection should list just the two references, even if you later change the picker. **Abstained** means the reference ran but found no unambiguous match; **unavailable** means the comparison could not run; **selected, no attempt recorded** means there is no attempt for that font on the selected candidate.
4. Source roles stay sealed in Review. Click **Mark review complete**, then **Unblind and compare**. Open **Review > Font comparison summary** or the HTML report to see exploratory counts by source class. Generated null probes remain separate from empirical matched controls. Counts are attempts, not independent trials.

## Command line

Save the two synthetic PNGs above beside the extracted CLI. They contain no validated text.

Windows PowerShell:

```powershell
.\LaserLabCLI.exe font-ocr --image blank.png --variant "oracle,classic"
.\LaserLabCLI.exe font-ocr --image geometric.png --variant "oracle,classic"
```

Linux or macOS:

```sh
./LaserLabCLI font-ocr --image blank.png --variant oracle,classic
./LaserLabCLI font-ocr --image geometric.png --variant oracle,classic
```

Each command should return `codeofreality-template:oracle` followed by `codeofreality-template:classic`, with no Tesseract attempt. A completed blank test has `available: true`, null `failure_reason`, null language and script, and no text or glyph boxes. The geometric input may match or abstain. Exit 0 means the requested comparisons completed, not that they matched; exit 2 means the selection was invalid or one or more comparisons could not complete. Use `all` by itself, never mixed into the list.

To exercise the other comparison commands on Linux or macOS:

```sh
./LaserLabCLI symbol-compare --laser-image geometric.png --reported-symbol-image geometric.png --control-laser-image blank.png --control-laser-image geometric.png --variant oracle,classic --no-tesseract
./LaserLabCLI font-calibrate --variant oracle,classic
```

On Windows, replace `./LaserLabCLI` with `.\LaserLabCLI.exe`. The paired geometric inputs deliberately produce a tie against the identical geometric control; the blank control should be unavailable and excluded from measured distances. The calibration checks self-rendered glyphs only. Neither command measures accuracy on laser footage.

All three commands report ordered `selected_references`. The expected SHA-256 identifies the reviewed font even if it was unavailable. Check execution status separately.

If you see English OCR instead, check the engine ID. A `tesseract` attempt with language `eng` is normal for the separate English model. It does not mean that the reference selection was ignored. Confirm the experimental selection and start a new analysis; changing the picker does not change past results. If the expected template attempts are still missing, record the executable version, menu or command, and sanitized engine IDs or error. Follow the [reporting instructions](README.md#4-record-results) without sending private media or experiment archives. A passing field check verifies the software path, not recognition accuracy on real footage.
