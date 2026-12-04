"""A local, scrollable System Check with an explicit build-only copy action."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout


class SystemCheckDialog(QDialog):
    def __init__(self, details: str, build_details: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle("LaserLab System Check")
        self.resize(620, 540)
        layout = QVBoxLayout(self)
        self.details = QPlainTextEdit(details)
        self.details.setReadOnly(True)
        self.details.setAccessibleName("System Check results")
        self.details.setLayoutDirection(Qt.LeftToRight)
        layout.addWidget(self.details, stretch=1)
        self.copy_status = QLabel("Copy only the app version and recorded build details for a support check.")
        self.copy_status.setWordWrap(True)
        layout.addWidget(self.copy_status)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.copy_button = buttons.addButton("Copy build details", QDialogButtonBox.ActionRole)
        self.close_button = buttons.button(QDialogButtonBox.Close)
        self.close_button.setDefault(True)
        buttons.rejected.connect(self.reject)
        self.copy_button.clicked.connect(lambda: self._copy_build(build_details))
        layout.addWidget(buttons)

    def _copy_build(self, text: str) -> None:
        QApplication.clipboard().setText(text)
        self.copy_status.setText("Copied build details only. Nothing was sent.")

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
