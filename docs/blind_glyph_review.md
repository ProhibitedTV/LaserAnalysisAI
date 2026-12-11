# Blind Glyph Review: synthetic practice

Run from a source checkout of this prototype with the project dependencies installed. These are **practice images**, not laser captures. Do not put research media or personal data into the exercise.

## Desktop handoff

1. Run `python -m gui.blind_glyph_review_demo`. It uses the computer language if supported, otherwise English. To override for one session, add `--language es`, `fr`, `pt` (Brazilian Portuguese), `ar`, or `en`.
2. Have the first reviewer work alone. Click **Start my review**. On each crop, draw and **Submit sketch**, choose **Nothing** if you see no mark, or choose **Unsure** if you cannot choose confidently. **Undo stroke** and **Clear sketch** do not submit answers.
3. At the handoff screen, let the second reviewer take over without discussing the crops or responses. The crop and drawing are cleared for handoff. This demo has two reviewers.
4. Read the table only after both reviews finish. It shows response counts and sketch overlap, not names or raw drawings.

## Terminal alternative

From an interactive terminal, run `python -m laserlab.blind_glyph_review_demo --reviewers 4` (2–12 reviewers supported). Each reviewer takes a private turn. Type `nothing`, `unsure`, or `?` for format help. To submit a sketch, enter for example `sketch [[[0.2,0.3],[0.7,0.8]]]`: the outer list contains strokes, and each stroke contains normalized x/y points. Responses are not echoed. Do not record or share the session; prior crop displays can remain in terminal scrollback. Ctrl+C stops the exercise without an aggregate.

## Reading the result

Overlap means mean pairwise pixel intersection-over-union for sketches on the same crop grid. A measured 0% means those pairs did not overlap; no sketch pairs means overlap was not measured. Nothing and Unsure count as separate answers, not sketches or zero-overlap pairs. Shared visible marks can prompt similar drawings. This exercise does not establish reviewer independence, recognition accuracy, statistical significance, or a shared origin for glyphs. It is not an operator-proof blinding protocol.

Keyboard sketching: with focus on the crop, use the arrow keys to position the cursor. Press Enter to start a stroke, move with the arrows, and press Enter again to end it. Use Tab to reach **Submit sketch**, **Nothing**, or **Unsure**. Starting a stroke never submits an answer.
