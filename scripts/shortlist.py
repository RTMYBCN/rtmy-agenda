"""Paso 2 — Preselección de candidatos para validación humana.

Lee data/candidates/<lunes>.json, aplica el criterio de config/shortlist.json
y genera:
  data/shortlists/<lunes>.json   lista numerada (lo que se valida)
  data/shortlists/<lunes>.html   vista previa del email de validación

Puntuación (transparente, se guarda por evento en "motivos"):
  +2 categoría que no depende del idioma (música, danza, circo, fiestas, ferias)
  +0..3 distrito céntrico (ver puntos_distrito)
  +1 tiene enlace de venta de entradas
  +1 tiene imagen
  +1 cae en viernes, sábado o domingo
"""

import html
import json
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CFG = json.loads((ROOT / "config" / "shortlist.json").read_text(encoding="utf-8"))
SETTINGS = json.loads((ROOT / "config" / "settings.json").read_text(encoding="utf-8"))
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]


def week_start():
    if len(sys.argv) > 1:
        return date.fromisoformat(sys.argv[1])
    import os
    if os.environ.get("WEEK_START"):
        return date.fromisoformat(os.environ["WEEK_START"])
    if SETTINGS.get("week_start_override"):
        return date.fromisoformat(SETTINGS["week_start_override"])
    t = date.today()
    return t + timedelta(days=(7 - t.weekday()) or 7)


def grupo(e):
    """Tipo del evento. Si un espectáculo también está etiquetado como exposición, gana el espectáculo."""
    grupos = [CFG["categorias_agenda"][c] for c in e["categorias"] if c in CFG["categorias_agenda"]]
    no_expo = [g for g in grupos if g != "Exposiciones"]
    return (no_expo or grupos or [None])[0]


def toca_finde(e, ws):
    s, f = date.fromisoformat(e["inicio"]), date.fromisoformat(e["fin"])
    finde = [ws + timedelta(days=d) for d in (4, 5, 6)]
    return any(s <= d <= f for d in finde)


def puntuar(e, ws):
    motivos, p = [], 0
    if grupo(e) and grupo(e) != "Exposiciones":
        p += 2; motivos.append("categoría de agenda +2")
    d = CFG["puntos_distrito"].get(e.get("distrito") or "", 0)
    if d:
        p += d; motivos.append(f"{e['distrito']} +{d}")
    if any("entrades" in k.lower() or "reserv" in k.lower() for k in e["enlaces"]):
        p += 1; motivos.append("venta/reserva online +1")
    if e.get("imagen"):
        p += 1; motivos.append("con imagen +1")
    if toca_finde(e, ws):
        p += 1; motivos.append("fin de semana +1")
    return p, motivos


def elegibles(eventos, ws):
    excl = set(CFG["categorias_excluidas"])
    eventos_ok, expos = [], []
    for e in eventos:
        if excl & set(e["categorias"]) or not e["enlaces"] or not grupo(e):
            continue
        e = dict(e, grupo=grupo(e))
        e["puntos"], e["motivos"] = puntuar(e, ws)
        if e["grupo"] == "Exposiciones":
            if (e["nombre"] or "").lower().startswith("espectacle"):
                continue  # espectáculo mal etiquetado como exposición en la fuente
            if e["dias"] <= CFG["exposicion_duracion_max_dias"]:
                expos.append(e)
        elif e["dias"] <= CFG["duracion_max_dias"]:
            eventos_ok.append(e)
    return unir_repetidos(eventos_ok), unir_repetidos(expos)


def unir_repetidos(lista):
    """Un mismo espectáculo con varios pases (fechas o lugares) se muestra una sola vez."""
    por_nombre = {}
    for e in sorted(lista, key=lambda e: (-e["puntos"], e["inicio"])):
        k = " ".join((e["nombre"] or "").lower().split())
        if k not in por_nombre:
            por_nombre[k] = dict(e, pases=[])
        else:
            base = por_nombre[k]
            base["pases"].append({"inicio": e["inicio"], "lugar": e.get("lugar"), "id": e["id"]})
            base["inicio"], base["fin"] = min(base["inicio"], e["inicio"]), max(base["fin"], e["fin"])
    return list(por_nombre.values())


def elegir(lista, n, tope_cat=None):
    lista = sorted(lista, key=lambda e: (-e["puntos"], e["inicio"], e["nombre"] or ""))
    out, por_cat = [], {}
    for e in lista:
        if tope_cat and por_cat.get(e["grupo"], 0) >= tope_cat:
            continue
        out.append(e)
        por_cat[e["grupo"]] = por_cat.get(e["grupo"], 0) + 1
        if len(out) >= n:
            break
    return sorted(out, key=lambda e: (e["inicio"], e["nombre"] or ""))


def fecha(e):
    s, f = date.fromisoformat(e["inicio"]), date.fromisoformat(e["fin"])
    fmt = lambda d: f"{d.day} {MESES[d.month - 1]}"
    return fmt(s) if s == f else f"{fmt(s)} – {fmt(f)}"


