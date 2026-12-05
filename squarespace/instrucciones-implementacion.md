# Agenda de Barcelona — cómo implementarla en Squarespace

Se hace **una sola vez**. Después, la agenda se actualiza sola desde GitHub (`events.json`) sin tocar Squarespace.

## Antes de empezar
- GitHub Pages activo: https://rtmybcn.github.io/rtmy-agenda/events.json debe abrir y mostrar los eventos. ✅ (comprobado el 05/12/2026)
- Archivos que vas a pegar (en el repositorio, carpeta `squarespace/`):
  - `agenda-es.html` → página en castellano
  - `agenda-en.html` → página en inglés

## Paso 1 — Crear la página en castellano
1. En `ricetomeetyou.squarespace.com/config/pages`, crea una **página en blanco** donde tengáis las demás páginas en castellano (la misma ubicación que la del taller, que vive en `/esp/taller-de-paella-barcelona`).
2. Engranaje ⚙️ de la página → **General**:
   - Título de la página: `Agenda de Barcelona`
   - Slug de URL: el que dé como resultado **`/esp/agenda-barcelona`** (igual que hicisteis con la página del taller).
3. Pestaña **SEO**:
   - Título SEO: `Qué hacer en Barcelona esta semana | Rice to Meet You`
   - Descripción SEO: `Conciertos, exposiciones y fiestas de calle en Barcelona que se disfrutan sin hablar el idioma. Planes comprobados y actualizados cada jueves.`
4. Guarda.

## Paso 2 — Pegar el código (castellano)
1. Edita la página → **Añadir bloque → Código**.
2. Modo **HTML**. Pega el contenido **entero** de `agenda-es.html`.
3. Desactiva "Mostrar código fuente" si aparece activado.
4. Guarda y publica.
5. Si la plantilla muestra el título de la página como encabezado, ocúltalo: el bloque ya incluye el H1 "Qué hacer en Barcelona esta semana" y la página debe tener **un solo H1**.

## Paso 3 — Repetir en inglés
Igual que los pasos 1 y 2, con:
- Slug resultante: **`/eng/whats-on-barcelona`**
- Título SEO: `Things to do in Barcelona this week | Rice to Meet You`
- Descripción SEO: `Concerts, exhibitions and street festivities in Barcelona you can enjoy without speaking the language. Checked plans, updated every Thursday.`
- Código: `agenda-en.html`

## Paso 4 — Enlazar las dos versiones (hreflang)
Vuestro hreflang se inyecta por JavaScript en la Inyección de código global. Añade el par nuevo con el mismo formato que los existentes:
`/esp/agenda-barcelona` ↔ `/eng/whats-on-barcelona`

## Paso 5 — Comprobar (lo hago yo contigo)
Cuando esté publicado, avísame y verifico con Chrome:
1. Se cargan las 11 fichas en cada idioma.
2. Hay un único H1 con la keyword.
3. El schema `Event` aparece en el código renderizado (11 eventos).
4. El botón "Reserva tu sitio / Book your spot" lleva a la reserva del taller.
5. Vista en móvil.

## Para cambiar textos más adelante
Edita solo la sección entre `TEXTOS (edita solo esta parte)` y `FIN TEXTOS` del bloque de código. El resto no se toca.
