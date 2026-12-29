# gerador de carrosséis · infinita madrugada

Gera carrosséis (1080x1350, e 1080x1920 em `vertical/`) para TikTok/Instagram da banda
Infinita Madrugada: "esses caras tentaram → e conseguiram" com artistas conhecidos, e no fim a banda.

## instalar
```
pip install -r requirements.txt
copy .env.exemplo .env      # e preencha a chave do Gemini (e o Gmail, se for usar o envio)
```

## rodar
```
python gerar.py nacional              # 1 carrossel nacional
python gerar.py internacional -n 5    # 5 carrosséis internacionais
python gerar.py nacional --sem-ia     # textos padrão, sem chamar o Gemini
```
Abra `saida/index.html` (todos) ou `saida/<pasta>/index.html` (um carrossel, com botão de copiar legenda).

## estrutura (8 slides, igual à referência)
1-2 artista A: "esses caras tentaram" (foto de começo de carreira) → "e conseguiram" (print do perfil no Spotify, com os ouvintes mensais)
3-4 artista B · 5-6 artista C
7 banda: "estamos na nossa vez de tentar" · 8 banda: "segue a gnt e dá uma chance pro nosso som? <3" (frase no alto)
Cada carrossel usa 3 dos 6 artistas; o histórico (`saida/historico.json`) evita repetir combinação e fotos.

**Print do Spotify:** `artistas/<nome>/spotify.jpg` (pode ter `spotify2.jpg`... e o programa alterna).
Tire um print novo de vez em quando para o número de ouvintes ficar atualizado. Sem print, usa foto de show com o nome.

## fotos dos artistas (`artistas/<nome>/`)
Na 1ª vez o programa baixa sozinho: Wikimedia Commons (licença livre), Deezer e TheAudioDB (fotos de divulgação),
e o Gemini classifica cada foto:
- `jovens` (começo de carreira) → slide "tentou"
- `show`, `premio`, `veis` (já consagrados) → slide "conseguiu"
- `outro` (capa de disco, outra pessoa…) → não usa

**Suas fotos mandam:** coloque arquivos com o nome começando pela categoria (`jovens2.jpg`, `show.jpg`, `premio.jpg`,
`veis.jpg`) — elas têm prioridade sobre as baixadas. Use fotos grandes (1000px+), em pé de preferência.

Corrigir a classificação: edite `"categoria"` no `creditos.json` da pasta (ou renomeie o arquivo com o prefixo).
Rodar a classificação de novo: `python classificar.py internacional --refazer`.

## outras pastas
- `banda/` fotos da banda (HEIC/JPG/PNG), usadas nos slides 7 e 8 em rodízio. Fotos de show/público com nome
  começando por `show` (ex.: `show_1.jpg`, `palco.jpg`) vão de preferência para o slide 8 (a chamada).
- `saida/antigos/` carrosséis da estrutura antiga (antes das críticas).
- `config.py` listas de artistas (nunca misturar nacional com internacional), formatos, modelo do Gemini.

## créditos
Commons: autor + licença na legenda. Deezer/TheAudioDB/suas fotos: "foto de divulgação"
(para pôr o autor de uma foto sua: `"arquivo.jpg": {"autor": "nome"}` no `creditos.json`).
