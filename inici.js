/* Actualitat Diària · inici.js
   S'executa abans de pintar la pàgina: tria l'aspecte (Astrolabi, Almanac o un dels clàssics:
   Jardí, Diari, Titulars), el tema clar/fosc i la mida del text que el lector tenia desats, i
   activa només el full d'estil que toca (astrolabi.css, almanac.css o disseny.css). La resta ho
   fa disseny.js. */
(function () {
  var arrel = document.documentElement;
  function llegeix(k) { try { return localStorage.getItem(k); } catch (e) { return null; } }
  /* «pell» diu quin aspecte ha triat el lector; si no n'ha triat cap, l'Astrolabi */
  var pell = llegeix("pell");
  if (pell !== "almanac" && pell !== "classic") pell = "astrolabi";
  var classic = pell === "classic";
  var format = llegeix("format");
  if (format !== "diari" && format !== "titulars") format = "jardi";
  if (!classic) format = pell;
  var tema = llegeix("tema");
  if (tema !== "light" && tema !== "dark") {
    /* sense tria desada: els clàssics són foscos, com sempre; els altres segueixen el sistema */
    tema = classic ? "dark" : arrel.getAttribute("data-theme");
    if (tema !== "light" && tema !== "dark") {
      tema = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light";
    }
  }
  arrel.setAttribute("data-format", format);
  arrel.setAttribute("data-theme", tema);
  var mida = llegeix("mida");
  if (mida === "0" || mida === "2" || mida === "3") arrel.setAttribute("data-mida", mida);
  if (llegeix("vista") === "titulars") arrel.setAttribute("data-vista", "titulars");
  if (!arrel.lang) arrel.lang = "ca";
  var a = document.getElementById("css-almanac"), c = document.getElementById("css-classic"), s = document.getElementById("css-astrolabi");
  /* una edició feta amb la plantilla d'abans no porta l'enllaç a astrolabi.css: s'hi afegeix aquí */
  if (!s) {
    s = document.createElement("link");
    s.id = "css-astrolabi"; s.rel = "stylesheet"; s.href = "astrolabi.css";
    (a && a.parentNode ? a.parentNode : document.head).insertBefore(s, a ? a.nextSibling : null);
  }
  if (!document.getElementById("lletres-astrolabi")) {
    var l = document.createElement("link");
    l.id = "lletres-astrolabi"; l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=Alegreya:ital,wght@0,400;0,500;0,700;0,800;1,400;1,500&family=Alegreya+Sans:ital,wght@0,400;0,500;0,700;1,400&display=swap";
    document.head.appendChild(l);
  }
  s.media = format === "astrolabi" ? "all" : "not all";
  if (a) a.media = format === "almanac" ? "all" : "not all";
  if (c) c.media = classic ? "all" : "not all";
})();
