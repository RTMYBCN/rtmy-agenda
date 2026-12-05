/* RTMY · Agenda de Barcelona — pinta las fichas desde events.json.
   Los textos fijos vienen de window.RTMY_AGENDA (sección TEXTOS del bloque de Squarespace). */
(function () {
  "use strict";
  var root = document.getElementById("rtmy-agenda");
  if (!root) return;
  var T = window.RTMY_AGENDA || {};
  var lang = T.idioma === "en" ? "en" : "es";
  var locale = lang === "en" ? "en-GB" : "es-ES";
  var lista = root.querySelector("[data-ag-lista]");
  var BASE = T.datos || "https://rtmybcn.github.io/rtmy-agenda/";

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  // Fecha de hoy en Barcelona (YYYY-MM-DD), sin depender de la zona horaria del visitante
  function hoyBCN() {
    var p = new Intl.DateTimeFormat("en-CA", { timeZone: "Europe/Madrid", year: "numeric", month: "2-digit", day: "2-digit" }).formatToParts(new Date());
    var o = {}; p.forEach(function (x) { o[x.type] = x.value; });
    return o.year + "-" + o.month + "-" + o.day;
  }
  function fecha(iso, opts) {
    var d = new Date(iso + "T12:00:00");
    return new Intl.DateTimeFormat(locale, opts).format(d);
  }
  function rango(e) {
    var o = { day: "numeric", month: "short" };
    return e.inicio === e.fin ? fecha(e.inicio, o) : fecha(e.inicio, o) + " – " + fecha(e.fin, o);
  }

  function ficha(e) {
    var t = e[lang], et = T.etiquetas || {};
    var cat = (T.categorias || {})[e.categoria] || e.categoria;
    var cuando = e.categoria === "exposicion" ? (et.hasta + " " + fecha(e.fin, { day: "numeric", month: "short" }))
      : e.inicio === e.fin ? fecha(e.inicio, { weekday: "short", day: "numeric", month: "short" }) : rango(e);
    var ilu = (T.catSrc && T.catSrc[e.categoria]) || (BASE + "img/cat-" + e.categoria + ".webp");
    return '<article class="ag-card ag-reveal">' +
      '<img class="ag-ilu" src="' + esc(ilu) + '" alt="" width="64" height="64" loading="lazy">' +
      '<div class="ag-top"><span class="ag-when">' + esc(cuando) + '</span><span class="ag-cat">' + esc(cat) + "</span></div>" +
      "<h3>" + esc(t.titulo) + "</h3>" +
      '<ul class="ag-meta">' +
      "<li><b>" + esc(et.hora) + "</b>" + esc(e.hora[lang]) + "</li>" +
      "<li><b>" + esc(et.donde) + "</b>" + esc(e.lugar[lang]) + "</li>" +
      "<li><b>" + esc(et.precio) + "</b>" + esc(e.precio[lang]) + "</li></ul>" +
      '<p class="ag-desc">' + esc(t.descripcion) + "</p>" +
      '<a class="ag-link" href="' + esc(e.url) + '" target="_blank" rel="noopener">' + esc(et.enlace) + " →</a>" +
      "</article>";
  }

  function bloqueTaller() {
    var c = T.taller; if (!c) return "";
    return '<aside class="ag-cta ag-reveal">' +
      '<p class="ag-eyebrow">' + esc(c.antetitulo) + "</p><h2>" + esc(c.titulo) + "</h2><p>" + esc(c.texto) + "</p>" +
      '<a class="ag-btn" href="' + esc(c.url) + '">' + esc(c.boton) + "</a>" +
      (T.sticker ? '<img class="ag-sticker" src="' + esc(T.stickerSrc || BASE + "img/copa-cava.webp") + '" alt="" width="130" height="130" loading="lazy">' : "") +
      "</aside>";
  }

  // Desfase horario de Barcelona ese día (+01:00 en invierno, +02:00 en verano)
  function desfase(iso) {
    try {
      var p = new Intl.DateTimeFormat("en-US", { timeZone: "Europe/Madrid", timeZoneName: "shortOffset" })
        .formatToParts(new Date(iso + "T12:00:00Z")).filter(function (x) { return x.type === "timeZoneName"; })[0].value;
      var m = /GMT([+-])(\d{1,2})/.exec(p);
      return m ? m[1] + ("0" + m[2]).slice(-2) + ":00" : "+01:00";
    } catch (err) { return "+01:00"; }
  }

  function schema(eventos) {
    var g = eventos.map(function (e) {
      var hora = /^\d{2}:\d{2}$/.test(e.hora.es) ? "T" + e.hora.es + ":00" + desfase(e.inicio) : "";
      return {
        "@type": "Event", name: e[lang].titulo, description: e[lang].descripcion,
        startDate: e.inicio + hora, endDate: e.fin,
        eventStatus: "https://schema.org/EventScheduled",
        eventAttendanceMode: "https://schema.org/OfflineEventAttendanceMode",
        location: { "@type": "Place", name: e.lugar[lang],
          address: { "@type": "PostalAddress", streetAddress: e.direccion[lang], addressLocality: "Barcelona", addressCountry: "ES" } },
        url: e.url
      };
    });
    var s = document.createElement("script");
    s.type = "application/ld+json";
    s.textContent = JSON.stringify({ "@context": "https://schema.org", "@graph": g });
    document.head.appendChild(s);
  }

  function animar() {
    var els = root.querySelectorAll(".ag-reveal");
    if (!("IntersectionObserver" in window) || window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
      els.forEach(function (el) { el.classList.add("is-in"); }); return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("is-in"); io.unobserve(en.target); } });
    }, { threshold: 0.12 });
    els.forEach(function (el) { io.observe(el); });
  }

  function pintar(data) {
    var hoy = hoyBCN();
    var vivos = data.eventos.filter(function (e) { return e.fin >= hoy; });   // lo pasado desaparece solo
    if (!vivos.length) { lista.innerHTML = '<p class="ag-empty">' + esc(T.vacio) + "</p>"; return; }

    var expos = vivos.filter(function (e) { return e.categoria === "exposicion"; });
    var resto = vivos.filter(function (e) { return e.categoria !== "exposicion"; });
    resto.sort(function (a, b) {
      var ka = (a.inicio < hoy ? hoy : a.inicio) + a.hora.es, kb = (b.inicio < hoy ? hoy : b.inicio) + b.hora.es;
      return ka < kb ? -1 : ka > kb ? 1 : 0;
    });
    var corte = 6, html = "";
    var titulo = function (txt, sub) { return "<h2>" + esc(txt) + (sub ? "<small>" + esc(sub) + "</small>" : "") + "</h2>"; };
    if (resto.length) {
      var ini = resto[0].inicio < hoy ? hoy : resto[0].inicio;
      var fin = resto.reduce(function (m, e) { return e.fin > m ? e.fin : m; }, ini);
      html += '<section class="ag-day">' + titulo(T.tituloSemana, rango({ inicio: ini, fin: fin })) +
        '<div class="ag-grid">' + resto.slice(0, corte).map(ficha).join("") + "</div></section>";
    }
    html += bloqueTaller();
    if (resto.length > corte) {
      html += '<section class="ag-day ag-cont"><div class="ag-grid">' + resto.slice(corte).map(ficha).join("") + "</div></section>";
    }
    if (expos.length) {
      html += '<section class="ag-day">' + titulo(T.tituloExpos) + '<div class="ag-grid">' + expos.map(ficha).join("") + "</div></section>";
    }
    lista.innerHTML = html;
    schema(vivos);
    var act = root.querySelector("[data-ag-actualizado]");
    if (act) act.textContent = fecha(data.generado.slice(0, 10), { day: "numeric", month: "long", year: "numeric" });
    animar();
  }

  fetch(BASE + "events.json", { cache: "no-cache" })
    .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
    .then(pintar)
    .catch(function () { lista.innerHTML = '<p class="ag-empty">' + esc(T.error) + "</p>"; });
})();
