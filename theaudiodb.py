"""Fonte extra: fotos de divulgação do artista no TheAudioDB (API pública, chave de teste).

Baixa a foto principal e os "fanarts" (fotos da banda em alta). São fotos de divulgação
(direitos reservados); o crédito vai como "foto de divulgação".

Uso:  python theaudiodb.py nacional | internacional | <pasta_do_artista>
"""
import sys
import time
import unicodedata
from io import BytesIO

import requests
from PIL import Image

from config import ARTISTAS, PASTA_ARTISTAS

API = "https://www.theaudiodb.com/api/v1/json/123/search.php"
CAMPOS = ["strArtistThumb", "strArtistFanart", "strArtistFanart2", "strArtistFanart3", "strArtistFanart4",
          "strArtistWideThumb"]


def _norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return "".join(ch for ch in s if ch.isalnum())


def baixa_theaudiodb(artista):
    from wikimedia import carrega_creditos, salva_creditos

    pasta = PASTA_ARTISTAS / artista["pasta"]
    pasta.mkdir(parents=True, exist_ok=True)
    creditos = carrega_creditos(pasta)
    creditos["_tadb_tentado"] = True
    salva_creditos(pasta, creditos)

    try:
        r = requests.get(API, params={"s": artista["nome"]}, timeout=30)
        r.raise_for_status()
        lista = (r.json() or {}).get("artists") or []
    except Exception as e:
        print(f"  TheAudioDB: erro {e}")
        return 0
    lista = [a for a in lista if _norm(a.get("strArtist", "")) == _norm(artista["nome"])]
    if not lista:
        print(f"  TheAudioDB: '{artista['nome']}' não encontrado")
        return 0
    a = lista[0]
    n = 0
    for campo in CAMPOS:
        url = a.get(campo)
        if not url:
            continue
        nome = f"tadb_{a['idArtist']}_{campo.replace('strArtist', '').lower()}.jpg"
        if (pasta / nome).exists():
            continue
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
            im = Image.open(BytesIO(resp.content)).convert("RGB")
        except Exception as e:
            print(f"  TheAudioDB: falhou {campo}: {e}")
            continue
        im.save(pasta / nome, quality=95)
        creditos[nome] = {"titulo": f"TheAudioDB: {a['strArtist']} ({campo})", "autor": "divulgação",
                          "licenca": "foto de divulgação", "fonte": "theaudiodb"}
        n += 1
        print(f"  + TheAudioDB: {nome} ({im.width}x{im.height})")
        time.sleep(0.3)
    salva_creditos(pasta, creditos)
    return n


if __name__ == "__main__":
    alvo = sys.argv[1] if len(sys.argv) > 1 else "internacional"
    for x in ARTISTAS.get(alvo) or [x for t in ARTISTAS.values() for x in t if x["pasta"] == alvo]:
        baixa_theaudiodb(x)
