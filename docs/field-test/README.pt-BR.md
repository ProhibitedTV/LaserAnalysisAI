# Teste de campo do OCR nativo (somente imagens sintéticas)

[English](README.md) · [Español](README.es.md) · **Português (Brasil)** · [Français](README.fr.md) · [Deutsch](README.de.md)

[Comparar fontes de referência específicas](font-subsets.pt-BR.md)

Use estas duas imagens artificiais para verificar se o executável instalado consegue comparar modelos do CodeOfReality sem o Tesseract nem material particular de pesquisa. Nenhum dos arquivos tem um rótulo conhecido de texto codificado. É um teste de funcionamento, não um experimento científico independente.

## 1. Baixar e identificar a compilação

Comece pela [última versão estável](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Escolha o ZIP nativo e o arquivo `.zip.sha256` correspondente à sua plataforma. Siga as [instruções de download e verificação](../getting-started/README.pt-BR.md#baixar-e-verificar) antes de abri-lo. Extraia o ZIP em uma nova pasta e preserve as instalações e pastas de experimentos existentes.

Consulte o arquivo `BUILD-INFO.json` para encontrar `version`, `source_revision`, `target` e `build_channel`. Se estiver testando uma compilação de desenvolvimento, use o ZIP e o arquivo de verificação correspondentes e registre a identidade da compilação, sem se basear apenas no número da versão. Artefatos do GitHub Actions podem exigir login e expirar.

## 2. Verificação no aplicativo

Abra o LaserLab extraído (o pacote do aplicativo no macOS). Registre se a janela abre e se **Help > System Check** mostra as sete fontes verificadas do CodeOfReality separadamente do Tesseract, que é opcional. Verifique se a opção **Appearance > Compare CodeOfReality glyphs (experimental)** pode ser ativada. A ausência do Tesseract não indica que falta uma fonte de referência. Os nomes dos menus foram mantidos em inglês para que você os encontre na versão estável.

## 3. Verificação opcional pela linha de comando

Salve os arquivos originais [blank.pgm](blank.pgm) e [geometric.pgm](geometric.pgm) na pasta do aplicativo extraído. São imagens sintéticas em tons de cinza (formato PGM de texto), não capturas. Abra um terminal nessa pasta.

PowerShell no Windows:

```powershell
.\LaserLabCLI.exe font-verify --require-all
.\LaserLabCLI.exe font-ocr --image blank.pgm --variant all
.\LaserLabCLI.exe font-ocr --image geometric.pgm --variant all
```

Terminal no Linux ou macOS:

```sh
./LaserLabCLI font-verify --require-all
./LaserLabCLI font-ocr --image blank.pgm --variant all
./LaserLabCLI font-ocr --image geometric.pgm --variant all
```

Resultado esperado: sete fontes verificadas e sete tentativas distintas de `codeofreality-template:<variant>` por imagem. Na imagem em branco, o comparador deve se abster sem retornar texto nem caixas de glifos. A imagem geométrica pode ter uma correspondência ou uma abstenção; ela não tem um rótulo de referência validado. Verifique `available` e `failure_reason` independentemente do texto. O comparador de referências deve retornar valores nulos para idioma e sistema de escrita. Ele é independente do Tesseract; abster-se diante da imagem em branco não é uma falha.

## 4. Registrar os resultados

- Sistema operacional e arquitetura:
- Nome do ZIP nativo e resultado da verificação SHA-256:
- Campos `version`, `source_revision`, `target` e `build_channel` de `BUILD-INFO.json`:
- A janela abre, o diagnóstico funciona e a opção experimental pode ser ativada:
- Número de fontes verificadas:
- Imagem em branco: tentativas disponíveis, falhas e texto inesperado:
- Imagem geométrica: tentativas disponíveis, falhas, correspondências ou abstenções:
- A instalação anterior foi preservada, quando aplicável:
- Etapas exatas e mensagem de erro sem dados particulares:

[Relate problemas no software](https://github.com/ProhibitedTV/LaserAnalysisAI/issues/new/choose). Se precisar compartilhar diagnósticos, use **Help > Export Support Bundle** e revise o pacote com os dados sensíveis ocultados antes de compartilhá-lo. Não anexe gravações particulares, dados de participantes nem arquivos ZIP de pesquisa ou revisão. A aprovação neste teste não demonstra a precisão do OCR em gravações de luz laser.
