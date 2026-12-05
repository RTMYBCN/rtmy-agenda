"""Paso 4 — Genera docs/events.json, el único archivo que lee la web.

Incluye solo fichas de semanas validadas por Leo ("validado_por_leo": true)
y quita las que ya han terminado (fin < hoy, hora de Barcelona).
La página además oculta en el navegador lo que termine entre una publicación y la siguiente.
"""
import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
TZ = ZoneInfo("Europe/Madrid")
CAMPOS = ("n", "categoria", "inicio", "fin", "hora", "lugar", "direccion", "precio", "url", "es", "en")


def main():
    hoy = datetime.now(TZ).date().isoformat()
    eventos, semanas = [], []
    for f in sorted((ROOT / "data" / "cards").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        if not d.get("validado_por_leo"):
            continue
        semanas.append(d["semana"])
        for e in d["fichas"]:
            if e["fin"] < hoy:
                continue
            ev = {k: e[k] for k in CAMPOS}
            ev["id"] = f"{d['semana']}-{e['n']}"
            eventos.append(ev)
    eventos.sort(key=lambda e: (e["inicio"], e["hora"]["es"]))
    out = {
        "generado": datetime.now(TZ).isoformat(timespec="minutes"),
        "semanas": semanas,
        "atribucion": "Open Data BCN (Ajuntament de Barcelona), CC BY 4.0",
        "eventos": eventos,
    }
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "events.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(eventos)} eventos publicados (hoy {hoy})")


if __name__ == "__main__":
    main()
