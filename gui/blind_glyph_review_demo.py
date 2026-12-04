"""Standalone desktop practice window for synthetic Blind Glyph Review crops."""

from __future__ import annotations

import argparse
import sys

from PyQt5.QtCore import QLocale, QPointF, QRectF, Qt, pyqtSignal
from PyQt5.QtGui import QColor, QKeySequence, QPainter, QPen
from PyQt5.QtWidgets import (
    QApplication, QGridLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem,
    QVBoxLayout, QWidget,
)

from laserlab.blind_glyph_review import BlindGlyphReview, Response
from laserlab.blind_glyph_review_demo import _CROPS

# UI labels only: response codes and aggregate evidence are unchanged.
_LANG = {'es': 0, 'fr': 1, 'pt': 2, 'ar': 3}
_TEXT = {
    "Blind Glyph Review: synthetic practice": (
        "Revisión a ciegas: práctica sintética",
        "Examen à l’aveugle : exercice synthétique",
        "Revisão às cegas: prática sintética",
        "مراجعة معماة: تدريب اصطناعي",
    ),
    "Synthetic crop and sketch canvas": (
        "Recorte sintético y área de dibujo",
        "Extrait synthétique et zone de dessin",
        "Recorte sintético e área de desenho",
        "جزء اصطناعي مقتطع ومساحة للرسم",
    ),
    "Use arrow keys to move the cursor. Enter starts or ends a stroke. Tab moves to answer options.": (
        "Mueve el cursor con las flechas. Intro inicia o termina un trazo. Tab lleva a las respuestas.",
        "Déplacez le curseur avec les flèches. Entrée commence ou termine un trait. Tab atteint les réponses.",
        "Use as setas para mover o cursor. Enter inicia ou termina um traço. Tab leva às respostas.",
        "حرّك المؤشر بالأسهم. اضغط Enter لبدء خط أو إنهائه. اضغط Tab للانتقال إلى الإجابات.",
    ),
    "Start my review": (
        "Iniciar mi revisión",
        "Commencer mon examen",
        "Iniciar minha revisão",
        "بدء مراجعتي",
    ),
    "Submit sketch": (
        "Enviar dibujo",
        "Valider le dessin",
        "Enviar desenho",
        "اعتماد الرسم",
    ),
    "Nothing": (
        "Nada",
        "Rien",
        "Nada",
        "لا شيء",
    ),
    "Unsure": (
        "No estoy seguro",
        "Incertain",
        "Não tenho certeza",
        "غير متأكد",
    ),
    "Undo stroke": (
        "Deshacer trazo",
        "Annuler le trait",
        "Desfazer traço",
        "التراجع عن الخط",
    ),
    "Remove the last stroke ({shortcut}).": (
        "Quita el último trazo ({shortcut}).",
        "Annule le dernier trait ({shortcut}).",
        "Remove o último traço ({shortcut}).",
        "إزالة آخر خط ({shortcut}).",
    ),
    "Clear sketch": (
        "Borrar dibujo",
        "Effacer le dessin",
        "Limpar desenho",
        "مسح الرسم",
    ),
    "Crop": (
        "Recorte",
        "Extrait",
        "Recorte",
        "الجزء المقتطع",
    ),
    "Sketch": (
        "Dibujo",
        "Dessin",
        "Desenho",
        "رسم",
    ),
    "Sketch pairs": (
        "Pares de dibujos",
        "Paires de dessins",
        "Pares de desenhos",
        "أزواج الرسوم",
    ),
    "Mean overlap": (
        "Superposición media",
        "Chevauchement moyen",
        "Sobreposição média",
        "متوسط التداخل",
    ),
    "Aggregate synthetic review counts": (
        "Totales de la práctica sintética",
        "Totaux de l’exercice synthétique",
        "Totais da prática sintética",
        "إجماليات التدريب الاصطناعي",
    ),
    "Reviewer {reviewer} of 2: take over when ready. Do the review alone. These are synthetic patterns, not camera footage.": (
        "Revisor {reviewer} de 2: toma el control cuando estés listo. Haz la revisión por tu cuenta. Son patrones sintéticos, no grabaciones.",
        "Personne {reviewer} sur 2 : prenez la main quand vous êtes prêt. Faites l’examen seul. Il s’agit de motifs synthétiques, pas d’enregistrements.",
        "Pessoa revisora {reviewer} de 2: comece quando estiver pronta. Faça a revisão sem ajuda. São padrões sintéticos, não gravações.",
        "المراجع {reviewer} من 2: ابدأ عندما تكون جاهزًا. راجع بمفردك. هذه أنماط اصطناعية وليست تسجيلات كاميرا.",
    ),
    "Crop {position} of {total}. Draw what you see, or choose Nothing or Unsure. Keyboard: arrows move; Enter starts or ends a stroke.": (
        "Recorte {position} de {total}. Dibuja lo que ves o elige Nada o No estoy seguro. Usa las flechas para moverte e Intro para iniciar o terminar un trazo.",
        "Extrait {position} sur {total}. Dessinez ce que vous voyez ou choisissez Rien ou Incertain. Utilisez les flèches pour vous déplacer et Entrée pour commencer ou terminer un trait.",
        "Recorte {position} de {total}. Desenhe o que vê ou escolha Nada ou Não tenho certeza. Use as setas para mover o cursor e Enter para iniciar ou terminar um traço.",
        "الجزء {position} من {total}. ارسم ما تراه أو اختر لا شيء أو غير متأكد. حرّك المؤشر بالأسهم واستخدم Enter لبدء خط أو إنهائه.",
    ),
    "Draw on the crop before submitting a sketch, or choose Nothing or Unsure.": (
        "Dibuja sobre el recorte antes de enviar, o elige Nada o No estoy seguro.",
        "Dessinez sur l’extrait avant de valider, ou choisissez Rien ou Incertain.",
        "Desenhe sobre o recorte antes de enviar ou escolha Nada ou Não tenho certeza.",
        "ارسم على الجزء المقتطع قبل اعتماد الرسم، أو اختر لا شيء أو غير متأكد.",
    ),
    "Practice complete. Overlap compares where sketch marks were drawn; it does not identify symbols or establish significance.": (
        "Práctica finalizada. La superposición compara dónde se trazaron las marcas; no identifica símbolos ni demuestra significación.",
        "Exercice terminé. Le chevauchement compare l’emplacement des traits ; il n’identifie pas de symboles et n’établit pas de significativité.",
        "Prática concluída. A sobreposição compara onde os traços foram feitos; não identifica símbolos nem comprova significância.",
        "اكتمل التدريب. يقارن التداخل مواضع الخطوط المرسومة، لكنه لا يحدد الرموز ولا يثبت دلالة إحصائية.",
    ),
    "Not measured": (
        "No medido",
        "Non mesuré",
        "Não medido",
        "غير مقاس",
    ),
}


