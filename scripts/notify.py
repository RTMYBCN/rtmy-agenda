"""Avisos por email y lista de validación en GitHub.

Uso:
  python scripts/notify.py issue-body <lunes>        → escribe el cuerpo del issue en /tmp/issue.md
  python scripts/notify.py mail-shortlist <lunes> <url_issue>
  python scripts/notify.py mail-published

Email: SMTP de Hostinger (smtp.hostinger.com, SSL 465), usuario info@ricetomeetyou.fun,
contraseña en el secreto SMTP_PASSWORD. Destinatario: MAIL_TO (por defecto info@ricetomeetyou.fun).
"""
import html
import json
import os
import subprocess
import smtplib
import sys
from datetime import date, timedelta
from email.message import EmailMessage
from email.utils import make_msgid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
ROOT = Path(__file__).resolve().parent.parent
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
USER = os.environ.get("SMTP_USER", "info@ricetomeetyou.fun")
TO = os.environ.get("MAIL_TO", "info@ricetomeetyou.fun")
PAGE_ES = "https://www.ricetomeetyou.fun/esp/agenda-barcelona"
PAGE_EN = "https://www.ricetomeetyou.fun/eng/whats-on-barcelona"
MARK = "<!-- rtmy-agenda:{} -->"


def f(d):
    d = date.fromisoformat(d)
    return f"{DIAS[d.weekday()]} {d.day} {MESES[d.month - 1]}"


def rango(e):
    return f(e["inicio"]) if e["inicio"] == e["fin"] else f"{f(e['inicio'])} – {f(e['fin'])}"


def enlace(e):
    for k in ("Web venda d'entrades", "Venda d'entrades", "Web", "Web inscripcions", "Informació i reserves"):
        v = e.get("enlaces", {}).get(k)
        if v and str(v).startswith("http"):
            return v
    return None


def shortlist(week):
    return json.loads((ROOT / "data" / "shortlists" / f"{week}.json").read_text(encoding="utf-8"))


def send(subject, body_html, body_txt, msgid=None):
    """Envía el correo y devuelve el Message-ID (para casar la respuesta). None si no se envió."""
    pwd = os.environ.get("SMTP_PASSWORD")
    if not pwd:
        print("Sin SMTP_PASSWORD: no se envía email", file=sys.stderr)
        return None
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, f"Agenda RTMY <{USER}>", TO
    msg["Message-ID"] = msgid or make_msgid(domain="ricetomeetyou.fun")
    msg.set_content(body_txt)
    msg.add_alternative(body_html, subtype="html")
    with smtplib.SMTP_SSL("smtp.hostinger.com", 465, timeout=60) as s:
        s.login(USER, pwd)
        s.send_message(msg)
    print("Email enviado a", TO)
    return msg["Message-ID"]


def issue_body(week):
    d = shortlist(week)
    ws = date.fromisoformat(week); we = ws + timedelta(days=6)
    lines = [
        f"## Agenda de Barcelona · semana del {ws.day} {MESES[ws.month-1]} al {we.day} {MESES[we.month-1]}",
        "",
        "**Marca los eventos que quieres publicar** y deja el resto sin marcar. "
        "Si las casillas no te dejan marcar (por ejemplo, desde el móvil), escribe un **comentario solo con los números**, "
        "por ejemplo `1, 4, 7, 12`: el comentario manda sobre las casillas. "
        "El viernes por la mañana se comprueban, se hacen las fichas ES/EN y se publican. "
        "Lo que no se pueda verificar queda fuera.",
        "",
        f"Origen: {d['stats']['total']} eventos esa semana → {d['stats']['elegibles']} cumplen el criterio "
        "(sin teatro ni nada que dependa del idioma). Fuente: Open Data BCN, CC BY 4.0.",
        "",
    ]
    grupo = None
    for e in d["eventos"]:
        g = "Exposiciones" if e["grupo"] == "Exposiciones" else "Eventos de la semana"
        if g != grupo:
            lines += ["", f"### {g}", ""]
            grupo = g
        url = enlace(e)
        extra = f" (+{len(e['pases'])} pases más)" if e.get("pases") else ""
        precio = "; ".join(e["precios"])[:70] or "—"
        lugar = " · ".join(x for x in (e.get("lugar"), e.get("distrito")) if x)
        web = f" · [web]({url})" if url else ""
        lines.append(f"- [ ] **{e['n']}** · {e['nombre']} — {rango(e)} · {lugar}{extra} · {precio} · _{e['grupo']}_{web}")
    lines += ["", MARK.format(week)]
    Path("/tmp/issue.md").write_text("\n".join(lines), encoding="utf-8")
    print("/tmp/issue.md")


ENVIO_MARK = "<!-- rtmy-agenda-envio: {} -->"


