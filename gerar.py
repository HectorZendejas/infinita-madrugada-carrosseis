"""Gera carrosséis da Infinita Madrugada, no formato da referência.

Estrutura (8 slides):
  1-2  artista A: "esses caras tentaram" (foto do começo) -> "e conseguiram" (print do perfil no spotify)
  3-4  artista B: idem
  5-6  artista C: idem
  7    banda: "estamos na nossa vez de tentar"
  8    banda: "segue a gnt e dá uma chance pro nosso som? <3" (de preferência foto de show: banda/show*.jpg)

Print do spotify: artistas/<pasta>/spotify.jpg (ou spotify2.jpg...). Sem print, usa foto de show com o nome.

Uso:
  python gerar.py nacional            -> 1 carrossel nacional
  python gerar.py internacional -n 5  -> 5 carrosséis internacionais
  python gerar.py nacional --sem-ia   -> textos padrão da referência (sem Gemini)

Fotos de cada artista (artistas/<pasta>/):
  "tentou"    = foto reconhecível: divulgação do Deezer, retratos, ou arquivo começando com "tentou_"
  "conseguiu" = foto de show: fotos de show do Wikimedia Commons, ou arquivo começando com "conseguiu_"
  (dá para forçar no creditos.json com "papel": "tentou" | "conseguiu" | "ambos")

Saída: saida/<data>_<tipo>_<n>/  slide_1..8.png (1080x1350, principal), vertical/slide_1..8.png (1080x1920),
       post.json e index.html (galeria para aprovar). saida/index.html lista todos.
"""
import argparse
import html
import json
import random
from collections import Counter
from datetime import date
from pathlib import Path

from config import (ARTISTAS, FORMATOS, HISTORICO, NOME_BANDA, PALAVRAS_RETRATO, PARES, PASTA_ARTISTAS,
                    PASTA_BANDA, PASTA_SAIDA)
from recorte import abre_imagem, detecta_rostos
from slides import slide_artista, slide_banda, slide_spotify

EXT_IMG = {".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif"}
_cache_img = {}


def carrega(caminho):
    if caminho not in _cache_img:
        im = abre_imagem(caminho)
        _cache_img[caminho] = (im, detecta_rostos(im))
    return _cache_img[caminho]


def fotos_da_pasta(pasta, com_spotify=False):
    if not pasta.exists():
        return []
    fs = sorted(p for p in pasta.iterdir() if p.suffix.lower() in EXT_IMG)
    return fs if com_spotify else [p for p in fs if not eh_print_spotify(p)]


def eh_print_spotify(p):
    return p.name.lower().startswith("spotify")


def prints_spotify(pasta):
    return [p for p in fotos_da_pasta(pasta, com_spotify=True) if eh_print_spotify(p)]


def creditos_artista(artista):
    arq = PASTA_ARTISTAS / artista["pasta"] / "creditos.json"
    return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}


def texto_credito(nome_artista, cred):
    cred = cred or {}
    if cred.get("fonte") in ("deezer", "theaudiodb"):
        return f"{nome_artista}: foto de divulgação"
    if not cred.get("fonte") and not cred.get("titulo"):   # foto que vc colocou
        if cred.get("autor"):
            return f"{nome_artista}: foto de {cred['autor']}"
        return f"{nome_artista}: foto de divulgação"
    return f"{nome_artista}: foto de {cred.get('autor', 'autor desconhecido')} ({cred.get('licenca', '?')}), via Wikimedia Commons"


def outro_integrante(foto, creditos, artista):
    """Banda: o título/nome da foto cita outro integrante e não cita o líder (e não é foto da banda)."""
    c = creditos.get(foto.name) or {}
    texto = f"{foto.name} {c.get('titulo', '')}".lower().replace("_", " ").replace("-", " ")
    cita_outro = any(k in texto for k in artista.get("outros", []))
    cita_lider = any(k in texto for k in artista.get("lider_chaves", []))
    return cita_outro and not cita_lider and c.get("quem") != "banda"


def papel(foto, creditos, artista=None):
    """'tentou', 'conseguiu', 'veis' (divulgação recente: conseguiu, ou tentou se faltar), 'ambos' ou None (não usar)."""
    from classificar import categoria_pelo_nome
    c = creditos.get(foto.name) or {}
    if c.get("papel") in ("tentou", "conseguiu", "ambos"):
        return c["papel"]
    cat = categoria_pelo_nome(foto.name) or c.get("categoria")
    if cat == "outro":
        return None
    if cat == "jovens":
        return "tentou"
    if cat in ("show", "premio"):
        return "conseguiu"
    if cat == "veis":
        return "veis"
    if c.get("fonte") in ("deezer", "theaudiodb"):
        return "veis"
    if c.get("titulo"):   # Commons: quase sempre show
        return "tentou" if any(k in c["titulo"].lower() for k in PALAVRAS_RETRATO) else "conseguiu"
    return "ambos"         # foto manual sem indicação