def enlace(e):
    for pref in ("Web venda d'entrades", "Venda d'entrades", "Web", "Web inscripcions", "Informació i reserves"):
        if pref in e["enlaces"] and str(e["enlaces"][pref]).startswith("http"):
            return e["enlaces"][pref]
    for v in e["enlaces"].values():
        if str(v).startswith("http"):
            return v
    return None


def fila(n, e):
    url = enlace(e)
    nombre = html.escape(e["nombre"] or "")
    titulo = f'<a href="{html.escape(url)}">{nombre}</a>' if url else nombre
    precio = html.escape("; ".join(e["precios"])[:80]) or "—"
    lugar = html.escape(" · ".join(x for x in (e.get("lugar"), e.get("distrito")) if x))
    if e.get("pases"):
        lugar += f" <i>(+{len(e['pases'])} pase{'s' if len(e['pases']) > 1 else ''} más)</i>"
    return (f"<tr><td class=n>{n}</td><td><b>{titulo}</b><br><span class=m>{lugar}</span></td>"
            f"<td>{html.escape(fecha(e))}</td><td>{html.escape(e['grupo'])}</td><td>{precio}</td>"
            f"<td class=p title=\"{html.escape(', '.join(e['motivos']))}\">{e['puntos']}</td></tr>")


def render(ws, eventos, expos, stats):
    we = ws + timedelta(days=6)
    cab = "<tr><th>#</th><th>Evento · lugar</th><th>Fecha</th><th>Tipo</th><th>Precio</th><th>Pts</th></tr>"
    filas_ev = "".join(fila(i + 1, e) for i, e in enumerate(eventos))
    filas_ex = "".join(fila(len(eventos) + i + 1, e) for i, e in enumerate(expos))
    return f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">
<title>Agenda RTMY · preselección {ws}</title>
<style>
body{{font-family:-apple-system,Helvetica,Arial,sans-serif;color:#2b2420;max-width:900px;margin:24px auto;padding:0 16px}}
h1{{font-size:22px;margin:0 0 4px}} h2{{font-size:17px;margin:28px 0 8px}}
p.s{{color:#6b5f57;margin:0 0 16px}} table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{text-align:left;padding:8px 6px;border-bottom:1px solid #e8e0d8;vertical-align:top}}
th{{background:#f6f1ea;font-weight:600}} td.n{{font-weight:700;width:28px}} td.p{{text-align:center;color:#6b5f57}}
span.m{{color:#6b5f57;font-size:13px}} a{{color:#b5482b}}
.box{{background:#f6f1ea;border-radius:8px;padding:12px 16px;margin:16px 0;font-size:14px}}
</style></head><body>
<h1>Agenda de Barcelona · semana del {ws.day} al {we.day} de {MESES[we.month-1]}</h1>
<p class="s">Preselección automática para validar. Fuente: Open Data BCN (Ajuntament de Barcelona), CC BY 4.0.</p>
<div class="box"><b>Cómo validar:</b> marca en GitHub las casillas de los eventos que quieres publicar.
Los textos se traducirán y reescribirán en ES/EN al preparar las fichas.<br>
<b>Origen de la lista:</b> {stats['total']} eventos esa semana → {stats['elegibles']} cumplen el criterio → se muestran los {len(eventos)} con más puntos (máx. {CFG['max_por_categoria']} por tipo) + {len(expos)} exposiciones.</div>
<h2>Eventos de la semana</h2><table>{cab}{filas_ev}</table>
<h2>Exposiciones</h2><table>{cab}{filas_ex}</table>
<p class="s" style="margin-top:20px">Pasa el ratón por los puntos para ver por qué se ha elegido cada evento.</p>
</body></html>"""


def main():
    ws = week_start()
    src = ROOT / "data" / "candidates" / f"{ws}.json"
    eventos = json.loads(src.read_text(encoding="utf-8"))
    ok, ex = elegibles(eventos, ws)
    sel = elegir(ok, CFG["max_eventos"], CFG["max_por_categoria"])
    sel_ex = elegir(ex, CFG["max_exposiciones"])
    stats = {"total": len(eventos), "elegibles": len(ok) + len(ex)}
    out = ROOT / "data" / "shortlists"
    out.mkdir(parents=True, exist_ok=True)
    numerada = [dict(e, n=i + 1) for i, e in enumerate(sel + sel_ex)]
    (out / f"{ws}.json").write_text(json.dumps(
        {"semana": str(ws), "stats": stats, "eventos": numerada}, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / f"{ws}.html").write_text(render(ws, sel, sel_ex, stats), encoding="utf-8")
    Path("/tmp/week.txt").write_text(str(ws))
    print(f"{stats['total']} eventos → {len(ok)} elegibles + {len(ex)} expos → {len(sel)} + {len(sel_ex)} preseleccionados")


if __name__ == "__main__":
    main()
