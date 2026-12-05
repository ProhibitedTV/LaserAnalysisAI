# Erste Schritte mit LaserLab

[English](README.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Français](README.fr.md) · **Deutsch** · [العربية](README.ar.md)

LaserLab analysiert Bilder und Aufnahmen auf deinem eigenen Computer. Das Programm vergleicht Muster in Aufnahmen von Laserlicht mit passenden Kontrollaufnahmen. Beginne mit der mitgelieferten Demo: Du brauchst weder einen Laser noch private Aufnahmen, ein Cloud-Konto oder Tesseract.

## Herunterladen und prüfen

1. Öffne die [neueste stabile Version](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Lade unter **Assets** das ZIP-Archiv für deine Plattform und die zugehörige Datei `.zip.sha256` herunter.
2. Öffne ein Terminal im Downloadordner und ersetze `<zip-file>` im passenden Befehl unten durch den Namen des ZIP-Archivs. Vergleiche die angezeigte SHA-256-Prüfsumme mit der in `.zip.sha256`. Wenn die Werte nicht übereinstimmen, öffne das Archiv nicht. Lade es erneut von der Versionsseite herunter.
3. Entpacke das vollständige ZIP-Archiv in einen neuen Ordner. Lass deine bisherige Installation und die Experimentordner unverändert. Lass `sample_media/` neben der Anwendung. Für das native Paket brauchst du keine separate Python-Installation.

| Plattform | Endung des ZIP-Archivs | Zu öffnende Anwendung |
| --- | --- | --- |
| Windows, 64 Bit | `windows-x86_64.zip` | `LaserLab.exe` |
| Linux, 64 Bit | `linux-x86_64.zip` | `LaserLab` |
| Mac mit Intel-Prozessor | `macos-x86_64.zip` | `LaserLab.app` |
| Mac mit Apple Silicon | `macos-arm64.zip` | `LaserLab.app` |

| Plattform | Befehl für SHA-256 |
| --- | --- |
| PowerShell unter Windows | `Get-FileHash -Algorithm SHA256 "<zip-file>"` |
| Terminal unter Linux | `sha256sum "<zip-file>"` |
| Terminal unter macOS | `shasum -a 256 "<zip-file>"` |

## Die erste Analyse ausführen

Diese Anleitung übersetzt die Dokumentation, nicht die Anwendung oder die OCR-Module (Texterkennung). Die fett gedruckten englischen Bezeichnungen findest du so in der stabilen Anwendung.

1. Öffne **Setup** und erstelle ein Experiment. Wähle **Run bundled demo**, um den Ablauf ohne eigene Aufnahmen auszuprobieren.
2. Für ein eigenes Experiment fügst du in **Setup** vorhandene Aufnahmen und passende Kontrollaufnahmen hinzu. Wähle danach einen **Analysis Plan**. Verwende für Vergleiche voneinander unabhängige Paare aus Aufnahme und Kontrolle. Mehrere Einzelbilder aus derselben Aufnahme sind keine unabhängigen Stichproben.
3. Prüfe in **Run** die Protokollqualität und analysiere die verblindeten Proben. Sieh dir in **Review** die markierten Bereiche, die Originalbilder, die bearbeiteten Bilder und gegebenenfalls die OCR-Versuche an, bevor du aufdeckst, welche Aufnahmen Kontrollen waren.
4. Wenn die Prüfung abgeschlossen ist und du die Zuordnung der Quellen aufdecken möchtest, wähle **Unblind and compare**. Mit **Compare** siehst du die Statistiken zu den Kontrollen, mit **Export** erstellst du Berichte. Prüfe die exportierten Dateien vor der Weitergabe, insbesondere nach der Aufhebung der Verblindung. Sie können die Zuordnung der Quellen offenlegen und Originalaufnahmen enthalten.

## OCR prüfen und Hilfe erhalten

- Öffne **Help > System Check**, um die genaue installierte Version zu prüfen und zu sehen, ob das optionale Tesseract und die CodeOfReality-Referenzschriftarten verfügbar sind. **Appearance > Wordmark font** ändert nur die Schrift im Logo. Die Einstellung ändert weder die OCR-Sprache noch aktiviert sie den Vergleich mit den Referenzschriftarten.
- Um die OCR-Installation ohne private Aufnahmen zu prüfen, nutze den [OCR-Test mit synthetischen Bildern](../field-test/README.de.md). Er prüft die Funktionsfähigkeit der Software, nicht die Erkennungsgenauigkeit bei Aufnahmen von Laserlicht.
- Eine visuelle Übereinstimmung oder ein OCR-Ergebnis ist kein Beleg für eine Nachricht, eine Sprache oder eine externe Quelle. Ein Nullergebnis bedeutet, dass diese Analyse die Vergleichsbasis der Kontrollen nicht übertroffen hat. Es widerlegt nicht die übergeordnete Hypothese.
- Wenn sich die Anwendung nicht öffnen lässt, beginne mit der [Fehlerbehebung (Englisch)](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Troubleshooting). Falls du Diagnosedaten weitergeben musst, nutze **Help > Export Support Bundle** und prüfe die bereinigten Dateien vor dem Senden. Hänge keine privaten Aufnahmen oder Forschungsexporte an öffentliche Fehlermeldungen an.

[Vollständiger Forschungsablauf (Englisch)](../researcher_workflow.md) · [Projekt-README (Englisch)](../../README.md) · [Hilfe (Englisch)](../../SUPPORT.md)
