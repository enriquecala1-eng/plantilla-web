// Menú móvil accesible. Nada más: la web funciona sin JavaScript.
(function () {
  var boton = document.querySelector(".menu-boton");
  var menu = document.getElementById("menu");
  if (!boton || !menu) return;
  boton.addEventListener("click", function () {
    var abierto = menu.classList.toggle("abierto");
    boton.setAttribute("aria-expanded", abierto);
    boton.setAttribute("aria-label", abierto ? "Cerrar menú" : "Abrir menú");
  });
  menu.addEventListener("click", function (e) {
    if (e.target.tagName === "A") { menu.classList.remove("abierto"); boton.setAttribute("aria-expanded", false); }
  });
})();
