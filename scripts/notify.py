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
import smtplib
import sys
from datetime import date, timedelta
from email.message import EmailMessage
from pathlib import Path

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


def send(subject, body_html, body_txt):
    pwd = os.environ.get("SMTP_PASSWORD")
    if not pwd:
        print("Sin SMTP_PASSWORD: no se envía email", file=sys.stderr)
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, f"Agenda RTMY <{USER}>", TO
    msg.set_content(body_txt)
    msg.add_alternative(body_html, subtype="html")
    with smtplib.SMTP_SSL("smtp.hostinger.com", 465, timeout=60) as s:
        s.login(USER, pwd)
        s.send_message(msg)
    print("Email enviado a", TO)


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


def mail_shortlist(week, url):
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
<p style="color:#7A6A63">También puedes marcarlos en GitHub. Tienes hasta el viernes a las 08:00. Lo que marques se comprueba, se traduce y se publica solo.</p>
<ol style="padding-left:18px;line-height:1.5">{filas}</ol></div>"""
    txt = f"Elige los eventos de la semana del {ws.day} al {we.day} {MESES[we.month-1]}: {url}\n"
    send(subject, body, txt)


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
        mail_shortlist(sys.argv[2], sys.argv[3])
    elif cmd == "mail-published":
        mail_published()
