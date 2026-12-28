"""Lee la respuesta de Leo al email de la agenda y la deja como comentario en el issue.

Se ejecuta en GitHub Actions (el buzón no es accesible desde las sesiones de Claude).
- IMAP de Hostinger: imap.hostinger.com, SSL 993, usuario info@ricetomeetyou.fun, contraseña SMTP_PASSWORD.
- Solo LEE: abre el buzón en modo lectura y no marca, mueve ni borra nada.
- Casa la respuesta con el correo enviado de ESA semana por su Message-ID (In-Reply-To / References),
  o, si viene de la página de selección (docs/elegir/<lunes>.html), por la etiqueta exacta
  "[rtmy-agenda:<lunes>]" del asunto. Así una lista de otra semana con los mismos números no cuenta.
- Solo cuenta lo recibido entre el envío real y el cierre del plazo (scripts/plazo.py).
- Elige la última respuesta VÁLIDA (scripts/seleccion.py). Si hay tokens ambiguos o fuera de rango,
  no publica una selección parcial: deja un comentario pidiendo aclaración (una sola vez).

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
from datetime import datetime, timezone
from email.header import decode_header, make_header
from email.utils import parsedate_to_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seleccion  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REPO = "RTMYBCN/rtmy-agenda"
USER = os.environ.get("SMTP_USER", "info@ricetomeetyou.fun")
PREFIX = "Selección recibida por email:"
ENVIO_TAG = "<!-- rtmy-agenda-envio: "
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


def primera_parte(cuerpo):
    """Texto de la respuesta antes del texto citado."""
    lineas = []
    for l in cuerpo.splitlines():
        if CORTES.match(l.strip()):
            break
        lineas.append(l)
    return "\n".join(lineas)


def registro_envio(comentarios):
    """Último registro de envío del issue (lo escribe notify.py al enviar el correo)."""
    reg = None
    for c in comentarios:
        body = c.get("body") or ""
        if body.startswith(ENVIO_TAG):
            reg = json.loads(body[len(ENVIO_TAG):].split(" -->", 1)[0])
    return reg


def _ids(valor):
    return set(re.findall(r"<[^<>\s]+>", valor or ""))


def elegir_respuesta(mensajes, registro, validos):
    """Función pura. mensajes: dicts {fecha (aware), dominio, refs (set de <msgid>), asunto, cuerpo}.

    Devuelve {"estado": "valida"|"ambiguo"|"sin_respuesta", ...} con la última respuesta válida
    dentro de la ventana [envío, cierre] que responde al correo de esta semana.
    """
    envio = datetime.strptime(registro["enviado"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    cierre = datetime.strptime(registro["cierre"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    msgid = registro["msgid"]
    etiqueta = f"[rtmy-agenda:{registro['semana']}]"
    mejor = None
    ultima_ambigua = None
    for m in mensajes:
        if msgid not in m["refs"] and etiqueta not in (m.get("asunto") or ""):
            continue                                    # otra lista/semana u otro correo
        if m["dominio"] not in PERMITIDOS:
            continue                                    # remitente no autorizado
        if not (envio <= m["fecha"] <= cierre):
            continue                                    # fuera de plazo
        r = seleccion.parsear(primera_parte(m["cuerpo"]), set(validos))
        if r["ok"]:
            if mejor is None or m["fecha"] > mejor["fecha"]:
                mejor = {"fecha": m["fecha"], "numeros": r["numeros"]}
        elif r["motivo"] != "sin números":
            if ultima_ambigua is None or m["fecha"] > ultima_ambigua["fecha"]:
                ultima_ambigua = {"fecha": m["fecha"], "motivo": r["motivo"],
                                  "tokens": r["ambiguos"] + r["fuera_de_rango"]}
    if mejor:
        return {"estado": "valida", **mejor}
    if ultima_ambigua:
        return {"estado": "ambiguo", **ultima_ambigua}
    return {"estado": "sin_respuesta"}


def leer_buzon(registro):
    """Lee los correos del buzón (solo lectura) que pueden ser respuesta al envío registrado."""
    imap = imaplib.IMAP4_SSL("imap.hostinger.com", 993)
    imap.login(USER, os.environ["SMTP_PASSWORD"])
    imap.select("INBOX", readonly=True)
    desde = datetime.strptime(registro["enviado"], "%Y-%m-%dT%H:%M:%SZ").strftime("%d-%b-%Y")
    _, data = imap.search(None, f'(SINCE "{desde}")')
    mensajes = []
    for num in data[0].split():
        _, raw = imap.fetch(num, "(BODY.PEEK[])")
        msg = email.message_from_bytes(raw[0][1])
        try:
            fecha = parsedate_to_datetime(msg.get("Date"))
        except Exception:
            continue
        if fecha.tzinfo is None:
            fecha = fecha.replace(tzinfo=timezone.utc)
        mensajes.append({
            "fecha": fecha,
            "dominio": email.utils.parseaddr(msg.get("From", ""))[1].lower().rsplit("@", 1)[-1],
            "refs": _ids(msg.get("In-Reply-To")) | _ids(msg.get("References")),
            "asunto": str(make_header(decode_header(msg.get("Subject", "")))),
            "cuerpo": texto_plano(msg),
        })
    imap.logout()
    return mensajes


def prueba():
    """Modo de prueba (MODO_PRUEBA=1): comprueba que llega el correo de docs/elegir/prueba.html.

    Busca en las últimas 48 h los correos con la etiqueta [rtmy-agenda:prueba] y aplica las mismas reglas
    (dominio permitido, parseo de números). Solo lee: no comenta ni publica nada. En el registro (público)
    escribe solo el dominio del remitente, la hora y los números leídos.
    """
    from datetime import timedelta
    ahora = datetime.now(timezone.utc)
    registro = {"semana": "prueba", "msgid": "<sin-msgid>",
                "enviado": (ahora - timedelta(hours=48)).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "cierre": ahora.strftime("%Y-%m-%dT%H:%M:%SZ")}
    validos = list(range(1, 100))
    mensajes = leer_buzon(registro)
    vistos = [m for m in mensajes if "[rtmy-agenda:prueba]" in (m.get("asunto") or "")]
    for m in vistos:
        r = seleccion.parsear(primera_parte(m["cuerpo"]), set(validos))
        print(json.dumps({"fecha": str(m["fecha"]), "dominio": m["dominio"],
                          "dominio_permitido": m["dominio"] in PERMITIDOS, "lectura": r}, ensure_ascii=False))
    res = elegir_respuesta(mensajes, registro, validos)
    print("PRUEBA:", len(vistos), "correo(s) con la etiqueta;", json.dumps({**res, "fecha": str(res.get("fecha", ""))}, ensure_ascii=False))


def main():
    if os.environ.get("MODO_PRUEBA") == "1":
        prueba(); return
    issues = json.loads(gh_api(f"repos/{REPO}/issues?labels=agenda-semanal&state=open&per_page=5"))
    issues = [i for i in issues if "pull_request" not in i]
    if not issues:
        print("No hay issue abierto de la agenda"); return
    issue = issues[0]
    comentarios = json.loads(gh_api(f"repos/{REPO}/issues/{issue['number']}/comments?per_page=100"))
    registro = registro_envio(comentarios)
    if not registro:
        print("El issue no tiene registro de envío del correo: nada que leer"); return
    semana = registro["semana"]
    validos = [e["n"] for e in json.loads((ROOT / "data" / "shortlists" / f"{semana}.json").read_text(encoding="utf-8"))["eventos"]]

    res = elegir_respuesta(leer_buzon(registro), registro, validos)
    print(json.dumps({**res, "fecha": str(res.get("fecha", ""))}, ensure_ascii=False))
    if res["estado"] == "sin_respuesta":
        return
    if res["estado"] == "valida":
        cuerpo = f"{PREFIX} {', '.join(map(str, res['numeros']))}"
    else:
        cuerpo = (f"Respuesta por email con datos a aclarar ({res['motivo']}): {', '.join(res['tokens'])}. "
                  "Responde solo con los números separados por comas o espacios, por ejemplo 17, 20, 25, 26. "
                  "Hasta entonces no se publica nada de esta semana.")
    if any((c.get("body") or "").strip() == cuerpo for c in comentarios):
        print("Ese resultado ya está en el issue"); return
    gh_api(f"repos/{REPO}/issues/{issue['number']}/comments", "-f", f"body={cuerpo}")
    print(cuerpo)


if __name__ == "__main__":
    main()
