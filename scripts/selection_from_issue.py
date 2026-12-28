"""Lee las casillas marcadas en el issue de la semana y guarda la selección.

Uso: python scripts/selection_from_issue.py [<lunes>]
- Sin argumento, usa el issue abierto más reciente con la etiqueta agenda-semanal.
- Escribe data/selections/<lunes>.json y muestra los datos de cada evento elegido.
Requiere gh autenticado con acceso al repositorio.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO = "RTMYBCN/rtmy-agenda"
AUTORIZADOS = {"OWNER", "MEMBER", "COLLABORATOR"}


def gh_api(path, *args):
    """API REST de GitHub vía gh (GraphQL no está disponible en las sesiones de Claude)."""
    return subprocess.run(["gh", "api", path, *args], check=True, capture_output=True, text=True).stdout


def main():
    raw = json.loads(gh_api(f"repos/{REPO}/issues?labels=agenda-semanal&state=open&per_page=10"))
    issues = [{"number": i["number"], "title": i["title"], "body": i.get("body") or "", "url": i["html_url"]}
              for i in raw if "pull_request" not in i]
    week = sys.argv[1] if len(sys.argv) > 1 else None
    issue = None
    for it in issues:
        m = re.search(r"<!-- rtmy-agenda:(\d{4}-\d{2}-\d{2}) -->", it["body"])
        if m and (week is None or m.group(1) == week):
            issue, week = it, m.group(1)
            break
    if not issue:
        print(json.dumps({"error": "No hay issue abierto de la agenda" + (f" para {week}" if week else "")}))
        sys.exit(2)

    marcados = sorted({int(n) for n in re.findall(r"^- \[[xX]\] \*\*(\d+)\*\*", issue["body"], re.M)})
    origen = "casillas"
    # Alternativa: un comentario de Leo (propietario o colaborador) con los números ("1, 4, 7" o "1 4 7"). Manda el último que haya.
    comentarios = json.loads(gh_api(f"repos/{REPO}/issues/{issue['number']}/comments?per_page=100"))
    for c in reversed(comentarios):
        texto = (c.get("body") or "").strip()
        if c.get("user", {}).get("type") == "Bot":
            if c.get("user", {}).get("login") != "github-actions[bot]" or not texto.startswith("Selección recibida por email:"):
                continue
            texto = texto.split(":", 1)[1].strip()
        elif c.get("author_association") not in AUTORIZADOS:
            continue                      # el repositorio es público: un comentario de cualquiera no cuenta
        if re.fullmatch(r"[\d\s,;.y\-]+", texto) and re.search(r"\d", texto):
            marcados = sorted({int(n) for n in re.findall(r"\d+", texto)})
            origen = "comentario"
            break
    sl = json.loads((ROOT / "data" / "shortlists" / f"{week}.json").read_text(encoding="utf-8"))
    elegidos = [e for e in sl["eventos"] if e["n"] in marcados]
    sel = {"semana": week, "issue": issue["number"], "issue_url": issue["url"], "origen": origen, "seleccionados": marcados}
    (ROOT / "data" / "selections").mkdir(parents=True, exist_ok=True)
    (ROOT / "data" / "selections" / f"{week}.json").write_text(json.dumps(sel, ensure_ascii=False, indent=1), encoding="utf-8")
    campos = ("n", "nombre", "inicio", "fin", "dias", "lugar", "direccion", "distrito", "precios", "horario",
              "descripcion", "enlaces", "categorias", "grupo", "pases")
    print(json.dumps({"semana": week, "issue": issue["number"], "origen": origen, "seleccionados": marcados,
                      "eventos": [{k: e.get(k) for k in campos} for e in elegidos]}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
