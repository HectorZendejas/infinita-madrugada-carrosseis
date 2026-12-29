"""Abertura de imagens (inclui HEIC), detecção de rosto com OpenCV e recorte vertical."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
import pillow_heif
from PIL import Image, ImageFilter, ImageOps, ImageEnhance

pillow_heif.register_heif_opener()


def abre_imagem(caminho):
    im = Image.open(caminho)
    im = ImageOps.exif_transpose(im)
    return im.convert("RGB")


@lru_cache(maxsize=1)
def _cascatas():
    base = cv2.data.haarcascades
    return (cv2.CascadeClassifier(base + "haarcascade_frontalface_default.xml"),
            cv2.CascadeClassifier(base + "haarcascade_frontalface_alt2.xml"),
            cv2.CascadeClassifier(base + "haarcascade_profileface.xml"))


def _sobrepoe(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    ix = max(0, min(ax + aw, bx + bw) - max(ax, bx))
    iy = max(0, min(ay + ah, by + bh) - max(ay, by))
    return ix * iy > 0.3 * min(aw * ah, bw * bh)


MODELO_YUNET = Path(__file__).resolve().parent / "modelos" / "face_detection_yunet_2023mar.onnx"


@lru_cache(maxsize=1)
def _yunet():
    if not MODELO_YUNET.exists():
        return None
    return cv2.FaceDetectorYN.create(str(MODELO_YUNET), "", (320, 320), 0.75, 0.3, 100)


def detecta_rostos(im):
    """Retorna lista de (x, y, w, h) em coordenadas da imagem original.

    Usa o detector YuNet (rede neural do OpenCV); se o modelo não existir, cai no Haar.
    Rostos muito menores que o maior (ex.: plateia ao fundo) são ignorados.
    """
    det = _yunet()
    if det is None:
        return _detecta_haar(im)
    escala = min(1.0, 1280 / max(im.size))
    peq = im.resize((round(im.width * escala), round(im.height * escala)))
    bgr = cv2.cvtColor(np.asarray(peq), cv2.COLOR_RGB2BGR)
    det.setInputSize((peq.width, peq.height))
    _, faces = det.detect(bgr)
    if faces is None:
        return []
    caixas = [tuple(f[:4]) for f in faces if f[2] >= 0.02 * min(peq.size)]
    if not caixas:
        return []
    maior = max(c[2] for c in caixas)
    caixas = [c for c in caixas if c[2] >= 0.4 * maior]
    return [tuple(round(v / escala) for v in c) for c in caixas]


def _detecta_haar(im):
    escala = 900 / max(im.size)
    escala = min(1.0, escala)
    peq = im.resize((round(im.width * escala), round(im.height * escala)))
    cinza = cv2.equalizeHist(cv2.cvtColor(np.asarray(peq), cv2.COLOR_RGB2GRAY))
    minimo = max(24, int(min(peq.size) * 0.05))
    frontal, alt, perfil = _cascatas()
    achados = []
    # confirmação: frontal_default + alt2 concordando reduz falsos positivos
    a = frontal.detectMultiScale(cinza, 1.1, 6, minSize=(minimo, minimo))
    b = alt.detectMultiScale(cinza, 1.1, 4, minSize=(minimo, minimo))
    for r in a:
        if any(_sobrepoe(r, s) for s in b):
            achados.append(tuple(int(v) for v in r))
    if not achados:
        achados = [tuple(int(v) for v in r) for r in b]
    if not achados:
        achados = [tuple(int(v) for v in r) for r in perfil.detectMultiScale(cinza, 1.1, 6, minSize=(minimo, minimo))]
    return [tuple(round(v / escala) for v in r) for r in achados]


def recorta(im, largura, altura, rostos=None):
    """Recorta/redimensiona para largura x altura mantendo os rostos.

    Retorna (imagem, rostos_no_destino, modo). modo = 'corte' ou 'encaixe'
    ('encaixe' = foto larga demais para caber todo mundo: a foto inteira fica no meio
    com o fundo preenchido por ela mesma desfocada).
    """
    if rostos is None:
        rostos = detecta_rostos(im)
    W, H = im.size
    alvo = largura / altura

    # maior recorte possível na proporção do destino
    if W / H > alvo:
        cw_max, ch_max = H * alvo, H
    else:
        cw_max, ch_max = W, W / alvo

    if rostos:
        x0 = min(r[0] for r in rostos)
        x1 = max(r[0] + r[2] for r in rostos)
        y0 = min(r[1] for r in rostos)
        y1 = max(r[1] + r[3] for r in rostos)
        rosto_h = max(r[3] for r in rostos)
        margem = max(r[2] for r in rostos) * 0.6
        if (x1 - x0) + 2 * margem > cw_max * 1.02 and len(rostos) > 1:
            if alvo < 0.7:   # 9:16: cortaria gente demais -> foto inteira com fundo desfocado
                return _encaixe(im, largura, altura, rostos)
            # 4:5: preenche a tela; a janela fica onde cabe o maior número de rostos inteiros
            cw, ch = cw_max, ch_max
            centros = sorted(r[0] + r[2] / 2 for r in rostos)

            def cabe(left):
                return sum(left + margem * 0.3 <= r[0] and r[0] + r[2] <= left + cw - margem * 0.3 for r in rostos)
            opcoes = [np.clip(c - cw / 2, 0, W - cw) for c in centros]
            opcoes += [np.clip(r[0] - margem * 0.4, 0, W - cw) for r in rostos]
            opcoes += [np.clip(r[0] + r[2] + margem * 0.4 - cw, 0, W - cw) for r in rostos]
            meio = np.clip((x0 + x1) / 2 - cw / 2, 0, W - cw)
            left = max(opcoes, key=lambda l: (cabe(l), -abs(l - meio)))
            dentro = [r for r in rostos if left <= r[0] and r[0] + r[2] <= left + cw] or rostos
            cy = (min(r[1] for r in dentro) + max(r[1] + r[3] for r in dentro)) / 2
            top = np.clip(cy - 0.33 * ch, 0, H - ch)
            caixa = (int(left), int(top), int(left + cw), int(top + ch))
            fator = largura / (caixa[2] - caixa[0])
            saida = im.crop(caixa).resize((largura, altura), Image.LANCZOS)
            novos = [(round((x - caixa[0]) * fator), round((y - caixa[1]) * fator), round(w * fator), round(h * fator))
                     for x, y, w, h in rostos]
            novos = [r for r in novos if 0 <= r[0] + r[2] / 2 <= largura and 0 <= r[1] + r[3] / 2 <= altura]
            return saida, novos, "corte"
        # zoom moderado quando a pessoa está pequena: rosto com ~9% da altura,
        # no máximo 1.8x e sem baixar de ~1100px de altura (evita ampliar demais)
        ch = max(rosto_h / 0.09, ((x1 - x0) + 2 * margem) / alvo, (y1 - y0) * 2.5,
                 ch_max / 1.8, min(ch_max, 1100))
        ch = min(ch, ch_max)
        cw = ch * alvo
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        left = np.clip(cx - cw / 2, 0, W - cw)
        top = np.clip(cy - 0.33 * ch, 0, H - ch)   # rostos a ~1/3 da altura
    else:
        cw, ch = cw_max, ch_max
        left = (W - cw) / 2
        top = (H - ch) * 0.3
    caixa = (int(left), int(top), int(left + cw), int(top + ch))

    fator = largura / (caixa[2] - caixa[0])
    saida = im.crop(caixa).resize((largura, altura), Image.LANCZOS)
    novos = [(round((x - caixa[0]) * fator), round((y - caixa[1]) * fator), round(w * fator), round(h * fator))
             for x, y, w, h in rostos]
    novos = [r for r in novos if 0 <= r[0] + r[2] / 2 <= largura and 0 <= r[1] + r[3] / 2 <= altura]
    return saida, novos, "corte"


def _encaixe(im, largura, altura, rostos):
    fundo = ImageOps.fit(im, (largura, altura), Image.LANCZOS)
    fundo = fundo.filter(ImageFilter.GaussianBlur(40))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.7)
    # zoom máximo em que todos os rostos (com folga) ainda cabem na largura
    x0 = min(r[0] for r in rostos)
    x1 = max(r[0] + r[2] for r in rostos)
    folga = max(r[2] for r in rostos) * 0.7
    vao = min(im.width, (x1 - x0) + 2 * folga)
    fw = round(largura * im.width / vao)
    fh = round(im.height * fw / im.width)
    if fh > altura:  # não precisa de fundo: cabe cortando
        fh, fw = altura, round(im.width * altura / im.height)
    frente = im.resize((fw, fh), Image.LANCZOS)
    fator = fw / im.width
    cx = (x0 + x1) / 2 * fator
    ox = int(np.clip(largura / 2 - cx, largura - fw, 0))
    oy = round(np.clip(altura * 0.40 - fh / 2, 0, altura - fh))
    # bordas suaves em cima e embaixo para a foto "derreter" no fundo
    grad = int(fh * 0.10)
    col = np.full(fh, 255.0)
    rampa = np.linspace(0, 255, grad)
    if oy > 0:
        col[:grad] = rampa
    if oy + fh < altura:
        col[-grad:] = rampa[::-1]
    mascara = Image.fromarray(np.repeat(col.astype(np.uint8)[:, None], fw, axis=1), "L")
    fundo.paste(frente, (ox, oy), mascara)
    novos = [(round(r[0] * fator + ox), round(r[1] * fator + oy), round(r[2] * fator), round(r[3] * fator)) for r in rostos]
    return fundo, novos, "encaixe"
