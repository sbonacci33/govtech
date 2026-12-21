// Los enlaces con fragmento funcionan en el servidor y en la copia sin conexión.
(() => {
  const paginas = new Map(Array.from(document.querySelectorAll("[data-pagina]"), p => [p.id, p]));
  const enlaces = document.querySelectorAll("#secciones a");
  const boton = document.querySelector(".menu");
  const contenido = document.getElementById("contenido");
  const primera = location.pathname === "/radar" ? "agenda" : "inicio";

  function menu(abierto) {
    boton.setAttribute("aria-expanded", String(abierto));
  }

  function navegar(alCargar = false) {
    let destino = location.hash.slice(1);
    try {
      destino = decodeURIComponent(destino);
    } catch {
      destino = "";
    }
    const pagina = paginas.get(destino) || paginas.get(primera);
    for (const p of paginas.values()) p.hidden = p !== pagina;
    for (const enlace of enlaces) {
      if (enlace.hash === "#" + pagina.dataset.pagina) enlace.setAttribute("aria-current", "page");
      else enlace.removeAttribute("aria-current");
    }
    menu(false);
    document.title = pagina.dataset.titulo + " · Síntesis";
    if (!alCargar) pagina.focus({ preventScroll: true });
    window.scrollTo(0, 0);
  }

  boton.addEventListener("click", () => menu(boton.getAttribute("aria-expanded") !== "true"));
  document.addEventListener("keydown", evento => {
    if (evento.key === "Escape" && boton.getAttribute("aria-expanded") === "true") {
      menu(false);
      boton.focus();
    }
  });

  document.addEventListener("click", evento => {
    const enlace = evento.target.closest("a");
    if (!boton.contains(evento.target)) menu(false);
    if (evento.target.closest("[data-imprimir]")) window.print();
    if (enlace?.hash === "#contenido") {
      evento.preventDefault();
      contenido.focus();
    } else if (enlace && enlace.hash && enlace.hash === location.hash) {
      evento.preventDefault();
      navegar();
    }
  });

  for (const selector of document.querySelectorAll("[data-corte]")) {
    selector.addEventListener("change", () => {
      const url = new URL(location.href);
      url.searchParams.set("corte", selector.value);
      location.assign(url);
    });
  }

  window.addEventListener("hashchange", () => navegar());
  navegar(true);
})();
