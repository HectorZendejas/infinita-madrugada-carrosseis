"""Textos do carrossel (Gemini), no formato da referência.

Ordem das frases (8):
  1 tentou A · 2 conseguiu A (print do spotify) · 3 tentou B · 4 conseguiu B · 5 tentou C · 6 conseguiu C
  7 banda: "estamos na nossa vez de tentar" · 8 banda chamando: "segue a gnt e dá uma chance pro nosso som? <3"
"""
import json
import os
import random
import re
import unicodedata

from dotenv import load_dotenv

from config import GEMINI_MODELO_PADRAO, GEMINI_MODELOS_RESERVA, NOME_BANDA, RAIZ

load_dotenv(RAIZ / ".env")

PROMPT = """vc escreve os textos de um carrossel de tiktok/instagram da {banda}, banda de rock alternativo de fortaleza.
o carrossel mostra artistas que "tentaram" e "conseguiram" (o slide do "conseguiu" é o print do perfil deles no
spotify com milhões de ouvintes), e no fim a banda dizendo que agora é a vez dela e chamando o povo pra ouvir.

textos de um post da banda que funcionou, um por slide:
"esses caras tentaram" (foto antiga dos strokes) / "e conseguiram" (print do spotify dos strokes) /
"ele também tentou" (foto do kevin parker) / "e também conseguiu" (print do spotify do tame impala) /
"estamos na nossa vez de tentar" (foto da banda) / "segue a gnt e da uma chance pro nosso som? <3" (foto da banda num show)
legenda daquele post: "☝️🎧 #strokes #thestrokes #tameimpala #arcticmonkeys"

agora escreva 8 frases, nesta ordem:
1. {a1}: frase de "tentou/tentaram"
2. {a1}: frase de "conseguiu/conseguiram"
3. {a2}: frase de "tentou/tentaram"
4. {a2}: frase de "conseguiu/conseguiram"
5. {a3}: frase de "tentou/tentaram"
6. {a3}: frase de "conseguiu/conseguiram"
7. a {banda}: agora é a vez dela de tentar (tipo "estamos na nossa vez de tentar")
8. a {banda} chamando quem tá vendo, de um jeito fofo e direto (tipo "segue a gnt e dá uma chance pro nosso som? <3")

regras:
- as frases 1, 3 e 5 TÊM que conter uma forma de "tentar" (tentou, tentaram...).
- as frases 2, 4 e 6 TÊM que conter uma forma de "conseguir" (conseguiu, conseguiram...).
- a frase 7 TEM que conter "tentar" e falar da gente ("nossa vez", "a gente").
- a frase 8 é um convite: seguir a banda e/ou dar uma chance / ouvir o som. pode terminar com "? <3" ou "<3".
  até 11 palavras. pode usar "gnt". NUNCA fala de link nem de bio.
- concordância: artista solo = "ele/esse"; banda = "eles/esses/esses caras". cada artista vem marcado (solo) ou (banda).
- encadeie como na referência: a partir do 2º artista use "também" ("ele também tentou", "e também conseguiram").
- frases 1 a 7 curtíssimas: 2 a 7 palavras. tudo minúsculo. sem emoji. sem ponto final. sem nome de artista.
- tom íntimo e informal, "vc" (nunca "você"), acentos certinho.
- NÃO invente fatos (nada de carreira, datas, números, prêmios, história, "primeiro", "depois", "de novo")
  e NÃO diga nem insinue que os artistas conhecem, indicam ou ouviram a {banda}.
- varie em relação a carrosséis anteriores, mas sem fugir do formato. frases 8 já usadas: {usados}

legenda: 1 linha curta, minúscula, 1-2 emojis, no espírito de "☝️🎧". sem hashtags dentro.
hashtags: 10 a 15, sem "#", minúsculas, sem espaço: os 3 artistas (variações tipo "strokes" e "thestrokes"),
gêneros ({genero}), descoberta de música, e "infinitamadrugada". nada de artista que não está no carrossel.

responda SÓ com json:
{{"frases": ["...", "...", "...", "...", "...", "...", "...", "..."], "legenda": "...", "hashtags": ["..."]}}
"""

PROIBIDO = re.compile(r"\b(link|bio|primeiro|depois|de novo)\b", re.I)

VEZ = ["estamos na nossa vez de tentar", "agora é a nossa vez de tentar", "chegou a nossa vez de tentar",
       "agora é a gente tentando", "agora quem tá tentando é a gente"]
CHAMADAS = ["segue a gnt e dá uma chance pro nosso som? <3", "dá uma chance pro nosso som? <3",
            "segue a gnt e escuta a gente? <3", "bora dar uma chance pro nosso som? <3",
            "se curtiu, segue a gnt e escuta nosso som <3"]
