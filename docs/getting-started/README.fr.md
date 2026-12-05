# Premiers pas avec LaserLab

[English](README.md) · [Español](README.es.md) · [Português (Brasil)](README.pt-BR.md) · **Français** · [Deutsch](README.de.md) · [العربية](README.ar.md)

LaserLab analyse des images et des enregistrements sur votre propre ordinateur. Il compare les motifs observés sur des enregistrements de lumière laser à ceux de témoins appariés. Commencez par la démonstration intégrée : vous n’avez besoin ni d’un laser, ni d’enregistrements privés, ni d’un compte cloud, ni de Tesseract.

## Télécharger et vérifier

1. Ouvrez la [dernière version stable](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Dans la rubrique **Assets**, téléchargez le ZIP adapté à votre plateforme et le fichier `.zip.sha256` correspondant.
2. Ouvrez un terminal dans le dossier de téléchargement et remplacez `<zip-file>` dans la commande ci-dessous par le nom du ZIP. Comparez l’empreinte SHA-256 affichée à celle du fichier `.zip.sha256`. Si elles diffèrent, n’ouvrez pas l’archive et téléchargez-la de nouveau depuis la page de la version.
3. Décompressez l’intégralité du ZIP dans un nouveau dossier. Conservez l’ancienne installation et les dossiers d’expériences. Laissez `sample_media/` à côté de l’application. Le téléchargement natif ne nécessite pas d’installation séparée de Python.

| Plateforme | Suffixe du ZIP | Application à ouvrir |
| --- | --- | --- |
| Windows 64 bits | `windows-x86_64.zip` | `LaserLab.exe` |
| Linux 64 bits | `linux-x86_64.zip` | `LaserLab` |
| Mac Intel | `macos-x86_64.zip` | `LaserLab.app` |
| Mac Apple Silicon | `macos-arm64.zip` | `LaserLab.app` |

| Plateforme | Commande SHA-256 |
| --- | --- |
| PowerShell sous Windows | `Get-FileHash -Algorithm SHA256 "<zip-file>"` |
| Terminal sous Linux | `sha256sum "<zip-file>"` |
| Terminal sous macOS | `shasum -a 256 "<zip-file>"` |

## Lancer la première analyse

Ce guide traduit la documentation, pas l’application ni les moteurs de reconnaissance optique de caractères (OCR). Les libellés en gras restent en anglais pour vous aider à les trouver dans la version stable.

1. Ouvrez **Setup** et créez une expérience. Choisissez **Run bundled demo** pour essayer la procédure sans utiliser vos enregistrements.
2. Pour votre propre expérience, ajoutez les enregistrements existants et leurs témoins appariés dans **Setup**, puis choisissez un **Analysis Plan**. Utilisez des paires d’enregistrements indépendantes pour les comparaisons : plusieurs images d’un même enregistrement ne constituent pas des échantillons indépendants.
3. Dans **Run**, vérifiez la qualité du protocole et analysez les échantillons sans révéler leur rôle. Dans **Review**, examinez les régions surlignées, les images d’origine et traitées ainsi que les tentatives de reconnaissance, avant de révéler quels enregistrements étaient les témoins.
4. Une fois l’examen terminé et lorsque vous êtes prêt à révéler le rôle de chaque source, choisissez **Unblind and compare**. Utilisez **Compare** pour consulter les statistiques des témoins et **Export** pour créer des rapports. Vérifiez les fichiers exportés avant de les partager, surtout après avoir levé l’aveugle : ils peuvent révéler l’attribution des sources et inclure des enregistrements d’origine.

## Vérifier l’OCR et obtenir de l’aide

- Ouvrez **Help > System Check** pour vérifier la version installée et la disponibilité de Tesseract (facultatif) et des polices de référence CodeOfReality. **Appearance > Wordmark font** change uniquement la police du logo. Cela ne modifie pas la langue de l’OCR et n’active pas les comparaisons avec les références.
- Pour vérifier l’installation de l’OCR sans enregistrements privés, suivez le [test avec des images synthétiques](../field-test/README.fr.md). Il vérifie le fonctionnement du logiciel, pas la précision de la reconnaissance sur des enregistrements de lumière laser.
- Une ressemblance visuelle ou un résultat OCR ne prouve ni l’existence d’un message, ni celle d’une langue ou d’une source extérieure. Un résultat nul signifie que cette analyse n’a pas dépassé le niveau des témoins, et non que l’hypothèse générale est réfutée.
- Si l’application ne s’ouvre pas, consultez le [guide de dépannage (en anglais)](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Troubleshooting). Si vous devez partager des données de diagnostic, utilisez **Help > Export Support Bundle** et vérifiez les fichiers expurgés avant l’envoi. Ne joignez pas d’enregistrements privés ni de fichiers d’exportation de recherche à des tickets publics.

[Procédure de recherche complète (en anglais)](../researcher_workflow.md) · [README du projet (en anglais)](../../README.md) · [Assistance (en anglais)](../../SUPPORT.md)
