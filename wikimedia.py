"""Busca fotos de artistas no Wikimedia Commons (licença livre) e guarda créditos.

Estratégia (sem homônimos): parte do item do artista no Wikidata (QID em config.py) e junta
  1. a imagem oficial do item (P18)
  2. os arquivos da categoria do artista no Commons + categorias dos integrantes
  3. arquivos do Commons marcados como "retrata" esse artista (P180)
Depois filtra licença, tamanho e presença de rosto, e guarda as melhores em artistas/<pasta>/.

Uso:  python wikimedia.py nacional | internacional | <pasta_do_artista>  [--max N]
"""
import argparse
import json
import re
import time
from html import unescape

import requests

from config import ARTISTAS, LICENCAS_OK, PASTA_ARTISTAS

WD = "https://www.wikidata.org/w/api.php"
CM = "https://commons.wikimedia.org/w/api.php"
HEADERS = {"User-Agent": "CarrosselMaker/0.1 (uso pessoal; banda independente)"}
MIN_LADO = 800
MAX_FOTOS = 5
EXTENSOES = (".jpg", ".jpeg", ".png", ".webp", ".tif", ".tiff")
RUIM = ("logo", "signature", "assinatura", "album", "capa", "cover", "poster", "cartaz", "map",
        "autograph", "ticket", "setlist", "drawing", "flag", "wax", "estátua", "statue", "grave",
        "túmulo", "tumulo", "mural", "graffiti", "grafite", "ingresso")
BOM = ("live", "concert", "show", "ao vivo", "festival", "performing", "stage", "palco",
       "lollapalooza", "primavera", "coachella", "glastonbury", "rock in rio", "montreux")


def _get(url, params, tentativas=6):
    params = {"format": "json", "formatversion": 2, **params}
    for i in range(tentativas):
        r = requests.get(url, params=params, headers=HEADERS, timeout=40)
        if r.status_code == 429 or r.status_code >= 500:
            espera = int(r.headers.get("Retry-After", 0) or 0) or 5 * (i + 1)
            time.sleep(espera)
            continue
        r.raise_for_status()
        time.sleep(0.4)
        return r.json()
    r.raise_for_status()


def _limpa_html(txt):
    txt = re.sub(r"<[^>]+>", "", txt or "")
    return re.sub(r"\s+", " ", unescape(txt)).strip()


# ---------------------------------------------------------------- coleta de títulos
def _wikidata(qid):
    e = _get(WD, {"action": "wbgetentities", "ids": qid, "props": "claims|sitelinks"})["entities"][qid]
    claims = e.get("claims", {})

    def val(p):
        return [s["mainsnak"].get("datavalue", {}).get("value") for s in claims.get(p, [])]

    cat = e.get("sitelinks", {}).get("commonswiki", {}).get("title")
    if not cat and val("P373"):
        cat = "Category:" + val("P373")[0]
    return {"p18": ["File:" + v for v in val("P18") if v], "categoria": cat}


def _arquivos_categoria(cat, profundidade=1):
    """Retorna lista de (titulo, veio_de_subcategoria)."""
    titulos, subcats = [], []
    cont = {}
    while True:
        r = _get(CM, {"action": "query", "list": "categorymembers", "cmtitle": cat,
                      "cmtype": "file|subcat", "cmlimit": 500, **cont})
        if "error" in r:
            print(f"  ! categoria {cat}: {r['error'].get('info')}")
            break
        for m in r.get("query", {}).get("categorymembers", []):
            if m["ns"] == 6:
                titulos.append((m["title"], False))
            else:
                subcats.append(m["title"])
        if "continue" not in r:
            break
        cont = r["continue"]
    if profundidade > 0:
        for sc in subcats[:25]:
            titulos += [(t, True) for t, _ in _arquivos_categoria(sc, profundidade - 1)]
    return titulos


def _retrata(qid):
    titulos, cont = [], {}
    for _ in range(3):
        r = _get(CM, {"action": "query", "list": "search", "srsearch": f"haswbstatement:P180={qid}",
                      "srnamespace": 6, "srlimit": 100, **cont})
        if "error" in r:
            print(f"  ! busca 'retrata' falhou: {r['error'].get('info')}")
            break
        titulos += [s["title"] for s in r.get("query", {}).get("search", [])]
        if "continue" not in r:
            break
        cont = r["continue"]
    return titulos


def _infos(titulos):
    saida = []
    for i in range(0, len(titulos), 40):
        r = _get(CM, {"action": "query", "titles": "|".join(titulos[i:i + 40]), "prop": "imageinfo|categories",
                      "iiprop": "url|size|extmetadata", "iiurlwidth": 1920, "cllimit": "max"})
        saida += [p for p in r["query"].get("pages", []) if p.get("imageinfo")]
    return saida


