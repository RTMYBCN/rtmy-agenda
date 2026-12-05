"""Comprueba un archivo de fichas antes de publicarlo. Sale con error si algo no cumple.

Uso: python scripts/validate_cards.py data/cards/<lunes>.json
"""
import json
import re
import sys
from datetime import date

CATS = {"musica", "calle", "fiestas", "exposicion"}
BILINGUES = ("hora", "lugar", "direccion", "precio")
PROHIBIDAS = [r"\bpaellera\b", r"hidden gem", r"explosión de sabores", r"viaje gastronómico", r"no somos turísticos"]
ES_EN_FUGAS = [r"\bVarios pases\b", r"\bGratis\b", r"\bDesde\b", r"\bentre las\b", r"\bfachada\b", r" y C\. "]


def main(path):
    d = json.load(open(path, encoding="utf-8"))
    err = []
    if not d.get("validado_por_leo"):
        err.append("Falta validado_por_leo: true")
    for f in d.get("fichas", []):
        n = f.get("n")
        for k in ("n", "categoria", "inicio", "fin", "hora", "lugar", "direccion", "precio", "url", "es", "en", "verificacion"):
            if k not in f:
                err.append(f"#{n}: falta {k}")
        if f.get("categoria") not in CATS:
            err.append(f"#{n}: categoría no válida {f.get('categoria')}")
        try:
            if date.fromisoformat(f["inicio"]) > date.fromisoformat(f["fin"]):
                err.append(f"#{n}: inicio posterior a fin")
        except Exception:
            err.append(f"#{n}: fechas no ISO")
        for k in BILINGUES:
            v = f.get(k)
            if not (isinstance(v, dict) and v.get("es") and v.get("en")):
                err.append(f"#{n}: {k} debe tener es y en")
        for lang in ("es", "en"):
            t = f.get(lang, {})
            if not (t.get("titulo") and t.get("descripcion")):
                err.append(f"#{n}: falta título/descripción {lang}")
        if not str(f.get("url", "")).startswith("https://"):
            err.append(f"#{n}: url debe ser https")
        if f.get("verificacion", {}).get("estado") not in ("ok", "revisar"):
            err.append(f"#{n}: verificación debe ser ok o revisar (lo no verificable no se publica)")
        texto = json.dumps(f, ensure_ascii=False).lower()
        for pat in PROHIBIDAS:
            if re.search(pat, texto):
                err.append(f"#{n}: expresión prohibida por la marca: {pat}")
        en_txt = json.dumps({k: (f.get(k) or {}).get("en") for k in BILINGUES} | {"en": f.get("en")}, ensure_ascii=False)
        for pat in ES_EN_FUGAS:
            if re.search(pat, en_txt):
                err.append(f"#{n}: posible castellano en la versión inglesa: {pat}")
    if err:
        print("ERRORES:\n- " + "\n- ".join(err))
        sys.exit(1)
    print(f"OK · {len(d['fichas'])} fichas válidas")


if __name__ == "__main__":
    main(sys.argv[1])
