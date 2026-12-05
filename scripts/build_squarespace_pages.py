"""Genera las páginas de agenda para Squarespace con la misma cabecera/pie que el resto de la web.
Fuente de la cabecera y el pie: contacto-es.html / contacto-en.html (NUEVA WEB)."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("/mnt/user-data/uploads/NUEVA WEB")
BASE = "https://rtmybcn.github.io/rtmy-agenda/"

CFG = {
 "es": {
  "src": "taller-paella-es.html", "scripts_src": "contacto-es.html", "slug": "/esp/agenda-barcelona", "other": "/eng/whats-on-barcelona",
  "nav_label": "Agenda", "home_name": "Inicio",
  "textos": {
   "agenda_eyebrow": "Agenda semanal · se actualiza cada jueves",
   "agenda_h1_keyword": "Qué hacer en Barcelona", "agenda_h1_lema": "esta semana",
   "agenda_intro": "Conciertos, exposiciones y fiestas de calle que se disfrutan sin hablar el idioma. Cada jueves elegimos los planes de la semana siguiente y comprobamos fechas y precios en la web de cada organizador.",
   "agenda_aviso": "Fechas, horarios y precios comprobados en la web de cada organizador el día de la publicación. Pueden cambiar: confírmalos antes de ir. Datos de base: Open Data BCN (Ajuntament de Barcelona), licencia CC BY 4.0. Última actualización:",
  },
  "agenda": {"idioma": "es", "datos": BASE,
   "etiquetas": {"hora": "Hora", "hasta": "Hasta el", "donde": "Dónde", "precio": "Precio", "enlace": "Más info y entradas"},
   "categorias": {"musica": "Música", "calle": "En la calle", "fiestas": "Fiestas", "exposicion": "Exposición"},
   "tituloSemana": "Planes de la semana", "tituloExpos": "Exposiciones toda la semana",
   "taller": {"antetitulo": "Taller de paella en Barcelona", "titulo": "Haces tu propia paella. La de verdad.",
     "texto": "En nuestro taller de El Raval cocinas tu paella de principio a fin, con copa de cava de bienvenida, una tapa, dos vinos y postre. Sin experiencia previa, en español o en inglés. 69 € por persona.",
     "boton": "Reserva tu sitio", "url": "/esp/taller-de-paella-barcelona#rtmy-reservar"},
   "sticker": True,
   "vacio": "Estamos preparando la agenda de la próxima semana. Vuelve el jueves.",
   "error": "No hemos podido cargar la agenda. Prueba a recargar la página."},
  "alt_sticker": "Ilustración de una paella, sello de Rice to Meet You",
 },
 "en": {
  "src": "taller-paella-en.html", "scripts_src": "contacto-en.html", "slug": "/eng/whats-on-barcelona", "other": "/esp/agenda-barcelona",
  "nav_label": "What's on", "home_name": "Home",
  "textos": {
   "agenda_eyebrow": "Weekly guide · updated every Thursday",
   "agenda_h1_keyword": "Things to do in Barcelona", "agenda_h1_lema": "this week",
   "agenda_intro": "Concerts, exhibitions and street festivities you can enjoy without speaking the language. Every Thursday we pick the following week's plans and check dates and prices on each organiser's website.",
   "agenda_aviso": "Dates, times and prices checked on each organiser's website on the day of publication. They can change, so please confirm before you go. Base data: Open Data BCN (Barcelona City Council), CC BY 4.0 licence. Last updated:",
  },
  "agenda": {"idioma": "en", "datos": BASE,
   "etiquetas": {"hora": "Time", "hasta": "Until", "donde": "Where", "precio": "Price", "enlace": "More info & tickets"},
   "categorias": {"musica": "Music", "calle": "Street", "fiestas": "Festivities", "exposicion": "Exhibition"},
   "tituloSemana": "This week's plans", "tituloExpos": "Exhibitions all week",
   "taller": {"antetitulo": "Paella cooking class in Barcelona", "titulo": "You cook your own paella. The real one.",
     "texto": "At our workshop in El Raval you cook your paella from start to finish, with a welcome glass of cava, a tapa, two wines and dessert. No experience needed, in English or Spanish. €69 per person.",
     "boton": "Book your spot", "url": "/eng/paella-cooking-class-barcelona#rtmy-reservar"},
   "sticker": True,
   "vacio": "We're putting together next week's guide. Check back on Thursday.",
   "error": "We couldn't load the guide. Please try reloading the page."},
  "alt_sticker": "Illustration of a paella pan, Rice to Meet You stamp",
 },
}

def between(s, start, end):
    i = s.index(start); j = s.index(end, i) + len(end); return s[i:j]

for lang, c in CFG.items():
    src = (SRC / c["src"]).read_text(encoding="utf-8")
    textos_js = between(src, "const TEXTOS = {", "\n};")
    enlaces_js = between(src, "const ENLACES = {", "\n};")
    imagenes_js = between(src, "const IMAGENES = {", "\n};")
    # quitar textos propios de contacto (dejamos los comunes: idioma, nav, pie, legal)
    keep = re.compile(r'^\s*(lang_|nav_|btn_reserva|pie_|legal_|copyright|odr_)')
    lines = [l for l in textos_js.splitlines()[1:-1] if keep.match(l) or not l.strip()]
    lines = [l for i, l in enumerate(lines) if l.strip() or (i and lines[i-1].strip())]
    extra = [f'  nav_agenda: {json.dumps(c["nav_label"], ensure_ascii=False)},'] + \
            [f'  {k}: {json.dumps(v, ensure_ascii=False)},' for k, v in c["textos"].items()]
    textos_js = "const TEXTOS = {\n" + "\n".join(lines).rstrip().rstrip(",") + ",\n\n" + "\n".join(extra).rstrip(",") + "\n};"
    enlaces_js = re.sub(r'(version_(?:en|es): )"[^"]*"', lambda m: m.group(1) + '"' + c["other"] + '"', enlaces_js)
    enlaces_js = enlaces_js.replace("\n};", f',\n  agenda: "{c["slug"]}"\n}};')
    imagenes_js = "const IMAGENES = {\n  logo: " + re.search(r'logo: ("[^"]+")', imagenes_js).group(1) + "\n};"

    cabecera = between(src, '<div class="rtmy-lang-banner"', '</aside>')
    cabecera = re.sub(r'(data-enlace="version_(?:en|es)" href=")[^"]*"', lambda m: m.group(1) + c["other"] + '"', cabecera)
    cabecera = re.sub(r'(href=")[^"]*("[^>]*data-enlace="version_en"|)', r'\1\2', cabecera) if False else cabecera
    cabecera = re.sub(r' class="rtmy-active"', '', cabecera)
    cabecera = re.sub(r'(<a [^>]*class="[^"]*)\s*\brtmy-active\b', r'\1', cabecera)
    blog_li = re.search(r'\n(\s*)<li><a data-enlace="blog"[^\n]*</li>', cabecera)
    cabecera = cabecera.replace(blog_li.group(0), f'\n{blog_li.group(1)}<li><a data-enlace="agenda" data-txt="nav_agenda" href="{c["slug"]}">{c["nav_label"]}</a></li>' + blog_li.group(0), 1)

    pie = between(src, "<!-- FOOTER -->", "</footer>").replace(' class="rtmy-active"', "")
    blog_li = re.search(r'\n(\s*)<li><a data-enlace="blog"[^\n]*</li>', pie)
    pie = pie.replace(blog_li.group(0), f'\n{blog_li.group(1)}<li><a data-enlace="agenda" data-txt="nav_agenda" href="{c["slug"]}">{c["nav_label"]}</a></li>' + blog_li.group(0), 1)

    ssrc = (SRC / c["scripts_src"]).read_text(encoding="utf-8")
    scripts = between(ssrc, "<!-- ═══ APLICACIÓN DE TEXTOS", "</script>") + "\n\n" + between(ssrc, "<!-- ═══ COMPORTAMIENTO DE PÁGINA", "</script>")
    if lang == "en":  # el banner en inglés debe ofrecer español a quien NO tenga el navegador en inglés
        scripts = scripts.replace("navigator.language || 'es'", "navigator.language || 'en'").replace("lang.startsWith('es')", "lang.startsWith('en')")
    t = c["textos"]
    page = f'''<!-- ═══════════════════════════════════════════════════════════════════
     RTMY · AGENDA DE BARCELONA · {"ESPAÑOL" if lang=="es" else "INGLÉS"}
     URL destino: {c["slug"]}
     Misma cabecera, menú móvil y pie que el resto de la web (copiados de
     {c["src"]}; scripts de {c["scripts_src"]}). Requiere css-global-marca.css en la inyección global.
     Las fichas se cargan solas desde {BASE}events.json
     Para cambiar textos o enlaces: edita TEXTOS, ENLACES o AGENDA abajo.
     ═══════════════════════════════════════════════════════════════════ -->
<script>
{textos_js}

{enlaces_js}

{imagenes_js}

/* Textos de las fichas de la agenda */
window.RTMY_AGENDA = {json.dumps(c["agenda"], ensure_ascii=False, indent=2)};
</script>

<div class="rtmy-page">

{cabecera}

<!-- AGENDA -->
<div id="rtmy-agenda" lang="{lang}">
  <header class="ag-hero ag-wrap">
    <p class="ag-eyebrow" data-txt="agenda_eyebrow">{t["agenda_eyebrow"]}</p>
    <h1><span class="keyword" data-txt="agenda_h1_keyword">{t["agenda_h1_keyword"]}</span> <span class="lema" data-txt="agenda_h1_lema">{t["agenda_h1_lema"]}</span></h1>
    <p class="ag-intro" data-txt="agenda_intro">{t["agenda_intro"]}</p>
    <img class="ag-sticker" src="{BASE}img/paella.webp" alt="{c["alt_sticker"]}" width="150" height="150">
  </header>
  <div class="ag-wrap" data-ag-lista aria-live="polite"></div>
  <div class="ag-wrap ag-foot"><p><span data-txt="agenda_aviso">{t["agenda_aviso"]}</span> <span data-ag-actualizado></span>.</p></div>
</div>

{pie}

</div><!-- /.rtmy-page -->

{scripts}

<link rel="stylesheet" href="{BASE}agenda.css">
<script src="{BASE}agenda.js" defer></script>

<!-- ═══ DATOS ESTRUCTURADOS BREADCRUMB ═══ -->
<script type="application/ld+json">
{json.dumps({"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
  {"@type":"ListItem","position":1,"name":c["home_name"],"item":"https://www.ricetomeetyou.fun" + ("/" if lang=="es" else "/eng/home")},
  {"@type":"ListItem","position":2,"name":t["agenda_h1_keyword"] + " " + t["agenda_h1_lema"],"item":"https://www.ricetomeetyou.fun" + c["slug"]}]}, ensure_ascii=False, indent=2)}
</script>
'''
    (ROOT / "squarespace" / f"agenda-{lang}.html").write_text(page, encoding="utf-8")
    print(lang, len(page))
