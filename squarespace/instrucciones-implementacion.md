# Agenda de Barcelona — implementación en Squarespace (v2: con cabecera, pie y enlaces)

Las dos páginas ya existen (/esp/agenda-barcelona y /eng/whats-on-barcelona) con su SEO y hreflang.
Solo hay que **sustituir su código** y **añadir el enlace global**.

## Paso 1 — Sustituir el código de la página en castellano
1. Abre la página `/esp/agenda-barcelona` en el editor.
2. Edita el bloque de Código, **borra todo** su contenido y pega **entero** `agenda-es.html` (versión nueva).
3. Guarda.

## Paso 2 — Lo mismo en inglés
`/eng/whats-on-barcelona` → pega entero `agenda-en.html` (versión nueva).

Ahora las dos páginas tienen la misma cabecera, menú móvil y pie que el resto de la web.
La cabecera se ha copiado de las páginas del taller (`taller-paella-es/en.html`).

## Paso 3 — Enlace a la agenda desde todas las páginas
1. Configuración → Avanzado → **Inyección de código** → recuadro **Pie de página (Footer)**.
2. Al final de lo que ya haya, pega **entero** `enlace-agenda-global.html`.
3. Guarda.

Resultado: en todas las páginas con la plantilla de marca aparece "Agenda" (ES) / "What's on" (EN)
en la columna **Navegación** del pie y en el **menú móvil**, justo antes de "Blog".
La barra superior de escritorio no se toca (mantiene sus 5 enlaces).

## Paso 4 — Comprobación
Avísame y lo verifico en Chrome: cabecera y pie en la agenda, y el enlace en el pie y el menú móvil
de otras páginas (home, taller, blog) en los dos idiomas.
