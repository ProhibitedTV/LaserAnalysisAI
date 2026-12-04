"""Display a local Glyph Replay gallery without exporting either recording."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog, QDialogButtonBox, QGridLayout, QLabel, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

LABELS = {
    "empirical_laser": "Laser (declared)",
    "declared_matched_control": "Matched control (declared)",
    "generated_null": "Generated null",
}


class GlyphReplayDialog(QDialog):
    def __init__(self, report, previews, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Glyph Replay • local shape comparison")
        self.resize(940, 610)
        outer = QVBoxLayout(self)
        self.scroller = QScrollArea()
        self.scroller.setWidgetResizable(True)
        self.scroller.setAccessibleName("Shape comparison and crop previews")
        content = QWidget()
        body = QVBoxLayout(content)
        self.scroller.setWidget(content)
        outer.addWidget(self.scroller, 1)
        selection = ("Saved discovery selection verified." if report["verified_selection_receipt"]
                     else "Discovery selection was not saved before replay.")
        note = QLabel(selection + " " + report["limitations"])
        note.setWordWrap(True)
        body.addWidget(note)
        self.table = QTableWidget(0, 5)
        self.table.setAccessibleName("Holdout crop results")
        self.table.setMinimumHeight(180)
        self.table.setHorizontalHeaderLabels(["Holdout source", "Blind ID", "Frame", "Candidate", "Shape overlap"])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        body.addWidget(self.table, 1)
        lines = []
        entries = []
        for key, row in report["groups"].items():
            if not row["frames"]:
                lines.append(f"{LABELS[key]}: no frames at the selected preprocessing settings.")
            else:
                lines.append(
                    f"{LABELS[key]}: {row['frames_with_measured_crops']}/{row['frames']} frames measured "
                    f"({row['frames_with_only_unavailable_crops']} with only unavailable crops; "
                    f"{row['frames_without_candidates']} with no candidates). "
                    f"Crops: {row['measured_crops']} measured, {row['unavailable_crops']} unavailable."
                )
            entries.extend((key, candidate) for candidate in row["closest"])
        self.coverage_summary = QLabel(
            "\n".join(lines) + "\nClosest saved crops per source class (up to six). Higher overlap means more similar shapes."
        )
        self.coverage_summary.setWordWrap(True)
        body.addWidget(self.coverage_summary)
        self.table.setRowCount(len(entries))
        for row, (kind, candidate) in enumerate(entries):
            values = (LABELS[kind], candidate["blind_id"], candidate["frame_index"], candidate["roi_id"],
                      f"{candidate['foreground_iou']:.3f}")
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem("—" if value is None else str(value)))
        self.table.resizeColumnsToContents()
        images = QGridLayout()
        self.preview_labels = []
        for i, title in enumerate(("Discovery original crop", "Discovery processed crop",
                                   "Holdout original crop", "Holdout processed crop")):
            pair, column = divmod(i, 2)
            caption = QLabel(title)
            caption.setWordWrap(True)
            images.addWidget(caption, 2 * pair, column)
            label = QLabel("Unavailable")
            label.setAccessibleName(title)
            label.setMinimumSize(100, 160)
            label.setAlignment(Qt.AlignCenter)
            images.addWidget(label, 2 * pair + 1, column)
            self.preview_labels.append(label)
        body.addLayout(images)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.close_button = buttons.button(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        def show(row):
            holdout = (previews["holdout"][entries[row][1]["number"]] if 0 <= row < len(entries)
                       else (None, None))
            for label, data in zip(self.preview_labels, (*previews["discovery"], *holdout)):
                pixmap = QPixmap()
                if data and pixmap.loadFromData(data):
                    label.setPixmap(pixmap.scaled(205, 160, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                else:
                    label.setText("Unavailable")

        self.table.currentCellChanged.connect(lambda row, *_: show(row))
        if entries:
            self.table.selectRow(0)
        show(self.table.currentRow())

    def showEvent(self, event) -> None:
        super().showEvent(event)
        owner = self.parentWidget()
        screen = owner.screen() if owner is not None else self.screen()
        if screen is not None:
            area = screen.availableGeometry()
            self.resize(min(self.width(), max(1, area.width() - 24)),
                        min(self.height(), max(1, area.height() - 64)))
            frame = self.frameGeometry()
            frame.moveCenter(area.center())
            self.move(frame.topLeft())
