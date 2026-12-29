"""Envia carrosséis por e-mail (Gmail): 1 e-mail por carrossel, com os 8 slides em anexo
(JPG alta qualidade, na ordem) e a legenda pronta para copiar no corpo.

Configuração no .env:
  EMAIL_REMETENTE=seu.email@gmail.com
  EMAIL_SENHA_APP=xxxx xxxx xxxx xxxx     (senha de app do Google, não a senha normal)
  EMAIL_DESTINO=amigo@gmail.com           (vários: separe por vírgula)

Uso:
  python enviar.py                  -> envia todos os carrosséis ainda não enviados
  python enviar.py -n 1             -> envia só 1 (o mais antigo não enviado) — bom para agendar 1 por dia
  python enviar.py --pasta 2026-12-23_nacional_3   -> envia um específico (mesmo se já foi)
  python enviar.py --vertical       -> manda a versão 1080x1920 em vez da 1080x1350 (padrão)
  python enviar.py --teste          -> mostra o que seria enviado, sem enviar

Os já enviados ficam em saida/enviados.json (não manda repetido).
"""
import argparse
import json
import os
import smtplib
from datetime import datetime
from email.message import EmailMessage
from io import BytesIO

from dotenv import load_dotenv
from PIL import Image

from config import PASTA_SAIDA, RAIZ

load_dotenv(RAIZ / ".env")
ENVIADOS = PASTA_SAIDA / "enviados.json"


def carrega_enviados():
    return json.loads(ENVIADOS.read_text(encoding="utf-8")) if ENVIADOS.exists() else {}


def _registros(enviados, pasta):
    r = enviados.get(pasta, [])
    return [r] if isinstance(r, dict) else r


def ja_enviado(enviados, pasta, destinos):
    return any(set(destinos) <= set(x.get("para", [])) for x in _registros(enviados, pasta))


def pendentes(enviados, destinos):
    def ordem(p):   # nacional antes de internacional, e 2 antes de 10
        data, tipo, n = (p.name.split("_") + ["", "", ""])[:3]
        return (data, tipo != "nacional", tipo, int(n) if n.isdigit() else 0)
    pastas = sorted((p for p in PASTA_SAIDA.iterdir() if (p / "post.json").exists() and "rascunho" not in p.name),
                    key=ordem)
    return [p for p in pastas if not ja_enviado(enviados, p.name, destinos)]


