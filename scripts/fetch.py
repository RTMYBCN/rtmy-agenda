"""Paso 1 — Descarga la agenda de Open Data BCN y filtra la semana objetivo.

Solo usa la librería estándar de Python. Fase de prueba: además de los
candidatos, guarda el esquema de campos y unos registros de muestra para
poder ajustar el filtrado con datos reales.

Salidas (en data/):
  schema/<dataset>.json          campos detectados + 3 registros de muestra
  candidates/<AAAA-MM-DD>.json   eventos que se solapan con la semana objetivo
  candidates/<AAAA-MM-DD>-resumen.json  recuento por dataset
"""

import json
import os
import re
import sys
import urllib.request
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CONFIG = json.loads((ROOT / "config" / "settings.json").read_text(encoding="utf-8"))

CKAN = "https://opendata-ajuntament.barcelona.cat/data/api/3/action/package_show?id="
UA = {"User-Agent": "rtmy-agenda/0.1 (+https://ricetomeetyou.fun)"}
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}")


TOKEN = os.environ.get("OPENDATA_BCN_TOKEN", "").strip()


def get(url, timeout=300):
    headers = dict(UA)
    if TOKEN:
        # Método oficial de Open Data BCN: token de usuario en la cabecera Authorization
        headers["Authorization"] = TOKEN
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def target_week():
    override = os.environ.get("WEEK_START") or CONFIG.get("week_start_override")
    if override:
        start = date.fromisoformat(override)
    else:
        today = date.today()
        start = today + timedelta(days=(7 - today.weekday()) or 7)  # próximo lunes
    return start, start + timedelta(days=6)


DATASTORE = "https://opendata-ajuntament.barcelona.cat/data/api/3/action/datastore_search?limit=1000&resource_id="


def datastore_all(resource_id):
    """API CKAN oficial del portal (datastore_search), paginada de 1000 en 1000."""
    recs, offset, total = [], 0, None
    while True:
        page = json.loads(get(f"{DATASTORE}{resource_id}&offset={offset}", timeout=120))
        result = page["result"]
        total = result.get("total", total)
        batch = result.get("records", [])
        recs.extend(batch)
        offset += len(batch)
        if not batch or (total is not None and offset >= total):
            return recs


def json_resource(dataset):
    meta = json.loads(get(CKAN + dataset, timeout=60))
    resources = meta["result"]["resources"]
    for res in resources:
        if (res.get("format") or "").upper() == "JSON":
            return res["url"]
    raise RuntimeError(f"Sin recurso JSON en {dataset}: {[r.get('format') for r in resources]}")


def records_of(payload):
    if isinstance(payload, list):
        return payload
    for key in ("records", "result", "data", "items", "events"):
        if isinstance(payload, dict) and isinstance(payload.get(key), list):
            return payload[key]
    raise RuntimeError(f"Estructura desconocida: claves {list(payload)[:20]}")


def flatten(obj, prefix=""):
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            out.update(flatten(v, f"{prefix}{k}."))
    elif isinstance(obj, list):
        for i, v in enumerate(obj[:3]):
            out.update(flatten(v, f"{prefix}{i}."))
    else:
        out[prefix[:-1]] = obj
    return out


def parse_d(value):
    if isinstance(value, str) and DATE_RE.match(value):
        try:
            return datetime.fromisoformat(value[:10]).date()
        except ValueError:
            return None
    return None


def event_range(flat):
    """Devuelve (inicio, fin) buscando campos de fecha por nombre."""
    starts, ends = [], []
    for k, v in flat.items():
        d = parse_d(v)
        if not d:
            continue
        name = k.lower()
        if any(t in name for t in ("modif", "creat", "updat", "publi", "insert")):
            continue  # fechas de gestión del registro, no del evento
        tokens = [t for t in re.split(r"[._\-]", name) if t]
        if any(t.startswith(("start", "inici", "begin")) or t == "from" for t in tokens):
            starts.append(d)
        elif any(t.startswith(("end", "final")) or t in ("fi", "until", "to") for t in tokens):
            ends.append(d)
    if not starts:
        return None, None
    s = min(starts)
    e = max(ends) if ends else s
    return s, e


TAG_RE = re.compile(r"<[^>]+>")


def text(html):
    return re.sub(r"\s+", " ", TAG_RE.sub(" ", (html or "").replace("&nbsp;", " "))).strip()


