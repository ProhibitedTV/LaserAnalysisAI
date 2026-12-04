"""Local, side-effect-free dashboard catalogs; analysis values stay untranslated."""
from __future__ import annotations

LANGUAGE_CHOICES = {
    "en": "English",
    "system": "System language",
    "es": "Español (vista previa)",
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
    "es": {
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
        "See what image-analysis tools find in laser recordings, then compare those findings against a similar control recording. No coding or login required.":
            "Mira qué detectan las herramientas de análisis de imágenes en las grabaciones del láser. Luego compara los resultados con una grabación similar de control. No necesitas programar ni iniciar sesión.",
        "First time? Start with the bundled demo; it needs no recordings. For your own test, add a laser video and a comparison video recorded with the same camera and scene settings.":
            "¿Es tu primera vez? Empieza con la demostración incluida. No necesitas grabaciones propias. Para hacer tu prueba, añade un vídeo del láser y otro de comparación con la misma cámara y en las mismas condiciones.",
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
        "See what image-analysis tools find in laser recordings, then compare those findings against a similar control recording. No coding or login required.":
            "اطّلع على ما ترصده أدوات تحليل الصور في تسجيلات الليزر، ثم قارن النتائج بتسجيل ضابط مماثل. لا تحتاج إلى البرمجة أو تسجيل الدخول.",
        "First time? Start with the bundled demo; it needs no recordings. For your own test, add a laser video and a comparison video recorded with the same camera and scene settings.":
            "هل هذه تجربتك الأولى؟ ابدأ بالعرض المرفق، فلا تحتاج إلى تسجيلات خاصة بك. لإجراء اختبارك، أضف فيديو لليزر وفيديو للمقارنة صُوّر بالكاميرا نفسها وفي الظروف نفسها.",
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