def envio_registrado(week, comentarios):
    """Devuelve el registro de envío ya guardado en el issue para esta semana, o None (evita reenvíos)."""
    for c in reversed(comentarios):
        body = c.get("body") or ""
        if body.startswith("<!-- rtmy-agenda-envio: "):
            reg = json.loads(body.split(": ", 1)[1].split(" -->", 1)[0])
            if reg.get("semana") == week:
                return reg
    return None


def mail_shortlist(week, url, comentarios_issue=(), ahora=None):
    """Envía el correo con el plazo calculado desde el envío REAL. Devuelve el registro (o None si no envió)."""
    from datetime import datetime, timezone
    import plazo
    if envio_registrado(week, comentarios_issue):
        print("Ese envío ya está registrado: no se reenvía")
        return None
    envio = ahora or datetime.now(timezone.utc)
    limite = plazo.cierre(envio)
    limite_txt = f"{f(limite.date().isoformat())} a las {limite:%H:%M} (hora de Barcelona)"
    d = shortlist(week)
    ws = date.fromisoformat(week); we = ws + timedelta(days=6)
    filas = "".join(
        f"<li><b>{e['n']}</b> · {html.escape(e['nombre'] or '')} <span style='color:#7A6A63'>— {html.escape(rango(e))} · "
        f"{html.escape(e.get('lugar') or '')}</span></li>" for e in d["eventos"])
    subject = f"Agenda RTMY · elige los planes del {ws.day} al {we.day} {MESES[we.month-1]}"
    body = f"""<div style="font-family:Helvetica,Arial,sans-serif;color:#241512;max-width:640px">
<h2 style="color:#741C1C;margin:0 0 8px">Agenda de Barcelona · {ws.day}–{we.day} {MESES[we.month-1]}</h2>
<p>Hay <b>{len(d['eventos'])} propuestas</b> (de {d['stats']['total']} eventos de esa semana).</p>
<p><a href="{url}" style="display:inline-block;background:#741C1C;color:#fff;padding:12px 20px;border-radius:999px;text-decoration:none;font-weight:bold">Elegir eventos en GitHub</a></p>
<p><b>Desde el móvil, lo más fácil: responde a este email solo con los números</b> que quieres publicar, por ejemplo <b>1, 4, 7, 12</b>.</p>
<p style="color:#7A6A63">También puedes marcarlos en GitHub. Tienes hasta {limite_txt}. Lo que marques se comprueba, se traduce y se publica solo.</p>
<ol style="padding-left:18px;line-height:1.5">{filas}</ol></div>"""
    txt = f"Elige los eventos de la semana del {ws.day} al {we.day} {MESES[we.month-1]}: {url}\n"
    msgid = send(subject, body, txt)
    if msgid is None:
        return None
    return {"semana": week, "msgid": msgid.strip(), "enviado": envio.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "cierre": plazo.iso_utc(limite), "validos": [e["n"] for e in d["eventos"]]}


def mail_published():
    d = json.loads((ROOT / "docs" / "events.json").read_text(encoding="utf-8"))
    filas = "".join(f"<li>{html.escape(e['es']['titulo'])} <span style='color:#7A6A63'>— {html.escape(rango(e))}</span></li>" for e in d["eventos"])
    body = f"""<div style="font-family:Helvetica,Arial,sans-serif;color:#241512;max-width:640px">
<h2 style="color:#741C1C;margin:0 0 8px">Agenda publicada</h2>
<p>La agenda tiene ahora <b>{len(d['eventos'])} eventos</b>.</p>
<p><a href="{PAGE_ES}">Ver en castellano</a> · <a href="{PAGE_EN}">Ver en inglés</a></p>
<ul style="padding-left:18px;line-height:1.5">{filas}</ul></div>"""
    send(f"Agenda RTMY publicada · {len(d['eventos'])} eventos", body, f"Agenda publicada: {PAGE_ES}\n")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "issue-body":
        issue_body(sys.argv[2])
    elif cmd == "mail-shortlist":
        # Envía, y después deja en el issue el registro del envío (Message-ID, hora real y plazo).
        url = sys.argv[3]
        repo_path = url.split("github.com/", 1)[-1].rsplit("/issues/", 1)[0]
        num = url.rsplit("/", 1)[-1]
        comentarios = json.loads(subprocess.run(
            ["gh", "api", f"repos/{repo_path}/issues/{num}/comments?per_page=100"],
            check=True, capture_output=True, text=True).stdout)
        reg = mail_shortlist(sys.argv[2], url, comentarios)
        if reg:
            subprocess.run(["gh", "api", f"repos/{repo_path}/issues/{num}/comments", "-f",
                            "body=" + ENVIO_MARK.format(json.dumps(reg, ensure_ascii=False))], check=True)
            print(json.dumps(reg, ensure_ascii=False))
    elif cmd == "mail-published":
        mail_published()
