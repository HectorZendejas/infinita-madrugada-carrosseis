# Infinita Madrugada · carousel generator

**[English](#english) · [Português](#português)**

![Example carousel](docs/exemplo.jpg)

---

## English

An automatic generator of TikTok/Instagram photo carousels for **Infinita Madrugada**, an alternative rock band
from Fortaleza, Brazil. Each carousel tells a short story: well-known artists *tried* and *made it*. At the end
it's the band's turn to try, with an invitation to follow them.

### What a carousel looks like (8 slides)

| Slide | Content | Example text |
|---|---|---|
| 1 | Artist A, photo from early in their career | "esses caras tentaram" (these guys tried) |
| 2 | Artist A, Spotify profile screenshot showing monthly listeners | "e conseguiram" (and they made it) |
| 3–4 | Artist B, same pattern | "ele também tentou" → "e também conseguiu" |
| 5–6 | Artist C, same pattern | … |
| 7 | Infinita Madrugada, band photo | "agora é a nossa vez de tentar" (now it's our turn to try) |
| 8 | Infinita Madrugada, call to action (text at the top) | "segue a gnt e dá uma chance pro nosso som? <3" |

Rules the generator follows:
- National (Brazilian) and international artists are **never mixed** in one carousel, because they reach different audiences.
- The texts come from Google Gemini: informal, lowercase Brazilian Portuguese, in the style of the reference post.
  Gemini is told **not to invent facts** about the artists and **never to claim an artist knows or recommends the band**.
  Forbidden words ("link", "bio", "primeiro"…) are checked, and broken closing lines are replaced.
- A history file prevents repeating the same trio of artists, and spreads photo usage around.
- The band's own photos are always real photos from `banda/`. Nothing is AI-generated.

### Output

Each run creates a folder `saida/<date>_<type>_<n>/` containing:
- `slide_1.png` … `slide_8.png`: **1080×1350** (4:5), the main format;
- `vertical/slide_1.png` … `slide_8.png`: **1080×1920** (9:16), full-screen TikTok version;
- `post.json`: caption, hashtags, photo credits and the slide list;
- `index.html`: a preview gallery with a "copy caption" button.

`saida/index.html` lists every carousel generated so far.

### How it works

1. **Photos.** The first time an artist is used, the generator downloads photos on its own from
   Wikimedia Commons (free licenses, found through the artist's Wikidata ID), Deezer and TheAudioDB (press photos).
   Duplicates are removed with a perceptual hash, and photos with no detectable face are discarded.
2. **Classification.** Gemini Vision labels each photo: `jovens` (early career), `show` (on stage),
   `premio` (award), `veis` (recent press photo) or `outro` (not usable). For bands, it also notes
   who appears: the whole band, the frontman, or another member.
3. **Choosing.** For each artist it picks the least-used photo that fits a vertical frame well. Your own photos
   always win over downloaded ones. Bands prefer a whole-band shot or the frontman.
4. **Cropping.** OpenCV (YuNet face detector) finds faces, and the crop keeps them around the upper third.
   On wide group photos, the 4:5 crop keeps the most whole faces it can. The 9:16 version shows the full photo
   over a blurred copy of itself.
5. **Text.** Pillow draws the text in the reference style: TikTok Sans, white with a thin black outline,
   lowercase and centered. The text is placed where it doesn't cover faces.

### Requirements

- Python 3.11+ (developed on 3.14, Windows)
- A Google Gemini API key ([aistudio.google.com](https://aistudio.google.com)). Optional: use `--sem-ia` to skip it.
- Optional: a Gmail account with an [app password](https://myaccount.google.com/apppasswords), if you want carousels sent by email.

### Setup

```bash
git clone https://github.com/HectorZendejas/infinita-madrugada-carrosseis.git
cd infinita-madrugada-carrosseis
pip install -r requirements.txt
cp .env.exemplo .env          # Windows: copy .env.exemplo .env
```

Then fill in `.env`:

```ini
GEMINI_API_KEY=your_gemini_key
EMAIL_REMETENTE=you@gmail.com        # only needed for enviar.py
EMAIL_SENHA_APP=xxxxxxxxxxxxxxxx     # Gmail app password (not your normal password)
EMAIL_DESTINO=you@gmail.com          # several: separate with commas
```

`.env` is in `.gitignore`. Never commit it.

### Usage

```bash
python gerar.py nacional                 # 1 carousel with Brazilian artists
python gerar.py internacional -n 5       # 5 carousels with international artists
python gerar.py nacional --sem-ia        # default texts, no Gemini call
python gerar.py nacional -n 3 --enviar   # generate and email each one
```

Sending by email (one email per carousel: the 8 images, a `.zip` with its own folder, and the caption in the body):

```bash
python enviar.py                     # send every carousel not sent yet
python enviar.py -n 1                # send only the oldest pending one
python enviar.py --pasta 2026-12-26_nacional_3   # send a specific one
python enviar.py --para a@x.com,b@y.com          # different recipients, this time only
python enviar.py --vertical          # send the 1080×1920 version
python enviar.py --teste             # dry run: show what would be sent
```

Email subjects look like `[nacional 07] Rubel / Terno Rei / Cícero`. Attachments are named
`nacional_07_slide_1.jpg`… so carousels never get mixed up.

### Customizing

**Your own artist photos.** Drop files into `artistas/<artist>/` with a name starting with the category,
for example `jovens2.jpg`, `show.jpg`, `premio.jpg` or `veis.jpg`. They take priority over downloaded photos.
Large (1000px+) portrait photos work best.

**Spotify screenshots.** Save as `artistas/<artist>/spotify.jpg` (add `spotify2.jpg`… to rotate).
Take new ones from time to time so the listener count stays current.

**Band photos.** Put them in `banda/` (HEIC/JPG/PNG). Files whose names start with `show`, `palco` or `ao_vivo`
(live / crowd shots) are preferred for the final call-to-action slide.

**Fix a photo's classification.** Edit `"categoria"` in that artist's `creditos.json`, or rename the file with
a category prefix. To re-run classification: `python classificar.py internacional --refazer`.

**Adding or changing artists.** Edit `ARTISTAS` in `config.py`:

```python
{"nome": "Artist Name", "pasta": "artist_folder", "qid": "Q12345",   # Wikidata ID
 "solo": True, "apelidos": ["nickname"]},
```

For bands, use `"solo": False` and add `lider` / `lider_chaves` (the frontman) and `outros` (other members' names).
`"so_ele": True` keeps only photos showing that one person (used for Tame Impala → Kevin Parker only).
Six artists per type gives 20 unique trios. Add more artists for more combinations.

### Project layout

| Path | Purpose |
|---|---|
| `gerar.py` | Main script: chooses artists and photos, builds the slides, writes the output |
| `textos.py` | Gemini prompt, validation and default texts |
| `slides.py` | Slide drawing (text style, Spotify slide, band slides) |
| `recorte.py` | Face detection and cropping |
| `classificar.py` | Photo classification with Gemini Vision |
| `wikimedia.py` / `deezer.py` / `theaudiodb.py` | Photo downloaders |
| `enviar.py` | Email sending through Gmail SMTP |
| `config.py` | Artists, formats, Gemini models |
| `artistas/`, `banda/` | Photos, Spotify screenshots and `creditos.json` files |
| `fonts/`, `modelos/` | TikTok Sans / Open Sans fonts, YuNet face model |

### Credits and licenses

Wikimedia Commons photos keep their author and license. Both are written into each carousel's caption.
Deezer and TheAudioDB images and the Spotify screenshots are press material owned by their rights holders.
They are included only to make the generator work. To credit the author of a photo you added yourself, write
`"file.jpg": {"autor": "name"}` in that folder's `creditos.json`.

### Troubleshooting

- **Gemini quota exhausted.** The generator falls back to the lighter models listed in `config.py`, then to the
  default texts. You can also run it with `--sem-ia`.
- **"resolução baixa" warning.** The source photo is small and will look soft. Add a bigger photo of that artist.
- **Gmail login fails.** You need an *app password*, which requires 2-step verification on the Google account.

---

## Português

Gerador automático de carrosséis de fotos para TikTok/Instagram da **Infinita Madrugada**, banda de rock
alternativo de Fortaleza. Cada carrossel conta uma história curta: artistas conhecidos *tentaram* e *conseguiram*.
No fim, é a vez da banda tentar, com um convite para seguir vocês.

### Como é um carrossel (8 slides)

| Slide | Conteúdo | Texto de exemplo |
|---|---|---|
| 1 | Artista A, foto do começo da carreira | "esses caras tentaram" |
| 2 | Artista A, print do perfil no Spotify com os ouvintes mensais | "e conseguiram" |
| 3–4 | Artista B, mesmo esquema | "ele também tentou" → "e também conseguiu" |
| 5–6 | Artista C, mesmo esquema | … |
| 7 | Infinita Madrugada, foto da banda | "agora é a nossa vez de tentar" |
| 8 | Infinita Madrugada, chamada (frase no alto) | "segue a gnt e dá uma chance pro nosso som? <3" |

Regras que o gerador segue:
- Artistas nacionais e internacionais **nunca se misturam** no mesmo carrossel, porque os públicos são diferentes.
- Os textos vêm do Google Gemini: informais, em minúsculas, no estilo do post de referência.
  O Gemini é instruído a **não inventar fatos** sobre os artistas e a **nunca dizer que um artista conhece ou indica a banda**.
  Palavras proibidas ("link", "bio", "primeiro"…) são checadas, e frases finais com erro são trocadas.
- Um histórico evita repetir o mesmo trio de artistas e distribui o uso das fotos.
- As fotos da banda são sempre fotos reais da pasta `banda/`. Nada é gerado por IA.

### O que sai

Cada execução cria uma pasta `saida/<data>_<tipo>_<n>/` com:
- `slide_1.png` … `slide_8.png`: **1080×1350** (4:5), o formato principal;
- `vertical/slide_1.png` … `slide_8.png`: **1080×1920** (9:16), versão de tela cheia do TikTok;
- `post.json`: legenda, hashtags, créditos das fotos e a lista de slides;
- `index.html`: galeria para aprovar, com botão de copiar a legenda.

`saida/index.html` lista todos os carrosséis já gerados.

### Como funciona

1. **Fotos.** Na primeira vez que um artista é usado, o programa baixa fotos sozinho do Wikimedia Commons
   (licença livre, encontradas pelo ID do artista no Wikidata), do Deezer e do TheAudioDB (fotos de divulgação).
   Fotos repetidas são removidas por comparação visual, e fotos sem rosto detectado são descartadas.
2. **Classificação.** O Gemini Vision classifica cada foto: `jovens` (começo de carreira), `show` (no palco),
   `premio` (premiação), `veis` (divulgação recente) ou `outro` (não usar). Nas bandas, também anota quem
   aparece: a banda toda, o vocalista ou outro integrante.
3. **Escolha.** Para cada artista, pega a foto menos usada que encaixa bem na vertical. Suas fotos sempre têm
   prioridade sobre as baixadas. Nas bandas, a preferência é a banda reunida ou o vocalista.
4. **Recorte.** O OpenCV (detector de rostos YuNet) acha os rostos, e o recorte deixa eles por volta do terço de cima.
   Em foto larga de grupo, o corte 4:5 mantém o máximo de rostos inteiros. A versão 9:16 mostra a foto inteira
   sobre uma cópia dela desfocada.
5. **Texto.** O Pillow escreve no estilo da referência: fonte TikTok Sans, branca com contorno preto fino,
   em minúsculas e centralizada. A frase vai para onde não cobre rostos.

### Requisitos

- Python 3.11+ (feito no 3.14, Windows)
- Uma chave da API do Google Gemini ([aistudio.google.com](https://aistudio.google.com)). Opcional: dá para rodar com `--sem-ia`.
- Opcional: uma conta do Gmail com [senha de app](https://myaccount.google.com/apppasswords), se quiser receber os carrosséis por e-mail.

### Instalação

```bash
git clone https://github.com/HectorZendejas/infinita-madrugada-carrosseis.git
cd infinita-madrugada-carrosseis
pip install -r requirements.txt
cp .env.exemplo .env          # Windows: copy .env.exemplo .env
```

Depois preencha o `.env`:

```ini
GEMINI_API_KEY=sua_chave_do_gemini
EMAIL_REMETENTE=voce@gmail.com       # só para o enviar.py
EMAIL_SENHA_APP=xxxxxxxxxxxxxxxx     # senha de app do Gmail (não é a senha normal)
EMAIL_DESTINO=voce@gmail.com         # vários: separe por vírgula
```

O `.env` está no `.gitignore`. Nunca suba ele para o GitHub.

### Como usar

```bash
python gerar.py nacional                 # 1 carrossel com artistas nacionais
python gerar.py internacional -n 5       # 5 carrosséis internacionais
python gerar.py nacional --sem-ia        # textos padrão, sem chamar o Gemini
python gerar.py nacional -n 3 --enviar   # gera e manda cada um por e-mail
```

Envio por e-mail (um e-mail por carrossel: as 8 imagens, um `.zip` com a pasta dele e a legenda no corpo):

```bash
python enviar.py                     # manda todos os que ainda não foram
python enviar.py -n 1                # manda só o mais antigo pendente
python enviar.py --pasta 2026-12-26_nacional_3   # manda um específico
python enviar.py --para a@x.com,b@y.com          # outros destinatários, só desta vez
python enviar.py --vertical          # manda a versão 1080×1920
python enviar.py --teste             # simula: mostra o que seria enviado
```

O assunto vem assim: `[nacional 07] Rubel / Terno Rei / Cícero`. Os anexos se chamam
`nacional_07_slide_1.jpg`…, então os carrosséis não se misturam.

### Personalizando

**Suas fotos dos artistas.** Coloque em `artistas/<artista>/` com o nome começando pela categoria,
por exemplo `jovens2.jpg`, `show.jpg`, `premio.jpg` ou `veis.jpg`. Elas têm prioridade sobre as baixadas.
Fotos grandes (1000px+) e em pé funcionam melhor.

**Prints do Spotify.** Salve como `artistas/<artista>/spotify.jpg` (pode ter `spotify2.jpg`… e o programa alterna).
Tire prints novos de vez em quando para o número de ouvintes ficar atualizado.

**Fotos da banda.** Coloque em `banda/` (HEIC/JPG/PNG). Arquivos com nome começando por `show`, `palco` ou `ao_vivo`
(fotos de show ou com público) vão de preferência para o último slide, o da chamada.

**Corrigir a classificação de uma foto.** Edite `"categoria"` no `creditos.json` do artista, ou renomeie o arquivo
com o prefixo da categoria. Para classificar de novo: `python classificar.py internacional --refazer`.

**Adicionar ou trocar artistas.** Edite `ARTISTAS` no `config.py`:

```python
{"nome": "Nome do Artista", "pasta": "pasta_do_artista", "qid": "Q12345",   # ID no Wikidata
 "solo": True, "apelidos": ["apelido"]},
```

Para bandas, use `"solo": False` e preencha `lider` / `lider_chaves` (o vocalista) e `outros` (nomes dos outros integrantes).
`"so_ele": True` usa só fotos com aquela pessoa sozinha (é o caso do Tame Impala: só o Kevin Parker).
Seis artistas por tipo dão 20 trios diferentes. Coloque mais artistas para ter mais combinações.

### Estrutura do projeto

| Caminho | Para que serve |
|---|---|
| `gerar.py` | Script principal: escolhe artistas e fotos, monta os slides, grava a saída |
| `textos.py` | Prompt do Gemini, validação e textos padrão |
| `slides.py` | Desenho dos slides (estilo do texto, slide do Spotify, slides da banda) |
| `recorte.py` | Detecção de rostos e recorte |
| `classificar.py` | Classificação das fotos com o Gemini Vision |
| `wikimedia.py` / `deezer.py` / `theaudiodb.py` | Download das fotos |
| `enviar.py` | Envio por e-mail pelo SMTP do Gmail |
| `config.py` | Artistas, formatos, modelos do Gemini |
| `artistas/`, `banda/` | Fotos, prints do Spotify e arquivos `creditos.json` |
| `fonts/`, `modelos/` | Fontes TikTok Sans / Open Sans, modelo de rosto YuNet |

### Créditos e licenças

As fotos do Wikimedia Commons mantêm autor e licença, e os dois vão na legenda de cada carrossel.
As imagens do Deezer e do TheAudioDB e os prints do Spotify são material de divulgação dos detentores dos direitos.
Estão aqui só para o gerador funcionar. Para creditar o autor de uma foto que você colocou, escreva
`"arquivo.jpg": {"autor": "nome"}` no `creditos.json` da pasta.

### Problemas comuns

- **Cota do Gemini acabou.** O programa passa para os modelos mais leves listados no `config.py` e, se não der,
  usa os textos padrão. Também dá para rodar com `--sem-ia`.
- **Aviso de "resolução baixa".** A foto original é pequena e vai ficar mole. Coloque uma foto maior desse artista.
- **Login do Gmail falha.** Precisa ser uma *senha de app*, que exige verificação em duas etapas na conta Google.
