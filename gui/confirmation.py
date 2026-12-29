"""Keyboard-safe confirmation for local references and source reveal."""
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout

from laserlab.localization import label


class ConfirmationDialog(QDialog):
    def __init__(self, parent, title: str, details: str, action: str):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setLayoutDirection(parent.layoutDirection())
        layout = QVBoxLayout(self)
        self.details = QPlainTextEdit()
        self.details.setReadOnly(True)
        self.details.setTabChangesFocus(True)
        self.details.setAccessibleName(title)
        self.details.setPlainText(details)
        layout.addWidget(self.details)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        self.confirm = buttons.button(QDialogButtonBox.Ok)
        self.confirm.setText(action)
        self.confirm.setAutoDefault(False)
        self.cancel = buttons.button(QDialogButtonBox.Cancel)
        self.cancel.setText(label(parent.language, "Cancel"))
        self.cancel.setDefault(True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.cancel.setFocus()
        screen = parent.screen()
        if screen:
            area = screen.availableGeometry()
            self.resize(min(560, max(1, area.width() - 32)), min(330, max(1, area.height() - 64)))
