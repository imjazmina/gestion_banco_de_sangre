/* Navegación parcial para los asistentes por pasos (Donar, Reprogramar).

   Cada paso sigue siendo un enlace o un formulario GET: el servidor arma la
   pantalla y el estado viaja en la URL. Este script solo evita la recarga
   completa. Pide la URL por detrás, reemplaza el <main> y deja la posición de
   la pantalla donde estaba. Sin JavaScript, los enlaces navegan como siempre.

   Se activa dentro de cualquier elemento con [data-parcial]. */
(function () {
  if (!window.fetch || !window.DOMParser || !window.history.pushState) return;

  var enCurso = null;

  function zona(nodo) {
    return nodo && nodo.closest ? nodo.closest("[data-parcial]") : null;
  }

  function cabeceras() {
    var h = {"Accept": "text/html"};
    var sid = "";
    try { sid = sessionStorage.getItem("sid") || ""; } catch (e) {}
    if (sid) {
      h["X-Sesion"] = sid;
      h["X-Sesion-Resuelta"] = "1";
    }
    return h;
  }

  function pasos(raiz) {
    var vistos = {};
    var nodos = raiz.querySelectorAll("[data-paso]");
    for (var i = 0; i < nodos.length; i++) vistos[nodos[i].getAttribute("data-paso")] = true;
    return vistos;
  }

  function ir(url, apilar) {
    if (enCurso) enCurso.abort();
    var control = window.AbortController ? new AbortController() : null;
    enCurso = control;
    var main = document.querySelector("main");
    if (main) main.setAttribute("aria-busy", "true");

    fetch(url, {
      headers: cabeceras(),
      credentials: "same-origin",
      redirect: "follow",
      signal: control ? control.signal : undefined
    }).then(function (r) {
      return r.text().then(function (html) { return {r: r, html: html}; });
    }).then(function (res) {
      enCurso = null;
      var doc = new DOMParser().parseFromString(res.html, "text/html");
      var nuevo = doc.querySelector("main");
      // Si la respuesta es otra pantalla (login, Mi cita, error), se navega
      // de verdad para que cargue con su propio contenido y scripts.
      if (!res.r.ok || !main || !nuevo || !nuevo.querySelector("[data-parcial]")) {
        window.location.assign(res.r.url || url);
        return;
      }
      var antes = pasos(main);
      var destino = res.r.redirected ? res.r.url : url;
      main.innerHTML = nuevo.innerHTML;
      main.removeAttribute("aria-busy");
      if (doc.title) document.title = doc.title;
      if (apilar) window.history.pushState({parcial: true}, "", destino);

      // Si apareció un paso nuevo fuera de la pantalla, se lo acerca.
      var nuevos = main.querySelectorAll("[data-paso]");
      for (var i = 0; i < nuevos.length; i++) {
        if (!antes[nuevos[i].getAttribute("data-paso")]) {
          var caja = nuevos[i].getBoundingClientRect();
          if (caja.top > window.innerHeight - 80 || caja.top < 0) {
            nuevos[i].scrollIntoView({behavior: "smooth", block: "start"});
          }
          break;
        }
      }
    }).catch(function (e) {
      if (e && e.name === "AbortError") return;
      window.location.assign(url);
    });
  }

  document.addEventListener("click", function (e) {
    if (e.defaultPrevented || e.button !== 0 ||
        e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    var a = e.target.closest ? e.target.closest("a[href]") : null;
    if (!a || !zona(a) || a.target || a.hasAttribute("download")) return;
    var url = new URL(a.href, window.location.href);
    if (url.origin !== window.location.origin || url.pathname !== window.location.pathname) return;
    e.preventDefault();
    ir(url.href, true);
  });

  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (e.defaultPrevented || !form || form.tagName !== "FORM" || !zona(form)) return;
    if ((form.getAttribute("method") || "GET").toUpperCase() !== "GET") return;
    e.preventDefault();
    var accion = new URL(form.getAttribute("action") || window.location.href, window.location.href);
    accion.search = new URLSearchParams(new FormData(form)).toString();
    ir(accion.href, true);
  });

  window.addEventListener("popstate", function () {
    if (document.querySelector("[data-parcial]")) ir(window.location.href, false);
  });
})();