def eh_manual(foto, creditos):
    c = creditos.get(foto.name) or {}
    return not c.get("fonte") and not c.get("titulo")


def historico():
    if HISTORICO.exists():
        return json.loads(HISTORICO.read_text(encoding="utf-8"))
    return {"carrosseis": []}


def chave_foto(artista, foto):
    return f"{artista['pasta']}/{foto.name}"


_cache_hash = {}


def hash_foto(foto):
    """Assinatura visual (dHash 16x16) para achar a mesma foto vinda de fontes diferentes."""
    if foto not in _cache_hash:
        import numpy as np
        g = np.asarray(carrega(foto)[0].convert("L").resize((17, 16)), dtype=np.int16)
        _cache_hash[foto] = (g[:, 1:] > g[:, :-1]).flatten()
    return _cache_hash[foto]


def mesma_foto(a, b, limite=40):
    return a == b or int((hash_foto(a) != hash_foto(b)).sum()) <= limite


def remove_repetidas(fotos):
    """Das fotos quase idênticas, fica só a de maior resolução."""
    ordem = sorted(fotos, key=lambda f: -carrega(f)[0].width * carrega(f)[0].height)
    unicas = []
    for f in ordem:
        if not any(mesma_foto(f, u) for u in unicas):
            unicas.append(f)
    return [f for f in fotos if f in unicas]


def encaixe_ruim(foto, largura=1080, altura=1350):
    """Penalidade (0..2) para foto que não preenche bem a tela vertical."""
    im, rostos = carrega(foto)
    pen = 0.0
    if len(rostos) > 1:
        x0 = min(r[0] for r in rostos)
        x1 = max(r[0] + r[2] for r in rostos)
        margem = max(r[2] for r in rostos) * 0.6
        if (x1 - x0) + 2 * margem > im.height * largura / altura * 1.02:
            pen += 1.5          # grupo largo: vai para o modo "encaixe" (fundo desfocado)
    if max(im.size) < 1100:
        pen += 0.5              # resolução baixa
    return pen


def menos_usada(artista, fotos, uso, evitar=None):
    """Escolhe a foto: suas fotos primeiro; depois menos usada, que preenche bem a tela
    e combina com solo (1 rosto) ou banda (vários)."""
    opcoes = [f for f in fotos if not (evitar and mesma_foto(f, evitar))] or fotos
    manuais = [f for f in opcoes if f in artista.get("manuais", ())]
    if manuais:              # fotos que vc escolheu têm prioridade
        opcoes = manuais

    def custo(f):
        c = 2.0 * uso[chave_foto(artista, f)] + encaixe_ruim(f)
        if "solo" in artista:
            n = len(carrega(f)[1])
            if artista["solo"] and n > 1:
                c += 1.0
            if not artista["solo"]:
                # preferência (não regra): banda reunida ou o líder; outro integrante sozinho fica por último
                if artista["creditos"].get(f.name, {}).get("quem") == "outro" or \
                        outro_integrante(f, artista["creditos"], artista):
                    c += 4.0
        return c + random.random() * 1.0   # um pouco de sorte para variar

    return min(opcoes, key=custo)


