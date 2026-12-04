"""Review the exact media-free exchange before selecting a local output file."""
from __future__ import annotations

import json

from PyQt5.QtCore import Qt

from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QLabel,
    QPlainTextEdit, QVBoxLayout,
)


# Only the review controls are translated. The exact JSON remains unchanged.
_REVIEW_COPY = {
    "de": {
        "title": "Lokalen Ergebnisaustausch prüfen",
        "note": "Prüfen Sie die JSON-Vorschau und die Vorgaben zu Einwilligung, Datenschutz und Quellenangaben. Die Datei bleibt auf diesem Gerät und wird nicht an Veilbreak gesendet. Optionen und Ergebnisse können Rückschlüsse auf die Aufnahme zulassen.",
        "hashes": "Datei-Prüfsummen einschließen",
        "hash_help": "Prüfsummen können dieselbe Aufnahme in verschiedenen Exporten erkennbar machen. Aktivieren Sie die Option nur bei Bedarf.",
        "reference": "Optionaler Verweis auf die Community",
        "no_reference": "Kein Community-Verweis",
        "document": "JSON-Daten, die gespeichert werden",
        "document_help": "Schreibgeschützte Vorschau. Beim Speichern wird nur eine lokale Datei erstellt, ohne etwas zu senden.",
        "privacy": "Ich habe genau diese Vorschau geprüft.",
        "privacy_help": "Bestätigen Sie, dass Sie diese Vorschau und die Vorgaben zu Einwilligung, Datenschutz und Quellenangaben geprüft haben.",
        "save": "Speichern", "cancel": "Abbrechen",
        "review": "Nach einer Änderung müssen Sie die Vorschau erneut prüfen. Die Originaldateien bleiben unverändert.",
        "error": "Die Vorschau konnte nicht aktualisiert werden. Schließen Sie sie und prüfen Sie den Stand der Auswertung.",
    },
    "es": {
        "title": "Revisar el intercambio local",
        "note": "Revisa el JSON que se guardará y los requisitos de consentimiento, privacidad y atribución. El archivo se guarda en este equipo: no se envía a Veilbreak. Las opciones y los resultados pueden revelar información.",
        "hashes": "Incluir huellas de los archivos",
        "hash_help": "Las huellas pueden vincular una grabación con otras exportaciones. Déjalas desactivadas si no las necesitas.",
        "reference": "Referencia comunitaria opcional",
        "no_reference": "Sin referencia comunitaria",
        "document": "JSON exacto que se guardará",
        "document_help": "Vista previa de solo lectura. Al guardar, se crea un archivo local y no se envía nada.",
        "privacy": "He revisado esta vista previa exacta.",
        "privacy_help": "Confirma que revisaste este contenido y los requisitos de consentimiento, privacidad y atribución.",
        "save": "Guardar", "cancel": "Cancelar",
        "review": "Si cambias una opción, debes revisar de nuevo. Los archivos de origen se conservan.",
        "error": "No se pudo actualizar la vista previa. Ciérrala y comprueba el estado de la revisión.",
    },
    "fr": {
        "title": "Vérifier l’échange local",
        "note": "Vérifiez le JSON qui sera enregistré et les exigences de consentement, de confidentialité et d’attribution. Le fichier reste sur cet appareil : rien n’est envoyé à Veilbreak. Les options et les résultats peuvent révéler des informations.",
        "hashes": "Inclure les empreintes des fichiers",
        "hash_help": "Les empreintes peuvent relier un enregistrement à d’autres exports. Ne les incluez que si nécessaire.",
        "reference": "Référence communautaire facultative",
        "no_reference": "Aucune référence communautaire",
        "document": "JSON exact à enregistrer",
        "document_help": "Aperçu en lecture seule. L’enregistrement crée un fichier local sans rien envoyer.",
        "privacy": "J’ai vérifié cet aperçu exact.",
        "privacy_help": "Confirmez que vous avez vérifié cet aperçu et les exigences de consentement, de confidentialité et d’attribution.",
        "save": "Enregistrer", "cancel": "Annuler",
        "review": "Toute modification demande une nouvelle vérification. Les fichiers d’origine sont conservés.",
        "error": "Impossible d’actualiser l’aperçu. Fermez-le et vérifiez l’état de l’examen.",
    },
    "pt": {
        "title": "Revisar o intercâmbio local",
        "note": "Confira o JSON que será salvo e os requisitos de consentimento, privacidade e atribuição. O arquivo fica neste dispositivo: nada é enviado ao Veilbreak. As opções e os resultados podem revelar informações.",
        "hashes": "Incluir impressões digitais dos arquivos",
        "hash_help": "Esses identificadores podem vincular uma gravação a outras exportações. Deixe desmarcado se não precisar.",
        "reference": "Referência comunitária opcional",
        "no_reference": "Sem referência comunitária",
        "document": "JSON exato a ser salvo",
        "document_help": "Prévia somente leitura. Salvar cria um arquivo local sem enviar nada.",
        "privacy": "Revisei esta prévia exata.",
        "privacy_help": "Confirme que revisou esta prévia e os requisitos de consentimento, privacidade e atribuição.",
        "save": "Salvar", "cancel": "Cancelar",
        "review": "Se mudar uma opção, revise novamente. Os arquivos originais são preservados.",
        "error": "Não foi possível atualizar a prévia. Feche-a e verifique o estado da revisão.",
    },
    "ar": {
        "title": "مراجعة التبادل المحلي",
        "note": "راجع ملف JSON الذي سيُحفظ ومتطلبات الموافقة والخصوصية وذكر المصدر. يبقى الملف على هذا الجهاز، ولا يُرسل شيء إلى Veilbreak. قد تكشف الخيارات والنتائج بعض المعلومات.",
        "hashes": "تضمين البصمات الرقمية للملفات",
        "hash_help": "قد تربط البصمات التسجيل نفسه بملفات أخرى مُصدّرة. اترك الخيار معطّلًا إن لم تحتج إليه.",
        "reference": "مرجع مجتمعي اختياري",
        "no_reference": "لا يوجد مرجع مجتمعي",
        "document": "بيانات JSON كما ستُحفظ",
        "document_help": "معاينة للقراءة فقط. ينشئ الحفظ ملفًا محليًا دون إرسال أي شيء.",
        "privacy": "راجعت هذه المعاينة كما هي.",
        "privacy_help": "أكّد أنك راجعت هذه المعاينة ومتطلبات الموافقة والخصوصية وذكر المصدر.",
        "save": "حفظ", "cancel": "إلغاء",
        "review": "يتطلب تغيير أي خيار مراجعة جديدة. تبقى الملفات الأصلية محفوظة.",
        "error": "تعذّر تحديث المعاينة. أغلقها وتحقّق من حالة المراجعة.",
    },
}


