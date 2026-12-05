# Comparar fontes de referência específicas do CodeOfReality

[English](font-subsets.md) · [Español](font-subsets.es.md) · **Português (Brasil)**

Use a [versão estável v0.9.9](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/tag/v0.9.9) ou uma versão publicada posterior que inclua o seletor de fontes da v0.9.9. A versão estável v0.9.8 permite fazer o [teste com todas as fontes](README.pt-BR.md), mas não tem esse seletor nem aceita uma lista separada por vírgulas.

## Verificar a instalação

Baixe o ZIP nativo para sua plataforma e verifique o SHA-256 antes de extrair o conteúdo em uma nova pasta. Consulte as [instruções de verificação](../getting-started/README.pt-BR.md#baixar-e-verificar). Abra o executável dessa pasta e confirme a versão e a compilação em **Help > System Check** ou no arquivo `BUILD-INFO.json` incluído. Um artefato do GitHub Actions com o mesmo número não é a versão publicada.

## Aplicativo de desktop

Os rótulos de menu e botões permanecem em inglês para você encontrá-los na versão estável.

1. Abra o LaserLab e consulte **Help > System Check**. A verificação das fontes locais aparece separada do Tesseract, cujo idioma padrão é o inglês. Quando disponíveis, **Build** e **Source revision** se referem ao executável que você abriu. Se a identificação não aparecer, consulte `BUILD-INFO.json` e confirme qual executável foi aberto.
2. Abra **Appearance > OCR reference fonts…**. Confira a disponibilidade local das referências. Marque **Oracle** e **Classic OTF**, desmarque as demais fontes e clique em **OK**. A seleção ativa a comparação para a próxima análise desta sessão, sem alterar a fonte do logotipo nem o Tesseract. Para desativá-la, desmarque todas as fontes.
3. Crie um experimento de teste com duas imagens sintéticas locais: salve [geometric.png](geometric.png) em uma pasta e [blank.png](blank.png) em outra. Em **Add Capture**, use **Image Set** para adicionar a pasta da imagem geométrica como entrada de laser e a pasta da imagem em branco como controle equivalente declarado. Esses rótulos servem para testar o software, não para sustentar uma hipótese. Rode a análise e, caso solicitado, prossiga no modo exploratório. Em **Review**, selecione um resultado candidato. A seleção salva deve listar apenas as duas referências, mesmo que você altere o seletor depois. **Abstained** indica que a comparação foi executada, mas não encontrou uma correspondência inequívoca. **Unavailable** significa que ela não pôde ser executada. **Selected, no attempt recorded** indica que não há uma tentativa registrada com essa fonte para o resultado escolhido.
4. O papel de cada fonte continua oculto em **Review**. Clique em **Mark review complete** e depois em **Unblind and compare**. Abra **Review > Font comparison summary** ou o relatório HTML para ver as contagens exploratórias por tipo de fonte. Os testes nulos gerados ficam separados dos controles empíricos equivalentes. As contagens indicam tentativas, não ensaios independentes.

## Linha de comando

Salve as duas imagens PNG ao lado do executável da CLI extraído. Elas não têm texto validado.

PowerShell do Windows:

```powershell
.\LaserLabCLI.exe font-ocr --image blank.png --variant "oracle,classic"
.\LaserLabCLI.exe font-ocr --image geometric.png --variant "oracle,classic"
```

Terminal do Linux ou macOS:

```sh
./LaserLabCLI font-ocr --image blank.png --variant oracle,classic
./LaserLabCLI font-ocr --image geometric.png --variant oracle,classic
```

Cada comando deve retornar `codeofreality-template:oracle` seguido de `codeofreality-template:classic`, sem tentativas do Tesseract. O teste concluído com a imagem em branco tem `available: true`, `failure_reason` nulo, idioma e sistema de escrita nulos, e nenhum texto nem caixas em volta dos caracteres. A imagem geométrica pode gerar correspondência ou abstenção. O código de saída 0 indica que as comparações foram concluídas, não que houve uma correspondência. O código 2 indica uma seleção inválida ou que uma ou mais comparações não puderam ser concluídas. Use `all` sozinho, nunca na mesma lista com outros valores.

Para testar os outros comandos de comparação no Linux ou macOS:

```sh
./LaserLabCLI symbol-compare --laser-image geometric.png --reported-symbol-image geometric.png --control-laser-image blank.png --control-laser-image geometric.png --variant oracle,classic --no-tesseract
./LaserLabCLI font-calibrate --variant oracle,classic
```

No Windows, substitua `./LaserLabCLI` por `.\LaserLabCLI.exe`. As entradas geométricas produzem de propósito um empate com o controle geométrico idêntico. O controle em branco deve aparecer como indisponível e não entrar no cálculo de distâncias. A calibração verifica apenas caracteres gerados a partir das próprias fontes. Nenhum desses comandos mede a precisão em gravações de luz laser.

Os três comandos retornam `selected_references` em ordem. O SHA-256 esperado identifica a fonte revisada mesmo quando indisponível. Verifique separadamente se a comparação foi executada.

Se você vir apenas OCR em inglês, confira o identificador do mecanismo. Uma tentativa `tesseract` com o idioma `eng` é normal para o modelo de inglês e não indica que o seletor foi ignorado. Confirme a seleção experimental e inicie outra análise; mudar o seletor não altera os resultados anteriores. Se as tentativas esperadas ainda não aparecerem, anote a versão do executável, o menu ou comando e os identificadores ou erros sem dados particulares. Siga as [instruções para relatar problemas](README.pt-BR.md) sem enviar gravações particulares nem arquivos de experimentos. Passar nesse teste confirma o funcionamento do software, não sua precisão em gravações reais.
