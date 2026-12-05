# Primeiros passos com o LaserLab

[English](README.md) · [Español](README.es.md) · **Português (Brasil)** · [Français](README.fr.md) · [Deutsch](README.de.md) · [العربية](README.ar.md)

O LaserLab analisa imagens e gravações no seu próprio computador. Ele compara padrões em gravações de luz laser com controles equivalentes. Comece pela demonstração incluída: você não precisa de um laser, de gravações particulares, de uma conta na nuvem nem do Tesseract.

## Baixar e verificar

1. Abra a [última versão estável](https://github.com/ProhibitedTV/LaserAnalysisAI/releases/latest). Em **Assets**, baixe o ZIP para sua plataforma e o arquivo `.zip.sha256` correspondente.
2. Abra um terminal na pasta de downloads e substitua `<zip-file>` no comando abaixo pelo nome do ZIP. Compare o SHA-256 exibido com o do arquivo `.zip.sha256`. Se forem diferentes, não abra o arquivo: baixe-o novamente pela página da versão.
3. Extraia todo o ZIP para uma nova pasta. Preserve a instalação anterior e as pastas dos experimentos. Deixe `sample_media/` ao lado do aplicativo. A versão nativa não exige a instalação separada do Python.

| Plataforma | Sufixo do ZIP | Aplicativo a abrir |
| --- | --- | --- |
| Windows de 64 bits | `windows-x86_64.zip` | `LaserLab.exe` |
| Linux de 64 bits | `linux-x86_64.zip` | `LaserLab` |
| Mac com Intel | `macos-x86_64.zip` | `LaserLab.app` |
| Mac com Apple Silicon | `macos-arm64.zip` | `LaserLab.app` |

| Plataforma | Comando SHA-256 |
| --- | --- |
| PowerShell do Windows | `Get-FileHash -Algorithm SHA256 "<zip-file>"` |
| Terminal do Linux | `sha256sum "<zip-file>"` |
| Terminal do macOS | `shasum -a 256 "<zip-file>"` |

## Rodar a primeira análise

Este guia traduz a documentação, não o aplicativo nem os mecanismos de OCR. Os rótulos em negrito foram mantidos em inglês para você encontrá-los na versão estável.

1. Abra **Setup** (configuração) e crie um experimento. Selecione **Run bundled demo** para testar o fluxo sem usar suas próprias gravações.
2. Para um experimento próprio, adicione em **Setup** as gravações existentes e seus controles equivalentes. Depois, escolha um **Analysis Plan** (plano de análise). Use pares de gravações independentes nas comparações: mais quadros de uma mesma gravação não contam como amostras independentes.
3. Em **Run** (execução), verifique a qualidade do protocolo e analise as amostras sem revelar sua origem. Em **Review** (revisão), examine as regiões destacadas, as imagens originais e processadas e as tentativas de OCR antes de revelar quais gravações eram controles.
4. Ao terminar a revisão e estar pronto para revelar o papel de cada gravação, selecione **Unblind and compare**. Use **Compare** para consultar as estatísticas dos controles e **Export** para salvar relatórios. Revise os arquivos exportados antes de compartilhar, sobretudo depois de revelar a origem das amostras: eles podem identificar as fontes e incluir gravações originais.

## Verificar o OCR e obter ajuda

- Abra **Help > System Check** para conferir a versão instalada e ver se o Tesseract (opcional) e as fontes de referência do CodeOfReality estão disponíveis. **Appearance > Wordmark font** só muda a fonte do logotipo; não muda o idioma do OCR nem ativa comparações com as referências.
- Para verificar a instalação do OCR sem usar gravações particulares, siga o [teste com imagens sintéticas](../field-test/README.pt-BR.md). Ele verifica o funcionamento do software; não mede a precisão do reconhecimento em gravações de luz laser.
- Uma correspondência visual ou um resultado do OCR não é evidência de mensagem, idioma ou fonte externa. Um resultado nulo indica que essa análise não superou o nível dos controles, e não que a hipótese mais ampla foi refutada.
- Se o aplicativo não abrir, comece pela [Solução de problemas (em inglês)](https://github.com/ProhibitedTV/LaserAnalysisAI/wiki/Troubleshooting). Se precisar compartilhar diagnósticos, use **Help > Export Support Bundle** e revise os arquivos com dados sensíveis ocultados antes de enviá-los. Não inclua gravações particulares ou arquivos de pesquisa exportados em chamados públicos.

[Fluxo de pesquisa completo (em inglês)](../researcher_workflow.md) · [README do projeto (em inglês)](../../README.md) · [Suporte (em inglês)](../../SUPPORT.md)
