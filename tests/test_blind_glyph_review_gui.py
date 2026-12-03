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


if __name__ == "__main__":
    unittest.main()