def prepara_artistas(tipo):
    from classificar import classifica_artista
    from deezer import baixa_deezer
    from theaudiodb import baixa_theaudiodb
    from wikimedia import baixa_artista
    lista = []
    for a in ARTISTAS[tipo]:
        pasta = PASTA_ARTISTAS / a["pasta"]
        if "_bloqueados" not in creditos_artista(a) and not creditos_artista(a).get("_commons_tentado"):
            print(f"{a['nome']}: buscando fotos livres no Wikimedia Commons...")
            baixa_artista(a)
        if not creditos_artista(a).get("_deezer_tentado"):
            print(f"{a['nome']}: buscando foto de divulgação no Deezer...")
            baixa_deezer(a)
        if not creditos_artista(a).get("_tadb_tentado"):
            print(f"{a['nome']}: buscando fotos de divulgação no TheAudioDB...")
            baixa_theaudiodb(a)
        classifica_artista(a)
        cred = creditos_artista(a)
        fotos = remove_repetidas([f for f in fotos_da_pasta(pasta) if papel(f, cred, a)])
        if a.get("so_ele"):   # artista solo com banda de apoio: só foto com 1 rosto (ele sozinho)
            fotos = [f for f in fotos if len(carrega(f)[1]) == 1 or eh_manual(f, cred)]
        papeis = {f: papel(f, cred, a) for f in fotos}
        tentou = [f for f in fotos if papeis[f] in ("tentou", "ambos")]
        conseguiu = [f for f in fotos if papeis[f] in ("conseguiu", "ambos", "veis")]
        if not tentou:   # sem foto de começo de carreira: usa divulgação como "tentou"
            tentou = [f for f in fotos if papeis[f] == "veis"] or fotos
        a = {**a, "manuais": {f for f in fotos if eh_manual(f, cred)}, "creditos": cred}
        spotify = prints_spotify(pasta)
        # para ter par: foto "tentou" + (print do spotify, ou outra foto de "conseguiu")
        pode_par = bool(tentou and (spotify or (conseguiu and len(set(tentou) | set(conseguiu)) >= 2)))
        lista.append({**a, "fotos": fotos, "tentou": tentou, "conseguiu": conseguiu, "spotify": spotify,
                      "pode_par": pode_par, "creditos": cred})

    sem_par = [a["nome"] for a in lista if not a["pode_par"]]
    sem_spotify = [a["nome"] for a in lista if a["pode_par"] and not a["spotify"]]
    if sem_par:
        print("⚠ fora dos carrosséis (falta foto):", ", ".join(sem_par))
    if sem_spotify:
        print("ℹ sem print do spotify (usa foto de show com o nome):", ", ".join(sem_spotify))
    if sum(a["pode_par"] for a in lista) < PARES:
        raise SystemExit(f"Preciso de pelo menos {PARES} artistas com foto 'tentou' + print do spotify (ou foto de show).")
    return lista


def escolhe_artistas(artistas, hist, tipo):
    usadas = {tuple(c["chave"]) for c in hist["carrosseis"] if c["tipo"] == tipo and "chave" in c}
    aptos = [a for a in artistas if a["pode_par"]]
    vezes = Counter(n for c in hist["carrosseis"] if c["tipo"] == tipo for n in c.get("chave", []))
    melhor = None
    for _ in range(400):
        pares = random.sample(aptos, PARES)
        chave = tuple(a["nome"] for a in pares)
        if chave not in usadas:
            custo = sum(vezes[n] for n in chave) + random.random()  # espalha os artistas
            if melhor is None or custo < melhor[0]:
                melhor = (custo, pares, chave)
    if melhor is None:
        print("ℹ todas as combinações já foram usadas; repetindo uma")
        pares = random.sample(aptos, PARES)
        return pares, tuple(a["nome"] for a in pares)
    return melhor[1], melhor[2]


def escolhe_banda(uso):
    """Slide 7: foto da banda; slide 8 (chamada): de preferência foto de show (banda/show*.jpg, palco*, ao_vivo*)."""
    fotos = fotos_da_pasta(PASTA_BANDA)
    if not fotos:
        raise SystemExit(f"Coloque fotos da banda em {PASTA_BANDA}")
    banda = {"pasta": "banda"}
    de_show = [f for f in fotos if f.name.lower().startswith(("show", "palco", "ao_vivo", "aovivo", "final"))]
    outras = [f for f in fotos if f not in de_show] or fotos
    f8 = menos_usada(banda, de_show or fotos, uso)
    f7 = menos_usada(banda, outras, uso, evitar=f8)
    return banda, f7, f8


