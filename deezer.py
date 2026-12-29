"""Fonte reserva: foto oficial de divulgação do artista no Deezer (API pública).

Usada só para artista sem nenhuma foto no Wikimedia Commons nem foto manual.
Atenção: são fotos de divulgação com direitos reservados (não são licença livre);
o crédito vai como "foto de divulgação".

Uso:  python deezer.py <pasta_do_artista>
"""
import sys
import unicodedata
from io import BytesIO

import requests
from PIL import Image

from config import ARTISTAS, PASTA_ARTISTAS

API = "https://api.deezer.com/search/artist"
TAMANHOS = ("1500x1500", "1000x1000")   # o CDN entrega até ~1200px


def _norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


def baixa_deezer(artista):
    from recorte import abre_imagem, detecta_rostos
    from wikimedia import carrega_creditos, salva_creditos

    pasta = PASTA_ARTISTAS / artista["pasta"]
    pasta.mkdir(parents=True, exist_ok=True)
    creditos = carrega_creditos(pasta)
    creditos["_deezer_tentado"] = True
    salva_creditos(pasta, creditos)

    r = requests.get(API, params={"q": artista["nome"], "limit": 10}, timeout=30)
    r.raise_for_status()
    alvo = _norm(artista["nome"])
    achados = [a for a in r.json().get("data", []) if _norm(a["name"]) == alvo and a.get("picture_xl")]
    if not achados:
        print(f"  Deezer: artista '{artista['nome']}' não encontrado")
        return 0
    a = max(achados, key=lambda x: x.get("nb_fan", 0))   # homônimos: o mais ouvido
    if "/artist//" in a["picture_xl"] or "/images/artist/" not in a["picture_xl"]:
        print(f"  Deezer: '{a['name']}' não tem foto")
        return 0

    nome = f"deezer_{a['id']}.jpg"
    destino = pasta / nome
    for t in TAMANHOS:
        try:
            r = requests.get(a["picture_xl"].replace("1000x1000", t), timeout=60)
            r.raise_for_status()
            Image.open(BytesIO(r.content)).convert("RGB").save(destino, quality=95)
            break
        except Exception:
            continue
    else:
        print("  Deezer: falhou o download")
        return 0

    if not detecta_rostos(abre_imagem(destino)):
        print(f"  Deezer: foto de '{a['name']}' sem rosto detectado (vai usar centralizado)")
    creditos = carrega_creditos(pasta)
    creditos[nome] = {"titulo": f"Deezer: {a['name']}", "autor": "divulgação", "licenca": "foto de divulgação",
                      "fonte": "deezer", "pagina": a.get("link", "")}
    salva_creditos(pasta, creditos)
    print(f"  + Deezer: {nome} ({a['name']}, {a.get('nb_fan')} fãs)")
    return 1


if __name__ == "__main__":
    alvo = sys.argv[1] if len(sys.argv) > 1 else ""
    for x in [x for t in ARTISTAS.values() for x in t if x["pasta"] == alvo or alvo in ARTISTAS and x in ARTISTAS[alvo]]:
        baixa_deezer(x)
