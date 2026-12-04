"""Standalone desktop practice window for synthetic Blind Glyph Review crops."""

from __future__ import annotations

import sys

from PyQt5.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from laserlab.blind_glyph_review import BlindGlyphReview, Response
from laserlab.blind_glyph_review_demo import _CROPS


class SketchCanvas(QWidget):
    """Draw on a normalized copy of a synthetic crop, never its source bytes."""

    sketch_changed = pyqtSignal(bool)

    def __init__(self):
        super().__init__()
        self.setMinimumSize(280, 220)
        self.setAccessibleName("Synthetic crop and sketch canvas")
        self.setAccessibleDescription("Use arrow keys to move the cursor. Enter starts or ends a stroke. Tab moves to answer options.")
        self._keyboard_cursor = None
        self._keyboard_pen = False
        self.crop = ()
        self.strokes = []
        self._drawing = False
        self._sample_count = 0

    def set_crop(self, crop):
        self.crop = crop
        self.clear_sketch()

    def clear_sketch(self):
        self.strokes.clear()
        self._drawing = False
        self._sample_count = 0
        self._keyboard_cursor = None
        self._keyboard_pen = False
        self.sketch_changed.emit(False)
        self.update()

    def undo_stroke(self):
        if not self.strokes:
            return
        self._sample_count -= len(self.strokes.pop())
        self._drawing = False
        self._keyboard_pen = False
        self.sketch_changed.emit(bool(self.strokes))
        self.update()

    def _box(self):
        if not self.crop:
            return QRectF()
        rows, cols = len(self.crop), len(self.crop[0])
        cell = min((self.width() - 12) / cols, (self.height() - 12) / rows)
        width, height = cols * cell, rows * cell
        return QRectF((self.width() - width) / 2, (self.height() - height) / 2, width, height)

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton or not self.crop or not self._box().contains(event.localPos()):
            return
        if self._sample_count >= 2048:
            return
        self._keyboard_pen = False
        self._keyboard_cursor = None
        self.strokes.append([])
        self._drawing = True
        self._add_point(event.localPos())

    def mouseMoveEvent(self, event):
        if self._drawing and event.buttons() & Qt.LeftButton:
            if not self._box().contains(event.localPos()):
                # Do not turn a margin drag into marks along the crop border.
                self._drawing = False
                return
            self._add_point(event.localPos())

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._drawing = False

    def keyPressEvent(self, event):
        direction = {
            Qt.Key_Left: (-1, 0), Qt.Key_Right: (1, 0),
            Qt.Key_Up: (0, -1), Qt.Key_Down: (0, 1),
        }.get(event.key())
        enter = event.key() in (Qt.Key_Return, Qt.Key_Enter)
        if not self.crop or (direction is None and not enter):
            return super().keyPressEvent(event)
        event.accept()
        self._drawing = False
        x, y = self._keyboard_cursor or (0.5, 0.5)
        if direction is not None:
            dx, dy = direction
            x = max(0.0, min(1.0, x + dx / 40))
            y = max(0.0, min(1.0, y + dy / 40))
        elif not event.isAutoRepeat():
            if self._keyboard_pen:
                self._keyboard_pen = False
                return
            if self._sample_count < 2048:
                self.strokes.append([])
                self._keyboard_pen = True
        self._keyboard_cursor = (x, y)
        if self._keyboard_pen:
            box = self._box()
            self._add_point(QPointF(box.x()+x*box.width(), box.y()+y*box.height()))
        self.update()

    def _add_point(self, point):
        if self._sample_count >= 2048:
            return
        box = self._box()
        xy = tuple(max(0.0, min(1.0, value)) for value in (
            (point.x()-box.left())/box.width(), (point.y()-box.top())/box.height(),
        ))
        stroke = self.strokes[-1]
        if not stroke or stroke[-1] != xy:
            stroke.append(xy)
            self._sample_count += 1
            if self._sample_count == 1:
                self.sketch_changed.emit(True)
            self.update()

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#18242c"))
        if not self.crop:
            return
        box = self._box()
        painter.fillRect(box, QColor("#243744"))
        cell = box.width() / len(self.crop[0])
        for y, row in enumerate(self.crop):
            for x, dot in enumerate(row):
                if dot == "#":
                    painter.fillRect(QRectF(box.x()+x*cell, box.y()+y*cell, cell, cell), QColor("#98b4c7"))
        painter.setClipRect(box)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#ffbf65"), 4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        for stroke in self.strokes:
            points = [QPointF(box.x()+x*box.width(), box.y()+y*box.height()) for x, y in stroke]
            if points:
                painter.drawPoint(points[0])
            for previous, current in zip(points, points[1:]):
                painter.drawLine(previous, current)
        if self._keyboard_cursor is not None:
            x, y = self._keyboard_cursor
            center = QPointF(box.x()+x*box.width(), box.y()+y*box.height())
            painter.setPen(QPen(QColor("#18242c"), 3))
            painter.drawEllipse(center, 5, 5)
            painter.setPen(QPen(QColor("#ffffff"), 1))
            painter.drawEllipse(center, 5, 5)


