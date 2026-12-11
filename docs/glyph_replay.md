# Glyph Replay

Glyph Replay compares a **shape selected in one saved experiment** against the saved candidate crops in a different experiment. It does not use OCR labels, run OCR, alter experiment files, or send images anywhere.

## Desktop

1. Use two different local experiments with already-saved runs. Verify the roles and explicitly unblind each run after its review. The holdout must include both a declared laser and a declared matched-control recording.
2. Open the discovery experiment, then choose **Compare > Glyph Replay across saved runs**. Select the discovery crop by blind ID, preprocessing variant and ROI ID. The picker shows the first 300 saved laser candidates in run order without ranking by OCR or detector score.
3. Choose the separate holdout experiment. Replay scans its saved crops for the **same** preprocessing variant and fingerprint. The table shows the six closest measured crops per source class, plus counts that include unavailable crops and frames without candidates. Select a row to compare discovery and holdout originals and processed crops side by side.
4. Use the ranking as a starting point for inspection, not a verdict. Strong visual overlap in the matched controls matters just as much as overlap in laser footage.

## CLI

```sh
python -m laserlab.cli glyph-replay --discovery experiments/discovery --holdout experiments/holdout --blind-id B000001 --variant grayscale --roi-id roi-000-full-frame
```

Use the discovery crop's actual IDs. The JSON contains descriptive counts and the closest saved crops for each class, with no recording paths or OCR text. It is a local diagnostic, not a submission format.

To freeze the discovery selection **before** inspecting a holdout, use **Compare > Save Glyph Replay selection**. Then in Glyph Replay choose **Use a saved Glyph Replay selection…** before picking the holdout folder. The equivalent CLI flow:

```sh
python -m laserlab.cli glyph-replay-selection --discovery experiments/discovery --blind-id B000001 --variant grayscale --roi-id roi-000-full-frame --output discovery-selection.json
python -m laserlab.cli glyph-replay --discovery experiments/discovery --holdout experiments/holdout --selection discovery-selection.json
```

The receipt pins the run, selected candidate, preprocessing fingerprint, matcher, and processed crop pixel hash. Replay refuses a mismatch before opening the holdout. Receipts are local, contain no images, and may link matching saved material through their fingerprints. This is a repeatability aid, not proof of preregistration, when someone looked at a holdout, or independent acquisition.


## What the comparison does and does not establish

- A foreground mask isolates high-contrast strokes. The matcher normalizes scale and position within the crop, then reports foreground intersection over union, from 0 to 1. It does not normalize rotation or perspective. A blank, noisy, unsuitable, missing, or unreadable crop is unavailable rather than a distance of zero.
- A fixed scan includes the saved proposals for the chosen variant, not just candidates with OCR hits. The scan is limited to 5,000 candidate crops; use a shorter holdout if it exceeds that limit.
- Exact recording/frame hash overlap is refused, including between the declared laser and matched controls within the holdout. This detects exact reuse, not provenance after re-encoding. The tool does not certify independent acquisition.
- Keep the discovery choice and comparison settings fixed before inspecting the holdout. Related frames and ROI proposals are not independent trials. The gallery does not calculate significance or establish text, origin, or experimental replication.

### Read the coverage before the ranked crops

For each source class, the gallery and JSON count frames with at least one measured crop, frames with candidates but only unavailable crops, and frames with no candidate. Those three counts partition frames saved with the selected preprocessing fingerprint. An unmeasured frame is not a zero-overlap result. Several measurable crops can still come from one frame; frame and crop totals are descriptive, not independent sample sizes.
