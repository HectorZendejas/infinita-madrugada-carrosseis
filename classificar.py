"""Classifica as fotos de cada artista com o Gemini (lendo a imagem), nas categorias:

  jovens  -> começo de carreira / bem jovens / foto antiga          => slide "tentou"
  show    -> no palco, ao vivo                                       => slide "conseguiu"
  premio  -> premiação, troféu, tapete vermelho                      => slide "conseguiu"
  veis    -> foto de divulgação recente / já consagrados, mais velhos => slide "conseguiu"
  outro   -> não serve (capa de disco, logo, texto, não é o artista) => não usada

O nome do arquivo manda mais que o Gemini: jovens*.jpg, show*.jpg, premio*.jpg, veis*.jpg,
tentou*.jpg, conseguiu*.jpg. O resultado fica no creditos.json ("categoria"); para corrigir,
edite lá ou renomeie o arquivo.

Uso:  python classificar.py nacional | internacional | <pasta>   [--refazer]
"""
import json
import os
import sys
from io import BytesIO

from config import ARTISTAS, GEMINI_MODELO_PADRAO, PASTA_ARTISTAS

CATEGORIAS = ("jovens", "show", "premio", "veis", "outro")
PREFIXOS = {"jovem": "jovens", "jovens": "jovens", "tentou": "jovens", "antiga": "jovens",
            "show": "show", "palco": "show", "aovivo": "show", "conseguiu": "show",
            "premio": "premio", "prêmio": "premio", "award": "premio",
            "veis": "veis", "velho": "veis", "atual": "veis"}

PROMPT = """esta foto deveria ser do artista/banda "{nome}".
classifique a foto em UMA categoria:
- "jovens": foto do começo da carreira, eles bem mais novos do que hoje, foto antiga de divulgação
- "show": tocando ao vivo, no palco
- "premio": premiação, segurando troféu, tapete vermelho, evento
- "veis": foto de divulgação mais recente, já consagrados / mais velhos (não é palco nem prêmio)
- "outro": não serve (capa de disco, logo, desenho, montagem com texto, muito escura/borrada, ou claramente não é esse artista)
{extra}responda só json: {{"categoria": "...", {campo_extra}"motivo": "até 8 palavras"}}"""

EXTRA_BANDA = """também diga QUEM aparece (campo "quem"):
- "banda": aparecem 2 ou mais integrantes da banda
- "lider": aparece só o integrante mais famoso, {lider}
- "outro": aparece só outro integrante (não o {lider})
- "incerto": não dá pra saber
"""


MODELOS_VISAO = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", GEMINI_MODELO_PADRAO]
_ESGOTADOS = set()


def categoria_pelo_nome(nome_arquivo):
    base = nome_arquivo.lower().split(".")[0]
    for p, c in PREFIXOS.items():
        if base.startswith(p):
            return c
    return None


def _gemini():
    from dotenv import load_dotenv
    from google import genai
    from google.genai import types
    from config import RAIZ
    load_dotenv(RAIZ / ".env")
    return genai.Client(api_key=os.environ["GEMINI_API_KEY"], http_options=types.HttpOptions(timeout=90_000))


def classifica_foto(cliente, caminho, artista):
    """Retorna (categoria, quem, motivo). quem só para banda com líder definido."""
    from google.genai import types
    from recorte import abre_imagem
    im = abre_imagem(caminho)
    im.thumbnail((768, 768))
    buf = BytesIO()
    im.save(buf, "JPEG", quality=85)
    parte = types.Part.from_bytes(data=buf.getvalue(), mime_type="image/jpeg")
    banda = bool(artista.get("lider")) and not artista.get("solo")
    texto = PROMPT.format(nome=artista["nome"],
                          extra=EXTRA_BANDA.format(lider=artista["lider"]) if banda else "",
                          campo_extra='"quem": "...", ' if banda else "")
    import time
    erro = None
    for modelo in MODELOS_VISAO:
        if modelo in _ESGOTADOS:
            continue
        for tentativa in range(3):
            try:
                r = cliente.models.generate_content(
                    model=modelo, contents=[parte, texto],
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0))
                d = json.loads(r.text)
                if d.get("categoria") in CATEGORIAS:
                    quem = d.get("quem") if banda and d.get("quem") in ("banda", "lider", "outro", "incerto") else None
                    return d["categoria"], quem, d.get("motivo", "")
            except Exception as e:
                erro = e
                if "404" in str(e) or "quota" in str(e).lower():
                    _ESGOTADOS.add(modelo)          # cota do dia acabou: pula esse modelo
                    break
                time.sleep(4 * (tentativa + 1))   # erro passageiro: espera e tenta de novo
    print(f"    ! não classificou {caminho.name}: {str(erro)[:200]}")
    return None, None, ""


def classifica_artista(artista, refazer=False):
    from gerar import fotos_da_pasta
    from wikimedia import carrega_creditos, salva_creditos
    pasta = PASTA_ARTISTAS / artista["pasta"]
    creditos = carrega_creditos(pasta)
    cliente = None
    mudou = False
    banda = bool(artista.get("lider")) and not artista.get("solo")
    for f in fotos_da_pasta(pasta):
        if categoria_pelo_nome(f.name):
            continue   # foto que vc nomeou: confia no nome
        info = creditos.setdefault(f.name, {})
        falta_quem = banda and not info.get("quem") and info.get("categoria") != "outro"
        if info.get("categoria") and not falta_quem and not refazer:
            continue
        cliente = cliente or _gemini()
        cat, quem, motivo = classifica_foto(cliente, f, artista)
        if cat:
            info["categoria"] = cat
            info["motivo"] = motivo
            if quem:
                info["quem"] = quem
            mudou = True
            print(f"  {artista['nome']}: {f.name} -> {cat}{' / ' + quem if quem else ''} ({motivo})")
    if mudou:
        salva_creditos(pasta, creditos)


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    alvo = args[0] if args else "nacional"
    for x in ARTISTAS.get(alvo) or [x for t in ARTISTAS.values() for x in t if x["pasta"] == alvo]:
        classifica_artista(x, refazer="--refazer" in sys.argv)