class ResearchExchangeDialog(QDialog):
    def __init__(self, preview: dict, preview_builder, parent=None):
        super().__init__(parent)
        language = getattr(parent, "language", "en")
        self._review_copy = _REVIEW_COPY.get(language, {})
        if language == "ar":
            self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle(self._text("title", "Review local results exchange"))
        self.resize(850, 650)
        self.preview_builder = preview_builder
        self.preview = preview
        layout = QVBoxLayout(self)
        note = QLabel(self._text("note", "Review the exact JSON below along with consent, privacy and attribution requirements. Saving creates a local file; it does not submit results to Veilbreak. Settings and outcomes may still disclose context. Source hashes can link recordings across exports."))
        note.setWordWrap(True)
        layout.addWidget(note)
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        layout.addWidget(self.summary)
        self.hashes = QCheckBox(self._text("hashes", "Include recorded source hashes"))
        hash_help = self._text("hash_help", "Source hashes can link the same recording across different exports. Leave off unless needed.")
        self.hashes.setToolTip(hash_help)
        self.hashes.setAccessibleDescription(hash_help)
        layout.addWidget(self.hashes)
        self.reference = QComboBox()
        self.reference.setAccessibleName(self._text("reference", "Optional linked community reference"))
        self.reference.addItem(self._text("no_reference", "No community reference ID"), None)
        for choice in preview["_reference_choices"]:
            self.reference.addItem(f"Veilbreak {choice['record_type']} #{choice['record_id']}", choice)
        layout.addWidget(self.reference)
        self.document = QPlainTextEdit()
        self.document.setReadOnly(True)
        self.document.setLayoutDirection(Qt.LeftToRight)
        self.document.setAccessibleName(self._text("document", "Exact JSON to be saved"))
        self.document.setAccessibleDescription(self._text("document_help", "Read-only preview. Saving creates a local file without sending it."))
        layout.addWidget(self.document, 1)
        self.message = QLabel()
        self.message.setWordWrap(True)
        layout.addWidget(self.message)
        self.privacy = QCheckBox(self._text("privacy", "I reviewed this exact preview and the sharing requirements."))
        self.privacy.setAccessibleDescription(self._text("privacy_help", "Confirm review of this exact preview and the consent, privacy and attribution requirements."))
        layout.addWidget(self.privacy)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.save_button = buttons.button(QDialogButtonBox.Save)
        self.save_button.setText(self._text("save", "Save"))
        buttons.button(QDialogButtonBox.Cancel).setText(self._text("cancel", "Cancel"))
        self.save_button.setEnabled(False)
        buttons.accepted.connect(self._accept_review)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.hashes.toggled.connect(self._refresh)
        self.reference.currentIndexChanged.connect(self._refresh)
        self.privacy.toggled.connect(lambda checked: self.save_button.setEnabled(checked and self.preview is not None))
        self._show_document()

    def _text(self, key: str, fallback: str) -> str:
        return self._review_copy.get(key, fallback)

    def showEvent(self, event) -> None:
        super().showEvent(event)
        owner = self.parentWidget()
        screen = owner.screen() if owner is not None else self.screen()
        if screen is not None:
            self._fit_to_work_area(screen.availableGeometry())

    def _fit_to_work_area(self, work_area) -> None:
        # Leave room for window borders and the title bar on compact displays.
        self.resize(min(self.width(), max(1, work_area.width() - 24)),
                    min(self.height(), max(1, work_area.height() - 64)))
        frame = self.frameGeometry()
        frame.moveCenter(work_area.center())
        self.move(frame.topLeft())

    def options(self) -> dict:
        return {"include_source_hashes": self.hashes.isChecked(), "reference": self.reference.currentData()}

    def _accept_review(self) -> None:
        if self.preview is not None and self.privacy.isChecked():
            self.accept()

    def _show_document(self) -> None:
        document = self.preview["document"]
        findings = document.get("findings") or {}
        privacy = document.get("privacy") or {}
        purpose = "Practice demo" if document.get("experiment_purpose") == "practice_demo" else "Saved analysis"
        self.summary.setText(f"{purpose}: {findings.get('evidence_level', 'not tested')}. "
                             f"Declared independent pairs: {findings.get('declared_independent_pair_count', 'unknown')}. "
                             f"Source hashes: {'included' if privacy.get('source_hashes_included') else 'excluded'}. "
                             f"Community reference ID: {'included' if document.get('community_references') else 'excluded'}.")
        self.document.setPlainText(json.dumps(document, indent=2, sort_keys=True, allow_nan=False))
        self.message.setText(self._text("review", "Changing options requires a fresh review. Source files and saved results are preserved."))

    def _refresh(self, *_args) -> None:
        self.privacy.setChecked(False)
        self.save_button.setEnabled(False)
        try:
            self.preview = self.preview_builder(**self.options())
            self._show_document()
        except Exception:
            self.preview = None
            self.document.clear()
            self.summary.clear()
            self.message.setText(self._text("error", "The saved experiment could not be refreshed. Close this preview and check the current review state before trying again."))
