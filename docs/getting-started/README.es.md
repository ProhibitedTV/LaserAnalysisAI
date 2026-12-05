# Primeros pasos con LaserLab

[English](README.md) · **Español** · [Português (Brasil)](README.pt-BR.md) · [Français](README.fr.md) · [Deutsch](README.de.md) · [العربية](README.ar.md)

LaserLab analiza imágenes y grabaciones en tu propio equipo. Compara patrones en grabaciones de luz láser con controles equivalentes. Empieza con la demostración incluida: no necesitas un láser, grabaciones privadas, una cuenta en la nube ni Tesseract.

## Descargar y verificar

1. Abre la [última versión estable](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). En **Assets**, descarga el ZIP de tu plataforma y el archivo `.zip.sha256` correspondiente.
2. En una terminal abierta en la carpeta de descargas, sustituye `<zip-file>` en el comando de abajo por el nombre de tu archivo ZIP. Compara el SHA-256 que aparece con el de `.zip.sha256`. Si son distintos, no abras el archivo: vuelve a descargarlo desde la página de la versión.
3. Extrae todo el ZIP en una carpeta nueva. Conserva la instalación anterior y las carpetas de tus experimentos. Deja `sample_media/` junto a la aplicación. La versión nativa no requiere instalar Python por separado.

| Plataforma | Sufijo del ZIP | Aplicación que debes abrir |
| --- | --- | --- |
| Windows de 64 bits | `windows-x86_64.zip` | `LaserLab.exe` |
| Linux de 64 bits | `linux-x86_64.zip` | `LaserLab` |
| Mac con Intel | `macos-x86_64.zip` | `LaserLab.app` |
| Mac con Apple Silicon | `macos-arm64.zip` | `LaserLab.app` |

| Plataforma | Comando de SHA-256 |
| --- | --- |
| PowerShell de Windows | `Get-FileHash -Algorithm SHA256 "<zip-file>"` |
| Terminal de Linux | `sha256sum "<zip-file>"` |
| Terminal de macOS | `shasum -a 256 "<zip-file>"` |

## Ejecutar el primer análisis

Esta guía traduce la documentación, no la aplicación ni los motores de OCR. Las etiquetas en negrita se mantienen en inglés para que puedas encontrarlas en la versión estable.

1. Abre **Setup** (configuración) y crea un experimento. Elige **Run bundled demo** para probar el flujo sin usar grabaciones propias.
2. Para un experimento propio, añade en **Setup** las grabaciones existentes y sus controles equivalentes. Después, elige un **Analysis Plan** (plan de análisis). Usa pares de grabaciones independientes para comparar: más fotogramas de una misma grabación no cuentan como muestras independientes.
3. En **Run** (ejecución), comprueba la calidad del protocolo y analiza las muestras con su origen oculto. En **Review** (revisión), inspecciona las regiones resaltadas, las imágenes originales y procesadas y los intentos de OCR antes de revelar qué grabaciones eran controles.
4. Cuando termines la revisión y quieras revelar el papel de cada grabación, elige **Unblind and compare**. Usa **Compare** para consultar las estadísticas de los controles y **Export** para guardar informes. Revisa las exportaciones antes de compartirlas, sobre todo después de revelar el origen: pueden identificar las fuentes e incluir grabaciones originales.

## Comprobar el OCR y obtener ayuda

- Abre **Help > System Check** para comprobar la versión instalada y ver si Tesseract (opcional) y las fuentes de referencia de CodeOfReality están disponibles. **Appearance > Wordmark font** solo cambia la tipografía del logotipo; no cambia el idioma del OCR ni activa las comparaciones con las referencias.
- Para comprobar la instalación del OCR sin grabaciones privadas, usa la [prueba con imágenes sintéticas](../field-test/README.es.md). Verifica el funcionamiento del programa; no mide la precisión del reconocimiento en grabaciones de luz láser.
- Una coincidencia visual o un resultado del OCR no demuestra que haya un mensaje, un idioma o una fuente externa. Un resultado nulo significa que este análisis no superó el nivel de los controles, no que se haya refutado la idea general.
- Si la aplicación no se abre, consulta [Solución de problemas (en inglés)](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Troubleshooting). Si necesitas compartir datos de diagnóstico, usa **Help > Export Support Bundle** y revisa los archivos depurados antes de enviarlos. No adjuntes grabaciones privadas ni exportaciones de investigación a incidencias públicas.

[Flujo de investigación completo (en inglés)](../researcher_workflow.md) · [README del proyecto (en inglés)](../../README.md) · [Soporte (en inglés)](../../SUPPORT.md)