INICIOS_VEZ = ("estamos", "agora", "chegou", "e agora", "é a nossa", "a gente", "e a gente")


def _cliente():
    from google import genai
    from google.genai import types
    chave = os.environ.get("GEMINI_API_KEY")
    if not chave:
        raise SystemExit("GEMINI_API_KEY não encontrada no .env")
    return genai.Client(api_key=chave, http_options=types.HttpOptions(timeout=90_000))


def _limpa(s):
    s = (s or "").strip().strip('"').strip()
    s = re.sub(r"(?<!<3)[.!]+$", "", s)
    return s.lower()


def _rotulo(a):
    return f"{a['nome']} ({'solo' if a.get('solo') else 'banda'})"


def textos_padrao(pares):
    """Textos fixos da referência, com concordância certa. Usados se o Gemini falhar."""
    frases = []
    for i, a in enumerate(pares):
        solo = a.get("solo")
        if i == 0:
            frases += ["ele tentou" if solo else "esses caras tentaram", "e conseguiu" if solo else "e conseguiram"]
        else:
            frases += ["ele também tentou" if solo else "esses também tentaram",
                       "e também conseguiu" if solo else "e também conseguiram"]
    return frases + [VEZ[0], CHAMADAS[0]]


def _corrige_finais(frases):
    """Slides 7 e 8 só aceitam formas boas; se o Gemini errar, troca por uma da lista."""
    f7, f8 = frases[6], frases[7]
    if not (f7.startswith(INICIOS_VEZ) and "tent" in f7):
        frases[6] = random.choice(VEZ)
    convite = any(k in f8 for k in ("segue", "chance", "escuta", "ouve", "ouvir", "som"))
    if not convite or PROIBIDO.search(f8) or len(f8.split()) > 12:
        frases[7] = random.choice(CHAMADAS)
    return frases


def _valida(frases):
    if len(frases) != 8:
        return "precisa de 8 frases"
    for i in (0, 2, 4):
        if "tent" not in frases[i]:
            return f"frase {i + 1} sem 'tentar'"
    for i in (1, 3, 5):
        if "consegu" not in frases[i]:
            return f"frase {i + 1} sem 'conseguir'"
    if any(PROIBIDO.search(f) for f in frases):
        return "palavra proibida"
    if any(len(f.split()) > 8 for f in frases[:7]):
        return "frase longa demais"
    return None


def _tag(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9_]", "", s.lower())


def _hashtags(lista, artistas):
    tags = []
    for h in lista:
        h = _tag(h)
        if h and h not in tags:
            tags.append(h)
    if "infinitamadrugada" not in tags:
        tags.insert(0, "infinitamadrugada")
    for a in artistas:   # garante a tag de cada artista
        t = _tag(a["nome"])
        if t not in tags:
            tags.append(t)
    return tags[:15]


def gera_textos(pares, tipo, usados=(), usar_ia=True, tentativas=3):
    padrao = {"frases": textos_padrao(pares), "legenda": "☝️🎧",
              "hashtags": _hashtags([], pares), "modelo": "padrão"}
    if not usar_ia:
        return padrao

    from google.genai import types
    genero = "indie, rock alternativo, psicodelia" if tipo == "internacional" else \
        "rock nacional, indie brasileiro, mpb alternativa"
    prompt = PROMPT.format(banda=NOME_BANDA.lower(), a1=_rotulo(pares[0]), a2=_rotulo(pares[1]),
                           a3=_rotulo(pares[2]), genero=genero,
                           usados=json.dumps(list(usados)[-15:], ensure_ascii=False))
    cliente = _cliente()
    modelos = [os.environ.get("GEMINI_MODEL", GEMINI_MODELO_PADRAO)] + GEMINI_MODELOS_RESERVA
    erro = None
    for modelo in modelos:
        for _ in range(tentativas):
            try:
                r = cliente.models.generate_content(
                    model=modelo, contents=prompt,
                    config=types.GenerateContentConfig(response_mime_type="application/json", temperature=1.0))
                d = json.loads(r.text)
                frases = [_limpa(f) for f in d.get("frases", [])]
                if len(frases) == 8:
                    frases = _corrige_finais(frases)
                erro = _valida(frases)
                if erro:
                    continue
                return {"frases": frases, "legenda": (d.get("legenda") or "☝️🎧").strip().lower(),
                        "hashtags": _hashtags(d.get("hashtags", []), pares), "modelo": modelo}
            except Exception as e:
                erro = e
                if "not found" in str(e).lower() or "404" in str(e) or "quota" in str(e).lower():
                    break   # modelo indisponível ou cota esgotada: tenta o próximo
    print(f"  ⚠ Gemini não gerou textos válidos ({erro}); usando os textos padrão da referência")
    return padrao
