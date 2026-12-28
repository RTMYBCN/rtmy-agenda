# Procedimiento del viernes — fichas y publicación de la agenda RTMY

Lo ejecuta la tarea programada de Claude cada viernes por la mañana (Europe/Madrid).
Repositorio: RTMYBCN/rtmy-agenda · Web: /esp/agenda-barcelona y /eng/whats-on-barcelona.

## Reglas que no se negocian
1. **Solo se publica lo verificable.** Cada dato (fecha, hora, lugar, precio, enlace) debe confirmarse en una fuente
   encontrada por búsqueda web (preferible la web oficial del organizador o de la sala). Si un evento no se puede
   confirmar, **queda fuera**. Nunca inventes ni completes un dato de memoria.
2. Estado de verificación: `ok` (todo confirmado en fuente oficial) o `revisar` (confirmado, pero con una discrepancia
   menor entre fuentes que se explica en `nota`). Nada más se publica.
3. **Público: visitantes que no hablan castellano ni catalán.** No publiques teatro, humor, visitas guiadas,
   charlas ni nada cuyo disfrute dependa del idioma, aunque Leo lo haya marcado por error: déjalo fuera y explícalo.
4. Textos **propios** (nunca copiados de la fuente), en ES y EN, 2–3 frases, tono cálido y directo, "tú"/"you",
   sin emojis, sin clichés turísticos ("hidden gem", "explosión de sabores", "viaje gastronómico"), sin posicionarse
   en negativo. Nunca la palabra "paellera".
5. Todos los campos de texto visibles son bilingües `{ "es": ..., "en": ... }`: `hora`, `lugar`, `direccion`, `precio`,
   y `es`/`en` con `titulo` y `descripcion`. En inglés: horas "9 pm", "6:30 pm"; precios "€17–72", "Free".
6. Categorías: `musica`, `calle` (pasacalles/bandas itinerantes), `fiestas` (iluminaciones, fiestas populares, ferias),
   `exposicion`.
7. Si un dato solo aparece en Open Data BCN y no en otra fuente, el evento puede publicarse como `revisar` solo si
   fecha y lugar están confirmados fuera; indícalo en `nota`.

## Pasos
1. Prepara el repositorio (clonado en el directorio de trabajo) y comprueba `gh auth status`.
2. Antes de decidir nada, comprueba el plazo: `plazo.estado(ahora, cierre, hay_seleccion_valida, ya_publicada)` (cierre = registro `rtmy-agenda-envio` del issue, calculado desde el envío real). Si devuelve `esperar`, **no comentes ni publiques**: reprograma la ejecución para el cierre. Si devuelve `publicada`, termina. Solo con `publicar` o `sin_seleccion` (tras el cierre) continúa.
   **Antes de leer la selección, pasa el buzón al issue** (GitHub retrasa horas las tareas programadas, así que
   no esperes a la del viernes): lanza el lector y espera a que termine.
   `gh api -X POST repos/RTMYBCN/rtmy-agenda/actions/workflows/mail-reply.yml/dispatches -f ref=main`
   Después consulta `gh api "repos/RTMYBCN/rtmy-agenda/actions/workflows/mail-reply.yml/runs?per_page=1"` cada
   30–60 s hasta que la ejecución creada tras tu llamada tenga `status: completed`. Si su `conclusion` no es
   `success` o no termina en 15 minutos, no concluyas «sin selección»: es un fallo (ver «Si algo falla»).
   Leo elige desde la página `https://rtmybcn.github.io/rtmy-agenda/elegir/<lunes>.html` (o respondiendo al correo);
   las dos vías llegan al issue como comentario «Selección recibida por email: …».
   `python3 scripts/selection_from_issue.py` → lee las casillas marcadas en el issue abierto con etiqueta
   `agenda-semanal`. **Si hay varias selecciones (casillas, comentarios con números, "Selección recibida por email:"),
   manda la más reciente, sin combinarlas**: es la que el script devuelve. No hagas intersecciones ni uniones. Guarda `data/selections/<lunes>.json` y muestra los datos de cada evento elegido.
   Solo cuentan los comentarios del propietario o colaboradores del repositorio y los del bot con «Selección recibida
   por email:»; el script ignora los demás (el repositorio es público).
   - Si no hay ninguna casilla marcada: comenta en el issue "No se ha marcado ningún evento; esta semana no se
     publica nada nuevo." (con `gh api .../issues/<n>/comments`) y termina (no cierres el issue).
3. Para cada evento elegido: busca en la web (varias búsquedas si hace falta) y confirma fecha, hora, lugar, precio y
   un enlace oficial https para "Más info y entradas". Anota la fuente.
4. Escribe `data/cards/<lunes>.json` con este formato (usa `data/cards/2026-12-14.json` como modelo exacto):
   `{"semana", "fuente_datos", "validado_por_leo": true, "regla_publicacion", "fichas": [...], "sin_verificar": [...]}`
   Cada ficha: `n, categoria, inicio, fin, hora{es,en}, lugar{es,en}, direccion{es,en}, precio{es,en}, url,
   es{titulo,descripcion}, en{titulo,descripcion}, verificacion{estado, fuente, nota}`.
   En `sin_verificar` lista lo que queda fuera con el motivo.
5. `python3 scripts/validate_cards.py data/cards/<lunes>.json` → debe decir OK. Si no, corrige y repite.
6. `python3 scripts/build_events.py` → regenera `docs/events.json` (junta las semanas validadas y quita lo pasado).
7. `git add data docs && git commit -m "Agenda: publica semana <lunes>"` y `git push` a `main`.
   El push dispara el email de confirmación a info@ricetomeetyou.fun.
8. Comenta en el issue un resumen (publicados, fuera y por qué) y ciérralo. **Usa solo la API REST** (los comandos
   `gh issue ...` usan GraphQL, que no está disponible en las sesiones de Claude):
   `gh api repos/RTMYBCN/rtmy-agenda/issues/<n>/comments -F body=@/tmp/resumen.md`
   `gh api -X PATCH repos/RTMYBCN/rtmy-agenda/issues/<n> -f state=closed`

## Si algo falla
No publiques nada a medias. Comenta en el issue qué ha fallado y en qué paso, y termina.
