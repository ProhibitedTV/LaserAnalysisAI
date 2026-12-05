"""Display a local Glyph Replay gallery without exporting either recording."""
from __future__ import annotations

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QDialog, QDialogButtonBox, QGridLayout, QLabel, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)

from laserlab.glyph_replay import LIMIT

LABELS = {
    "empirical_laser": "Laser (declared)",
    "declared_matched_control": "Matched control (declared)",
    "generated_null": "Generated null",
}

# Display translations only; saved reports, scores and identifiers are unchanged.
_LANGUAGE_INDEX = {'es': 0, 'fr': 1, 'pt': 2, 'ar': 3}
_TEXT = {
    "Glyph Replay • local shape comparison": (
        "Comparación local de formas",
        "Comparaison locale des formes",
        "Comparação local de formas",
        "مقارنة الأشكال محليًا",
    ),
    "Shape comparison and crop previews": (
        "Comparación de formas y vistas de recortes",
        "Comparaison des formes et aperçus des extraits",
        "Comparação de formas e prévias dos recortes",
        "مقارنة الأشكال ومعاينة الأجزاء المقتطعة",
    ),
    "Saved discovery selection verified.": (
        "Se verificó la selección guardada de la muestra inicial.",
        "La sélection enregistrée de l’échantillon initial a été vérifiée.",
        "A seleção salva da amostra inicial foi verificada.",
        "تم التحقق من الاختيار المحفوظ من العينة الأولى.",
    ),
    "Discovery selection was not saved before replay.": (
        "La selección de la muestra inicial no se guardó antes de comparar.",
        "La sélection de l’échantillon initial n’a pas été enregistrée avant la comparaison.",
        "A seleção da amostra inicial não foi salva antes da comparação.",
        "لم يُحفظ الاختيار من العينة الأولى قبل المقارنة.",
    ),
    "Holdout crop results": (
        "Resultados de los recortes de verificación",
        "Résultats des extraits de vérification",
        "Resultados dos recortes de verificação",
        "نتائج الأجزاء المقتطعة من عينة التحقق",
    ),
    "Holdout source": (
        "Fuente de verificación",
        "Source de vérification",
        "Fonte de verificação",
        "مصدر عينة التحقق",
    ),
    "Blind ID": (
        "ID ciego",
        "ID masqué",
        "ID cego",
        "المعرّف المجهول",
    ),
    "Frame": (
        "Fotograma",
        "Image",
        "Quadro",
        "الإطار",
    ),
    "Candidate": (
        "Candidato",
        "Candidat",
        "Candidato",
        "الشكل المرشّح",
    ),
    "Shape overlap": (
        "Superposición de formas",
        "Chevauchement des formes",
        "Sobreposição de formas",
        "تداخل الأشكال",
    ),
    "Laser (declared)": (
        "Láser (declarado)",
        "Laser (déclaré)",
        "Laser (declarado)",
        "ليزر (حسب التصنيف المعلن)",
    ),
    "Matched control (declared)": (
        "Control emparejado (declarado)",
        "Témoin apparié (déclaré)",
        "Controle pareado (declarado)",
        "عينة ضابطة مماثلة (حسب التصنيف المعلن)",
    ),
    "Generated null": (
        "Control nulo generado",
        "Témoin nul généré",
        "Controle nulo gerado",
        "عينة مرجعية مولّدة",
    ),
    "{source}: no frames at the selected preprocessing settings.": (
        "{source}: no hay fotogramas con los ajustes de preprocesamiento elegidos.",
        "{source} : aucune image avec les réglages de prétraitement sélectionnés.",
        "{source}: não há quadros com as configurações de pré-processamento selecionadas.",
        "{source}: لا توجد إطارات بإعدادات المعالجة المسبقة المختارة.",
    ),
    "{source}: {measured}/{frames} frames measured ({unavailable_frames} with only unavailable crops; {no_candidates} with no candidates). Crops: {measured_crops} measured, {unavailable_crops} unavailable.": (
        "{source}: se midieron {measured}/{frames} fotogramas ({unavailable_frames} con solo recortes no disponibles; {no_candidates} sin candidatos). Recortes: {measured_crops} medidos, {unavailable_crops} no disponibles.",
        "{source} : {measured}/{frames} images mesurées ({unavailable_frames} avec uniquement des extraits indisponibles ; {no_candidates} sans candidat). Extraits : {measured_crops} mesurés, {unavailable_crops} indisponibles.",
        "{source}: {measured}/{frames} quadros medidos ({unavailable_frames} apenas com recortes indisponíveis; {no_candidates} sem candidatos). Recortes: {measured_crops} medidos, {unavailable_crops} indisponíveis.",
        "{source}: قِيس {measured} من {frames} إطارًا ({unavailable_frames} بأجزاء مقتطعة غير متاحة فقط، و{no_candidates} دون أشكال مرشّحة). الأجزاء المقتطعة: {measured_crops} مقيسة و{unavailable_crops} غير متاحة.",
    ),
    "Closest saved crops per source class (up to six). Higher overlap means more similar shapes.": (
        "Recortes guardados más parecidos por tipo de fuente (hasta seis). Más superposición indica formas más parecidas.",
        "Extraits enregistrés les plus proches par type de source (jusqu’à six). Un chevauchement plus grand indique des formes plus proches.",
        "Recortes salvos mais parecidos por tipo de fonte (até seis). Quanto maior a sobreposição, mais parecidas são as formas.",
        "أكثر الأجزاء المقتطعة المحفوظة تشابهًا لكل نوع من المصادر (حتى ستة). يشير التداخل الأكبر إلى أشكال أكثر تشابهًا.",
    ),
    "Discovery original crop": (
        "Recorte original de la muestra inicial",
        "Extrait original de l’échantillon initial",
        "Recorte original da amostra inicial",
        "الجزء الأصلي المقتطع من العينة الأولى",
    ),
    "Discovery processed crop": (
        "Recorte procesado de la muestra inicial",
        "Extrait traité de l’échantillon initial",
        "Recorte processado da amostra inicial",
        "الجزء المعالَج من العينة الأولى",
    ),
    "Holdout original crop": (
        "Recorte original de la muestra de verificación",
        "Extrait original de l’échantillon de vérification",
        "Recorte original da amostra de verificação",
        "الجزء الأصلي المقتطع من عينة التحقق",
    ),
    "Holdout processed crop": (
        "Recorte procesado de la muestra de verificación",
        "Extrait traité de l’échantillon de vérification",
        "Recorte processado da amostra de verificação",
        "الجزء المعالَج من عينة التحقق",
    ),
    "Unavailable": (
        "No disponible",
        "Indisponible",
        "Indisponível",
        "غير متاح",
    ),
    "Close": (
        "Cerrar",
        "Fermer",
        "Fechar",
        "إغلاق",
    ),
    LIMIT: (
        "Solo exploración de similitud entre formas. No hay etiquetas de OCR, umbral de identificación, valor p ni afirmación de replicación. Varios candidatos de una grabación no son ensayos independientes. Las huellas digitales detectan copias exactas, no grabaciones recodificadas o relacionadas.",
        "Exploration de la similarité des formes uniquement. Ni étiquette OCR, ni seuil d’identification, ni valeur p, ni affirmation de réplication. Plusieurs candidats d’un même enregistrement ne sont pas des essais indépendants. Les empreintes détectent les copies exactes, pas les vidéos réencodées ou apparentées.",
        "Apenas uma exploração de semelhanças entre formas. Não há rótulos de OCR, limiar de identificação, valor-p nem alegação de replicação. Vários candidatos de uma gravação não são ensaios independentes. Os hashes detectam cópias exatas, não gravações recodificadas ou relacionadas.",
        "هذه مقارنة استكشافية لتشابه الأشكال فقط. لا تتضمن تسميات التعرّف البصري أو حدًا لتحديد الهوية أو قيمة احتمالية أو ادّعاء تكرار النتيجة. الأشكال المرشّحة من التسجيل نفسه ليست تجارب مستقلة. تكشف البصمات الرقمية التطابق التام، لا التسجيلات المعاد ترميزها أو المرتبطة.",
    ),
}


