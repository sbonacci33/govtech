// Todas las cifras llegan calculadas desde Python. La interfaz solo cambia la vista.
const periodos = document.querySelectorAll("[data-periodo]");
const movil = window.matchMedia("(max-width: 820px)");

for (const boton of periodos) {
  boton.addEventListener("click", () => {
    for (const opcion of periodos) {
      opcion.setAttribute("aria-pressed", String(opcion === boton));
    }
    for (const vista of document.querySelectorAll("[data-vista]")) {
      vista.hidden = vista.dataset.vista !== boton.dataset.periodo;
    }
  });
}

function enfocar(elemento) {
  elemento.focus({ preventScroll: true });
  elemento.scrollIntoView({ block: "start" });
}

function seleccionar(panel, boton) {
  for (const fila of panel.querySelectorAll(".fila")) {
    fila.setAttribute("aria-pressed", String(fila === boton));
    document.getElementById(fila.dataset.ficha).hidden = fila !== boton;
  }
}

for (const panel of document.querySelectorAll(".panel")) {
  const filas = [...panel.querySelectorAll(".fila")];
  const desplegar = panel.querySelector(".desplegar");

  for (const fila of filas) {
    fila.addEventListener("click", () => {
      seleccionar(panel, fila);
      if (movil.matches) enfocar(document.getElementById(fila.dataset.ficha));
    });
  }

  desplegar?.addEventListener("click", () => {
    const abrir = desplegar.getAttribute("aria-expanded") === "false";
    desplegar.setAttribute("aria-expanded", String(abrir));
    for (const texto of desplegar.querySelectorAll("span")) texto.hidden = !texto.hidden;
    for (const fila of filas.slice(5)) {
      fila.closest("li").hidden = !abrir;
      if (!abrir && fila.getAttribute("aria-pressed") === "true") {
        seleccionar(panel, filas[0]);
      }
    }
  });

  for (const volver of panel.querySelectorAll(".volver")) {
    volver.addEventListener("click", () => enfocar(panel.querySelector(".temas")));
  }
}

for (const boton of document.querySelectorAll("[data-modal]")) {
  boton.addEventListener("click", () => {
    document.getElementById(boton.dataset.modal).showModal();
  });
}
for (const ventana of document.querySelectorAll("dialog")) {
  ventana.addEventListener("click", (evento) => {
    if (evento.target === ventana) ventana.close();
  });
}

document.querySelector("#imprimir").addEventListener("click", () => window.print());
document.querySelector("#corte")?.addEventListener("change", (evento) => {
  const url = new URL(location.href);
  url.searchParams.set("corte", evento.target.value);
  location.assign(url);
});
