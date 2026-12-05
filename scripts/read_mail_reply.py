"""Lee la respuesta de Leo al email de la agenda y la deja como comentario en el issue.

Se ejecuta en GitHub Actions (el buzón no es accesible desde las sesiones de Claude).
- IMAP de Hostinger: imap.hostinger.com, SSL 993, usuario info@ricetomeetyou.fun, contraseña SMTP_PASSWORD.
- Solo LEE: abre el buzón en modo lectura y no marca, mueve ni borra nada.
- Busca respuestas ("Re:") al asunto "Agenda RTMY · elige los planes..." recibidas desde que se abrió el issue,
  toma la más reciente y extrae los números de su primera parte (antes del texto citado).
- Publica en el issue un comentario "Selección recibida por email: 1, 4, 7".
Uso: python scripts/read_mail_reply.py   (necesita SMTP_PASSWORD y GH_TOKEN en el entorno)
"""
import email
import email.utils
import imaplib
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime

REPO = "RTMYBCN/rtmy-agenda"
USER = os.environ.get("SMTP_USER", "info@ricetomeetyou.fun")
PREFIX = "Selección recibida por email:"
# Solo se aceptan respuestas enviadas desde estos dominios (separados por comas en MAIL_ALLOWED_DOMAINS)
PERMITIDOS = {d.strip().lower() for d in os.environ.get("MAIL_ALLOWED_DOMAINS", "ricetomeetyou.fun").split(",") if d.strip()}
CORTES = re.compile(r"^(>|El .+ escribió:|On .+ wrote:|-----|De: |From: |Enviado desde|Sent from)", re.I)


def gh_api(*args):
    return subprocess.run(["gh", "api", *args], check=True, capture_output=True, text=True).stdout


def texto_plano(msg):
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_type() == "text/plain":
            return part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
    for part in msg.walk() if msg.is_multipart() else [msg]:
        if part.get_content_type() == "text/html":
            html = part.get_payload(decode=True).decode(part.get_content_charset() or "utf-8", "replace")
            return re.sub(r"<[^>]+>", "\n", html)
    return ""


def numeros_de_respuesta(cuerpo):
    lineas = []
    for l in cuerpo.splitlines():
        if CORTES.match(l.strip()):
            break
        lineas.append(l)
    nums = re.findall(r"\b\d{1,3}\b", " ".join(lineas))
    return sorted({int(n) for n in nums})


def main():
    issues = json.loads(gh_api(f"repos/{REPO}/issues?labels=agenda-semanal&state=open&per_page=5"))
    issues = [i for i in issues if "pull_request" not in i]
    if not issues:
        print("No hay issue abierto de la agenda"); return
    issue = issues[0]
    abierto = datetime.fromisoformat(issue["created_at"].replace("Z", "+00:00"))

    imap = imaplib.IMAP4_SSL("imap.hostinger.com", 993)
    imap.login(USER, os.environ["SMTP_PASSWORD"])
    imap.select("INBOX", readonly=True)
    desde = abierto.strftime("%d-%b-%Y")
    _, data = imap.search(None, f'(SINCE "{desde}")')
    mejor = None
    for num in data[0].split():
        _, raw = imap.fetch(num, "(BODY.PEEK[])")
        msg = email.message_from_bytes(raw[0][1])
        asunto = str(make_header(decode_header(msg.get("Subject", ""))))
        if not re.match(r"^\s*(re|rv|aw)\s*:", asunto, re.I) or "Agenda RTMY" not in asunto:
            continue
        try:
            fecha = parsedate_to_datetime(msg.get("Date"))
        except Exception:
            continue
        if fecha < abierto:
            continue
        remitente = email.utils.parseaddr(msg.get("From", ""))[1].lower()
        dominio = remitente.rsplit("@", 1)[-1]
        if dominio not in PERMITIDOS:
            print(f"Ignorada respuesta de un remitente no autorizado ({dominio})")
            continue
        nums = numeros_de_respuesta(texto_plano(msg))
        if nums and (mejor is None or fecha > mejor[0]):
            mejor = (fecha, nums)
            print(f"Respuesta válida de …@{dominio} ({fecha:%d/%m %H:%M})")
    imap.logout()

    if not mejor:
        print("No hay respuesta por email con números"); return
    cuerpo = f"{PREFIX} {', '.join(map(str, mejor[1]))}"
    comentarios = json.loads(gh_api(f"repos/{REPO}/issues/{issue['number']}/comments?per_page=100"))
    if any((c.get("body") or "").strip() == cuerpo for c in comentarios):
        print("Esa selección ya está en el issue"); return
    gh_api(f"repos/{REPO}/issues/{issue['number']}/comments", "-f", f"body={cuerpo}")
    print(cuerpo)


if __name__ == "__main__":
    main()
