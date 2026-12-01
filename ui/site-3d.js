/* 30 nov 2026 (Mathieu : « j'aime vraiment les effets 3D quand tu scrolles, ca donne le gout de continuer ; a quelques places,
   sans alourdir le site, garder ca simple ») : trois effets, sans librairie (canvas 2D, ~6 Ko) :
   1. l'accueil : un slab fait de points holo, qui tourne doucement et se defait quand on descend ;
   2. le comparatif SlabIQ : 100 cartes qui arrivent en 3D, et s'allument selon le resultat du test (lu dans la page) ;
   3. partout : les blocs des sections se redressent en 3D quand on les voit.
   Rien si la personne a demande moins d'animations ; chaque effet ne tourne que lorsqu'il est a l'ecran. */
(function () {
  'use strict';
  if (!window.requestAnimationFrame || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)) return;
  var DPR = Math.min(window.devicePixelRatio || 1, 2), petit = innerWidth < 700;
  var HOLO = [[159, 230, 210], [185, 190, 255], [242, 179, 214], [241, 213, 142]];
  function holo(t) {
    t = ((t % 1) + 1) % 1; var k = t * 3, i = Math.min(2, Math.floor(k)), f = k - i, a = HOLO[i], b = HOLO[i + 1];
    return 'rgb(' + Math.round(a[0] + (b[0] - a[0]) * f) + ',' + Math.round(a[1] + (b[1] - a[1]) * f) + ',' + Math.round(a[2] + (b[2] - a[2]) * f) + ')';
  }
  var st = document.createElement('style');
  st.textContent = '.fx-slab{position:absolute; inset:0; width:100%; height:100%; z-index:0; pointer-events:none}' +
    '.fx-slab.fx-slab-cell{position:relative; inset:auto; display:block; height:300px; margin:6px 0 10px}' +
    '.fx-slab.fx-ap-cell{position:relative; inset:auto; display:block; height:170px; margin:-6px 0 6px}' +
    '.hero .visuel{transform-style:preserve-3d; will-change:transform}' +
    '.fx-grille{display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:clamp(16px,3vw,48px); max-width:620px; margin:30px auto 6px}' +
    '.fx-grille figure{margin:0} .fx-grille canvas{width:100%; display:block; aspect-ratio:1/1}' +
    '.fx-grille figcaption{margin-top:10px; font:600 15px/1.3 Barlow,sans-serif; color:var(--doux)} .fx-grille figcaption b{color:var(--texte)}' +
    '.fx-r{opacity:0; transform:perspective(900px) rotateX(16deg) translateY(46px); transform-origin:50% 100%}' +
    '.fx-r.fx-v{opacity:1; transform:none; transition:opacity .7s ease, transform .9s cubic-bezier(.2,.75,.2,1)}';
  document.head.appendChild(st);

  function quandVisible(el, f, seuil) {
    if (!('IntersectionObserver' in window)) { f(true); return; }
    new IntersectionObserver(function (es) { es.forEach(function (e) { f(e.isIntersecting); }); }, {threshold: seuil || 0}).observe(el);
  }
  // 1er dec 2026 (Mathieu : « je remonte, toutes les petites cartes ont disparu, ecran noir ») : sur l'iPhone, la barre de Safari qui
  // revient en remontant envoie un « resize » ; redimensionner une toile l'efface, et les 100 cartes (dessinees une seule fois)
  // ne revenaient plus. On ne touche la toile que si sa taille change vraiment, et on la redessine (apres) quand ca arrive.
  function toile(c, apres) {
    var x = c.getContext('2d'), w = 0, h = 0;
    function taille() { var r = c.getBoundingClientRect(), W2 = Math.round(r.width * DPR), H2 = Math.round(r.height * DPR);
      if (W2 === c.width && H2 === c.height && w) return false;
      w = r.width; h = r.height; c.width = W2; c.height = H2; x.setTransform(DPR, 0, 0, DPR, 0, 0); return true; }
    taille(); addEventListener('resize', function () { if (taille() && apres) apres(); });
    return {x: x, w: function () { return w; }, h: function () { return h; }};
  }

  // ---- 1a. les cartes de l'accueil s'inclinent en 3D avec la souris et en descendant
  var vis = document.querySelector('.hero .visuel'), mx = 0, my = 0;
  addEventListener('pointermove', function (e) { mx = e.clientX / innerWidth - 0.5; my = e.clientY / innerHeight - 0.5; }, {passive: true});
  if (vis) {
    var vu = false;
    var incl = function () {
      if (!vu) return;
      var r = vis.getBoundingClientRect(), p = Math.max(0, Math.min(1, (innerHeight * 0.35 - r.top) / Math.max(1, innerHeight)));
      vis.style.transform = 'perspective(1100px) rotateX(' + (p * 14 - my * 4).toFixed(2) + 'deg) rotateY(' + (-mx * 8 - p * 10).toFixed(2) + 'deg)';
      requestAnimationFrame(incl);
    };
    quandVisible(vis, function (v) { if (v && !vu) { vu = true; requestAnimationFrame(incl); } else if (!v) vu = false; });
  }
  // ---- 1b. un slab fait de points holo (« En resume ») : eclate quand on arrive, il se forme quand la section est la
  var zr = document.querySelector('#recap');
  if (zr) {
    zr.style.position = 'relative'; zr.style.overflow = 'hidden';
    // 1er dec 2026 (Mathieu, au cell : « la carte derriere, c'est bizarre ») : au cell, le slab n'est plus pale DERRIERE le titre et
    // les chiffres : il a sa propre place, entre le titre et les chiffres, et il y est plein
    var c1 = document.createElement('canvas'); c1.className = 'fx-slab' + (petit ? ' fx-slab-cell' : ''); c1.setAttribute('aria-hidden', 'true');
    var h2r = petit && zr.querySelector('.conteneur > h2');
    if (h2r) h2r.insertAdjacentElement('afterend', c1); else zr.insertBefore(c1, zr.firstChild);
    var cont = zr.querySelector('.conteneur'); if (cont) { cont.style.position = 'relative'; cont.style.zIndex = '1'; }
    if (!petit) { var st2 = document.createElement('style'); st2.textContent = '@media (min-width:900px){ #recap > .conteneur > *{margin-right:32%} }'; document.head.appendChild(st2); }
    var T1 = toile(c1), N = petit ? 420 : 900, P = [];
    var W = 1.3, H = 2.1, Lh = 0.42;                        // le slab : 1,3 x 2,1, son etiquette en haut
    function bord(n, x0, y0, x1, y1) { for (var i = 0; i < n; i++) { var f = Math.random(); P.push([x0 + (x1 - x0) * f, y0 + (y1 - y0) * f]); } }
    var q = N / 10;
    bord(q * 1.4, -W / 2, -H / 2, W / 2, -H / 2); bord(q * 1.4, -W / 2, H / 2, W / 2, H / 2);
    bord(q * 2, -W / 2, -H / 2, -W / 2, H / 2); bord(q * 2, W / 2, -H / 2, W / 2, H / 2);
    bord(q, -W / 2, -H / 2 + Lh, W / 2, -H / 2 + Lh);                               // le bas de l'etiquette
    bord(q * 0.6, -W / 2 + 0.12, -H / 2 + Lh + 0.12, W / 2 - 0.12, -H / 2 + Lh + 0.12);  // la carte dedans
    bord(q * 0.6, -W / 2 + 0.12, H / 2 - 0.12, W / 2 - 0.12, H / 2 - 0.12);
    bord(q * 0.4, -W / 2 + 0.12, -H / 2 + Lh + 0.12, -W / 2 + 0.12, H / 2 - 0.12); bord(q * 0.4, W / 2 - 0.12, -H / 2 + Lh + 0.12, W / 2 - 0.12, H / 2 - 0.12);
    while (P.length < N) { var u = Math.random(); P.push(u < 0.5 ? [(Math.random() - 0.5) * W, (u < 0.25 ? -1 : 1) * H / 2] : [(u < 0.75 ? -1 : 1) * W / 2, (Math.random() - 0.5) * H]); }
    P = P.map(function (p) {
      var a = Math.random() * 6.283, b = Math.acos(Math.random() * 2 - 1);
      return {x: p[0], y: p[1], z: (Math.random() - 0.5) * 0.12, dx: Math.sin(b) * Math.cos(a), dy: Math.sin(b) * Math.sin(a), dz: Math.cos(b), r: 0.6 + Math.random()};
    });
    var on1 = false, t0 = performance.now();
    function rendre1(now) {
      if (!on1) return;
      var t = (now - t0) / 1000, x = T1.x, w = T1.w(), h = T1.h();
      // 1er dec 2026 (Mathieu : « quand on est rendu sur la ligne, ca doit etre complet, la c'est encore un tas de pixels ») : le
      // slab est forme des que le haut de la section passe 60 % de l'ecran ; forme, il devient un vrai slab plein (k) et se tient droit
      var r = (petit && h2r ? c1 : zr).getBoundingClientRect(), p = Math.max(0, Math.min(1, (r.top - innerHeight * (petit && h2r ? 0.55 : 0.6)) / Math.max(1, innerHeight * 0.45)));
      var k = Math.max(0, Math.min(1, (0.1 - p) / 0.1)), lib = 1 - 0.85 * k;
      var ay = (Math.sin(t * 0.35) * 0.55 + mx * 0.6) * lib - p * 1.4, ax = (-0.18 + my * 0.3) * lib + p * 0.5;
      var cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(ax), sx = Math.sin(ax);
      // a l'ordi, le slab a sa colonne a droite (le texte et les chiffres lui laissent la place) ; au cell, derriere le texte
      var cr = cont ? cont.getBoundingClientRect() : {left: 0, width: w}, col = cr.width * 0.3;
      var s = petit ? (h2r ? Math.min(w * 0.5 / W, h * 0.84 / H) : Math.min(w * 0.6, h) * 0.42) : Math.min(col * 0.8 / W, h * 0.78 / H), ox = petit ? w * 0.5 : cr.left + cr.width - col / 2, oy = h * 0.5, e = p * p * 3.2;
      var pale = petit && !h2r;                          // pale seulement s'il est derriere le texte
      x.clearRect(0, 0, w, h);
      for (var i = 0; i < P.length; i++) {
        var o = P[i], X = o.x + o.dx * e, Y = o.y + o.dy * e, Z = o.z + o.dz * e;
        var x1 = X * cy + Z * sy, z1 = -X * sy + Z * cy, y1 = Y * cx - z1 * sx, z2 = Y * sx + z1 * cx;
        var f = 3.2 / (3.2 + z2), sx2 = ox + x1 * s * f, sy2 = oy + y1 * s * f;
        if (sx2 < -4 || sy2 < -4 || sx2 > w + 4 || sy2 > h + 4) continue;
        x.globalAlpha = Math.max(0, Math.min(1, (0.55 + 0.6 * f - 0.2) * (1 - p * 0.7) * (pale ? 0.45 : 1) * (1 - 0.8 * k)));
        x.fillStyle = holo((o.x + o.y) * 0.35 + t * 0.06);
        var d = o.r * (petit ? 1.9 : 2.2) * f; x.fillRect(sx2 - d / 2, sy2 - d / 2, d, d);
      }
      if (k > 0) {                                       // le slab plein : son boitier, son etiquette holo, sa carte et sa lettre
        var pr = function (X, Y) { var x1 = X * cy, z1 = -X * sy, y1 = Y * cx - z1 * sx, z2 = Y * sx + z1 * cx, f = 3.2 / (3.2 + z2); return [ox + x1 * s * f, oy + y1 * s * f]; };
        var quad = function (x0, y0, x1, y1) { var q = [pr(x0, y0), pr(x1, y0), pr(x1, y1), pr(x0, y1)]; x.beginPath(); x.moveTo(q[0][0], q[0][1]); for (var j = 1; j < 4; j++) x.lineTo(q[j][0], q[j][1]); x.closePath(); return q; };
        var a0 = pr(-W / 2, -H / 2), a1 = pr(W / 2, H / 2), gr = x.createLinearGradient(a0[0], a0[1], a1[0], a1[1]);
        gr.addColorStop(0, holo(0 + t * 0.06)); gr.addColorStop(0.5, holo(0.4 + t * 0.06)); gr.addColorStop(1, holo(0.8 + t * 0.06));
        x.globalAlpha = k * (pale ? 0.5 : 1);
        quad(-W / 2, -H / 2, W / 2, H / 2); x.fillStyle = 'rgba(21,21,25,.72)'; x.fill(); x.lineWidth = 2; x.strokeStyle = gr; x.stroke();
        quad(-W / 2 + 0.06, -H / 2 + 0.06, W / 2 - 0.06, -H / 2 + Lh - 0.04); x.fillStyle = gr; x.globalAlpha = k * (pale ? 0.4 : 0.85); x.fill();
        x.globalAlpha = k * (pale ? 0.5 : 1);
        quad(-W / 2 + 0.12, -H / 2 + Lh + 0.12, W / 2 - 0.12, H / 2 - 0.12); x.lineWidth = 1.5; x.stroke();
        var cc = pr(0, (Lh + 0.12) / 2), fs = Math.max(12, s * 0.62);
        x.font = '700 ' + fs.toFixed(0) + 'px "Barlow Condensed", Barlow, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
        x.fillStyle = gr; x.fillText('A+', cc[0], cc[1] + fs * 0.04);
      }
      x.globalAlpha = 1;
      requestAnimationFrame(rendre1);
    }
    quandVisible(c1, function (v) { if (v && !on1) { on1 = true; requestAnimationFrame(rendre1); } else if (!v) on1 = false; });
  }

  // ---- 1c. la page SlabIQ (« Une lettre. Toute la reponse. ») : un A+ fait de points holo, qui se forme a l'arrivee, tourne
  // doucement et se defait quand on descend vers les tests
  var pt = document.querySelector('#tests') && document.querySelector('.page-tete');
  if (pt) {
    pt.style.position = 'relative'; pt.style.overflow = 'hidden';
    // 1er dec 2026 (Mathieu, au cell : « ca fait bizarre, en arriere ») : au cell, le A+ n'est plus pale derriere le titre : il a sa
    // place au-dessus, plein ; a l'ordi, il reste a droite, a cote du titre
    var c3 = document.createElement('canvas'); c3.className = 'fx-slab' + (petit ? ' fx-ap-cell' : ''); c3.setAttribute('aria-hidden', 'true');
    var cn0 = petit && pt.querySelector('.conteneur');
    if (cn0) cn0.insertBefore(c3, cn0.firstChild); else pt.insertBefore(c3, pt.firstChild);
    var cn = pt.querySelector('.conteneur'); if (cn) { cn.style.position = 'relative'; cn.style.zIndex = '1'; }
    var T3 = toile(c3), Q = [], off = document.createElement('canvas'), ow = 220, oh = 120;
    off.width = ow; off.height = oh;
    var ox_ = off.getContext('2d'); ox_.fillStyle = '#fff'; ox_.font = '700 112px "Barlow Condensed", Barlow, sans-serif'; ox_.textAlign = 'center'; ox_.textBaseline = 'middle';
    ox_.fillText('A+', ow / 2, oh / 2 + 6);
    var px_ = ox_.getImageData(0, 0, ow, oh).data, pas = petit ? 4 : 3;
    for (var yy = 0; yy < oh; yy += pas) for (var xx = 0; xx < ow; xx += pas) if (px_[(yy * ow + xx) * 4 + 3] > 128) {
      var a3 = Math.random() * 6.283, b3 = Math.acos(Math.random() * 2 - 1), R = 1.6 + Math.random() * 1.4;
      Q.push({x: (xx - ow / 2) / 60, y: (yy - oh / 2) / 60, z: (Math.random() - 0.5) * 0.15, sx: R * Math.sin(b3) * Math.cos(a3), sy: R * Math.sin(b3) * Math.sin(a3), sz: R * Math.cos(b3), d: Math.random() * 0.5});
    }
    var on3 = false, t3 = null;
    var rendre3 = function (now) {
      if (!on3) return;
      if (t3 === null) t3 = now;
      var t = (now - t3) / 1000, x = T3.x, w = T3.w(), h = T3.h();
      var r = pt.getBoundingClientRect(), sc = Math.max(0, Math.min(1, -r.top / Math.max(1, r.height)));          // 0 en haut, 1 quand l'en-tete est passe
      var k = Math.max(0, Math.min(1, (t - 1.9) / 0.5)) * (1 - Math.max(0, Math.min(1, sc * 4))), lib = 1 - 0.9 * k;   // forme : plein et droit
      var ay = (Math.sin(t * 0.4) * 0.35 + mx * 0.5) * lib + sc * 1.2, ax = my * 0.25 * lib + sc * 0.4;
      var cy = Math.cos(ay), sy = Math.sin(ay), cx = Math.cos(ax), sx = Math.sin(ax);
      var s = cn0 ? Math.min(w * 0.16, h * 0.42) : petit ? Math.min(w * 0.42, h * 0.4) : Math.min(w * 0.16, h * 0.38), ox = cn0 ? w * 0.5 : petit ? w * 0.74 : w * 0.86, oy = h * 0.5;
      var pale3 = petit && !cn0;
      x.clearRect(0, 0, w, h);
      for (var i = 0; i < Q.length; i++) {
        var o = Q[i], k = Math.max(0, Math.min(1, (t - o.d) / 1.4)), e = 1 - Math.pow(1 - k, 3), m = Math.max(1 - e, sc * sc);
        var X = o.x + (o.sx - o.x) * m, Y = o.y + (o.sy - o.y) * m, Z = o.z + (o.sz - o.z) * m;
        var x1 = X * cy + Z * sy, z1 = -X * sy + Z * cy, y1 = Y * cx - z1 * sx, z2 = Y * sx + z1 * cx;
        var f = 3.4 / (3.4 + z2), X2 = ox + x1 * s * f, Y2 = oy + y1 * s * f;
        x.globalAlpha = Math.max(0, Math.min(1, (0.4 + 0.6 * f) * (1 - sc * 0.8) * (pale3 ? 0.4 : 0.95) * (1 - 0.85 * k)));
        x.fillStyle = holo(o.x * 0.12 + o.y * 0.1 + t * 0.05);
        var d = (petit ? 1.8 : 2.2) * f; x.fillRect(X2 - d / 2, Y2 - d / 2, d, d);
      }
      if (k > 0) {                                      // le A+ plein, en degrade holo, la ou les points l'ont dessine
        var fs = 112 / 60 * s, g3 = x.createLinearGradient(ox - 1.8 * s, oy - s, ox + 1.8 * s, oy + s);
        g3.addColorStop(0, holo(t * 0.05)); g3.addColorStop(0.5, holo(0.4 + t * 0.05)); g3.addColorStop(1, holo(0.8 + t * 0.05));
        x.font = '700 ' + fs.toFixed(0) + 'px "Barlow Condensed", Barlow, sans-serif'; x.textAlign = 'center'; x.textBaseline = 'middle';
        x.globalAlpha = k * (pale3 ? 0.45 : 1); x.fillStyle = g3; x.fillText('A+', ox, oy + 6 / 60 * s);
      }
      x.globalAlpha = 1;
      requestAnimationFrame(rendre3);
    };
    var partir3 = function () { quandVisible(c3, function (v) { if (v && !on3) { on3 = true; requestAnimationFrame(rendre3); } else if (!v) on3 = false; }); };
    if (document.fonts && document.fonts.load) document.fonts.load('700 112px "Barlow Condensed"').then(function () {
      Q = []; ox_.clearRect(0, 0, ow, oh); ox_.fillText('A+', ow / 2, oh / 2 + 6); px_ = ox_.getImageData(0, 0, ow, oh).data;
      for (var yy = 0; yy < oh; yy += pas) for (var xx = 0; xx < ow; xx += pas) if (px_[(yy * ow + xx) * 4 + 3] > 128) {
        var a3 = Math.random() * 6.283, b3 = Math.acos(Math.random() * 2 - 1), R = 1.6 + Math.random() * 1.4;
        Q.push({x: (xx - ow / 2) / 60, y: (yy - oh / 2) / 60, z: (Math.random() - 0.5) * 0.15, sx: R * Math.sin(b3) * Math.cos(a3), sy: R * Math.sin(b3) * Math.sin(a3), sz: R * Math.cos(b3), d: Math.random() * 0.5});
      }
      partir3();
    }, partir3); else partir3();
  }

  // ---- 2. les 100 cartes du comparatif (les chiffres viennent de la page, refaite a chaque test)
  var cmp = document.querySelector('.cmp-un .cmp-d');
  if (cmp) {
    var bA = cmp.querySelector('.cmp-a'), bS = cmp.querySelector('.cmp-s');
    var nA = Math.round(parseFloat((bA && bA.style.getPropertyValue('--w')) || '0')), nS = Math.round(parseFloat((bS && bS.style.getPropertyValue('--w')) || '0'));
    if (nA > 0 && nA <= 100 && nS >= 0 && nS <= 100) {
      var en = document.documentElement.lang === 'en' || document.body.classList.contains('en');
      var gr = document.createElement('div'); gr.className = 'fx-grille'; gr.setAttribute('aria-hidden', 'true');
      gr.innerHTML = '<figure><canvas></canvas><figcaption><span class="fr"><b>' + nA + ' cartes sur 100</b> avec le Radar Pro</span><span class="en"><b>' + nA + ' cards out of 100</b> with the Pro Radar</span></figcaption></figure>' +
        '<figure><canvas></canvas><figcaption><span class="fr"><b>' + nS + ' sur 100</b> seul</span><span class="en"><b>' + nS + ' out of 100</b> on your own</span></figcaption></figure>';
      (cmp.closest('.cmp') || cmp).insertAdjacentElement('afterend', gr);
      void en;
      var cs = gr.querySelectorAll('canvas'), tg = null, on2 = false;
      var redessiner = function () { if (tg === 'fin') { tg = -1e7; on2 = true; requestAnimationFrame(function (n) { tg = n - 1e7; rendre2(n); }); } };   // l'image finie, tout de suite
      var G = [[toile(cs[0], redessiner), nA, true], [toile(cs[1], redessiner), nS, false]];
      var ordre = []; for (var k = 0; k < 100; k++) ordre.push(k);
      ordre.sort(function () { return Math.random() - 0.5; });
      function rendre2(now) {
        if (!on2) return;
        if (tg === null) tg = now;
        var t = (now - tg) / 1000, fini = true;
        G.forEach(function (g) {
          var T = g[0], x = T.x, w = T.w(), h = T.h(), n = g[1], c = Math.min(w, h) / 10, cw = c * 0.62, ch = c * 0.84;
          x.clearRect(0, 0, w, h);
          for (var i = 0; i < 100; i++) {
            var col = i % 10, row = Math.floor(i / 10), d = ordre[i] * 0.011, a = Math.max(0, Math.min(1, (t - d) / 0.7));
            if (a < 1) fini = false;
            var e = 1 - Math.pow(1 - a, 3), z = (1 - e) * 2.4, f = 1 / (1 + z);
            var cxp = (col + 0.5) * c, cyp = (row + 0.5) * c, mx = w / 2, my = h / 2;
            var X = mx + (cxp - mx) * f, Y = my + (cyp - my) * f - (1 - e) * 30, rot = (1 - e) * (i % 2 ? 1.2 : -1.2);
            var lit = i < n, glow = lit ? Math.max(0, Math.min(1, (t - 1.4 - i * 0.008) / 0.4)) : 0;
            if (lit && glow < 1) fini = false;
            x.save(); x.translate(X, Y); x.rotate(rot); x.scale(f * Math.max(0.2, Math.abs(Math.cos(rot))), f);
            x.globalAlpha = e;
            x.fillStyle = lit && glow > 0 ? holo(i / 100 + t * 0.05) : '#2B2A32';
            if (lit && glow > 0) x.globalAlpha = e * (0.35 + 0.65 * glow);
            x.beginPath(); if (x.roundRect) x.roundRect(-cw / 2, -ch / 2, cw, ch, c * 0.1); else x.rect(-cw / 2, -ch / 2, cw, ch); x.fill();
            x.restore();
          }
          x.globalAlpha = 1;
        });
        if (!fini) requestAnimationFrame(rendre2); else { on2 = false; tg = 'fin'; }
      }
      // et chaque fois que la grille revient a l'ecran, on la redessine finie (Safari peut vider une toile sortie de l'ecran)
      quandVisible(gr, function (v) { if (v && tg === null && !on2) { on2 = true; requestAnimationFrame(rendre2); } }, 0.35);
      quandVisible(gr, function (v) { if (v) redessiner(); }, 0);
    }
  }

  // ---- 3. les blocs des sections se redressent en 3D (une fois)
  if ('IntersectionObserver' in window) {
    var blocs = document.querySelectorAll('main section > .conteneur > *, body > section > .conteneur > *, section:not(.hero) > .conteneur > *');
    var io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add('fx-v'); io.unobserve(e.target); } }); },
      {rootMargin: '0px 0px -8% 0px', threshold: 0.08});
    Array.prototype.forEach.call(blocs, function (b) {
      if (b.closest('.hero') || b.getBoundingClientRect().top < innerHeight) return;      // ce qu'on voit en arrivant : rien a faire
      b.classList.add('fx-r'); io.observe(b);
    });
  }
})();