def gera_um(tipo, artistas, hist, usar_ia=True):
    from textos import gera_textos

    pares, chave = escolhe_artistas(artistas, hist, tipo)
    uso = Counter(f for c in hist["carrosseis"] for f in c.get("fotos", []))

    # plano: (artista, foto, tipo_do_slide)  tipo: "tentou" | "spotify" | "conseguiu"
    plano = []
    for a in pares:
        f_tentou = menos_usada(a, a["tentou"], uso)
        if a["spotify"]:
            plano += [(a, f_tentou, "tentou"), (a, menos_usada(a, a["spotify"], uso), "spotify")]
        else:
            plano += [(a, f_tentou, "tentou"), (a, menos_usada(a, a["conseguiu"], uso, evitar=f_tentou), "conseguiu")]

    banda, foto7, foto8 = escolhe_banda(uso)

    anteriores = [c["frases"][-1] for c in hist["carrosseis"] if c.get("frases")]
    textos = gera_textos(pares, tipo, usados=anteriores, usar_ia=usar_ia)
    frases = textos["frases"]

    hoje = date.today().isoformat()
    n = 1
    while (PASTA_SAIDA / f"{hoje}_{tipo}_{n}").exists():
        n += 1
    pasta = PASTA_SAIDA / f"{hoje}_{tipo}_{n}"
    (pasta / "vertical").mkdir(parents=True)

    avisos = []
    for formato, (W, H, margem) in FORMATOS.items():
        destino = pasta if formato == "principal" else pasta / "vertical"
        for i, (a, foto, tipo_slide) in enumerate(plano):
            if tipo_slide == "spotify":
                s = slide_spotify(abre_imagem(foto), frases[i], W, H)
            else:
                im, rostos = carrega(foto)
                s, _ = slide_artista(im, rostos, a["nome"], frases[i], W, H, margem,
                                     mostrar_nome=tipo_slide == "conseguiu")
                if formato == "principal" and max(im.size) < 1100:
                    avisos.append(f"foto {a['pasta']}/{foto.name} tem resolução baixa ({im.size[0]}x{im.size[1]})")
            s.save(destino / f"slide_{i + 1}.png")
        for n, (foto, frase, chamada) in ((7, (foto7, frases[6], False)), (8, (foto8, frases[7], True))):
            im, rostos = carrega(foto)
            s, modo = slide_banda(im, rostos, frase, W, H, margem, chamada=chamada)
            s.save(destino / f"slide_{n}.png")
            if modo == "encaixe" and formato == "principal":
                avisos.append(f"foto da banda {foto.name} é larga: usei a foto inteira com fundo desfocado")

    creditos = list(dict.fromkeys(texto_credito(a["nome"], a["creditos"].get(f.name))
                                  for a, f, t in plano if t != "spotify"))
    avisos = list(dict.fromkeys(avisos))
    hashtags = " ".join("#" + h for h in textos["hashtags"])
    legenda_completa = f"{textos['legenda']}\n\n{hashtags}\n\nfotos:\n" + "\n".join(creditos)

    post = {
        "tipo": tipo,
        "ordem": list(chave),
        "slides": [f"{a['nome']} | {frases[i]} | {f.name}" for i, (a, f, _) in enumerate(plano)]
                  + [f"{NOME_BANDA} | {frases[6]} | {foto7.name}", f"{NOME_BANDA} | {frases[7]} | {foto8.name}"],
        "legenda": textos["legenda"],
        "hashtags": textos["hashtags"],
        "creditos": creditos,
        "legenda_completa": legenda_completa,
        "modelo_texto": textos.get("modelo"),
        "avisos": avisos,
    }
    (pasta / "post.json").write_text(json.dumps(post, ensure_ascii=False, indent=2), encoding="utf-8")
    (pasta / "index.html").write_text(galeria(pasta.name, post), encoding="utf-8")

    hist["carrosseis"].append({
        "pasta": pasta.name, "tipo": tipo, "chave": list(chave), "frases": frases,
        "fotos": [chave_foto(a, f) for a, f, _ in plano] + [chave_foto(banda, foto7), chave_foto(banda, foto8)],
    })
    return pasta, post


# --------------------------------------------------------------------- galerias
CSS = """
body{background:#0d0d10;color:#eee;font-family:system-ui,sans-serif;margin:0;padding:24px}
h1{font-size:20px;font-weight:600;margin:0 0 4px} .sub{color:#999;font-size:13px;margin-bottom:16px}
.tabs button{background:#222;color:#ddd;border:1px solid #333;padding:6px 14px;border-radius:6px;cursor:pointer;margin-right:6px}
.tabs button.on{background:#eee;color:#111}
.fila{display:flex;gap:10px;overflow-x:auto;padding:14px 0}
.fila img{height:56vh;border-radius:8px;flex:none;cursor:zoom-in}
.fila.ig img{height:66vh}
.caixa{background:#18181c;border:1px solid #2a2a30;border-radius:8px;padding:14px;margin-top:10px;max-width:900px}
pre{white-space:pre-wrap;margin:0;font:14px/1.5 system-ui,sans-serif}
.copiar{float:right;background:#2d6cdf;color:#fff;border:0;border-radius:6px;padding:6px 12px;cursor:pointer}
.aviso{color:#f0b429;font-size:13px} a{color:#8ab4ff}
.card{display:inline-block;margin:0 14px 14px 0;text-decoration:none;color:#ddd;vertical-align:top}
.card img{height:260px;border-radius:6px;display:block} .card span{font-size:12px}
#zoom{position:fixed;inset:0;background:#000d;display:none;align-items:center;justify-content:center}
#zoom img{max-height:96vh;max-width:96vw}
"""


