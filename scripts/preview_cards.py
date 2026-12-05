"""Vista previa de las fichas ES/EN de una semana (para validación, no es el diseño final de la web)."""
import html
import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MES_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
MES_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
ICONO = {"musica": "♪", "calle": "🥁", "fiestas": "✦", "exposicion": "▣"}
CAT = {"musica": ("Música", "Music"), "calle": ("En la calle", "Street"),
       "fiestas": ("Fiestas", "Festivities"), "exposicion": ("Exposición", "Exhibition")}


def rango(f, meses):
    s, e = date.fromisoformat(f["inicio"]), date.fromisoformat(f["fin"])
    a = f"{s.day} {meses[s.month - 1]}"
    return a if s == e else f"{a} – {e.day} {meses[e.month - 1]}"


def ficha(f, lang):
    t = f[lang]
    meses = MES_ES if lang == "es" else MES_EN
    cat = CAT[f["categoria"]][0 if lang == "es" else 1]
    cta = "Más info y entradas" if lang == "es" else "More info & tickets"
    return f"""<article class="card">
  <div class="ilu" aria-hidden="true">{ICONO[f['categoria']]}</div>
  <div class="body">
    <span class="cat">{html.escape(cat)}</span>
    <h3>{html.escape(t['titulo'])}</h3>
    <p class="meta"><b>{html.escape(rango(f, meses))}</b> · {html.escape(f['hora'][lang])}<br>{html.escape(f['lugar'][lang])} · {html.escape(f['precio'][lang])}</p>
    <p>{html.escape(t['descripcion'])}</p>
    <a href="{html.escape(f['url'])}">{cta} →</a>
  </div></article>"""


def main():
    week = sys.argv[1] if len(sys.argv) > 1 else "2026-12-14"
    d = json.loads((ROOT / "data" / "cards" / f"{week}.json").read_text(encoding="utf-8"))
    filas = []
    for f in d["fichas"]:
        v = f["verificacion"]
        badge = ('<span class="ok">✓ Verificada</span>' if v["estado"] == "ok"
                 else f'<span class="rev">⚠ Revisar: {html.escape(v["nota"])}</span>')
        filas.append(f"""<section><div class="hdr">#{f['n']} · {badge} <span class="src">Fuente: {html.escape(v['fuente'])}</span></div>
<div class="pair">{ficha(f, 'es')}{ficha(f, 'en')}</div></section>""")
    pend = "".join(f"<li><b>#{p['n']} {html.escape(p['nombre'])}</b> — {html.escape(p['motivo'])}</li>" for p in d["sin_verificar"])
    out = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Fichas agenda {week}</title>
<style>
body{{font-family:-apple-system,Helvetica,Arial,sans-serif;color:#2b2420;background:#fbf8f4;max-width:1100px;margin:24px auto;padding:0 16px}}
h1{{font-size:22px;margin:0 0 4px}} p.s{{color:#6b5f57;margin:0 0 20px}}
section{{margin:0 0 28px}} .hdr{{font-size:13px;margin-bottom:8px}} .src{{color:#8a7d73;margin-left:8px}}
.ok{{background:#e3f1e4;color:#22652a;padding:2px 8px;border-radius:10px}} .rev{{background:#fdf0d8;color:#8a5a00;padding:2px 8px;border-radius:10px}}
.pair{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}
.card{{background:#fff;border:1px solid #eadfd4;border-radius:12px;display:flex;overflow:hidden}}
.ilu{{flex:0 0 84px;background:#f3e6d6;display:flex;align-items:center;justify-content:center;font-size:34px;color:#b5482b}}
.body{{padding:14px 16px}} .cat{{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#b5482b}}
h3{{margin:4px 0 6px;font-size:17px}} .meta{{font-size:13px;color:#6b5f57;margin:0 0 8px}} .body p{{font-size:14px;line-height:1.45;margin:0 0 10px}}
a{{color:#b5482b;font-weight:600;font-size:14px;text-decoration:none}}
.box{{background:#fff;border:1px solid #eadfd4;border-radius:12px;padding:12px 18px;font-size:14px}}
@media(max-width:800px){{.pair{{grid-template-columns:1fr}}}}
</style></head><body>
<h1>Fichas de la agenda · semana del {week}</h1>
<p class="s">Vista previa de contenido (ES a la izquierda, EN a la derecha). El diseño final se hará con los tokens de marca RTMY. El icono sustituye a la ilustración por categoría. Datos: Open Data BCN (Ajuntament de Barcelona), CC BY 4.0, comprobados en webs oficiales.</p>
{''.join(filas)}
<h2 style="font-size:18px">Sin verificar (no se publicarían)</h2><div class="box"><ul>{pend}</ul></div>
</body></html>"""
    dest = ROOT / "data" / "cards" / f"{week}.html"
    dest.write_text(out, encoding="utf-8")
    print(dest)


if __name__ == "__main__":
    main()