def monta_email(pasta, remetente, destinos, vertical=False):
    post = json.loads((pasta / "post.json").read_text(encoding="utf-8"))
    origem = pasta / "vertical" if vertical else pasta
    formato = "vertical 1080x1920" if vertical else "carrossel 1080x1350"

    msg = EmailMessage()
    msg["From"] = remetente
    msg["To"] = ", ".join(destinos)
    num = pasta.name.rsplit("_", 1)[-1]
    num = f"{int(num):02d}" if num.isdigit() else num
    codigo = f"{post['tipo']}_{num}"          # ex.: nacional_07 (= pasta saida/<data>_nacional_7)
    msg["Subject"] = f"[{post['tipo']} {num}] {' / '.join(post['ordem'])} · carrossel infinita madrugada"
    slides = "\n".join(f"  {i}. {s.split(' | ')[1]}  ({s.split(' | ')[0]})" for i, s in enumerate(post["slides"], 1))
    msg.set_content(
        f"carrossel {codigo.replace('_', ' ')} ({formato}) — 8 imagens em anexo, já na ordem "
        f"({codigo}_slide_1 ... {codigo}_slide_8).\n"
        f"no computador: baixe o {codigo}.zip e extraia — vira a pasta {codigo}/ com os slides e a legenda.\n\n"
        f"===== LEGENDA (copiar e colar) =====\n\n{post['legenda_completa']}\n\n"
        f"===== slides =====\n{slides}\n"
    )
    import zipfile
    total = 0
    zbuf = BytesIO()
    with zipfile.ZipFile(zbuf, "w", zipfile.ZIP_STORED) as z:
        for i in range(1, 9):
            im = Image.open(origem / f"slide_{i}.png").convert("RGB")
            buf = BytesIO()
            im.save(buf, "JPEG", quality=93, subsampling=0, optimize=True)
            total += buf.tell()
            nome = f"{codigo}_slide_{i}.jpg"
            msg.add_attachment(buf.getvalue(), maintype="image", subtype="jpeg", filename=nome)
            z.writestr(f"{codigo}/{nome}", buf.getvalue())
        z.writestr(f"{codigo}/legenda.txt", post["legenda_completa"])
    total += zbuf.tell()
    msg.add_attachment(zbuf.getvalue(), maintype="application", subtype="zip", filename=f"{codigo}.zip")
    return msg, total


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-n", type=int, default=None, help="quantos enviar (padrão: todos os pendentes)")
    ap.add_argument("--pasta", help="nome da pasta em saida/ para enviar")
    ap.add_argument("--vertical", action="store_true", help="manda a versão 1080x1920")
    ap.add_argument("--teste", action="store_true", help="não envia, só mostra")
    ap.add_argument("--para", help="destinatário(s) só desta vez, no lugar do EMAIL_DESTINO (separe por vírgula)")
    a = ap.parse_args()

    remetente = os.environ.get("EMAIL_REMETENTE", "").strip()
    senha = os.environ.get("EMAIL_SENHA_APP", "").replace(" ", "").strip()
    destinos = [d.strip() for d in (a.para or os.environ.get("EMAIL_DESTINO", "")).split(",") if d.strip()]
    if not destinos or (not a.teste and (not remetente or not senha)):
        raise SystemExit("Configure EMAIL_REMETENTE, EMAIL_SENHA_APP e EMAIL_DESTINO no .env (veja o topo deste arquivo).")

    enviados = carrega_enviados()
    if a.pasta:
        fila = [PASTA_SAIDA / a.pasta]
    else:
        fila = pendentes(enviados, destinos)
        if a.n:
            fila = fila[:a.n]
    if not fila:
        print("Nada novo para enviar.")
        return

    import time

    def manda(msg):
        """Uma conexão por e-mail (anexos grandes derrubam conexões longas); tenta de novo se cair."""
        for tentativa in range(4):
            try:
                with smtplib.SMTP("smtp.gmail.com", 587, timeout=300) as smtp:
                    smtp.starttls()
                    smtp.login(remetente, senha)
                    smtp.send_message(msg)
                return
            except (smtplib.SMTPServerDisconnected, smtplib.SMTPDataError, TimeoutError, OSError) as e:
                if isinstance(e, smtplib.SMTPAuthenticationError) or tentativa == 3:
                    raise
                print(f"   (conexão caiu: {e}; tentando de novo em {20 * (tentativa + 1)}s)")
                time.sleep(20 * (tentativa + 1))

    falhas = []
    for pasta in fila:
        msg, total = monta_email(pasta, remetente or "(remetente)", destinos, a.vertical)
        if a.teste:
            print(f"[teste] {pasta.name} -> {', '.join(destinos)}  ({total / 1e6:.1f} MB)  assunto: {msg['Subject']}")
            continue
        try:
            manda(msg)
        except Exception as e:
            falhas.append(pasta.name)
            print(f"✘ falhou {pasta.name}: {e}")
            continue
        enviados[pasta.name] = _registros(enviados, pasta.name) + [
            {"para": destinos, "quando": datetime.now().isoformat(timespec="seconds"),
             "formato": "vertical" if a.vertical else "1080x1350"}]
        ENVIADOS.write_text(json.dumps(enviados, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"✔ enviado {pasta.name} -> {', '.join(destinos)} ({total / 1e6:.1f} MB)")
        time.sleep(3)
    if falhas:
        raise SystemExit(f"{len(falhas)} não foram: {', '.join(falhas)} — rode de novo para tentar só esses.")


if __name__ == "__main__":
    main()