def candidatos(artista):
    wd = _wikidata(artista["qid"])
    origem = {}
    for t in wd["p18"]:
        origem.setdefault(t, 6)                      # foto oficial do item
    for t in _retrata(artista["qid"]):
        origem.setdefault(t, 3)
    exigir = set()   # arquivos de subcategorias (ex.: de um integrante) precisam citar o artista
    if wd["categoria"]:
        for t, de_sub in _arquivos_categoria(wd["categoria"], profundidade=1):
            if t not in origem:
                origem[t] = 1 if de_sub else 2
                if de_sub:
                    exigir.add(t)
    titulos = [t for t in origem if t.lower().endswith(EXTENSOES) and not any(k in t.lower() for k in RUIM)]
    chaves = [k.lower() for k in artista.get("apelidos", [])] + [artista["nome"].lower().rstrip(".")]

    saida = []
    for p in _infos(titulos):
        titulo = p["title"]
        info = p["imageinfo"][0]
        meta = info.get("extmetadata", {})
        licenca = _limpa_html(meta.get("LicenseShortName", {}).get("value"))
        if not licenca.lower().startswith(LICENCAS_OK):
            continue
        w, h = info.get("width", 0), info.get("height", 0)
        if min(w, h) < MIN_LADO:
            continue
        cats = " ".join(c["title"] for c in p.get("categories", []))
        texto = f"{titulo} {cats}".lower().replace("_", " ")
        if titulo in exigir and not any(k in texto for k in chaves):
            continue
        pontos = origem.get(titulo, 0)
        pontos += min(w * h, 12e6) / 3e6
        pontos += 2 * sum(k in texto for k in BOM)
        pontos += 2 if h >= w else 0
        ano = re.findall(r"(?:19|20)\d\d", titulo)
        if ano:
            pontos += max(0, int(ano[-1]) - 2005) * 0.1
        saida.append({
            "titulo": titulo,
            "url_download": info.get("thumburl") or info["url"],
            "url_original": info["url"],
            "pagina": info.get("descriptionurl", ""),
            "largura": w, "altura": h,
            "autor": _limpa_html(meta.get("Artist", {}).get("value")) or "autor desconhecido",
            "licenca": licenca,
            "licenca_url": meta.get("LicenseUrl", {}).get("value", ""),
            "pontos": round(pontos, 2),
        })
    return sorted(saida, key=lambda c: -c["pontos"])


# ---------------------------------------------------------------- download
def _nome_arquivo(titulo):
    base = titulo.split(":", 1)[-1]
    base, ext = re.match(r"(.*?)(\.[^.]+)?$", base).groups()
    base = re.sub(r"[^\w\-]+", "_", base, flags=re.UNICODE).strip("_")[:100]
    return base + ".jpg"


def _baixa(c):
    """Baixa a imagem respeitando o limite do servidor (espera e tenta de novo no 429)."""
    urls = [c["url_download"].split("?")[0], c["url_original"]]
    ultimo = None
    for i in range(6):
        url = urls[min(i // 3, 1)]
        r = requests.get(url, headers=HEADERS, timeout=120)
        if r.status_code == 429:
            espera = int(r.headers.get("Retry-After", 0) or 0) or 15 * (i + 1)
            print(f"    (servidor pediu calma, esperando {espera}s)")
            time.sleep(espera)
            ultimo = r
            continue
        r.raise_for_status()
        time.sleep(2)
        return r.content
    ultimo.raise_for_status()


def carrega_creditos(pasta):
    arq = pasta / "creditos.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}


def salva_creditos(pasta, creditos):
    (pasta / "creditos.json").write_text(json.dumps(creditos, ensure_ascii=False, indent=2), encoding="utf-8")


def fotos_validas(creditos):
    return {k: v for k, v in creditos.items() if not k.startswith("_")}


def baixa_artista(artista, maximo=MAX_FOTOS):
    from io import BytesIO
    from PIL import Image
    from recorte import abre_imagem, detecta_rostos

    pasta = PASTA_ARTISTAS / artista["pasta"]
    pasta.mkdir(parents=True, exist_ok=True)
    creditos = carrega_creditos(pasta)
    bloqueados = set(creditos.get("_bloqueados", []))
    usados = {v.get("titulo") for v in fotos_validas(creditos).values()}
    print(f"{artista['nome']}: {len(fotos_validas(creditos))} foto(s) já na pasta")

    try:
        lista = candidatos(artista)
    except Exception as e:
        print(f"  ! Commons falhou para {artista['nome']}: {e}")
        lista = []
    print(f"  {len(lista)} candidata(s) com licença livre e tamanho bom")
    for c in lista:
        if len(fotos_validas(creditos)) >= maximo:
            break
        if c["titulo"] in bloqueados or c["titulo"] in usados:
            continue
        nome = _nome_arquivo(c["titulo"])
        destino = pasta / nome
        try:
            im = Image.open(BytesIO(_baixa(c))).convert("RGB")
            im.save(destino, quality=95)
        except Exception as e:
            print(f"  ! falhou {c['titulo']}: {e}")
            continue
        time.sleep(0.5)
        rostos = detecta_rostos(abre_imagem(destino))
        if not rostos:
            destino.unlink(missing_ok=True)
            bloqueados.add(c["titulo"])
            print(f"  - sem rosto detectado, descartada: {c['titulo']}")
            continue
        creditos[nome] = {k: c[k] for k in ("titulo", "autor", "licenca", "licenca_url", "pagina", "url_original")}
        usados.add(c["titulo"])
        print(f"  + {nome}  ({c['largura']}x{c['altura']}, {c['licenca']}, {c['autor']})")

    creditos["_bloqueados"] = sorted(bloqueados)
    creditos["_commons_tentado"] = True
    salva_creditos(pasta, creditos)
    n = len(fotos_validas(creditos))
    if n == 0:
        print(f"  !! NENHUMA foto livre boa para {artista['nome']}. Coloque uma manualmente em {pasta}")
    return n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("alvo", nargs="?", default="nacional")
    ap.add_argument("--max", type=int, default=MAX_FOTOS)
    a = ap.parse_args()
    lista = ARTISTAS.get(a.alvo) or [x for t in ARTISTAS.values() for x in t if x["pasta"] == a.alvo]
    if not lista:
        raise SystemExit(f"alvo desconhecido: {a.alvo}")
    faltando = [x["nome"] for x in lista if baixa_artista(x, a.max) == 0]
    if faltando:
        print("\nSem foto livre:", ", ".join(faltando))


if __name__ == "__main__":
    main()
