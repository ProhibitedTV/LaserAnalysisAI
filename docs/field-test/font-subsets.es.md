# Comparar fuentes de referencia específicas de CodeOfReality

[English](font-subsets.md) · **Español** · [Português (Brasil)](font-subsets.pt-BR.md)

Usa la [versión estable v0.9.9](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/tag/v0.9.9) o una versión publicada posterior que incluya el selector de fuentes de v0.9.9. La versión estable v0.9.8 permite hacer la [prueba de todas las fuentes](README.es.md), pero no tiene ese selector ni admite una lista separada por comas.

## Verificar la instalación

Descarga el ZIP nativo para tu plataforma y comprueba su SHA-256 antes de extraerlo en una carpeta nueva. Consulta las [instrucciones de verificación](../getting-started/README.es.md#descargar-y-verificar). Abre el ejecutable de esa carpeta y confirma la versión y la compilación en **Help > System Check** o en el archivo `BUILD-INFO.json` incluido. Un artefacto de GitHub Actions con el mismo número no es la versión publicada.

## Aplicación de escritorio

Los nombres de menús y botones se mantienen en inglés para que puedas encontrarlos en la versión estable.

1. Abre LaserLab y consulta **Help > System Check**. La verificación de las fuentes locales aparece por separado de Tesseract, cuyo idioma predeterminado es el inglés. Si aparecen **Build** y **Source revision**, corresponden al ejecutable que abriste. Si no se muestra esa información, consulta `BUILD-INFO.json` y confirma qué ejecutable abriste.
2. Abre **Appearance > OCR reference fonts…**. Comprueba la disponibilidad local de las referencias. Marca **Oracle** y **Classic OTF**, desmarca las demás y pulsa **OK**. La selección activa la comparación para el próximo análisis de esta sesión, sin cambiar la fuente del logotipo ni Tesseract. Para desactivarla, desmarca todas las fuentes.
3. Crea un experimento de prueba con dos imágenes sintéticas locales: guarda [geometric.png](geometric.png) en una carpeta y [blank.png](blank.png) en otra. En **Add Capture**, usa **Image Set** para añadir la carpeta geométrica como entrada láser y la carpeta de la imagen en blanco como control equivalente declarado. Estas etiquetas sirven para probar el programa, no para respaldar una hipótesis. Ejecuta el análisis y, si se te pregunta, continúa en modo exploratorio. En **Review**, elige un resultado candidato. La selección guardada debe incluir solo las dos referencias, aunque luego cambies el selector. **Abstained** significa que la comparación se ejecutó, pero no encontró una coincidencia inequívoca. **Unavailable** significa que no pudo ejecutarse. **Selected, no attempt recorded** significa que no hay un intento registrado con esa fuente para el resultado seleccionado.
4. El papel de cada fuente queda oculto en **Review**. Pulsa **Mark review complete** y después **Unblind and compare**. Abre **Review > Font comparison summary** o el informe HTML para ver recuentos exploratorios por tipo de fuente. Las pruebas nulas generadas se mantienen aparte de los controles empíricos equivalentes. Se cuentan intentos, no ensayos independientes.

## Línea de comandos

Guarda las dos imágenes PNG junto al ejecutable de la CLI que extrajiste. No contienen texto validado.

PowerShell de Windows:

```powershell
.\LaserLabCLI.exe font-ocr --image blank.png --variant "oracle,classic"
.\LaserLabCLI.exe font-ocr --image geometric.png --variant "oracle,classic"
```

Terminal de Linux o macOS:

```sh
./LaserLabCLI font-ocr --image blank.png --variant oracle,classic
./LaserLabCLI font-ocr --image geometric.png --variant oracle,classic
```

Cada comando debe devolver `codeofreality-template:oracle` seguido de `codeofreality-template:classic`, sin intentos de Tesseract. La prueba completada con la imagen en blanco tiene `available: true`, `failure_reason` nulo, idioma y escritura nulos, y ningún texto ni recuadro de carácter. La imagen geométrica puede dar una coincidencia o una abstención. El código de salida 0 indica que se completaron las comparaciones, no que hubo coincidencias. El código 2 indica que la selección no era válida o que una o más comparaciones no se completaron. Usa `all` por separado, nunca dentro de la lista.

Para probar los otros comandos de comparación en Linux o macOS:

```sh
./LaserLabCLI symbol-compare --laser-image geometric.png --reported-symbol-image geometric.png --control-laser-image blank.png --control-laser-image geometric.png --variant oracle,classic --no-tesseract
./LaserLabCLI font-calibrate --variant oracle,classic
```

En Windows, sustituye `./LaserLabCLI` por `.\LaserLabCLI.exe`. Las entradas geométricas producen deliberadamente un empate con el control geométrico idéntico. El control en blanco debe figurar como no disponible y quedar fuera del cálculo de distancias. La calibración solo evalúa caracteres generados a partir de las propias fuentes. Ninguno de los dos comandos mide la precisión en grabaciones de luz láser.

Los tres comandos devuelven `selected_references` en orden. El SHA-256 esperado identifica la fuente revisada aunque no esté disponible. Comprueba por separado si se ejecutó la comparación.

Si solo ves OCR en inglés, comprueba el identificador del motor. Un intento `tesseract` con el idioma `eng` es normal para el modelo de inglés y no indica que se haya ignorado el selector. Confirma la selección experimental e inicia un análisis nuevo; cambiar el selector no modifica resultados anteriores. Si siguen faltando los intentos esperados, registra la versión del ejecutable, el menú o comando y los identificadores o errores sin datos privados. Sigue las [instrucciones para informar de un problema](README.es.md) sin enviar grabaciones ni archivos de experimentos. Superar esta prueba verifica el funcionamiento del programa, no su precisión en grabaciones reales.
