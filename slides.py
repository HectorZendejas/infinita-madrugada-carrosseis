"""Montagem dos slides com Pillow, no estilo do carrossel de referência.

Estilo (tirado dos prints de referência):
- foto ocupando o slide todo, cores naturais, sem filtro/borda
- frase em minúsculas, branca com contorno preto fino, centralizada, fonte sem serifa
  (TikTok Sans, parecida com o texto "clássico" do TikTok), no meio da tela, fugindo dos rostos
- nome do artista grande, branco, negrito, no canto inferior esquerdo (tipografia de perfil
  de artista), com um degradê escuro discreto atrás para ler em fotos claras
"""
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from config import PASTA_FONTES
from recorte import recorta

FONTE = PASTA_FONTES / "TikTokSans.ttf"
FONTE_RESERVA = PASTA_FONTES / "OpenSans.ttf"


@lru_cache(maxsize=64)
def fonte(tamanho, peso=500):
    caminho = FONTE if FONTE.exists() else FONTE_RESERVA
    f = ImageFont.truetype(str(caminho), tamanho)
    try:
        eixos = f.get_variation_axes()
        valores = []
        for e in eixos:
            nome = e.get("name", b"")
            nome = nome.decode() if isinstance(nome, bytes) else str(nome)
            nome = nome.lower()
            if "weight" in nome:
                valores.append(peso)
            elif "optical" in nome:
                valores.append(e["maximum"])  # texto grande = tamanho óptico de título
            else:
                valores.append(e["default"])
        f.set_variation_by_axes(valores)
    except Exception:
        pass
    return f


def _quebra(texto, f, largura_max):
    palavras = texto.split()
    if not palavras:
        return []
    linhas, atual = [], palavras[0]
    for p in palavras[1:]:
        teste = f"{atual} {p}"
        if f.getlength(teste) <= largura_max:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    linhas.append(atual)
    # equilibra 2 linhas (como "estamos na nossa / vez de tentar")
    if len(linhas) == 2:
        melhor = linhas
        menor = abs(f.getlength(linhas[0]) - f.getlength(linhas[1]))
        for i in range(1, len(palavras)):
            a, b = " ".join(palavras[:i]), " ".join(palavras[i:])
            if f.getlength(a) <= largura_max and f.getlength(b) <= largura_max:
                d = abs(f.getlength(a) - f.getlength(b))
                if d < menor:
                    melhor, menor = [a, b], d
        linhas = melhor
    return linhas


def _sobrepoe(caixa, rostos, folga=0.15):
    x0, y0, x1, y1 = caixa
    for rx, ry, rw, rh in rostos:
        # protege principalmente olhos/nariz (metade de cima do rosto)
        fx0, fy0 = rx - rw * folga, ry - rh * folga
        fx1, fy1 = rx + rw * (1 + folga), ry + rh * 0.75
        if x0 < fx1 and x1 > fx0 and y0 < fy1 and y1 > fy0:
            return True
    return False


def escreve_frase(im, texto, rostos, posicoes, limite_inferior=None):
    """Frase branca com contorno preto, centralizada. Escolhe a 1ª posição vertical que não cobre rosto."""
    if not texto:
        return
    W, H = im.size
    tam = round(W * 0.075)
    f = fonte(tam, 500)
    contorno = max(2, round(tam * 0.05))
    linhas = _quebra(texto, f, W * 0.86)
    alt_linha = round(tam * 1.18)
    alt_total = alt_linha * len(linhas)
    larg = max(f.getlength(l) for l in linhas)

    escolhido = None
    for p in posicoes:
        cy = H * p
        y0 = cy - alt_total / 2
        if limite_inferior and y0 + alt_total > limite_inferior:
            continue
        caixa = ((W - larg) / 2, y0, (W + larg) / 2, y0 + alt_total)
        if not _sobrepoe(caixa, rostos):
            escolhido = y0
            break
    if escolhido is None:
        escolhido = H * posicoes[0] - alt_total / 2

    d = ImageDraw.Draw(im)
    for i, l in enumerate(linhas):
        y = escolhido + i * alt_linha + alt_linha / 2
        d.text((W / 2, y), l, font=f, fill="white", anchor="mm",
               stroke_width=contorno, stroke_fill="black")


