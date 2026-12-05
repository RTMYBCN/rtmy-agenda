"""Vista previa autónoma (un solo HTML) de la página de agenda, con CSS, JS, datos e imágenes incrustados."""
import base64
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://rtmybcn.github.io/rtmy-agenda/"


def data_uri(p):
    return "data:image/webp;base64," + base64.b64encode(p.read_bytes()).decode()


def main():
    css = (ROOT / "docs" / "agenda.css").read_text(encoding="utf-8")
    js = (ROOT / "docs" / "agenda.js").read_text(encoding="utf-8")
    data = (ROOT / "docs" / "events.json").read_text(encoding="utf-8")
    glob = Path("/mnt/user-data/uploads/NUEVA WEB/css-global-marca.css")
    gcss = f"<style>{glob.read_text(encoding='utf-8')}</style>" if glob.exists() else ""
    for lang in ("es", "en"):
        block = (ROOT / "squarespace" / f"agenda-{lang}.html").read_text(encoding="utf-8")
        block = block.replace(f'<link rel="stylesheet" href="{BASE}agenda.css">', f"<style>{css}</style>")
        shim = ("<script>window.fetch=function(){return Promise.resolve({ok:true,json:function(){return "
                + data + ";}});};window.RTMY_AGENDA.stickerSrc=" + json.dumps(data_uri(ROOT / "docs/img/copa-cava.webp")) + ";window.RTMY_AGENDA.catSrc=" + json.dumps({c: data_uri(ROOT / f"docs/img/cat-{c}.webp") for c in ("musica","calle","fiestas","exposicion")}) + ";</script>")
        block = block.replace(f'<script src="{BASE}agenda.js" defer></script>', shim + f"<script>{js}</script>")
        block = block.replace(f"{BASE}img/paella.webp", data_uri(ROOT / "docs/img/paella.webp"))
        page = ('<!DOCTYPE html><html lang="' + lang + '"><head><meta charset="utf-8">'
                '<meta name="viewport" content="width=device-width,initial-scale=1">'
                f"<title>Vista previa agenda {lang.upper()}</title>" + gcss + "<style>body{margin:0;background:#FBF7EE}</style></head><body>"
                + block + "</body></html>")
        out = ROOT / "preview" / f"agenda-{lang}.html"
        out.write_text(page, encoding="utf-8")
        print(out)


if __name__ == "__main__":
    main()
