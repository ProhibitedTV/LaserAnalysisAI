"""A scrollable, keyboard-readable introduction for first-time users."""
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout

from laserlab.localization import label, right_to_left

_STEPS = {
    "de": (
        "Willkommen bei LaserLab!",
        "Üben Sie mit den öffentlichen Videos aus der mitgelieferten Demo. Diese Clips sind keine passenden wissenschaftlichen Kontrollaufnahmen.",
        "Wählen Sie Eigene Aufnahmen analysieren, um ein eigenes Video zu prüfen. LaserLab öffnet einen lokalen Experimentordner und lässt Sie eine Aufnahme auswählen.",
        "Fügen Sie eine passende Kontrollaufnahme mit ähnlichem Kameraaufbau hinzu. Ein auffälliges Muster kann ein gewöhnliches Artefakt sein. Ein einzelnes Paar erlaubt nur eine beschreibende Auswertung. Zusätzliche Bilder sind keine neuen Experimente. Statistische Vergleiche benötigen geeignete Bedingungen und mindestens fünf vorher festgelegte, unabhängig aufgenommene Paare.",
        "Wählen und starten Sie einen Analyseplan. Prüfen Sie die vorgeschlagenen Formen, bevor Sie aufdecken, aus welchen Aufnahmen sie stammen.",
        "Ein Messwert oder Textfragment beweist weder eine Nachricht noch ihre Herkunft. Auch das Ausbleiben eines Befunds ist nützlich. Das Teilen von Ergebnissen ist freiwillig.",
        "Halten Sie Laserstrahlen von Augen und spiegelnden Flächen fern. Ein Veilbreak-Konto, ein API-Schlüssel oder Programmierkenntnisse sind nicht nötig.",
    ),
    "en": (
        "Welcome to LaserLab!",
        "Run the bundled demo to practice with public videos. These clips are not matched scientific controls.",
        "To work with your own recording, choose Analyze my footage. LaserLab opens a local experiment folder and asks you to choose a recording.",
        "Add a matched comparison recording from a similar camera setup; a striking pattern can be an ordinary artifact. One pair is descriptive only. Extra frames are not new experiments. Statistical comparisons need at least five independently acquired, predeclared matched pairs and suitable conditions.",
        "Choose an analysis plan and run it. Inspect the suggested shapes in Review before choosing to reveal their sources.",
        "A score or OCR fragment does not prove there is a message or show where it came from. Finding nothing can be useful too. Sharing is optional.",
        "Keep lasers away from eyes and reflective surfaces. No Veilbreak account, API key, or programming experience is needed to start.",
    ),
    "es": (
        "¡Te damos la bienvenida a LaserLab!",
        "Ejecuta la demostración incluida para practicar con videos públicos. Estos videos no son controles científicos emparejados.",
        "Para usar tu grabación, elige la opción de analizar tus propios videos. LaserLab abre una carpeta local para el experimento y te pide que elijas una grabación.",
        "Añade una grabación de comparación con una configuración de cámara similar. Un patrón llamativo puede ser un artefacto común. Un solo par aporta únicamente información descriptiva. Más fotogramas no equivalen a más experimentos. Para comparar estadísticamente se necesitan condiciones adecuadas y al menos cinco pares emparejados, definidos de antemano y adquiridos de forma independiente.",
        "Elige un plan de análisis y ejecútalo. Revisa las formas sugeridas antes de revelar de qué grabación provienen.",
        "Una puntuación o un fragmento de OCR no prueban que haya un mensaje ni indican su procedencia. No encontrar nada también aporta información. Compartir es opcional.",
        "Mantén los láseres lejos de los ojos y de las superficies reflectantes. No necesitas una cuenta de Veilbreak, una clave API ni experiencia en programación.",
    ),
    "fr": (
        "Bienvenue dans LaserLab !",
        "Lancez la démo incluse pour vous exercer avec des vidéos publiques. Ces vidéos ne sont pas des témoins scientifiques appariés.",
        "Pour utiliser votre propre enregistrement, choisissez l’option d’analyse de vos vidéos. LaserLab ouvre un dossier local pour l’expérience et vous demande de choisir un enregistrement.",
        "Ajoutez un enregistrement de comparaison réalisé avec un dispositif de prise de vue similaire. Un motif frappant peut être un simple artefact. Une seule paire ne permet qu’une description. Des images supplémentaires ne sont pas de nouvelles expériences. Une comparaison statistique exige des conditions appropriées et au moins cinq paires appariées, définies à l’avance et acquises indépendamment.",
        "Choisissez et lancez un plan d’analyse. Examinez les formes proposées avant de révéler leur source.",
        "Un score ou un fragment de reconnaissance de texte ne prouve ni l’existence d’un message ni son origine. L’absence de résultat reste informative. Le partage est facultatif.",
        "Éloignez les lasers des yeux et des surfaces réfléchissantes. Aucun compte Veilbreak, aucune clé API et aucune expérience de programmation ne sont nécessaires.",
    ),
    "pt": (
        "Boas-vindas ao LaserLab!",
        "Execute a demonstração incluída para praticar com vídeos públicos. Esses vídeos não são controles científicos pareados.",
        "Para usar sua própria gravação, escolha a opção de analisar seus vídeos. O LaserLab abre uma pasta local para o experimento e pede que você selecione uma gravação.",
        "Adicione uma gravação de comparação feita com uma configuração de câmera semelhante. Um padrão chamativo pode ser um artefato comum. Um único par serve apenas para descrição. Mais quadros não são novos experimentos. Comparações estatísticas exigem condições adequadas e pelo menos cinco pares definidos de antemão e obtidos de forma independente.",
        "Escolha um plano de análise e execute-o. Revise as formas sugeridas antes de revelar de qual gravação elas vieram.",
        "Uma pontuação ou um trecho de OCR não comprova que exista uma mensagem nem indica sua origem. Não encontrar nada também é informativo. Compartilhar é opcional.",
        "Mantenha lasers longe dos olhos e de superfícies reflexivas. Não é necessário ter conta no Veilbreak, chave de API ou experiência em programação.",
    ),
    "ar": (
        "مرحبًا بك في LaserLab!",
        "شغّل العرض التجريبي المرفق للتدرّب باستخدام مقاطع عامة. هذه المقاطع ليست عينات ضابطة علمية مماثلة.",
        "لاستخدام تسجيلك، اختر تحليل تسجيلاتك. يفتح LaserLab مجلدًا محليًا للتجربة ويطلب منك اختيار تسجيل.",
        "أضف تسجيلًا للمقارنة من إعداد تصوير مشابه. قد يكون النمط اللافت أثرًا عاديًا للتصوير. يتيح الزوج الواحد الوصف فقط. الإطارات الإضافية ليست تجارب جديدة. تتطلب المقارنة الإحصائية ظروفًا ملائمة وخمسة أزواج متماثلة على الأقل، حُددت مسبقًا وجُمعت بصورة مستقلة.",
        "اختر خطة التحليل وشغّلها. راجع الأشكال المقترحة قبل أن تقرر كشف مصادرها.",
        "لا تُثبت نتيجة رقمية أو كلمة تعرّف عليها البرنامج وجود رسالة أو مصدرها. عدم العثور على شيء نتيجة مفيدة أيضًا. المشاركة اختيارية.",
        "أبعد أشعة الليزر عن العيون والأسطح العاكسة. لا حاجة إلى حساب Veilbreak أو مفتاح واجهة برمجة التطبيقات أو خبرة برمجية.",
    ),
}


class HelpDialog(QDialog):
    def __init__(self, language: str, title: str, text: str, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(640, 520)
        layout = QVBoxLayout(self)
        if right_to_left(language):
            self.setLayoutDirection(Qt.RightToLeft)
        self.guide = QPlainTextEdit(text)
        self.guide.setReadOnly(True)
        self.guide.setTabChangesFocus(True)
        self.guide.setAccessibleName(title)
        layout.addWidget(self.guide, 1)
        box = QDialogButtonBox(QDialogButtonBox.Close)
        self.close_button = box.button(QDialogButtonBox.Close)
        self.close_button.setText(label(language, "Close"))
        box.rejected.connect(self.reject)
        layout.addWidget(box)
        self.guide.setFocus()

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


class WalkthroughDialog(HelpDialog):
    def __init__(self, language: str, parent=None) -> None:
        intro, *steps, footer = _STEPS.get(language, _STEPS["en"])
        content = [intro, *(f"{i}. {step}" for i, step in enumerate(steps, 1)), footer]
        super().__init__(language, label(language, "First-time walkthrough"), "\n\n".join(content), parent)
