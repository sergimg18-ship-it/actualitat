#!/usr/bin/env python3
"""Publica l'Actualitat Diària a la web app del mòbil (GitHub Pages).

La tasca programada «Actualitat diària» fa l'edició del dia, la publica a l'artefacte de
Claude i després la copia aquí amb aquest script. S'executa des de l'arrel del repositori.

  python3 publica.py EDICIO.html
      Escriu index.html a partir de l'edició publicada a l'artefacte: el document que
      comença pel <title> (el que fa la tasca) o la pàgina sencera tal com la serveix Claude.
      Hi afegeix la capçalera de l'app (manifest, icones, color de la barra i service worker).
      Escriu una línia «OK ...» i una altra que diu si cal copiar els fitxers de disseny:
        DISSENY AL DIA
        SINCRONITZA: disseny.css almanac.css ... (motiu)

  python3 publica.py --actiu NOM FITXER
      Copia al repositori un fitxer de disseny (css o js) llegit de l'artefacte, només si és
      vàlid: no buit, no una pàgina d'error, claus equilibrades i, per al js, sintaxi correcta.

  python3 publica.py --sincronitzat
      Apunta que avui s'han copiat tots els fitxers de disseny.

Els fitxers de disseny es tornen a copiar quan l'edició fa servir algun fitxer que aquí no hi
és, quan canvia l'estructura de la pàgina (la plantilla) o, si no, un cop per setmana.
"""
import datetime
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ARREL = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(ARREL, "index.html")
REGISTRE = os.path.join(ARREL, "disseny.json")
DIES_ENTRE_SINCRONITZACIONS = 7

CAPCALERA = """<!doctype html>
<html lang="ca">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="theme-color" content="#f5f2f9" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#120c26" media="(prefers-color-scheme: dark)">
<link rel="manifest" href="manifest.webmanifest">
<link rel="icon" type="image/png" href="icon-192.png">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Actualitat">
<style>:root{color-scheme:light;box-sizing:border-box;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}html{scroll-padding-top:env(safe-area-inset-top,0px)}body{margin:0;padding:0;font:14px -apple-system,BlinkMacSystemFont,sans-serif;background:#fff;color:#000}img{max-width:100%}[hidden]:not([hidden=until-found i]){display:none!important}</style>
</head>
<body>
"""

MARCA_PEU = "<!-- APP_MOBIL -->"
PEU = MARCA_PEU + """
<script>
/* app del mòbil: color de la barra segons el tema triat i funcionament sense connexió */
(function () {
  var arrel = document.documentElement;
  function barra() {
    var fosc = arrel.getAttribute("data-theme") === "dark";
    document.querySelectorAll('meta[name="theme-color"]').forEach(function (m) {
      m.removeAttribute("media");
      m.setAttribute("content", fosc ? "#120c26" : "#f5f2f9");
    });
  }
  if (window.MutationObserver) new MutationObserver(barra).observe(arrel, { attributes: true, attributeFilter: ["data-theme"] });
  if (arrel.getAttribute("data-theme")) barra();
  if ("serviceWorker" in navigator) addEventListener("load", function () {
    navigator.serviceWorker.register("sw.js").catch(function () {});
  });
})();
</script>
</body>
</html>
"""

DATA_LLARGA = re.compile(
    r"(dilluns|dimarts|dimecres|dijous|divendres|dissabte|diumenge), \d{1,2} d(?:e |')"
    r"[a-zç]+ de \d{4}")


def avui():
    try:
        from zoneinfo import ZoneInfo
        return datetime.datetime.now(ZoneInfo("Europe/Madrid")).date()
    except Exception:
        return datetime.date.today()


def falla(msg, codi=1):
    print("ERROR: " + msg)
    sys.exit(codi)


def contingut(text):
    """Treu l'embolcall <html>/<head>/<body> si n'hi ha i retorna el document de l'edició."""
    t = text.lstrip("﻿")
    cap = t.lstrip()[:200].lower()
    if cap.startswith("<!doctype") or cap.startswith("<html"):
        baix = t.lower()
        i = baix.find("<body")
        if i < 0:
            falla("la pàgina té <html> però no <body>")
        t = t[baix.index(">", i) + 1:]
        t = re.sub(r"(?is)\s*</body>\s*(</html>\s*)?$", "", t)
    if MARCA_PEU in t:
        t = t[:t.index(MARCA_PEU)]
    return t.strip("\n") + "\n"


def locals_de(html):
    """Fitxers del mateix lloc (css i js) que fa servir l'edició."""
    noms = []
    for m in re.finditer(r'<(?:link|script)\b[^>]*?\b(?:href|src)\s*=\s*"([^"]+)"', html, re.I):
        url = m.group(1).strip()
        if re.match(r"^(?:[a-z]+:|//|#|/)", url, re.I):
            continue
        url = url.split("?")[0].split("#")[0]
        if re.fullmatch(r"[\w.\-]+\.(?:css|js)", url) and url not in noms:
            noms.append(url)
    # els scripts poden afegir fulls d'estil pel seu compte (p. ex. inici.js afegeix astrolabi.css)
    for nom in list(noms):
        if nom.endswith(".js") and os.path.exists(os.path.join(ARREL, nom)):
            js = open(os.path.join(ARREL, nom), encoding="utf-8", errors="replace").read()
            for m in re.finditer(r'["\']([\w\-]+\.(?:css|js))["\']', js):
                if m.group(1) not in noms:
                    noms.append(m.group(1))
    return noms


