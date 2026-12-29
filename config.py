"""Configuração do gerador de carrosséis da Infinita Madrugada."""
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
PASTA_ARTISTAS = RAIZ / "artistas"
PASTA_BANDA = RAIZ / "banda"
PASTA_SAIDA = RAIZ / "saida"
PASTA_FONTES = RAIZ / "fonts"
HISTORICO = PASTA_SAIDA / "historico.json"

NOME_BANDA = "Infinita Madrugada"

# Estrutura (8 slides): PARES artistas com 2 slides cada ("tentou" + "conseguiu"),
# 1 artista "e esses?" e o slide da banda.  3*2 + 1 + 1 = 8
PARES = 3

# Palavras no título de uma foto do Commons que indicam retrato (vai como "tentou");
# o resto do Commons é quase sempre show (vai como "conseguiu").
PALAVRAS_RETRATO = ("portrait", "retrato", "interview", "entrevista", "award", "premiere", "red carpet",
                    "backstage", "press", "promo", "headshot", "festival de cinema", "photocall")

# Formatos de saída: nome -> (largura, altura, margem de baixo protegida pela UI do app)
FORMATOS = {
    "principal": (1080, 1350, 150),   # 4:5, formato principal do carrossel (raiz da pasta)
    "vertical": (1080, 1920, 430),    # 9:16, cópia em vertical/ (tela cheia do tiktok)
}

# Cada artista: nome exibido no slide, pasta em artistas/, o item no Wikidata (QID, identifica
# o artista sem confusão com homônimos), se é solo (o texto usa "ele") ou banda ("esses"),
# apelidos aceitos em fotos de subcategorias, e (bandas) o "lider": o integrante mais famoso.
# Em banda, só vale foto com 2+ integrantes ou do líder sozinho; outro integrante sozinho não entra.
ARTISTAS = {
    "internacional": [
        {"nome": "Arctic Monkeys", "pasta": "arctic_monkeys", "qid": "Q170599", "solo": False,
         "lider": "Alex Turner (vocalista)", "apelidos": ["alex turner"],
         "lider_chaves": ["alex turner", "turner"], "outros": ["helders", "jamie cook", "o'malley", "omalley"]},
        {"nome": "Tame Impala", "pasta": "tame_impala", "qid": "Q9619", "solo": True,
         "so_ele": True,   # só fotos do Kevin Parker sozinho (nada da banda de apoio)
         "apelidos": ["kevin parker"]},
        {"nome": "The Strokes", "pasta": "the_strokes", "qid": "Q211583", "solo": False,
         "lider": "Julian Casablancas (vocalista)", "apelidos": ["strokes", "julian casablancas"],
         "lider_chaves": ["casablancas"], "outros": ["hammond", "valensi", "fraiture", "moretti"]},
        {"nome": "The Neighbourhood", "pasta": "the_neighbourhood", "qid": "Q7753383", "solo": False,
         "lider": "Jesse Rutherford (vocalista)", "apelidos": ["neighbourhood", "jesse rutherford"],
         "lider_chaves": ["rutherford"], "outros": ["zach abels", "mikey margott", "brandon fried", "jeremy freedman"]},
        {"nome": "Bad Bunny", "pasta": "bad_bunny", "qid": "Q44333953", "solo": True},
        {"nome": "Mac DeMarco", "pasta": "mac_demarco", "qid": "Q14517", "solo": True},
    ],
    "nacional": [
        {"nome": "Rubel", "pasta": "rubel", "qid": "Q60999582", "solo": True},
        {"nome": "Tim Bernardes", "pasta": "tim_bernardes", "qid": "Q107436170", "solo": True},
        {"nome": "Charlie Brown Jr.", "pasta": "charlie_brown_jr", "qid": "Q1066845", "solo": False,
         "lider": "Chorão (vocalista)", "apelidos": ["charlie brown", "chorão", "chorao", "cbjr"],
         "lider_chaves": ["chorão", "chorao"],
         "outros": ["marcão", "marcao", "castanho", "champignon", "pelado", "graveto", "heitor", "pinguim"]},
        {"nome": "Terno Rei", "pasta": "terno_rei", "qid": "Q106548053", "solo": False,
         "lider": "Ale Sater (vocalista)", "lider_chaves": ["sater"]},
        {"nome": "Los Hermanos", "pasta": "los_hermanos", "qid": "Q1428929", "solo": False,
         "lider": "Marcelo Camelo ou Rodrigo Amarante (vocalistas)", "lider_chaves": ["camelo", "amarante"],
         "outros": ["medina", "barba", "laplan"]},
        {"nome": "Cícero", "pasta": "cicero", "qid": "Q10263173", "solo": True},
    ],
}

# Licenças aceitas (prefixos do LicenseShortName do Commons)
LICENCAS_OK = ("cc by", "cc-by", "cc0", "public domain", "pd", "cc by-sa", "cc-by-sa")

# Gemini
GEMINI_MODELO_PADRAO = "gemini-3.5-flash"     # troque no .env com GEMINI_MODEL=...
GEMINI_MODELOS_RESERVA = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite"]
