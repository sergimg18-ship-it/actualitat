# Actualitat Diària

Ciència, tecnologia i IA, espai i espiritualitat: el resum de cada dia, com a web app per al mòbil.

**https://sergimg18-ship-it.github.io/actualitat/**

Cada matí, la tasca programada «Actualitat diària» publica l'edició del dia a l'artefacte de Claude i, després, en copia l'HTML aquí amb `publica.py`. L'script hi afegeix la capçalera de l'app (manifest, icones i service worker) i, quan cal, torna a copiar els fitxers de disseny de l'artefacte (`disseny.css`, `almanac.css`, `astrolabi.css`, `inici.js`, `disseny.js`). Ho fa quan canvia l'estructura de la pàgina i, en tot cas, un cop per setmana.

No editeu `index.html` a mà: cada dia se sobreescriu.
