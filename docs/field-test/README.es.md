# Prueba de campo del OCR nativo (solo imágenes sintéticas)

[English](README.md) · **Español** · [Português (Brasil)](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md)

[Comparar fuentes de referencia específicas](font-subsets.es.md)

Usa estas dos imágenes artificiales para comprobar que el ejecutable instalado puede comparar plantillas de CodeOfReality sin Tesseract ni material privado de investigación. Ninguno de los archivos tiene una etiqueta de texto codificado conocida. Es una prueba de funcionamiento, no un experimento científico independiente.

## 1. Descargar e identificar la compilación

Empieza con la [última versión estable](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Elige el ZIP nativo y el archivo `.zip.sha256` correspondiente a tu plataforma. Sigue las [instrucciones de descarga y verificación](../getting-started/README.es.md#descargar-y-verificar) antes de abrirlo. Extrae el ZIP en una carpeta nueva; conserva las instalaciones y carpetas de experimentos existentes.

Consulta `BUILD-INFO.json` para encontrar `version`, `source_revision`, `target` y `build_channel`. Si pruebas una compilación de desarrollo, usa su ZIP y su suma de comprobación correspondientes, y registra su identidad en vez de basarte solo en el número de versión. Los artefactos de GitHub Actions pueden requerir iniciar sesión y caducar.

## 2. Comprobación en la aplicación

Abre la aplicación LaserLab extraída (el paquete de aplicación en macOS). Registra si se abre la ventana y si **Help > System Check** muestra las siete fuentes verificadas de CodeOfReality por separado de Tesseract, que es opcional. Comprueba si se puede activar **Appearance > Compare CodeOfReality glyphs (experimental)**. Que falte Tesseract no significa que falte una fuente de referencia. Los nombres de los menús se conservan en inglés para que puedas encontrarlos en la versión estable.

## 3. Comprobación opcional por línea de comandos

Guarda los archivos originales [blank.pgm](blank.pgm) y [geometric.pgm](geometric.pgm) en la carpeta de la aplicación extraída. Son imágenes sintéticas en escala de grises (formato PGM de texto), no capturas. Abre una terminal en esa carpeta.

PowerShell de Windows:

```powershell
.\LaserLabCLI.exe font-verify --require-all
.\LaserLabCLI.exe font-ocr --image blank.pgm --variant all
.\LaserLabCLI.exe font-ocr --image geometric.pgm --variant all
```

Terminal de Linux o macOS:

```sh
./LaserLabCLI font-verify --require-all
./LaserLabCLI font-ocr --image blank.pgm --variant all
./LaserLabCLI font-ocr --image geometric.pgm --variant all
```

Resultado esperado: siete fuentes verificadas y siete intentos distintos de `codeofreality-template:<variant>` por imagen. En la imagen en blanco, el comparador debe abstenerse sin devolver texto ni recuadros de glifos. La imagen geométrica puede dar una coincidencia o una abstención; no tiene una etiqueta de referencia validada. Comprueba `available` y `failure_reason` por separado del texto. El comparador de referencias debe devolver valores nulos para el idioma y el sistema de escritura. Es independiente de Tesseract; abstenerse ante una imagen en blanco no es un fallo.

## 4. Registrar los resultados

- Sistema operativo y arquitectura:
- Nombre del ZIP nativo y resultado de la verificación SHA-256:
- Campos `version`, `source_revision`, `target` y `build_channel` de `BUILD-INFO.json`:
- La ventana se abre, el diagnóstico funciona y se puede activar la opción experimental:
- Número de fuentes verificadas:
- Imagen en blanco: intentos disponibles, fallos y texto inesperado:
- Imagen geométrica: intentos disponibles, fallos, coincidencias o abstenciones:
- Se conserva la instalación anterior, si corresponde:
- Pasos exactos y mensaje de error sin datos privados:

[Notifica los problemas de software](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/new/choose). Si necesitas compartir diagnósticos, usa **Help > Export Support Bundle** y revisa el paquete depurado antes de enviarlo. No adjuntes grabaciones privadas, datos de participantes ni archivos ZIP de investigación o revisión. Superar esta prueba no demuestra la precisión del OCR en grabaciones de luz láser.