def degrade_baixo(im, altura_frac=0.45, forca=150):
    W, H = im.size
    h = int(H * altura_frac)
    a = (np.linspace(0, 1, h) ** 1.6 * forca).astype(np.uint8)
    mascara = Image.fromarray(np.repeat(a[:, None], W, axis=1), "L")
    preto = Image.new("RGB", (W, h), (0, 0, 0))
    base = im.crop((0, H - h, W, H))
    base.paste(preto, (0, 0), mascara)
    im.paste(base, (0, H - h))


def escreve_nome(im, nome, margem_ui):
    """Nome grande, negrito, canto inferior esquerdo. Retorna o topo do bloco (px)."""
    W, H = im.size
    esq = round(W * 0.065)
    tam = round(W * 0.14)
    while tam > 40 and fonte(tam, 800).getlength(nome) > W - 2 * esq:
        tam -= 4
    f = fonte(tam, 800)
    base = H - margem_ui
    d = ImageDraw.Draw(im)
    # sombra leve para não sumir em fundo claro
    sombra = Image.new("L", im.size, 0)
    ImageDraw.Draw(sombra).text((esq, base), nome, font=f, fill=160, anchor="ls")
    sombra = sombra.filter(ImageFilter.GaussianBlur(tam * 0.08))
    im.paste(Image.new("RGB", im.size, (0, 0, 0)), (0, 0), sombra)
    d.text((esq, base), nome, font=f, fill="white", anchor="ls")
    return base - tam


# --------------------------------------------------------------------- slides
def slide_artista(foto, rostos, nome, frase, largura, altura, margem_ui, mostrar_nome=True):
    """Slide de artista. Sem nome = slide "tentou" (só foto + frase, como na referência);
    com nome = slide "conseguiu"/"e esses?" (nome grande no canto, estilo perfil de artista)."""
    im, rostos_d, modo = recorta(foto, largura, altura, rostos)
    limite = None
    if mostrar_nome:
        degrade_baixo(im)
        limite = escreve_nome(im, nome, margem_ui) - altura * 0.03
    escreve_frase(im, frase, rostos_d, [0.45, 0.38, 0.52, 0.30, 0.58, 0.22], limite_inferior=limite)
    return im, modo


FUNDO_SPOTIFY = (18, 18, 18)


def slide_spotify(print_im, frase, largura, altura):
    """Slide "conseguiu": print do perfil no Spotify (com ouvintes mensais), como na referência.
    O print fica inteiro no meio (nome + ouvintes mensais bem legíveis), sobre o próprio print
    desfocado ocupando a tela; a frase vai no espaço de cima, sem cobrir rosto nem número."""
    from PIL import ImageEnhance
    # nunca corta o print (o número de ouvintes fica embaixo): se não couber, diminui
    esc_p = min(largura / print_im.width, altura * 0.76 / print_im.height)
    sw, sh = round(print_im.width * esc_p), round(print_im.height * esc_p)
    tela = print_im.resize((sw, sh), Image.LANCZOS)
    # fundo: o print ampliado (cobrindo a tela), bem desfocado e escurecido
    esc = max(largura / tela.width, altura / tela.height)
    fundo = tela.resize((round(tela.width * esc) + 1, round(tela.height * esc) + 1), Image.LANCZOS)
    fx, fy = (fundo.width - largura) // 2, (fundo.height - altura) // 2
    fundo = fundo.crop((fx, fy, fx + largura, fy + altura)).filter(ImageFilter.GaussianBlur(45))
    im = ImageEnhance.Brightness(fundo).enhance(0.55).convert("RGB")
    y0 = round(altura * 0.58 - sh / 2)
    im.paste(tela, ((largura - sw) // 2, y0))
    # frase no meio do espaço de cima
    escreve_frase(im, frase, [], [y0 * 0.55 / altura, y0 * 0.45 / altura], limite_inferior=y0 - 20)
    return im


def slide_banda(foto, rostos, frase, largura, altura, margem_ui, chamada=False):
    """Slides da banda (sem nome escrito, como nos exemplos da banda).
    chamada=False (slide 7): frase no terço de baixo, ex. "estamos na nossa vez de tentar".
    chamada=True  (slide 8): frase no alto, ex. "segue a gnt e dá uma chance pro nosso som? <3"."""
    im, rostos_d, modo = recorta(foto, largura, altura, rostos)
    limite = altura - margem_ui - altura * 0.02
    if chamada:
        posicoes = [0.13, 0.18, 0.24, 0.30]
    else:
        posicoes = [0.62, 0.56, 0.68, 0.50, 0.40]
    escreve_frase(im, frase, rostos_d, posicoes, limite_inferior=limite)
    return im, modo