def prices(timetable):
    cells = re.findall(r'class="timetable-price"[^>]*>(.*?)</td>', timetable or "", re.S)
    return sorted({text(c) for c in cells if text(c)})


def compact(rows):
    """Agrupa las filas del CSV ampliado (varias por evento) en un evento por register_id."""
    events = {}
    for row in rows:
        r = row["registro"]
        rid = (r.get("register_id") or "").strip("\ufeff")
        e = events.get(rid)
        if e is None:
            e = events[rid] = {
                "id": rid, "fuente": row["dataset"],
                "nombre": r.get("name"), "inicio": row["inicio"], "fin": row["fin"],
                "dias": (date.fromisoformat(row["fin"]) - date.fromisoformat(row["inicio"])).days + 1,
                "lugar": r.get("addresses_place"),
                "direccion": " ".join(x for x in (r.get("addresses_road_name"), r.get("addresses_start_street_number")) if x),
                "distrito": r.get("addresses_district_name"), "barrio": r.get("addresses_neighborhood_name"),
                "lat": r.get("geo_epgs_4326_lat"), "lon": r.get("geo_epgs_4326_lon"),
                "precios": prices(r.get("timetable")), "horario": text(r.get("timetable"))[:400],
                "descripcion": text(r.get("body"))[:1200],
                "imagen": r.get("image_data_image_optimized") or r.get("image_data_image") or None,
                "imagen_licencia": r.get("image_data_type_license") or None,
                "imagen_autor": r.get("image_data_author") or None,
                "categorias": [], "enlaces": {},
            }
        cat = r.get("secondary_filters_name")
        if cat and cat not in e["categorias"]:
            e["categorias"].append(cat)
        attr, val = r.get("values_attribute_name"), r.get("values_value")
        if attr and val and attr not in e["enlaces"]:
            e["enlaces"][attr] = val
    return sorted(events.values(), key=lambda e: (e["dias"], e["inicio"]))


def main():
    week_start, week_end = target_week()
    print(f"Semana objetivo: {week_start} → {week_end}")
    (DATA / "schema").mkdir(parents=True, exist_ok=True)
    (DATA / "candidates").mkdir(parents=True, exist_ok=True)

    resumen = {"semana": [str(week_start), str(week_end)], "datasets": {}}
    candidatos = []

    for src in CONFIG["sources"]:
        dataset = src["name"]
        try:
            if src.get("method") == "datastore":
                url = DATASTORE + src["resource_id"]
                print(f"[{dataset}] consultando API datastore {src['resource_id']}")
                recs = datastore_all(src["resource_id"])
                raw = b""
            else:
                url = json_resource(dataset)
                print(f"[{dataset}] descargando {url}")
                raw = get(url)
                recs = records_of(json.loads(raw.decode("utf-8-sig")))
        except Exception as exc:  # se registra y se sigue con el siguiente
            print(f"[{dataset}] ERROR: {exc}", file=sys.stderr)
            resumen["datasets"][dataset] = {"error": str(exc)}
            continue

        keys = sorted({k for r in recs[:500] for k in flatten(r)})
        (DATA / "schema" / f"{dataset}.json").write_text(
            json.dumps({"url": url, "total_registros": len(recs), "campos": keys,
                        "muestra": recs[:3]}, ensure_ascii=False, indent=2),
            encoding="utf-8")

        sin_fecha = 0
        en_semana = 0
        for r in recs:
            s, e = event_range(flatten(r))
            if not s:
                sin_fecha += 1
                continue
            if s <= week_end and e >= week_start:
                en_semana += 1
                candidatos.append({"dataset": dataset, "inicio": str(s), "fin": str(e), "registro": r})

        resumen["datasets"][dataset] = {
            "url": url, "bytes": len(raw), "total_registros": len(recs),
            "sin_fecha_detectada": sin_fecha, "en_semana": en_semana,
        }
        print(f"[{dataset}] {len(recs)} registros · {en_semana} en semana · {sin_fecha} sin fecha")

    tag = str(week_start)
    eventos = compact(candidatos)
    resumen["eventos_unicos"] = len(eventos)
    (DATA / "candidates" / f"{tag}.json").write_text(
        json.dumps(eventos, ensure_ascii=False, indent=1), encoding="utf-8")
    (DATA / "candidates" / f"{tag}-resumen.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
