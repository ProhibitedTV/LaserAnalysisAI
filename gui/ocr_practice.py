"""Compare matched practice frames only after the participant reveals the sources."""
from pathlib import Path

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog, QDialogButtonBox, QGridLayout, QLabel, QScrollArea, QVBoxLayout, QWidget,
)

from laserlab.artifacts import checked_image_artifact
from laserlab.review_clips import TEXT


def practice_result(frame: dict, *, blank: bool) -> str:
    """Distinguish a measured empty read from a missing or failed engine."""
    ocr = frame.get("ocr")
    if not isinstance(ocr, dict) or ocr.get("reason") == "no OCR attempts":
        return "No OCR measurement recorded."
    if ocr.get("available") is False:
        return "Tesseract unavailable. Open Help > System Check."
    text = ocr.get("text")
    if ocr.get("available") is not True or ocr.get("reason") or not isinstance(text, str):
        return "OCR incomplete. Open Help > System Check."
    normalized = " ".join(text.split())
    if not normalized:
        return "No text returned on blank." if blank else "Missed the known text."
    if blank:
        return f"False positive on blank: {normalized[:120]}"
    if normalized == TEXT:
        return f"Read the known text: {TEXT}"
    return f"Different reading: {normalized[:120]}"


def _label(text: str) -> QLabel:
    widget = QLabel()
    widget.setTextFormat(Qt.PlainText)
    widget.setText(text)
    widget.setWordWrap(True)
    return widget


class ControlPairDialog(QDialog):
    def __init__(self, parent, experiment: Path, run_dir: Path, pair: list[dict]):
        super().__init__(parent)
        self.setWindowTitle("Matched OCR practice controls")
        area = self.screen().availableGeometry()
        image_height = min(180, max(112, (area.height() - 340) // 2))
        image_width = min(320, max(220, (area.width() - 128) // 2))
        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        grid = QGridLayout(content)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(8)
        grid.addWidget(_label(
            f"Both clips at 1.000 s  /  {pair[0]['preprocessing_variant']}\n"
            "Compare the reading with each original. These generated clips cannot establish accuracy on real footage."
        ), 0, 0, 1, 2)
        self.previews = []
        for col, (caption, frame) in enumerate(zip((f"Known text: {TEXT}", "Blank speckle"), pair)):
            heading = _label(caption)
            font = heading.font()
            font.setBold(True)
            heading.setFont(font)
            grid.addWidget(heading, 1, col)
            grid.addWidget(_label(practice_result(frame, blank=bool(col))), 2, col)
            for row, key, description, root in (
                (3, "source_path", "Original", experiment / "frames"),
                (5, "processed_path", "Processed", run_dir),
            ):
                preview = _label(f"{description} unavailable")
                preview.setAccessibleName(f"{caption}, {description}")
                preview.setAlignment(Qt.AlignCenter)
                self.previews.append(preview)
                try:
                    path = checked_image_artifact(experiment, root, frame.get(key))
                    if path:
                        pixmap = QPixmap(str(path))
                        if not pixmap.isNull():
                            preview.setWordWrap(False)
                            preview.setPixmap(pixmap.scaled(image_width, image_height, Qt.KeepAspectRatio,
                                                           Qt.SmoothTransformation))
                            preview.setMinimumSize(preview.pixmap().size())
                except (OSError, TypeError, ValueError, RuntimeError):
                    pass
                grid.addWidget(_label(description), row, col)
                grid.addWidget(preview, row + 1, col)
            grid.setColumnStretch(col, 1)
        scroll.setWidget(content)
        layout.addWidget(scroll)
        buttons = QDialogButtonBox(QDialogButtonBox.Close, parent=self)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.resize(min(760, area.width() - 32), min(650, area.height() - 64))
