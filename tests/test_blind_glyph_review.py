from dataclasses import asdict
import json
import unittest

from laserlab.blind_glyph_review import BlindGlyphReview, Response


class BlindGlyphReviewTests(unittest.TestCase):
    def setUp(self):
        self.review = BlindGlyphReview(3, 2)
        self.alfa, self.beta = self.review.reviewer_ids

    def test_prompts_are_opaque_and_reviewers_cannot_see_partial_report(self):
        prompt = self.review.next_trial(self.alfa)
        self.assertEqual(set(asdict(prompt)), {"trial_id", "position", "total"})
        self.assertRegex(prompt.trial_id, r"^[a-f0-9]{32}$")
        self.review.submit(self.alfa, prompt.trial_id, Response("nothing"))
        self.assertEqual(self.review.next_trial(self.beta).position, 1)
        with self.assertRaises(ValueError):
            self.review.report()

    def test_out_of_order_and_duplicate_responses_are_refused(self):
        prompt = self.review.next_trial(self.alfa)
        other = next(t for t in self.review.trial_ids if t != prompt.trial_id)
        for token, trial in (("unknown", prompt.trial_id), (self.alfa, other)):
            with self.assertRaises(ValueError):
                self.review.submit(token, trial, Response("nothing"))
        self.review.submit(self.alfa, prompt.trial_id, Response("nothing"))
        with self.assertRaises(ValueError):
            self.review.submit(self.alfa, prompt.trial_id, Response("unsure"))

    def test_full_report_preserves_abstention_and_omits_private_tokens_and_sketches(self):
        for reviewer, response in ((self.alfa, Response("sketch", (((0.3, 0.7),),))),
                                   (self.beta, Response("unsure"))):
            while (prompt := self.review.next_trial(reviewer)) is not None:
                self.review.submit(reviewer, prompt.trial_id, response)
        report = self.review.report()
        self.assertEqual(report["reviewers_per_trial"], 2)
        self.assertEqual(report["trial_count"], 3)
        for row in report["trials"]:
            self.assertEqual(row["choices"], {"sketch": 1, "nothing": 0, "unsure": 1})
        serialized = json.dumps(report)
        self.assertNotIn(self.alfa, serialized)
        self.assertNotIn(self.beta, serialized)
        self.assertNotIn("0.7", serialized)

    def test_pairwise_overlap_counts_only_sketches_and_preserves_position(self):
        trial1, trial2, trial3 = self.review.trial_ids
        left = ((0.1, 0.2), (0.2, 0.4))
        right = ((0.8, 0.2), (0.9, 0.4))
        answers = {
            self.alfa: {trial1: Response("sketch", (left,)), trial2: Response("sketch", (left,)),
                        trial3: Response("nothing")},
            self.beta: {trial1: Response("sketch", (left[::-1],)), trial2: Response("sketch", (right,)),
                        trial3: Response("sketch", (right,))},
        }
        for reviewer in self.review.reviewer_ids:
            while (prompt := self.review.next_trial(reviewer)) is not None:
                self.review.submit(reviewer, prompt.trial_id, answers[reviewer][prompt.trial_id])
        report = self.review.report()
        rows = report["trials"]
        self.assertEqual(report["sketch_overlap_method"], "crop-position-stroke-mask-iou-v1")
        self.assertEqual([row["sketch_pair_count"] for row in rows], [1, 1, 0])
        self.assertEqual([row["mean_sketch_overlap_iou"] for row in rows], [1.0, 0.0, None])

    def test_malformed_response_coordinates_are_rejected(self):
        for invalid in (float("nan"), 1.01, -0.1, True):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                Response("sketch", (((0.2, invalid),),))
        with self.assertRaises(ValueError):
            Response("nothing", (((0.1, 0.1),),))
        with self.assertRaises(ValueError):
            Response("sketch")


if __name__ == "__main__":
    unittest.main()
