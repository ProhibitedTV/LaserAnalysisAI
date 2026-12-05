# OCR-Funktionstest mit synthetischen Bildern

[English](README.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · [Français](README.fr.md) · **Deutsch**

[Bestimmte Referenzschriftarten vergleichen (Englisch)](font-subsets.md)

Prüfe mit diesen beiden künstlichen Bildern, ob die installierte Anwendung Glyphen mit CodeOfReality-Vorlagen vergleichen kann, ohne Tesseract oder private Forschungsdaten zu verwenden. Für keine der Dateien ist ein Referenztext bekannt. Der Test prüft die Software und ist kein unabhängiges wissenschaftliches Experiment.

## 1. Version herunterladen und identifizieren

Beginne mit der [neuesten stabilen Version](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Wähle das native ZIP-Archiv und die passende Datei `.zip.sha256` für deine Plattform. Befolge vor dem Öffnen die [Anleitung zum Download und zur Prüfsumme](../getting-started/README.de.md#herunterladen-und-prüfen). Entpacke das ZIP in einen neuen Ordner. Lass vorhandene Installationen und Experimentordner unverändert.

Prüfe die Felder `version`, `source_revision`, `target` und `build_channel` in `BUILD-INFO.json`. Wenn du stattdessen einen Entwicklungskandidaten testest, verwende das zugehörige ZIP und seine passende Prüfsumme. Notiere die Identität des Builds, statt dich auf die Versionsnummer allein zu verlassen. Für Artefakte von GitHub Actions ist möglicherweise eine Anmeldung erforderlich, und sie können ablaufen.

## 2. Desktop-Anwendung prüfen

Öffne die entpackte LaserLab-Oberfläche (unter macOS das Anwendungspaket). Notiere, ob sich das Fenster öffnet und ob **Help > System Check** die sieben geprüften CodeOfReality-Schriftarten getrennt vom optionalen Tesseract aufführt. Notiere, ob sich **Appearance > Compare CodeOfReality glyphs (experimental)** aktivieren lässt. Fehlt Tesseract, bedeutet das nicht, dass eine Referenzschriftart fehlt.

## 3. Optionaler Test in der Befehlszeile

Speichere die unveränderten Dateien [blank.pgm](blank.pgm) und [geometric.pgm](geometric.pgm) im Ordner der entpackten Anwendung. Es sind PGM-Graustufenbilder im Klartextformat, keine Aufnahmen. Öffne ein Terminal in diesem Ordner.

PowerShell unter Windows:

```powershell
.\LaserLabCLI.exe font-verify --require-all
.\LaserLabCLI.exe font-ocr --image blank.pgm --variant all
.\LaserLabCLI.exe font-ocr --image geometric.pgm --variant all
```

Terminal unter Linux oder macOS:

```sh
./LaserLabCLI font-verify --require-all
./LaserLabCLI font-ocr --image blank.pgm --variant all
./LaserLabCLI font-ocr --image geometric.pgm --variant all
```

Erwartet werden sieben geprüfte Schriftarten und für jedes Bild sieben getrennte `codeofreality-template:<variant>`-Versuche. Beim leeren Bild sollte das Modul keine Zuordnung vornehmen und weder Text noch Rahmen um Glyphen ausgeben. Beim geometrischen Bild sind eine Zuordnung oder Enthaltung möglich; es gibt dafür keine validierte Referenzbeschriftung. Prüfe `available` und `failure_reason` unabhängig vom ausgegebenen Text. Der Referenzvergleich sollte für Sprache und Schriftsystem Nullwerte melden. Er ist von Tesseract getrennt; beim leeren Bild ist die Enthaltung kein Fehler.

## 4. Ergebnisse festhalten

- Betriebssystem und Architektur:
- Name des nativen ZIP-Archivs und Ergebnis der SHA-256-Prüfung:
- Werte für `version`, `source_revision`, `target` und `build_channel` aus `BUILD-INFO.json`:
- Öffnen der Oberfläche, Ergebnis von **System Check**, Aktivierung der experimentellen Option:
- Anzahl der geprüften Schriftarten:
- Leeres Bild: verfügbare Versuche, Fehler, unerwarteter Text:
- Geometrisches Bild: verfügbare Versuche, Fehler, Zuordnungen oder Enthaltungen:
- Falls zutreffend: bisherige Installation weiterhin vorhanden:
- Genaue Schritte und bereinigte Fehlermeldung:

[Softwareprobleme melden](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/new/choose). Falls weitere Diagnosedaten nötig sind, prüfe vor der Weitergabe die bereinigten Dateien aus **Help > Export Support Bundle**. Hänge keine privaten Aufnahmen, Angaben zu Teilnehmenden oder ZIP-Archive mit Forschungs- oder Prüfdaten an. Ein erfolgreicher Test bestätigt nicht die OCR-Genauigkeit für Aufnahmen von Laserlicht.
