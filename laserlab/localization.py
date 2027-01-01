"""Local, side-effect-free dashboard catalogs; analysis values stay untranslated."""
from __future__ import annotations

LANGUAGE_CHOICES = {
    "en": "English",
    "system": "System language",
    "de": "Deutsch (Vorschau)",
    "es": "Español (vista previa)",
    "fr": "Français (aperçu)",
    "pt": "Português do Brasil (prévia)",
    "ar": "العربية (معاينة)",
}
_RTL = {"ar", "fa", "he", "ur", "ps", "sd", "ug", "yi", "dv", "ku"}


def normalize_language_choice(value: object) -> str:
    return value if isinstance(value, str) and value in LANGUAGE_CHOICES else "en"


def locale_language(value: object) -> str:
    return value.strip().lower().replace("-", "_").split("_", 1)[0] if isinstance(value, str) else ""


def resolved_language(choice: object, system_locale: object = None) -> str:
    setting = normalize_language_choice(choice)
    if setting == "system":
        system = locale_language(system_locale)
        return system if system in _LABELS else "en"
    return setting


def right_to_left(language: str) -> bool:
    return locale_language(language) in _RTL


def label(language: str, english: str) -> str:
    return _LABELS.get(locale_language(language), {}).get(english, english)


def is_translatable_label(english: str) -> bool:
    return any(english in catalog for catalog in _LABELS.values())


def control_hint(language: str, key: str, english: str) -> str:
    return _HINTS.get(locale_language(language), {}).get(key, english)


