"""A local, scrollable System Check with an explicit build-only copy action."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QApplication, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QVBoxLayout


# Technical diagnostic values and the copied build record stay in English so
# the same information can be recognized across support conversations.
_COPY_TEXT = {
    "en": (
        "LaserLab System Check", "System Check results", "Copy build details", "Close",
        "Copy only the app version and recorded build details for a support check.",
        "Copied build details only. Nothing was sent.",
    ),
    "es": (
        "Comprobación del sistema de LaserLab", "Resultados de la comprobación", "Copiar datos de la versión", "Cerrar",
        "Los resultados técnicos están en inglés. Copia solo los datos de la versión para pedir ayuda.",
        "Solo se copiaron los datos de la versión. No se envió nada.",
    ),
    "fr": (
        "Vérification du système LaserLab", "Résultats de la vérification", "Copier les détails de la version", "Fermer",
        "Les résultats techniques sont en anglais. Copiez uniquement les détails de la version pour demander de l’aide.",
        "Seuls les détails de la version ont été copiés. Rien n’a été envoyé.",
    ),
    "pt": (
        "Verificação do sistema do LaserLab", "Resultados da verificação", "Copiar dados da versão", "Fechar",
        "Os resultados técnicos estão em inglês. Para pedir ajuda, copie apenas os dados da versão.",
        "Apenas os dados da versão foram copiados. Nada foi enviado.",
    ),
    "de": (
        "LaserLab-Systemprüfung", "Ergebnisse der Systemprüfung", "Build-Daten kopieren", "Schließen",
        "Die technischen Ergebnisse sind auf Englisch. Kopieren Sie für eine Support-Anfrage nur die Build-Daten.",
        "Nur die Build-Daten wurden kopiert. Es wurde nichts gesendet.",
    ),
    "ar": (
        "فحص نظام LaserLab", "نتائج فحص النظام", "نسخ تفاصيل الإصدار", "إغلاق",
        "النتائج الفنية باللغة الإنجليزية. انسخ تفاصيل الإصدار فقط لطلب المساعدة.",
        "نُسخت تفاصيل الإصدار فقط. لم يُرسل أي شيء.",
    ),
}


class SystemCheckDialog(QDialog):
    def __init__(self, details: str, build_details: str, parent=None) -> None:
        super().__init__(parent)
        language = getattr(parent, "language", "en")
        title, results, copy, close, guidance, self._copy_complete = _COPY_TEXT.get(language, _COPY_TEXT["en"])
        if language == "ar":
            self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle(title)
        self.resize(620, 540)
        layout = QVBoxLayout(self)
        self.details = QPlainTextEdit(details)
        self.details.setReadOnly(True)
        self.details.setAccessibleName(results)
        self.details.setLayoutDirection(Qt.LeftToRight)
        layout.addWidget(self.details, stretch=1)
        self.copy_status = QLabel(guidance)
        self.copy_status.setWordWrap(True)
        layout.addWidget(self.copy_status)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.copy_button = buttons.addButton(copy, QDialogButtonBox.ActionRole)
        self.close_button = buttons.button(QDialogButtonBox.Close)
        self.close_button.setText(close)
        self.close_button.setDefault(True)
        buttons.rejected.connect(self.reject)
        self.copy_button.clicked.connect(lambda: self._copy_build(build_details))
        layout.addWidget(buttons)

    def _copy_build(self, text: str) -> None:
        QApplication.clipboard().setText(text)
        self.copy_status.setText(self._copy_complete)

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