class GlyphReplayDialog(QDialog):
    def __init__(self, report, previews, parent=None):
        super().__init__(parent)
        language = getattr(parent, "language", "en")
        index = _LANGUAGE_INDEX.get(language)

        def tr(english):
            options = _TEXT.get(english)
            return options[index] if options and index is not None else english

        if language == "ar":
            self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle(tr("Glyph Replay • local shape comparison"))
        self.resize(940, 610)
        outer = QVBoxLayout(self)
        self.scroller = QScrollArea()
        self.scroller.setWidgetResizable(True)
        self.scroller.setAccessibleName(tr("Shape comparison and crop previews"))
        content = QWidget()
        body = QVBoxLayout(content)
        self.scroller.setWidget(content)
        outer.addWidget(self.scroller, 1)
        selection = ("Saved discovery selection verified." if report["verified_selection_receipt"]
                     else "Discovery selection was not saved before replay.")
        note = QLabel(tr(selection) + " " + tr(report["limitations"]))
        note.setWordWrap(True)
        body.addWidget(note)
        self.table = QTableWidget(0, 5)
        self.table.setAccessibleName(tr("Holdout crop results"))
        self.table.setMinimumHeight(180)
        self.table.setHorizontalHeaderLabels([tr(label) for label in (
            "Holdout source", "Blind ID", "Frame", "Candidate", "Shape overlap",
        )])
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        body.addWidget(self.table, 1)
        lines = []
        entries = []
        for key, row in report["groups"].items():
            source = tr(LABELS[key])
            if not row["frames"]:
                lines.append(tr("{source}: no frames at the selected preprocessing settings.").format(source=source))
            else:
                coverage = tr(
                    "{source}: {measured}/{frames} frames measured ({unavailable_frames} with only unavailable crops; "
                    "{no_candidates} with no candidates). Crops: {measured_crops} measured, {unavailable_crops} unavailable."
                )
                lines.append(coverage.format(
                    source=source, measured=row["frames_with_measured_crops"], frames=row["frames"],
                    unavailable_frames=row["frames_with_only_unavailable_crops"],
                    no_candidates=row["frames_without_candidates"], measured_crops=row["measured_crops"],
                    unavailable_crops=row["unavailable_crops"],
                ))
            entries.extend((key, candidate) for candidate in row["closest"])
        self.coverage_summary = QLabel(
            "\n".join(lines) + "\n" + tr(
                "Closest saved crops per source class (up to six). Higher overlap means more similar shapes."
            )
        )
        self.coverage_summary.setWordWrap(True)
        body.addWidget(self.coverage_summary)
        self.table.setRowCount(len(entries))
        for row, (kind, candidate) in enumerate(entries):
            values = (tr(LABELS[kind]), candidate["blind_id"], candidate["frame_index"], candidate["roi_id"],
                      f"{candidate['foreground_iou']:.3f}")
            for col, value in enumerate(values):
                self.table.setItem(row, col, QTableWidgetItem("—" if value is None else str(value)))
        self.table.resizeColumnsToContents()
        images = QGridLayout()
        self.preview_labels = []
        for i, title in enumerate(("Discovery original crop", "Discovery processed crop",
                                   "Holdout original crop", "Holdout processed crop")):
            pair, column = divmod(i, 2)
            caption = QLabel(tr(title))
            caption.setWordWrap(True)
            images.addWidget(caption, 2 * pair, column)
            label = QLabel(tr("Unavailable"))
            label.setAccessibleName(tr(title))
            label.setMinimumSize(100, 160)
            label.setAlignment(Qt.AlignCenter)
            images.addWidget(label, 2 * pair + 1, column)
            self.preview_labels.append(label)
        body.addLayout(images)
        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        self.close_button = buttons.button(QDialogButtonBox.Close)
        self.close_button.setText(tr("Close"))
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
                    label.setText(tr("Unavailable"))

        self.table.currentCellChanged.connect(lambda row, *_: show(row))
        if entries:
            self.table.setCurrentCell(0, 0)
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