_LABELS = {
    "de": {
        "Practice reading text (OCR)": "Texterkennung üben",
        "Compare OCR controls": "OCR-Kontrollen vergleichen",
        "You chose a folder. Switch the recording type to image-set or choose a video file.":
            "Sie haben einen Ordner gewählt. Stellen Sie den Aufnahmetyp auf Bilderordner um oder wählen Sie eine Videodatei.",
        "Choose an image folder or a supported image. For a video file, switch the recording type to Video.":
            "Wählen Sie einen Bilderordner oder eine unterstützte Bilddatei. Für eine Videodatei stellen Sie den Aufnahmetyp auf Video um.",
        "First-time walkthrough": "Erste Schritte", "Close": "Schließen",
        "File": "Datei", "Appearance": "Darstellung", "Accessibility": "Barrierefreiheit", "Help": "Hilfe",
        "Theme": "Farbschema", "Text size": "Textgröße", "Language": "Sprache",
        "System language": "Systemsprache", "LaserLab dark": "LaserLab dunkel", "Light": "Hell",
        "High contrast": "Hoher Kontrast", "Blue / orange": "Blau / Orange", "Go to tab": "Zum Tab wechseln",
        "This tab is not available at this step.": "Dieser Tab ist in diesem Schritt nicht verfügbar.",
        "Explain focused control": "Ausgewähltes Bedienelement erklären", "Control help": "Hilfe zum Bedienelement",
        "Use Tab to move to a control. Press F1 for its description.":
            "Mit der Tabulatortaste wechseln Sie zum nächsten Bedienelement. F1 zeigt die Beschreibung.",
        "Setup": "Einrichtung", "Run": "Analyse", "Review": "Prüfung", "Compare": "Vergleichen", "Export": "Export",
        "1  Experiment": "1  Experiment", "2  Add Capture": "2  Aufnahme hinzufügen",
        "3  Analysis Plan": "3  Analyseplan", "Demo": "Demo", "Start": "Start",
        "Run bundled demo": "Mitgelieferte Demo starten", "Analyze my footage": "Eigene Aufnahmen analysieren",
        "Try your own footage": "Mit eigenen Aufnahmen testen",
        "Open existing experiment": "Gespeichertes Experiment öffnen", "How it works": "So funktioniert es",
        "Explore Veilbreak protocols": "Veilbreak-Protokolle ansehen",
        "Explore recorded laser patterns": "Aufgezeichnete Lasermuster ansehen",
        "First time? Run the demo offline with the included clips. No account or recordings needed.": "Neu hier? Die Demo läuft offline mit Beispielvideos. Kein Konto und keine eigenen Aufnahmen nötig.",
        "Show experiment setup": "Experimenteinrichtung anzeigen",
        "Hide experiment setup": "Experimenteinrichtung ausblenden",
        "Review link": "Verknüpfung prüfen",
        "Dismiss": "Verwerfen",
        "Review the link before saving.": "Verknüpfung vor dem Speichern prüfen.",
        "Create or open a personal experiment to link it.": "Zum Verknüpfen ein eigenes Experiment erstellen oder öffnen.",
        "Selected for this session only.": "Nur für diese Sitzung ausgewählt.",
        "Selection dismissed.": "Auswahl verworfen.",
        "Check linked reference": "Verknüpfte Referenz prüfen",
        "Check online": "Online prüfen",
        "Update locally": "Lokal aktualisieren",
        "Veilbreak catalog loaded.": "Veilbreak-Katalog geladen.",
        "Running the demo. This may take a few minutes.": "Die Demo läuft. Das kann einige Minuten dauern.",
        "Experiment": "Experiment", "Directory": "Ordner", "Create / Open": "Erstellen / öffnen",
        "Continue to Add Capture": "Weiter zur Aufnahme",
        "Choose your recording": "Aufnahme auswählen", "&Video or image folder": "&Video oder Bilderordner",
        "Recording &type": "Aufnahme&typ", "What is this &recording?": "&Rolle der Aufnahme",
        "Browse": "Durchsuchen", "Add Capture": "Aufnahme hinzufügen", "video": "Video", "image-set": "Bilderordner",
        "Laser recording": "Laseraufnahme", "Matched comparison (same setup)": "Passende Kontrollaufnahme (gleicher Aufbau)",
        "Other comparison": "Andere Vergleichsaufnahme", "Camera / sensor noise": "Kamera- / Sensorrauschen",
        "Synthetic positive test": "Synthetischer Positivtest", "Synthetic negative test": "Synthetischer Negativtest",
        "Capture essentials": "Angaben zur Aufnahme", "Footage type": "Inhalt der Aufnahme",
        "Show advanced capture details": "Weitere Aufnahmeoptionen anzeigen",
        "Hide advanced capture details": "Weitere Aufnahmeoptionen ausblenden",
        "Choose image folder": "Bilderordner auswählen", "Choose video": "Video auswählen",
        "Videos": "Videos", "All files": "Alle Dateien",
        "Recording ready. Add the laser recording to compare.": "Die Aufnahme ist bereit. Fügen Sie die Laseraufnahme zum Vergleich hinzu.",
        "Laser recording ready. Next, add a matched comparison recording.":
            "Die Laseraufnahme ist bereit. Fügen Sie als Nächstes eine passende Kontrollaufnahme hinzu.",
        "Both recordings are ready. Next, check Pair Quality and choose an Analysis Plan. One pair remains descriptive.":
            "Beide Aufnahmen sind bereit. Prüfen Sie das Aufnahmepaar und wählen Sie einen Analyseplan. Ein einzelnes Paar erlaubt nur eine beschreibende Auswertung.",
        "Run Analysis": "Analyse starten", "Check pair quality": "Aufnahmepaar prüfen", "Save Analysis Plan": "Analyseplan speichern",
        "Mark review complete": "Prüfung abschließen", "Unblind and compare": "Quellen aufdecken und vergleichen",
        "Review unblinded": "Quellen aufgedeckt", "Review complete": "Prüfung abgeschlossen",
        "Reveal sources?": "Quellen aufdecken?", "Reveal sources": "Quellen aufdecken", "Cancel": "Abbrechen",
        "This shows which recordings the results came from and runs the comparison. You cannot hide the sources again for this run.":
            "Die Quellen der Ergebnisse werden angezeigt und verglichen. Sie lassen sich für diese Auswertung nicht erneut verbergen.",
        "Blind review marked complete": "Blindprüfung abgeschlossen.",
        "Include source media": "Originalaufnahmen einschließen",
        "Export Review Bundle": "Prüfpaket exportieren", "System Check": "Systemprüfung",
        "Choose a source path before adding a capture.":
            "Wählen Sie ein Video oder einen Bilderordner, bevor Sie eine Aufnahme hinzufügen.",
        "LaserLab could not load its image and video tools. No capture was added. Open Help > System Check and review the Troubleshooting guide for your installation.":
            "LaserLab konnte die Bild- und Videowerkzeuge nicht laden. Es wurde keine Aufnahme hinzugefügt. Öffnen Sie Hilfe > Systemprüfung und lesen Sie den Troubleshooting guide.",
        "The image and video tools did not respond. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "Die Bild- und Videowerkzeuge haben nicht reagiert. Es wurde keine Aufnahme hinzugefügt. Versuchen Sie es erneut. Falls das Problem bestehen bleibt, öffnen Sie Hilfe > Systemprüfung.",
        "LaserLab could not check its image and video tools. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "LaserLab konnte die Bild- und Videowerkzeuge nicht prüfen. Es wurde keine Aufnahme hinzugefügt. Versuchen Sie es erneut. Falls das Problem bestehen bleibt, öffnen Sie Hilfe > Systemprüfung.",
        "Try Help > System Check or Export Support Bundle. Review diagnostics before sharing; Help > Troubleshooting guide has recovery steps.":
            "Öffnen Sie Hilfe > Systemprüfung oder Export Support Bundle. Prüfen Sie die Diagnosedaten vor der Weitergabe. Der Troubleshooting guide im Hilfemenü erklärt mögliche Lösungen.",
    },
    "pt": {
        "Practice reading text (OCR)": "Praticar OCR",
        "Compare OCR controls": "Comparar controles de OCR",
        "You chose a folder. Switch the recording type to image-set or choose a video file.":
            "Você escolheu uma pasta. Mude o tipo de gravação para Pasta de imagens ou escolha um arquivo de vídeo.",
        "Choose an image folder or a supported image. For a video file, switch the recording type to Video.":
            "Escolha uma pasta de imagens ou um arquivo de imagem compatível. Para um vídeo, mude o tipo de gravação para Vídeo.",
        "Close": "Fechar",
        "First-time walkthrough": "Guia para começar",
        "Choose a source path before adding a capture.":
            "Escolha um vídeo ou uma pasta de imagens antes de adicionar uma captura.",
        "LaserLab could not load its image and video tools. No capture was added. Open Help > System Check and review the Troubleshooting guide for your installation.":
            "O LaserLab não conseguiu carregar as ferramentas de imagem e vídeo. Nenhuma captura foi adicionada. Abra Ajuda > Verificação do sistema e consulte o guia de solução de problemas.",
        "The image and video tools did not respond. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "As ferramentas de imagem e vídeo não responderam. Nenhuma captura foi adicionada. Tente novamente. Se o problema continuar, abra Ajuda > Verificação do sistema.",
        "LaserLab could not check its image and video tools. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "O LaserLab não conseguiu verificar as ferramentas de imagem e vídeo. Nenhuma captura foi adicionada. Tente novamente. Se o problema continuar, abra Ajuda > Verificação do sistema.",
        "Try Help > System Check or Export Support Bundle. Review diagnostics before sharing; Help > Troubleshooting guide has recovery steps.":
            "Abra Ajuda > Verificação do sistema ou Export Support Bundle. Confira os dados antes de compartilhá-los. A opção Troubleshooting guide no menu Ajuda indica como resolver problemas.",
        "Choose image folder": "Escolher pasta de imagens", "Choose video": "Escolher vídeo",
        "Videos": "Vídeos", "All files": "Todos os arquivos",
        "File": "Arquivo", "Appearance": "Aparência", "Accessibility": "Acessibilidade", "Help": "Ajuda",
        "Theme": "Tema", "Text size": "Tamanho do texto", "Language": "Idioma",
        "System language": "Idioma do sistema", "LaserLab dark": "LaserLab escuro",
        "Light": "Claro", "High contrast": "Alto contraste", "Blue / orange": "Azul / laranja",
        "Go to tab": "Ir para uma aba", "This tab is not available at this step.": "Esta aba não está disponível nesta etapa.",
        "Explain focused control": "Explicar o controle selecionado", "Control help": "Ajuda do controle",
        "Use Tab to move to a control. Press F1 for its description.": "Use Tab para ir até um controle. Pressione F1 para ler a descrição.",
        "Setup": "Configuração", "Run": "Análise", "Review": "Revisão", "Compare": "Comparar", "Export": "Exportar",
        "1  Experiment": "1  Experimento", "2  Add Capture": "2  Adicionar captura",
        "3  Analysis Plan": "3  Plano de análise", "Demo": "Demonstração", "Start": "Começar",
        "Run bundled demo": "Abrir demonstração incluída", "Analyze my footage": "Analisar meus arquivos",
        "Try your own footage": "Testar com meus arquivos",
        "Open existing experiment": "Abrir experimento salvo", "How it works": "Como funciona",
        "Explore Veilbreak protocols": "Explorar protocolos do Veilbreak",
        "Explore recorded laser patterns": "Explorar padrões do laser gravados",
        "First time? Run the demo offline with the included clips. No account or recordings needed.": "Primeira vez? Teste a demonstração offline com os vídeos incluídos. Você não precisa de conta ou gravações.",
        "Show experiment setup": "Mostrar configuração do experimento",
        "Hide experiment setup": "Ocultar configuração do experimento",
        "Review link": "Revisar vínculo",
        "Dismiss": "Descartar",
        "Review the link before saving.": "Revise o vínculo antes de salvar.",
        "Create or open a personal experiment to link it.": "Crie ou abra um experimento pessoal para vincular a referência.",
        "Selected for this session only.": "Seleção válida apenas nesta sessão.",
        "Selection dismissed.": "Seleção descartada.",
        "Check linked reference": "Verificar referência vinculada",
        "Check online": "Verificar online",
        "Update locally": "Atualizar localmente",
        "Veilbreak catalog loaded.": "Catálogo do Veilbreak carregado.",
        "Running the demo. This may take a few minutes.": "Demonstração em andamento. Pode levar alguns minutos.",
        "Experiment": "Experimento", "Directory": "Pasta", "Create / Open": "Criar / abrir",
        "Continue to Add Capture": "Continuar para adicionar captura",
        "Choose your recording": "Escolha a gravação", "&Video or image folder": "&Vídeo ou pasta de imagens",
        "Recording &type": "&Tipo de gravação", "What is this &recording?": "Qual é o papel desta g&ravação?",
        "Browse": "Procurar", "Add Capture": "Adicionar captura", "video": "vídeo", "image-set": "pasta de imagens",
        "Laser recording": "Gravação do laser", "Matched comparison (same setup)": "Controle pareado (mesmas condições)",
        "Other comparison": "Outra comparação", "Camera / sensor noise": "Ruído da câmera ou do sensor",
        "Synthetic positive test": "Teste sintético positivo", "Synthetic negative test": "Teste sintético negativo",
        "Capture essentials": "Informações da captura", "Footage type": "Conteúdo da gravação",
        "Show advanced capture details": "Mostrar opções avançadas de captura",
        "Hide advanced capture details": "Ocultar opções avançadas de captura",
        "Recording ready. Add the laser recording to compare.": "Gravação pronta. Adicione a gravação do laser para comparar.",
        "Laser recording ready. Next, add a matched comparison recording.":
            "Gravação do laser pronta. Adicione uma gravação de controle feita nas mesmas condições.",
        "Both recordings are ready. Next, check Pair Quality and choose an Analysis Plan. One pair remains descriptive.":
            "As duas gravações estão prontas. Verifique a qualidade do par e escolha um plano de análise. Um só par permite apenas uma comparação descritiva.",
        "Run Analysis": "Iniciar análise", "Check pair quality": "Verificar a qualidade do par",
        "Save Analysis Plan": "Salvar plano de análise",
        "Mark review complete": "Concluir a revisão", "Unblind and compare": "Revelar as fontes e comparar",
        "Review unblinded": "Fontes visíveis", "Review complete": "Revisão concluída",
        "Reveal sources?": "Revelar as fontes?", "Reveal sources": "Revelar as fontes", "Cancel": "Cancelar",
        "This shows which recordings the results came from and runs the comparison. You cannot hide the sources again for this run.":
            "Isso mostra de quais gravações vieram os resultados e inicia a comparação. Não dá para ocultar as fontes novamente nesta análise.",
        "Blind review marked complete": "Revisão às cegas concluída.",
        "Include source media": "Incluir arquivos originais",
        "Export Review Bundle": "Exportar pacote de revisão", "System Check": "Verificação do sistema",
    },
    "fr": {
        "Practice reading text (OCR)": "Essayer la reconnaissance de texte",
        "Compare OCR controls": "Comparer les témoins OCR",
        "You chose a folder. Switch the recording type to image-set or choose a video file.":
            "Vous avez choisi un dossier. Sélectionnez Dossier d’images comme type d’enregistrement ou choisissez un fichier vidéo.",
        "Choose an image folder or a supported image. For a video file, switch the recording type to Video.":
            "Choisissez un dossier d’images ou un fichier image pris en charge. Pour un fichier vidéo, sélectionnez Vidéo comme type d’enregistrement.",
        "Close": "Fermer",
        "First-time walkthrough": "Guide de démarrage",
        "Choose a source path before adding a capture.":
            "Choisissez une vidéo ou un dossier d’images avant d’ajouter une capture.",
        "LaserLab could not load its image and video tools. No capture was added. Open Help > System Check and review the Troubleshooting guide for your installation.":
            "LaserLab n’a pas pu charger les outils d’image et de vidéo. Aucune capture n’a été ajoutée. Ouvrez Aide > Vérification du système et consultez le guide de dépannage.",
        "The image and video tools did not respond. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "Les outils d’image et de vidéo n’ont pas répondu. Aucune capture n’a été ajoutée. Réessayez. Si le problème persiste, ouvrez Aide > Vérification du système.",
        "LaserLab could not check its image and video tools. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "LaserLab n’a pas pu vérifier les outils d’image et de vidéo. Aucune capture n’a été ajoutée. Réessayez. Si le problème persiste, ouvrez Aide > Vérification du système.",
        "Try Help > System Check or Export Support Bundle. Review diagnostics before sharing; Help > Troubleshooting guide has recovery steps.":
            "Ouvrez Aide > Vérification du système ou Export Support Bundle. Vérifiez les données avant de les partager. L’option Troubleshooting guide du menu Aide propose des solutions.",
        "Choose image folder": "Choisir un dossier d’images", "Choose video": "Choisir une vidéo",
        "Videos": "Vidéos", "All files": "Tous les fichiers",
        "File": "Fichier", "Appearance": "Apparence", "Accessibility": "Accessibilité", "Help": "Aide",
        "Theme": "Thème", "Text size": "Taille du texte", "Language": "Langue",
        "System language": "Langue du système", "LaserLab dark": "LaserLab sombre",
        "Light": "Clair", "High contrast": "Contraste élevé", "Blue / orange": "Bleu / orange",
        "Go to tab": "Aller à un onglet", "This tab is not available at this step.": "Cet onglet n’est pas disponible à cette étape.",
        "Explain focused control": "Expliquer le contrôle sélectionné", "Control help": "Aide du contrôle",
        "Use Tab to move to a control. Press F1 for its description.": "Utilisez Tab pour atteindre un contrôle, puis F1 pour lire sa description.",
        "Setup": "Configuration", "Run": "Analyse", "Review": "Examen", "Compare": "Comparer", "Export": "Exporter",
        "1  Experiment": "1  Expérience", "2  Add Capture": "2  Ajouter une capture",
        "3  Analysis Plan": "3  Plan d’analyse", "Demo": "Démo", "Start": "Commencer",
        "Run bundled demo": "Lancer la démo intégrée", "Analyze my footage": "Analyser mes enregistrements",
        "Try your own footage": "Essayer avec vos enregistrements",
        "Open existing experiment": "Ouvrir une expérience enregistrée", "How it works": "Comment ça marche",
        "Explore Veilbreak protocols": "Explorer les protocoles Veilbreak",
        "Explore recorded laser patterns": "Explorer les motifs du laser enregistrés",
        "First time? Run the demo offline with the included clips. No account or recordings needed.": "Première utilisation ? Lancez la démo hors ligne avec les vidéos fournies, sans compte ni enregistrement personnel.",
        "Show experiment setup": "Afficher la configuration",
        "Hide experiment setup": "Masquer la configuration",
        "Review link": "Vérifier le lien",
        "Dismiss": "Ignorer",
        "Review the link before saving.": "Vérifiez le lien avant d’enregistrer.",
        "Create or open a personal experiment to link it.": "Créez ou ouvrez une expérience personnelle pour y associer la référence.",
        "Selected for this session only.": "Sélection pour cette session uniquement.",
        "Selection dismissed.": "Sélection annulée.",
        "Check linked reference": "Vérifier la référence liée",
        "Check online": "Vérifier en ligne",
        "Update locally": "Mettre à jour localement",
        "Veilbreak catalog loaded.": "Catalogue Veilbreak chargé.",
        "Running the demo. This may take a few minutes.": "Démo en cours. Cela peut prendre quelques minutes.",
        "Experiment": "Expérience", "Directory": "Dossier", "Create / Open": "Créer / ouvrir",
        "Continue to Add Capture": "Continuer vers l’ajout d’une capture",
        "Choose your recording": "Choisir un enregistrement", "&Video or image folder": "&Vidéo ou dossier d’images",
        "Recording &type": "&Type d’enregistrement", "What is this &recording?": "Quel est le &rôle de cet enregistrement ?",
        "Browse": "Parcourir", "Add Capture": "Ajouter une capture", "video": "vidéo", "image-set": "dossier d’images",
        "Laser recording": "Enregistrement du laser", "Matched comparison (same setup)": "Témoin apparié (mêmes conditions)",
        "Other comparison": "Autre comparaison", "Camera / sensor noise": "Bruit de la caméra ou du capteur",
        "Synthetic positive test": "Test synthétique positif", "Synthetic negative test": "Test synthétique négatif",
        "Capture essentials": "Informations sur la capture", "Footage type": "Contenu de l’enregistrement",
        "Show advanced capture details": "Afficher les options avancées de capture",
        "Hide advanced capture details": "Masquer les options avancées de capture",
        "Recording ready. Add the laser recording to compare.": "Enregistrement prêt. Ajoutez celui du laser pour comparer.",
        "Laser recording ready. Next, add a matched comparison recording.":
            "Enregistrement du laser prêt. Ajoutez un témoin filmé dans les mêmes conditions.",
        "Both recordings are ready. Next, check Pair Quality and choose an Analysis Plan. One pair remains descriptive.":
            "Les deux enregistrements sont prêts. Vérifiez la qualité de la paire et choisissez un plan d’analyse. Une seule paire ne permet qu’une comparaison descriptive.",
        "Run Analysis": "Lancer l’analyse", "Check pair quality": "Vérifier la qualité de la paire",
        "Save Analysis Plan": "Enregistrer le plan d’analyse",
        "Mark review complete": "Terminer l’examen", "Unblind and compare": "Révéler les sources et comparer",
        "Review unblinded": "Sources visibles", "Review complete": "Examen terminé",
        "Reveal sources?": "Révéler les sources ?", "Reveal sources": "Révéler les sources", "Cancel": "Annuler",
        "This shows which recordings the results came from and runs the comparison. You cannot hide the sources again for this run.":
            "Cette action indique de quels enregistrements proviennent les résultats et lance la comparaison. Vous ne pourrez pas masquer de nouveau les sources de cette analyse.",
        "Blind review marked complete": "L’examen en aveugle est terminé.",
        "Include source media": "Inclure les fichiers d’origine",
        "Export Review Bundle": "Exporter le dossier d’examen", "System Check": "Vérification du système",
    },
    "es": {
        "Practice reading text (OCR)": "Practicar OCR",
        "Compare OCR controls": "Comparar controles de OCR",
        "You chose a folder. Switch the recording type to image-set or choose a video file.":
            "Elegiste una carpeta. Cambia el tipo de grabación a Carpeta de imágenes o elige un archivo de video.",
        "Choose an image folder or a supported image. For a video file, switch the recording type to Video.":
            "Elige una carpeta de imágenes o un archivo de imagen compatible. Para un video, cambia el tipo de grabación a Video.",
        "Close": "Cerrar",
        "Choose a source path before adding a capture.":
            "Elige un video o una carpeta de imágenes antes de añadir una grabación.",
        "LaserLab could not load its image and video tools. No capture was added. Open Help > System Check and review the Troubleshooting guide for your installation.":
            "LaserLab no pudo cargar las herramientas de imagen y video. No se añadió ninguna grabación. Abre Ayuda > Comprobar el sistema y consulta la guía de solución de problemas.",
        "The image and video tools did not respond. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "Las herramientas de imagen y video no respondieron. No se añadió ninguna grabación. Inténtalo de nuevo. Si el problema persiste, abre Ayuda > Comprobar el sistema.",
        "LaserLab could not check its image and video tools. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "LaserLab no pudo verificar las herramientas de imagen y video. No se añadió ninguna grabación. Inténtalo de nuevo. Si el problema persiste, abre Ayuda > Comprobar el sistema.",
        "Try Help > System Check or Export Support Bundle. Review diagnostics before sharing; Help > Troubleshooting guide has recovery steps.":
            "Ve a Ayuda > Comprobar el sistema o Export Support Bundle. Revisa los datos antes de compartirlos. La opción Troubleshooting guide del menú Ayuda ofrece pasos para resolver problemas.",
        "Choose image folder": "Elegir carpeta de imágenes", "Choose video": "Elegir video",
        "Videos": "Videos", "All files": "Todos los archivos",
        "File": "Archivo", "Appearance": "Apariencia", "Accessibility": "Accesibilidad", "Help": "Ayuda",
        "Theme": "Tema", "Text size": "Tamaño del texto", "Language": "Idioma",
        "Go to tab": "Ir a una pestaña", "This tab is not available at this step.": "Esta pestaña no está disponible en este paso.",
        "Review unblinded": "Fuentes visibles", "Review complete": "Revisión completa",
        "Reveal sources?": "¿Mostrar las fuentes?", "Reveal sources": "Mostrar las fuentes", "Cancel": "Cancelar",
        "This shows which recordings the results came from and runs the comparison. You cannot hide the sources again for this run.":
            "Esto muestra de qué grabaciones vienen los resultados y realiza la comparación. No podrás volver a ocultar las fuentes de este análisis.",
        "Blind review marked complete": "La revisión a ciegas se marcó como completa.",
        "System language": "Idioma del sistema", "LaserLab dark": "LaserLab oscuro", "Light": "Claro",
        "High contrast": "Alto contraste", "Blue / orange": "Azul / naranja",
        "Explain focused control": "Explicar el control seleccionado", "Control help": "Ayuda del control",
        "Use Tab to move to a control. Press F1 for its description.": "Usa Tab para ir a un control. Pulsa F1 para leer su descripción.",
        "Setup": "Configuración", "Run": "Análisis", "Review": "Revisión", "Compare": "Comparar", "Export": "Exportar",
        "1  Experiment": "1  Experimento", "2  Add Capture": "2  Añadir grabación",
        "3  Analysis Plan": "3  Plan de análisis", "Demo": "Demostración",
        "Run bundled demo": "Probar la demostración", "Analyze my footage": "Analizar mis imágenes",
        "Open existing experiment": "Abrir un experimento guardado", "How it works": "Cómo funciona",
        "Explore Veilbreak protocols": "Explorar guías de Veilbreak", "Start": "Empezar",
        "Explore recorded laser patterns": "Explora patrones de láser grabados",
        "First time? Run the demo offline with the included clips. No account or recordings needed.": "¿Es tu primera vez? Prueba la demostración sin conexión con los videos incluidos. No necesitas cuenta ni grabaciones.",
        "Show experiment setup": "Mostrar configuración",
        "Hide experiment setup": "Ocultar configuración",
        "Review link": "Revisar enlace",
        "Dismiss": "Descartar",
        "Review the link before saving.": "Revisa el enlace antes de guardar.",
        "Create or open a personal experiment to link it.": "Crea o abre un experimento personal para vincular la referencia.",
        "Selected for this session only.": "Selección válida solo para esta sesión.",
        "Selection dismissed.": "Selección descartada.",
        "Check linked reference": "Comprobar referencia vinculada",
        "Check online": "Comprobar en línea",
        "Update locally": "Actualizar localmente",
        "Veilbreak catalog loaded.": "Catálogo de Veilbreak cargado.",
        "Running the demo. This may take a few minutes.": "Demostración en curso. Puede tardar unos minutos.",
        "First-time walkthrough": "Guía para empezar", "Open Recent": "Abrir recientes", "Exit": "Salir",
        "Recording ready. Add the laser recording to compare.":
            "La grabación está lista. Añade la grabación del láser para comparar.",
        "Laser recording ready. Next, add a matched comparison recording.":
            "La grabación del láser está lista. Ahora añade una grabación de comparación en las mismas condiciones.",
        "Both recordings are ready. Next, check Pair Quality and choose an Analysis Plan. One pair remains descriptive.":
            "Las dos grabaciones están listas. Ahora comprueba la calidad del par y elige un plan de análisis. Un solo par permite una comparación descriptiva.",
        "Choose your recording": "Elige tu grabación", "&Video or image folder": "&Vídeo o carpeta de imágenes",
        "Recording &type": "&Tipo de grabación", "What is this &recording?": "¿Para qué sirve esta g&rabación?",
        "Footage type": "Tipo de imágenes", "Browse": "Buscar", "Add Capture": "Añadir grabación",
        "video": "vídeo", "image-set": "carpeta de imágenes", "Laser recording": "Grabación del láser",
        "Matched comparison (same setup)": "Grabación de comparación (mismo montaje)",
        "Other comparison": "Otra comparación", "Camera / sensor noise": "Ruido de cámara o sensor",
        "Synthetic positive test": "Prueba sintética positiva", "Synthetic negative test": "Prueba sintética negativa",
        "All frames": "Todos los fotogramas", "Suppress duplicates": "Omitir duplicados", "No cap": "Sin límite",
        "Profile": "Perfil", "Blind seed": "Número para repetir el orden aleatorio",
        "Run Analysis": "Iniciar análisis", "Estimate Run": "Estimar análisis",
        "Check pair quality": "Comprobar los pares", "Save Analysis Plan": "Guardar plan de análisis",
        "Primary metric": "Medida principal", "Control generation": "Generar imágenes de prueba",
        "Frame sampling mode": "Selección de fotogramas", "Mark review complete": "Marcar revisión como completa",
        "Unblind and compare": "Mostrar las fuentes y comparar", "Font comparison summary": "Resumen de fuentes comparadas",
        "Export Candidates CSV": "Exportar candidatos en CSV", "Export Review Bundle": "Exportar paquete de revisión",
        "Include source media": "Incluir grabaciones originales", "System Check": "Comprobar el sistema",
        "Export Support Bundle": "Exportar diagnóstico", "OCR reference fonts…": "Fuentes de referencia para OCR…",
    },
    "ar": {
        "Practice reading text (OCR)": "تجربة التعرف على النص",
        "Compare OCR controls": "مقارنة عينات التعرف على النص",
        "You chose a folder. Switch the recording type to image-set or choose a video file.":
            "اخترت مجلدًا. غيّر نوع التسجيل إلى مجلد صور أو اختر ملف فيديو.",
        "Choose an image folder or a supported image. For a video file, switch the recording type to Video.":
            "اختر مجلد صور أو ملف صورة مدعومًا. إذا كان الملف فيديو، فغيّر نوع التسجيل إلى فيديو.",
        "Close": "إغلاق",
        "First-time walkthrough": "دليل البدء",
        "Choose a source path before adding a capture.":
            "اختر فيديو أو مجلد صور قبل إضافة تسجيل.",
        "LaserLab could not load its image and video tools. No capture was added. Open Help > System Check and review the Troubleshooting guide for your installation.":
            "تعذّر تحميل أدوات الصور والفيديو في LaserLab. لم يُضف أي تسجيل. افتح المساعدة ثم فحص النظام وراجع دليل حل المشكلات.",
        "The image and video tools did not respond. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "لم تستجب أدوات الصور والفيديو. لم يُضف أي تسجيل. حاول مجددًا. إذا استمرت المشكلة، افتح المساعدة ثم فحص النظام.",
        "LaserLab could not check its image and video tools. No capture was added. Try again, or open Help > System Check if it keeps happening.":
            "تعذّر فحص أدوات الصور والفيديو في LaserLab. لم يُضف أي تسجيل. حاول مجددًا. إذا استمرت المشكلة، افتح المساعدة ثم فحص النظام.",
        "Try Help > System Check or Export Support Bundle. Review diagnostics before sharing; Help > Troubleshooting guide has recovery steps.":
            "افتح المساعدة ثم فحص النظام أو Export Support Bundle. راجع البيانات قبل مشاركتها. يتضمن خيار Troubleshooting guide في قائمة المساعدة خطوات لحل المشكلات.",
        "Choose image folder": "اختيار مجلد الصور", "Choose video": "اختيار فيديو",
        "Videos": "ملفات الفيديو", "All files": "جميع الملفات",
        "File": "ملف", "Appearance": "المظهر", "Accessibility": "إمكانية الوصول", "Help": "مساعدة",
        "Theme": "السمة", "Text size": "حجم النص", "Language": "اللغة", "System language": "لغة النظام",
        "Go to tab": "الانتقال إلى تبويب", "This tab is not available at this step.": "هذا التبويب غير متاح في هذه الخطوة.",
        "Review unblinded": "المصادر ظاهرة", "Review complete": "اكتملت المراجعة",
        "Reveal sources?": "هل تريد كشف المصادر؟", "Reveal sources": "كشف المصادر", "Cancel": "إلغاء",
        "This shows which recordings the results came from and runs the comparison. You cannot hide the sources again for this run.":
            "سيعرض البرنامج التسجيلات التي جاءت منها النتائج ويجري المقارنة. لا يمكنك إخفاء المصادر مرة أخرى في هذا التحليل.",
        "Export Review Bundle": "تصدير حزمة المراجعة",
        "Blind review marked complete": "تم وضع علامة الاكتمال على المراجعة المعمّاة.",
        "Explain focused control": "شرح الخيار المحدد", "Control help": "شرح الخيار",
        "Use Tab to move to a control. Press F1 for its description.": "استخدم مفتاح Tab للتنقل. اضغط F1 لعرض شرح الخيار.",
        "Setup": "الإعداد", "Run": "التحليل", "Review": "المراجعة", "Compare": "المقارنة", "Export": "التصدير",
        "1  Experiment": "1  التجربة", "2  Add Capture": "2  إضافة تسجيل", "3  Analysis Plan": "3  خطة التحليل",
        "Run bundled demo": "تشغيل العرض التجريبي", "Analyze my footage": "تحليل تسجيلاتي",
        "Open existing experiment": "فتح تجربة محفوظة", "How it works": "كيف يعمل البرنامج",
        "Explore Veilbreak protocols": "استعراض أدلة Veilbreak", "Start": "ابدأ",
        "Explore recorded laser patterns": "استكشف أنماط الليزر في التسجيلات",
        "First time? Run the demo offline with the included clips. No account or recordings needed.": "هل هذه تجربتك الأولى؟ شغّل العرض المرفق دون اتصال. لا تحتاج إلى حساب أو تسجيلات خاصة.",
        "Show experiment setup": "إظهار إعداد التجربة",
        "Hide experiment setup": "إخفاء إعداد التجربة",
        "Review link": "مراجعة الربط",
        "Dismiss": "تجاهل",
        "Review the link before saving.": "راجع الربط قبل الحفظ.",
        "Create or open a personal experiment to link it.": "أنشئ تجربة شخصية أو افتحها لربط المرجع.",
        "Selected for this session only.": "هذا الاختيار للجلسة الحالية فقط.",
        "Selection dismissed.": "أُلغي الاختيار.",
        "Check linked reference": "التحقق من المرجع المرتبط",
        "Check online": "التحقق عبر الإنترنت",
        "Update locally": "تحديث محلي",
        "Veilbreak catalog loaded.": "تم تحميل دليل Veilbreak.",
        "Running the demo. This may take a few minutes.": "العرض التجريبي قيد التشغيل. قد يستغرق بضع دقائق.",
        "Recording ready. Add the laser recording to compare.":
            "التسجيل جاهز. أضف تسجيل الليزر لإجراء المقارنة.",
        "Laser recording ready. Next, add a matched comparison recording.":
            "تسجيل الليزر جاهز. أضف الآن تسجيلًا للمقارنة في الظروف نفسها.",
        "Both recordings are ready. Next, check Pair Quality and choose an Analysis Plan. One pair remains descriptive.":
            "التسجيلان جاهزان. تحقّق الآن من جودة الزوج، ثم اختر خطة تحليل. يتيح زوج واحد مقارنة وصفية فقط.",
        "Choose your recording": "اختر التسجيل", "&Video or image folder": "فيديو أو مجلد صور",
        "Recording &type": "نوع التسجيل", "What is this &recording?": "ما الغرض من هذا التسجيل؟",
        "Browse": "استعراض", "Add Capture": "إضافة تسجيل", "video": "فيديو", "image-set": "مجلد صور",
        "Laser recording": "تسجيل الليزر", "Matched comparison (same setup)": "تسجيل للمقارنة (الإعداد نفسه)",
        "Run Analysis": "بدء التحليل", "System Check": "فحص النظام", "Include source media": "تضمين التسجيلات الأصلية",
    },
}