class BlindGlyphReviewDemo(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Blind Glyph Review: synthetic practice")
        self.resize(680, 500)
        self._review = BlindGlyphReview(len(_CROPS), 2)
        self._images = dict(zip(self._review.trial_ids, _CROPS))
        self._reviewer = 0
        self._trial = None
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.begin = QPushButton("Start my review")
        self.begin.clicked.connect(self._next)
        layout.addWidget(self.begin)
        self.canvas = SketchCanvas()
        self.canvas.setFocusPolicy(Qt.StrongFocus)
        layout.addWidget(self.canvas, 1)
        self.controls = QWidget()
        choices = QHBoxLayout(self.controls)
        choices.setContentsMargins(0, 0, 0, 0)
        self.submit_sketch = QPushButton("Submit sketch")
        self.nothing = QPushButton("Nothing")
        self.unsure = QPushButton("Unsure")
        self.undo = QPushButton("Undo stroke")
        undo_key = QKeySequence(QKeySequence.Undo)
        self.undo.setShortcut(undo_key)
        self.undo.setToolTip(f"Remove the last stroke ({undo_key.toString(QKeySequence.NativeText)}).")
        self.clear = QPushButton("Clear sketch")
        for button in (self.submit_sketch, self.nothing, self.unsure, self.undo, self.clear):
            choices.addWidget(button)
        self.submit_sketch.clicked.connect(lambda: self._submit("sketch"))
        self.nothing.clicked.connect(lambda: self._submit("nothing"))
        self.unsure.clicked.connect(lambda: self._submit("unsure"))
        self.undo.clicked.connect(self.canvas.undo_stroke)
        self.clear.clicked.connect(self.canvas.clear_sketch)
        self.canvas.sketch_changed.connect(self.undo.setEnabled)
        self.canvas.sketch_changed.connect(self.clear.setEnabled)
        layout.addWidget(self.controls)
        self.summary = QTableWidget(0, 6)
        self.summary.setHorizontalHeaderLabels(("Crop", "Sketch", "Nothing", "Unsure", "Sketch pairs", "Mean overlap"))
        self.summary.setEditTriggers(QTableWidget.NoEditTriggers)
        self.summary.setAccessibleName("Aggregate synthetic review counts")
        self.summary.hide()
        layout.addWidget(self.summary, 1)
        self._handoff()

    def _handoff(self):
        self._trial = None
        self.canvas.set_crop(())
        self.canvas.hide()
        self.controls.hide()
        self.status.setText(f"Reviewer {self._reviewer+1} of 2: take over when ready. "
                            "Do the review alone. These are synthetic patterns, not camera footage.")
        self.begin.show()
        self.begin.setFocus()

    def _next(self):
        self.begin.hide()
        reviewer = self._review.reviewer_ids[self._reviewer]
        prompt = self._review.next_trial(reviewer)
        if prompt is None:
            self._reviewer += 1
            if self._reviewer == len(self._review.reviewer_ids):
                self._show_summary()
            else:
                self._handoff()
            return
        self._trial = prompt.trial_id
        self.status.setText(f"Crop {prompt.position} of {prompt.total}. Draw what you see, "
                            "or choose Nothing or Unsure. Keyboard: arrows move; Enter starts or ends a stroke.")
        self.canvas.set_crop(self._images[self._trial])
        self.canvas.show()
        self.controls.show()
        # Do not carry a focused answer button onto the next crop. A held
        # Space key could otherwise submit several responses in succession.
        self.canvas.setFocus()

    def _submit(self, choice):
        if self._trial is None:
            return
        strokes = tuple(tuple(stroke) for stroke in self.canvas.strokes if stroke) if choice == "sketch" else ()
        if choice == "sketch" and not strokes:
            self.status.setText("Draw on the crop before submitting a sketch, or choose Nothing or Unsure.")
            return
        self._review.submit(self._review.reviewer_ids[self._reviewer], self._trial, Response(choice, strokes))
        self._next()

    def _show_summary(self):
        report = self._review.report()
        self._trial = None
        self.canvas.set_crop(())
        self.canvas.hide()
        self.controls.hide()
        self.status.setText("Practice complete. Overlap compares where sketch marks were drawn; "
                            "it does not identify symbols or establish significance.")
        self.summary.setRowCount(report["trial_count"])
        for index, row in enumerate(report["trials"]):
            overlap = row["mean_sketch_overlap_iou"]
            values = (index+1, *(row["choices"][k] for k in ("sketch", "nothing", "unsure")),
                      row["sketch_pair_count"], "Not measured" if overlap is None else f"{overlap:.1%}")
            for col, value in enumerate(values):
                self.summary.setItem(index, col, QTableWidgetItem(str(value)))
        self.summary.resizeColumnsToContents()
        self.summary.show()


def main():
    application = QApplication(sys.argv)
    window = BlindGlyphReviewDemo()
    window.show()
    return application.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
