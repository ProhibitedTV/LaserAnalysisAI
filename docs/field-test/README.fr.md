# Test de l’OCR natif sur images synthétiques

[English](README.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · **Français** · [Deutsch](README.de.md)

[Comparer des polices de référence précises (en anglais)](font-subsets.md)

Utilisez ces deux images artificielles pour vérifier que l’exécutable installé peut comparer les modèles de glyphes CodeOfReality sans Tesseract ni données privées de recherche. Aucun fichier ne comporte de texte de référence connu. Cette vérification du logiciel n’est pas une expérience scientifique indépendante.

## 1. Télécharger et identifier la version

Commencez par la [dernière version stable](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Choisissez le ZIP natif et le fichier `.zip.sha256` correspondant à votre plateforme. Suivez les [instructions de téléchargement et de vérification](../getting-started/README.fr.md#télécharger-et-vérifier) avant d’ouvrir l’archive. Décompressez-la dans un nouveau dossier sans modifier les installations ni les dossiers d’expériences existants.

Vérifiez les champs `version`, `source_revision`, `target` et `build_channel` dans `BUILD-INFO.json`. Si vous testez plutôt une version de développement, utilisez le ZIP et la somme de contrôle associés et relevez l’identité de la compilation, pas seulement son numéro de version. Les artefacts GitHub Actions peuvent nécessiter une connexion et expirer.

## 2. Vérifier l’application de bureau

Ouvrez l’interface de LaserLab extraite de l’archive (le paquet d’application sous macOS). Notez si la fenêtre s’ouvre et si **Help > System Check** indique les sept polices CodeOfReality vérifiées indépendamment de Tesseract, qui est facultatif. Notez si l’option **Appearance > Compare CodeOfReality glyphs (experimental)** peut être activée. L’absence de Tesseract ne signifie pas qu’une police de référence manque.

## 3. Vérification facultative en ligne de commande

Enregistrez les fichiers bruts [blank.pgm](blank.pgm) et [geometric.pgm](geometric.pgm) dans le dossier où vous avez extrait l’application. Ce sont des images PGM en texte brut, pas des captures. Ouvrez un terminal dans ce dossier.

PowerShell sous Windows :

```powershell
.\LaserLabCLI.exe font-verify --require-all
.\LaserLabCLI.exe font-ocr --image blank.pgm --variant all
.\LaserLabCLI.exe font-ocr --image geometric.pgm --variant all
```

Terminal sous Linux ou macOS :

```sh
./LaserLabCLI font-verify --require-all
./LaserLabCLI font-ocr --image blank.pgm --variant all
./LaserLabCLI font-ocr --image geometric.pgm --variant all
```

Résultat attendu : sept polices vérifiées et sept tentatives distinctes `codeofreality-template:<variant>` par image. Le comparateur doit s’abstenir sur l’image vide, sans texte ni cadre autour de glyphes. Sur l’image géométrique, il peut signaler une correspondance ou s’abstenir : cette image ne possède pas d’étiquette cible validée. Vérifiez `available` et `failure_reason` indépendamment du texte. Le comparateur de références doit renvoyer des valeurs nulles pour la langue et le système d’écriture. Il est distinct de Tesseract ; l’abstention sur l’image vide n’est pas un échec.

## 4. Noter les résultats

- Système d’exploitation et architecture :
- Nom du ZIP natif et résultat de la vérification SHA-256 :
- Valeurs de `version`, `source_revision`, `target` et `build_channel` dans `BUILD-INFO.json` :
- Ouverture de l’interface, bilan de **System Check**, activation de l’option expérimentale :
- Nombre de polices vérifiées :
- Image vide : tentatives disponibles, échecs, texte inattendu :
- Image géométrique : tentatives disponibles, échecs, correspondances ou abstentions :
- Ancienne installation préservée, le cas échéant :
- Étapes exactes et message d’erreur expurgé :

[Signaler un problème logiciel](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/new/choose). Si d’autres données de diagnostic sont nécessaires, relisez les fichiers expurgés obtenus avec **Help > Export Support Bundle** avant de les partager. Ne joignez pas d’enregistrements privés, de renseignements sur les participants ni de ZIP de recherche ou de vérification. La réussite de ce test ne valide pas la précision de l’OCR sur des enregistrements de lumière laser.