def _label(language, text):
    index = _LANG.get(language)
    return _TEXT[text][index] if index is not None and text in _TEXT else text


class SketchCanvas(QWidget):
    """Draw on a normalized copy of a synthetic crop, never its source bytes."""

    sketch_changed = pyqtSignal(bool)

    def __init__(self, language="en"):
        super().__init__()
        self.setMinimumSize(280, 220)
        self.setAccessibleName(_label(language, "Synthetic crop and sketch canvas"))
        self.setAccessibleDescription(_label(
            language, "Use arrow keys to move the cursor. Enter starts or ends a stroke. Tab moves to answer options.",
        ))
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
    def __init__(self, language="en"):
        super().__init__()
        self._language = language
        if language == "ar":
            self.setLayoutDirection(Qt.RightToLeft)
        self.setWindowTitle(self._t("Blind Glyph Review: synthetic practice"))
        self.resize(680, 500)
        self._review = BlindGlyphReview(len(_CROPS), 2)
        self._images = dict(zip(self._review.trial_ids, _CROPS))
        self._reviewer = 0
        self._trial = None
        layout = QVBoxLayout(self)
        self.status = QLabel()
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.begin = QPushButton(self._t("Start my review"))
        self.begin.clicked.connect(self._next)
        layout.addWidget(self.begin)
        self.canvas = SketchCanvas(language)
        self.canvas.setFocusPolicy(Qt.StrongFocus)
        layout.addWidget(self.canvas, 1)
        self.controls = QWidget()
        choices = QGridLayout(self.controls)
        choices.setContentsMargins(0, 0, 0, 0)
        self.submit_sketch = QPushButton(self._t("Submit sketch"))
        self.nothing = QPushButton(self._t("Nothing"))
        self.unsure = QPushButton(self._t("Unsure"))
        self.undo = QPushButton(self._t("Undo stroke"))
        undo_key = QKeySequence(QKeySequence.Undo)
        self.undo.setShortcut(undo_key)
        self.undo.setToolTip(self._t("Remove the last stroke ({shortcut}).",
                                    shortcut=undo_key.toString(QKeySequence.NativeText)))
        self.clear = QPushButton(self._t("Clear sketch"))
        for i, button in enumerate((self.submit_sketch, self.nothing, self.unsure, self.undo, self.clear)):
            choices.addWidget(button, i // 3, i % 3)
        self.submit_sketch.clicked.connect(lambda: self._submit("sketch"))
        self.nothing.clicked.connect(lambda: self._submit("nothing"))
        self.unsure.clicked.connect(lambda: self._submit("unsure"))
        self.undo.clicked.connect(self.canvas.undo_stroke)
        self.clear.clicked.connect(self.canvas.clear_sketch)
        self.canvas.sketch_changed.connect(self.undo.setEnabled)
        self.canvas.sketch_changed.connect(self.clear.setEnabled)
        layout.addWidget(self.controls)
        self.summary = QTableWidget(0, 6)
        self.summary.setHorizontalHeaderLabels([
            self._t(title) for title in ("Crop", "Sketch", "Nothing", "Unsure", "Sketch pairs", "Mean overlap")
        ])
        self.summary.setEditTriggers(QTableWidget.NoEditTriggers)
        self.summary.setAccessibleName(self._t("Aggregate synthetic review counts"))
        self.summary.hide()
        layout.addWidget(self.summary, 1)
        self._handoff()

    def _t(self, text, **values):
        return _label(self._language, text).format(**values)

    def _handoff(self):
        self._trial = None
        self.canvas.set_crop(())
        self.canvas.hide()
        self.controls.hide()
        self.status.setText(self._t(
            "Reviewer {reviewer} of 2: take over when ready. Do the review alone. "
            "These are synthetic patterns, not camera footage.", reviewer=self._reviewer + 1,
        ))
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
        self.status.setText(self._t(
            "Crop {position} of {total}. Draw what you see, or choose Nothing or Unsure. "
            "Keyboard: arrows move; Enter starts or ends a stroke.", position=prompt.position, total=prompt.total,
        ))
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
            self.status.setText(self._t("Draw on the crop before submitting a sketch, or choose Nothing or Unsure."))
            return
        self._review.submit(self._review.reviewer_ids[self._reviewer], self._trial, Response(choice, strokes))
        self._next()

    def _show_summary(self):
        report = self._review.report()
        self._trial = None
        self.canvas.set_crop(())
        self.canvas.hide()
        self.controls.hide()
        self.status.setText(self._t(
            "Practice complete. Overlap compares where sketch marks were drawn; "
            "it does not identify symbols or establish significance.",
        ))
        self.summary.setRowCount(report["trial_count"])
        for index, row in enumerate(report["trials"]):
            overlap = row["mean_sketch_overlap_iou"]
            values = (index+1, *(row["choices"][k] for k in ("sketch", "nothing", "unsure")),
                      row["sketch_pair_count"], self._t("Not measured") if overlap is None else f"{overlap:.1%}")
            for col, value in enumerate(values):
                self.summary.setItem(index, col, QTableWidgetItem(str(value)))
        self.summary.resizeColumnsToContents()
        self.summary.show()


def main():
    application = QApplication(sys.argv)
    parser = argparse.ArgumentParser(description="Open the synthetic Blind Glyph Review practice window.")
    parser.add_argument("--language", choices=("en", *_LANG), help="Override the computer language for this session.")
    args = parser.parse_args(application.arguments()[1:])
    language = args.language or QLocale.system().name().split("_", 1)[0]
    window = BlindGlyphReviewDemo(language)
    window.show()
    return application.exec_()


if __name__ == "__main__":
    raise SystemExit(main())
