import io
import subprocess
import sys
import unittest

from laserlab.blind_glyph_review_demo import run_demo


class BlindGlyphReviewDemoTests(unittest.TestCase):
    def test_two_reviewers_submit_without_early_output_or_response_leaks(self):
        output = io.StringIO()
        responses = iter(["junk private marker", "nothing", "unsure", "nothing",
                          "sketch [[[0.12345,0.6789]]]", "nothing", "nothing"])
        def read_private(prompt):
            visible = output.getvalue()
            self.assertNotIn('"choices"', visible)
            self.assertNotIn("junk private marker", visible)
            return next(responses)

        report = run_demo(2, read_private=read_private, output=output)
        self.assertEqual(report["trial_count"], 3)
        self.assertEqual(report["reviewers_per_trial"], 2)
        counts = [row["choices"] for row in report["trials"]]
        self.assertEqual(sum(row["nothing"] for row in counts), 4)
        self.assertEqual(sum(row["sketch"] for row in counts), 1)
        self.assertEqual(sum(row["unsure"] for row in counts), 1)
        self.assertNotIn("0.12345", output.getvalue())

    def test_terminal_help_keeps_the_crop_and_does_not_submit(self):
        output = io.StringIO()
        responses = iter(["?", "nothing", "unsure", "nothing", "nothing", "nothing", "nothing"])
        prompts = []

        def read_private(prompt):
            self.assertIn("? for help", prompt)
            visible = output.getvalue()
            prompts.append(sum(line.startswith("Crop ") for line in visible.splitlines()))
            self.assertNotIn('"choices"', visible)
            return next(responses)

        report = run_demo(2, read_private=read_private, output=output)
        self.assertEqual(prompts, [1, 1, 2, 3, 4, 5, 6])
        self.assertIn("Example format:", output.getvalue())
        self.assertEqual(sum(row["choices"]["nothing"] for row in report["trials"]), 5)
        self.assertEqual(sum(row["choices"]["unsure"] for row in report["trials"]), 1)

    def test_cli_entry_point_requires_a_terminal(self):
        command = [sys.executable, "-m", "laserlab.blind_glyph_review_demo"]
        help_run = subprocess.run([*command, "--help"], capture_output=True, text=True, timeout=5)
        self.assertEqual(help_run.returncode, 0)
        blocked = subprocess.run(command, input="nothing\n", capture_output=True, text=True, timeout=5)
        self.assertEqual(blocked.returncode, 2)
        self.assertIn("interactive terminal", blocked.stderr)
        self.assertNotIn('"choices"', blocked.stdout)


if __name__ == "__main__":
    unittest.main()