_HINTS = {
    "de": {
        "home_demo_button": "Probieren Sie LaserLab mit den mitgelieferten Clips aus. Eigene Aufnahmen werden nicht verwendet.",
        "home_analyze_button": "Bereiten Sie ein Experiment mit einem Video oder Bilderordner auf diesem Gerät vor.",
        "home_open_button": "Öffnen Sie einen Ordner, der bereits ein gespeichertes Experiment enthält.",
        "home_walkthrough_button": "Lesen Sie eine kurze Anleitung von der Einrichtung bis zu den Ergebnissen.",
        "experiment_path": "Wählen Sie einen Speicherordner für das Experiment, getrennt von den Originaldateien.",
        "source_path": "Wählen Sie ein Video oder einen Bilderordner. Die Originaldateien bleiben unverändert.",
        "kind_combo": "Wählen Sie Video für eine Videodatei oder Bilderordner für einzelne Bilder.",
        "label_combo": "Geben Sie die Rolle der Aufnahme an. Die Rollen bleiben bei der Blindprüfung verborgen.",
        "footage_class_combo": "Geben Sie an, was auf der Aufnahme zu sehen ist. Zum Üben wählen Sie eine Testaufnahme.",
        "add_capture_button": "Fügt die Aufnahme mit den angezeigten Einstellungen hinzu, ohne die Analyse zu starten.",
        "run_button": "Analysiert die Bilder nach dem gespeicherten Plan. Die Quellen bleiben zunächst verborgen.",
        "pair_quality_button": "Prüft das Aufnahmepaar auf Unterschiede und fehlende Angaben.",
        "complete_review_button": "Schließt die erste Prüfung ab, ohne die Quellen aufzudecken.",
        "unblind_button": "Zeigt, aus welchen Aufnahmen die Ergebnisse stammen. Schließen Sie zuerst die Prüfung ab.",
        "export_bundle_button": "Speichert eine ZIP-Datei auf diesem Gerät, ohne etwas hochzuladen.",
        "include_media": "Fügt Originalaufnahmen nach dem Aufdecken der Quellen hinzu. Lassen Sie das Feld sonst leer.",
        "system_check_button": "Zeigt die verwendete Version und prüft, welche optionalen Werkzeuge verfügbar sind.",
    },
    "pt": {
        "experiment_path": "Escolha onde salvar o experimento. Use uma pasta diferente da pasta dos arquivos originais.",
        "source_path": "Indique um vídeo ou uma pasta de imagens. Os arquivos originais não serão alterados.",
        "kind_combo": "Escolha Vídeo para um arquivo de vídeo ou Pasta de imagens para imagens estáticas.",
        "label_combo": "Informe o papel do arquivo. Os papéis ficam ocultos durante a revisão às cegas.",
        "footage_class_combo": "Indique o que aparece na gravação. Para praticar, escolha um tipo de imagem de teste.",
        "add_capture_button": "Adiciona este arquivo com as opções mostradas. Não inicia a análise.",
        "run_button": "Analisa as imagens com o plano salvo. As fontes ficam ocultas até você revelá-las.",
        "pair_quality_button": "Verifica diferenças e informações faltantes entre a gravação e seu controle.",
        "complete_review_button": "Marca o fim da primeira revisão sem revelar as fontes.",
        "unblind_button": "Mostra de quais gravações vieram os resultados. Termine primeiro a revisão às cegas.",
        "export_bundle_button": "Salva um arquivo ZIP neste dispositivo. Nenhum arquivo é enviado.",
        "include_media": "Inclui os arquivos originais depois de revelar as fontes. Deixe desmarcado para não incluir.",
        "system_check_button": "Mostra a versão aberta e se as ferramentas de leitura de arquivos e texto estão disponíveis.",
    },
    "fr": {
        "experiment_path": "Choisissez le dossier où enregistrer cette expérience. Utilisez un dossier distinct de vos images d’origine.",
        "source_path": "Indiquez un fichier vidéo ou un dossier d’images. Le fichier d’origine n’est pas modifié.",
        "kind_combo": "Choisissez Vidéo pour un fichier vidéo ou Dossier d’images pour des images fixes.",
        "label_combo": "Indiquez le rôle de cet enregistrement. Les rôles restent masqués pendant l’examen en aveugle.",
        "footage_class_combo": "Indiquez ce que montre l’enregistrement. Pour un essai pratique, choisissez un type d’image de test.",
        "add_capture_button": "Ajoute cet enregistrement à l’expérience avec les réglages affichés. L’analyse ne démarre pas.",
        "run_button": "Analyse les images selon le plan enregistré. Les sources restent masquées jusqu’à ce que vous les révéliez.",
        "pair_quality_button": "Vérifie les écarts et les informations manquantes entre l’enregistrement et son témoin.",
        "complete_review_button": "Indiquez que votre premier examen est terminé sans révéler les sources.",
        "unblind_button": "Révèle de quels enregistrements proviennent les résultats pour pouvoir les comparer. Terminez d’abord votre premier examen.",
        "export_bundle_button": "Enregistre un fichier ZIP sur cet appareil. Aucun fichier n’est envoyé.",
        "include_media": "Ajoute les enregistrements d’origine après la révélation des sources. Laissez cette option désactivée pour ne pas les inclure.",
        "system_check_button": "Vérifiez la version ouverte et la disponibilité des outils de lecture des fichiers et du texte.",
    },
    "es": {
        "home_demo_button": "Prueba la aplicación con los vídeos incluidos. No usa tus grabaciones.",
        "home_analyze_button": "Prepara un experimento con un vídeo o una carpeta de imágenes de este dispositivo.",
        "home_open_button": "Abre una carpeta que ya contiene un experimento guardado.",
        "home_walkthrough_button": "Consulta una explicación breve, desde la configuración hasta los resultados.",
        "home_veilbreak_button": "Consulta las guías de experimentos publicadas. No hace falta iniciar sesión ni subir archivos.",
        "experiment_path": "Elige dónde guardar el experimento. Usa una carpeta distinta de la de tus imágenes originales.",
        "source_path": "Selecciona un vídeo o una carpeta con las imágenes que quieras comprobar.",
        "kind_combo": "Elige Vídeo para un archivo de vídeo o Carpeta de imágenes para fotos fijas.",
        "label_combo": "Indica para qué sirve la grabación. La comparación se graba por separado en condiciones similares. Las etiquetas se ocultan durante la revisión a ciegas.",
        "footage_class_combo": "Describe qué muestra la grabación. Si es una muestra de práctica o calibración, elige ese tipo.",
        "wavelength_nm": "Anota en nanómetros la longitud de onda indicada en la etiqueta o documentación. Si no la sabes, déjala sin especificar.",
        "safety_ack_check": "Márcalo solo si ya revisaste la seguridad. Esta casilla no verifica el equipo.",
        "sampling_profile": "Elige un punto de partida para seleccionar fotogramas. El modo rápido usa menos; un análisis más amplio tarda más.",
        "all_frames": "Prueba todos los fotogramas en vez de saltar algunos. El límite puede detener la importación.",
        "frame_interval": "Al saltar fotogramas, toma uno de cada N. Por ejemplo, 5 conserva uno de cada cinco.",
        "max_frames": "Detén la importación al llegar a este número. Para quitar el límite, elige Todos los fotogramas y pon cero.",
        "deduplicate_frames": "Omite fotogramas casi iguales. Varios fotogramas de un vídeo siguen siendo una sola grabación.",
        "add_capture_button": "Añade la grabación con las opciones mostradas. Todavía no inicia el análisis.",
        "protocol_combo": "Elige el tipo de patrón que deseas buscar. Debajo se explica cada opción.",
        "primary_metric_combo": "Elige la medida principal para comparar resultados. Una puntuación alta no demuestra que haya un mensaje.",
        "control_generation": "Elige si se crean imágenes de prueba. No sustituyen una grabación de comparación.",
        "roi_enabled": "Analiza solo un rectángulo de la imagen. Desactívalo para analizarla entera.",
        "apply_protocol_button": "Guarda las opciones del experimento sin iniciar el análisis.",
        "blind_seed": "Con los mismos archivos, vuelve a usar este número para repetir el orden de las etiquetas ocultas.",
        "pair_quality_button": "Antes de analizar, comprueba si faltan datos o si las grabaciones tienen diferencias.",
        "run_button": "Analiza las imágenes según el plan guardado. Las etiquetas de origen se ocultan hasta que decidas mostrarlas.",
        "unblind_button": "Muestra de qué grabación viene cada resultado. Hazlo después de la primera revisión.",
        "font_summary_button": "Muestra posibles coincidencias de forma, respuestas sin coincidencia e intentos que no pudieron ejecutarse. No es texto descifrado.",
        "export_bundle_button": "Guarda un ZIP de revisión en este dispositivo. No se sube nada.",
        "include_media": "Añade al ZIP las grabaciones originales tras mostrar las etiquetas. Déjalo desactivado si no quieres incluirlas.",
        "system_check_button": "Identifica la versión abierta y comprueba las herramientas opcionales.",
        "support_bundle_button": "Guarda información de diagnóstico sin grabaciones originales. Revísala antes de compartirla.",
    },
    "ar": {
        "home_demo_button": "جرّب البرنامج بالمقاطع المرفقة. لن يستخدم تسجيلاتك.",
        "home_veilbreak_button": "تصفّح أدلة التجارب المنشورة. لا حاجة إلى تسجيل الدخول أو رفع ملفات.",
        "source_path": "اختر ملف فيديو أو مجلدًا يحتوي على الصور التي تريد فحصها.",
        "kind_combo": "اختر فيديو لملف فيديو، أو مجلد صور للصور الثابتة.",
        "label_combo": "حدّد الغرض من التسجيل. تُخفى أسماء المصادر أثناء المراجعة المعمّاة.",
        "add_capture_button": "أضف التسجيل بالإعدادات الحالية. لن يبدأ التحليل الآن.",
        "run_button": "ابدأ التحليل حسب الخطة المحفوظة. تبقى أسماء المصادر مخفية حتى تكشفها.",
        "unblind_button": "اكشف مصدر كل نتيجة بعد المراجعة الأولى حتى تتمكن من المقارنة.",
        "include_media": "أضف التسجيلات الأصلية إلى الأرشيف بعد كشف المصادر. اترك الخيار مغلقًا لإبقاء التسجيلات خارج الأرشيف.",
    },
}
