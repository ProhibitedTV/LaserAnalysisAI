import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5.QtCore import QEvent, QPoint, QPointF, Qt
from PyQt5.QtGui import QColor, QMouseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from gui.blind_glyph_review_demo import BlindGlyphReviewDemo, SketchCanvas


class BlindGlyphReviewGUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_localized_answers_preserve_separate_choices_and_hidden_handoff(self):
        for lang, nothing, unsure in (
            ("es", "Nada", "No estoy seguro"), ("fr", "Rien", "Incertain"),
            ("pt", "Nada", "Não tenho certeza"), ("ar", "لا شيء", "غير متأكد"),
        ):
            with self.subTest(lang=lang):
                window = BlindGlyphReviewDemo(lang)
                self.addCleanup(window.close)
                window.show()
                self.assertEqual(window.nothing.text(), nothing)
                self.assertEqual(window.unsure.text(), unsure)
                self.assertEqual(window.layoutDirection(), Qt.RightToLeft if lang == "ar" else Qt.LeftToRight)
                for button in (window.nothing, window.unsure):
                    window.begin.click()
                    for _ in range(3):
                        button.click()
                    self.assertTrue(window.canvas.isHidden())
                    self.assertFalse(window.canvas.crop)
                    self.assertEqual(window.summary.isHidden(), button is window.nothing)
                self.assertEqual(window.summary.rowCount(), 3)
                for row in range(3):
                    self.assertEqual([window.summary.item(row, col).text() for col in (1, 2, 3)], ["0", "1", "1"])

    def test_reviewers_handoff_without_crops_responses_or_report(self):
        window = BlindGlyphReviewDemo()
        window.show()
        self.addCleanup(window.close)
        self.assertTrue(window.canvas.isHidden())
        self.assertTrue(window.summary.isHidden())
        QTest.mouseClick(window.begin, Qt.LeftButton)
        QTest.mouseClick(window.submit_sketch, Qt.LeftButton)
        self.assertIn("Draw on the crop", window.status.text())
        center = QPoint(window.canvas.width()//2, window.canvas.height()//2)
        QTest.mouseClick(window.canvas, Qt.LeftButton, pos=center)
        self.assertTrue(window.canvas.strokes)
        QTest.mouseClick(window.submit_sketch, Qt.LeftButton)
        self.assertFalse(window.canvas.strokes)
        QTest.mouseClick(window.unsure, Qt.LeftButton)
        QTest.mouseClick(window.nothing, Qt.LeftButton)

        self.assertIn("Reviewer 2", window.status.text())
        self.assertTrue(window.canvas.isHidden())
        self.assertFalse(window.canvas.crop)
        self.assertTrue(window.summary.isHidden())
        QTest.mouseClick(window.begin, Qt.LeftButton)
        for _ in range(3):
            QTest.mouseClick(window.nothing, Qt.LeftButton)

        self.assertTrue(window.canvas.isHidden())
        self.assertFalse(window.summary.isHidden())
        self.assertEqual(window.summary.rowCount(), 3)
        totals = [sum(int(window.summary.item(row, col).text()) for row in range(3))
                  for col in range(1, 4)]
        self.assertEqual(totals, [1, 4, 1])
        self.assertIn("does not identify symbols", window.status.text())
        self.assertEqual([window.summary.item(row, 5).text() for row in range(3)],
                         ["Not measured"] * 3)

    def test_keyboard_answer_focus_does_not_carry_to_the_next_crop(self):
        window = BlindGlyphReviewDemo()
        window.show()
        self.addCleanup(window.close)
        self.app.processEvents()
        QTest.mouseClick(window.begin, Qt.LeftButton)
        window.nothing.setFocus()
        self.assertIs(window.focusWidget(), window.nothing)
        QTest.keyClick(window.focusWidget(), Qt.Key_Space)
        self.assertIn("Crop 2 of 3", window.status.text())
        self.assertIs(window.focusWidget(), window.canvas)
        QTest.keyClick(window.focusWidget(), Qt.Key_Space)
        self.assertIn("Crop 2 of 3", window.status.text())
        QTest.keyClick(window.focusWidget(), Qt.Key_Tab)
        self.assertIs(window.focusWidget(), window.submit_sketch)
        QTest.keyClick(window.focusWidget(), Qt.Key_Tab)
        self.assertIs(window.focusWidget(), window.nothing)
        QTest.keyClick(window.focusWidget(), Qt.Key_Space)
        self.assertIn("Crop 3 of 3", window.status.text())
        self.assertTrue(window.summary.isHidden())

    def test_keyboard_can_sketch_without_submitting_or_carrying_strokes(self):
        window = BlindGlyphReviewDemo()
        window.show()
        self.addCleanup(window.close)
        QTest.keyClick(window.begin, Qt.Key_Space)
        self.assertIs(window.focusWidget(), window.canvas)
        QTest.keyClick(window.canvas, Qt.Key_Left)
        self.assertFalse(window.canvas.strokes)
        QTest.keyClick(window.canvas, Qt.Key_Return)
        QTest.keyClick(window.canvas, Qt.Key_Up)
        QTest.keyClick(window.canvas, Qt.Key_Return)
        self.assertEqual(len(window.canvas.strokes), 1)
        self.assertEqual(len(window.canvas.strokes[0]), 2)
        QTest.keyClick(window.canvas, Qt.Key_Right)
        self.assertEqual(len(window.canvas.strokes[0]), 2)
        self.assertIn("Crop 1 of 3", window.status.text())
        QTest.keyClick(window.canvas, Qt.Key_Tab)
        self.assertIs(window.focusWidget(), window.submit_sketch)
        QTest.keyClick(window.submit_sketch, Qt.Key_Space)
        self.assertIn("Crop 2 of 3", window.status.text())
        self.assertEqual(window.canvas.strokes, [])
        self.assertIsNone(window.canvas._keyboard_cursor)
        self.assertFalse(window.canvas._keyboard_pen)

    def test_real_canvas_gestures_report_overlap_only_after_both_reviews(self):
        window = BlindGlyphReviewDemo()
        window.show()
        self.addCleanup(window.close)
        for _ in range(2):
            QTest.mouseClick(window.begin, Qt.LeftButton)
            for _ in range(3):
                self.assertTrue(window.summary.isHidden())
                center = QPoint(window.canvas.width() // 2, window.canvas.height() // 2)
                QTest.mouseClick(window.canvas, Qt.LeftButton, pos=center)
                QTest.mouseClick(window.submit_sketch, Qt.LeftButton)
        self.assertFalse(window.summary.isHidden())
        self.assertEqual([window.summary.item(row, 4).text() for row in range(3)], ["1"] * 3)
        self.assertEqual([window.summary.item(row, 5).text() for row in range(3)], ["100.0%"] * 3)

    def test_rectangular_crop_preserves_pixels_and_rejects_letterbox_drags(self):
        canvas = SketchCanvas()
        canvas.resize(360, 260)
        canvas.set_crop(("......#", ".......", "......."))
        canvas.show()
        self.addCleanup(canvas.close)
        box = canvas._box()
        self.assertAlmostEqual(box.width() / box.height(), 7 / 3)
        cell = box.width() / 7
        image = canvas.grab().toImage()
        far_dot = QPoint(int(box.left() + 6.5 * cell), int(box.top() + 0.5 * cell))
        self.assertEqual(image.pixelColor(far_dot), QColor("#98b4c7"))
        margin = QPoint(int(box.center().x()), int(box.top()) - 3)
        self.assertEqual(image.pixelColor(margin), QColor("#18242c"))
        QTest.mouseClick(canvas, Qt.LeftButton, pos=margin)
        self.assertEqual(canvas.strokes, [])

        near_edge = QPoint(int(box.center().x()), int(box.top()) + 1)
        QTest.mousePress(canvas, Qt.LeftButton, pos=near_edge)
        for point in (margin, QPoint(int(box.center().x()), int(box.center().y()))):
            event = QMouseEvent(QEvent.MouseMove, QPointF(point), Qt.NoButton, Qt.LeftButton, Qt.NoModifier)
            QApplication.sendEvent(canvas, event)
        QTest.mouseRelease(canvas, Qt.LeftButton, pos=near_edge)
        self.assertEqual(len(canvas.strokes), 1)
        self.assertEqual(len(canvas.strokes[0]), 1)
        self.assertAlmostEqual(canvas.strokes[0][0][1], 0.0, delta=2 / box.height())
        # The stroke cap does not leak into the letterbox immediately adjacent to it.
        self.assertEqual(canvas.grab().toImage().pixelColor(near_edge.x(), int(box.top()) - 1),
                         QColor("#18242c"))
        canvas.set_crop(("...", "...", "...", "...", "...", "...", "#.."))
        box = canvas._box()
        self.assertAlmostEqual(box.width() / box.height(), 3 / 7)
        self.assertEqual(canvas.strokes, [])

    def test_undo_affects_only_current_sketch_and_is_disabled_after_submission(self):
        window = BlindGlyphReviewDemo()
        window.show()
        self.addCleanup(window.close)
        QTest.mouseClick(window.begin, Qt.LeftButton)
        self.assertFalse(window.undo.isEnabled())
        self.assertFalse(window.clear.isEnabled())

        box = window.canvas._box()
        first = QPoint(int(box.center().x()), int(box.center().y()))
        second = QPoint(first.x() + 12, first.y())
        for point in (first, second):
            QTest.mouseClick(window.canvas, Qt.LeftButton, pos=point)
        self.assertTrue(window.undo.isEnabled())
        self.assertEqual(len(window.canvas.strokes), 2)
        kept_stroke = list(window.canvas.strokes[0])
        QTest.mouseClick(window.undo, Qt.LeftButton)
        self.assertEqual(window.canvas.strokes, [kept_stroke])
        self.assertEqual(window.canvas._sample_count, len(kept_stroke))
        QTest.mouseClick(window.undo, Qt.LeftButton)
        self.assertFalse(window.undo.isEnabled())
        self.assertFalse(window.canvas.strokes)
        self.assertEqual(window.canvas._sample_count, 0)

        QTest.mouseClick(window.canvas, Qt.LeftButton, pos=first)
        self.assertTrue(window.undo.isEnabled())
        QTest.mouseClick(window.submit_sketch, Qt.LeftButton)
        self.assertIn("Crop 2 of 3", window.status.text())
        self.assertFalse(window.undo.isEnabled())
        QTest.mouseClick(window.undo, Qt.LeftButton)
        self.assertFalse(window.canvas.strokes)
        self.assertTrue(window.summary.isHidden())
        for _ in range(2):
            QTest.mouseClick(window.nothing, Qt.LeftButton)
        QTest.mouseClick(window.begin, Qt.LeftButton)
        for _ in range(3):
            QTest.mouseClick(window.nothing, Qt.LeftButton)
        self.assertEqual(sum(int(window.summary.item(row, 1).text()) for row in range(3)), 1)


if __name__ == "__main__":
    unittest.main()