def galeria(nome, post):
    e = html.escape
    tt = "".join(f'<img src="slide_{i}.png" alt="slide {i}">' for i in range(1, 9))
    ig = "".join(f'<img src="vertical/slide_{i}.png" alt="slide {i}">' for i in range(1, 9))
    avisos = "".join(f'<div class="aviso">⚠ {e(a)}</div>' for a in post["avisos"])
    slides = "".join(f"<li>{e(s)}</li>" for s in post["slides"])
    return f"""<!DOCTYPE html><html lang="pt-br"><head><meta charset="utf-8"><title>{e(nome)}</title>
<style>{CSS}</style></head><body>
<h1>{e(nome)}</h1><div class="sub">{e(post['tipo'])} · {e(' → '.join(post['ordem']))} · <a href="../index.html">todos</a></div>
{avisos}
<div class="tabs"><button class="on" onclick="mostra('tt',this)">carrossel 1080×1350</button><button onclick="mostra('ig',this)">vertical 1080×1920</button></div>
<div class="fila" id="tt">{tt}</div><div class="fila ig" id="ig" style="display:none">{ig}</div>
<div class="caixa"><button class="copiar" onclick="copia()">copiar legenda</button><pre id="leg">{e(post['legenda_completa'])}</pre></div>
<div class="caixa"><b>slides</b><ol>{slides}</ol></div>
<div id="zoom" onclick="this.style.display='none'"><img></div>
<script>
function mostra(id,b){{for(const x of ['tt','ig'])document.getElementById(x).style.display=x==id?'flex':'none';
document.querySelectorAll('.tabs button').forEach(y=>y.classList.toggle('on',y==b));}}
function copia(){{navigator.clipboard.writeText(document.getElementById('leg').innerText);}}
document.querySelectorAll('.fila img').forEach(i=>i.onclick=()=>{{const z=document.getElementById('zoom');z.querySelector('img').src=i.src;z.style.display='flex';}});
</script></body></html>"""


def galeria_geral():
    e = html.escape
    pastas = sorted([p for p in PASTA_SAIDA.iterdir() if (p / "post.json").exists()], reverse=True)
    cards = "".join(f'<a class="card" href="{e(p.name)}/index.html"><img src="{e(p.name)}/slide_1.png"><span>{e(p.name)}</span></a>'
                    for p in pastas)
    (PASTA_SAIDA / "index.html").write_text(
        f'<!DOCTYPE html><html lang="pt-br"><head><meta charset="utf-8"><title>carrosséis</title><style>{CSS}</style></head>'
        f'<body><h1>carrosséis · infinita madrugada</h1><div class="sub">{len(pastas)} gerados</div>{cards}</body></html>',
        encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tipo", choices=list(ARTISTAS))
    ap.add_argument("-n", "--quantidade", type=int, default=1)
    ap.add_argument("--sem-ia", action="store_true", help="textos padrão da referência (sem Gemini)")
    ap.add_argument("--enviar", action="store_true", help="manda cada carrossel gerado por e-mail (veja enviar.py)")
    a = ap.parse_args()
    gerados = []

    PASTA_SAIDA.mkdir(exist_ok=True)
    artistas = prepara_artistas(a.tipo)
    hist = historico()
    for _ in range(a.quantidade):
        pasta, post = gera_um(a.tipo, artistas, hist, usar_ia=not a.sem_ia)
        HISTORICO.write_text(json.dumps(hist, ensure_ascii=False, indent=2), encoding="utf-8")
        gerados.append(pasta)
        print(f"\n✔ {pasta}")
        for s in post["slides"]:
            print("   ", s)
        for av in post["avisos"]:
            print("   ⚠", av)
    galeria_geral()
    print(f"\nGaleria: {PASTA_SAIDA / 'index.html'}")
    if a.enviar:
        import subprocess
        import sys
        for pasta in gerados:
            subprocess.run([sys.executable, str(Path(__file__).with_name("enviar.py")), "--pasta", pasta.name], check=False)


if __name__ == "__main__":
    main()