def empremta(html):
    """Resum de l'estructura (etiquetes i classes, enllaços i scripts), sense el text."""
    sense_fulls = re.sub(r"(?is)<template\b.*?</template>", "", html)
    peces = set()
    for m in re.finditer(r"<([a-z][a-z0-9]*)\b([^>]*)>", sense_fulls, re.I):
        etiqueta = m.group(1).lower()
        cl = re.search(r'\bclass\s*=\s*"([^"]*)"', m.group(2))
        peces.add(etiqueta + "." + ".".join(sorted((cl.group(1) if cl else "").split())))
    lligams = re.findall(r"(?i)<(?:link|script)\b[^>]*>", html)
    base = "\n".join(sorted(peces)) + "\n--\n" + "\n".join(lligams)
    return hashlib.sha1(base.encode("utf-8")).hexdigest()


def registre():
    try:
        return json.load(open(REGISTRE, encoding="utf-8"))
    except Exception:
        return {}


def publica_edicio(fitxer):
    if not os.path.exists(fitxer):
        falla("no trobo el fitxer " + fitxer)
    text = open(fitxer, encoding="utf-8").read()
    doc = contingut(text)
    if len(doc) < 5000:
        falla("l'edició és massa curta (%d caràcters); no la publico" % len(doc))
    if "<title" not in doc.lower() or "<main" not in doc.lower():
        falla("l'edició no té <title> o <main>; no la publico")
    if "{{" in doc and "}}" in doc and re.search(r"\{\{[A-Z_]+\}\}", doc):
        falla("l'edició encara té marcadors {{...}} sense substituir; no la publico")
    with open(INDEX, "w", encoding="utf-8") as f:
        f.write(CAPCALERA + doc + PEU)

    data = DATA_LLARGA.search(doc)
    noticies = len(re.findall(r"(?i)<article\b", doc))
    print("OK index.html · edició %s · %d notícies" % (data.group(0) if data else "sense data", noticies))

    noms = locals_de(doc)
    reg = registre()
    motius = []
    falten = [n for n in noms if not os.path.exists(os.path.join(ARREL, n))]
    if falten:
        motius.append("falten " + ", ".join(falten))
    if reg.get("empremta") and reg.get("empremta") != empremta(doc):
        motius.append("ha canviat l'estructura de la pàgina")
    try:
        dies = (avui() - datetime.date.fromisoformat(reg["sincronitzat"])).days
    except Exception:
        dies = None
    if dies is None:
        motius.append("no consta cap sincronització")
    elif dies >= DIES_ENTRE_SINCRONITZACIONS:
        motius.append("revisió setmanal")
    if motius and noms:
        print("SINCRONITZA: %s (%s)" % (" ".join(noms), "; ".join(motius)))
    else:
        print("DISSENY AL DIA")


def treu_comentaris_i_cadenes(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'', '""', text)


def copia_actiu(nom, fitxer):
    if not re.fullmatch(r"[\w.\-]+\.(?:css|js)", nom):
        falla("nom de fitxer no vàlid: " + nom, 2)
    if not os.path.exists(fitxer):
        falla("no trobo el fitxer " + fitxer, 2)
    dades = open(fitxer, "rb").read()
    try:
        text = dades.decode("utf-8")
    except UnicodeDecodeError:
        print("REBUTJAT %s: no és text UTF-8" % nom)
        sys.exit(2)
    net = text.lstrip("﻿ \n\r\t")
    if len(dades) < 200:
        print("REBUTJAT %s: massa curt (%d bytes)" % (nom, len(dades)))
        sys.exit(2)
    if net.startswith("<"):
        print("REBUTJAT %s: sembla una pàgina HTML, no un %s" % (nom, nom.rsplit(".", 1)[1]))
        sys.exit(2)
    if nom.endswith(".css"):
        sense = treu_comentaris_i_cadenes(text)
        if sense.count("{") != sense.count("}"):
            print("REBUTJAT %s: les claus { } no quadren (fitxer tallat?)" % nom)
            sys.exit(2)
    if nom.endswith(".js") and shutil.which("node"):
        with tempfile.NamedTemporaryFile("wb", suffix=".js", delete=False) as t:
            t.write(dades)
        r = subprocess.run(["node", "--check", t.name], capture_output=True, text=True)
        os.unlink(t.name)
        if r.returncode != 0:
            linies = r.stderr.strip().splitlines()
            linia = next((l for l in linies if "Error" in l), linies[0] if linies else "error de sintaxi")
            print("REBUTJAT %s: %s" % (nom, linia))
            sys.exit(2)
    desti = os.path.join(ARREL, nom)
    if os.path.exists(desti) and open(desti, "rb").read() == dades:
        print("IGUAL %s" % nom)
        return
    with open(desti, "wb") as f:
        f.write(dades)
    print("ACTUALITZAT %s (%d bytes)" % (nom, len(dades)))


def sincronitzat():
    if not os.path.exists(INDEX):
        falla("encara no hi ha index.html")
    doc = contingut(open(INDEX, encoding="utf-8").read())
    reg = {"sincronitzat": avui().isoformat(), "empremta": empremta(doc), "fitxers": locals_de(doc)}
    with open(REGISTRE, "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
        f.write("\n")
    print("OK disseny sincronitzat (%s)" % ", ".join(reg["fitxers"]))


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "--actiu":
        copia_actiu(a[1], a[2])
    elif a == ["--sincronitzat"]:
        sincronitzat()
    elif len(a) == 1 and not a[0].startswith("--"):
        publica_edicio(a[0])
    else:
        print(__doc__)
        sys.exit(1)
