/* Atlas das árvores do Porto: mapa em canvas + passos de texto. Dados inline (#dados). */
(function () {
  'use strict';
  var D = JSON.parse(document.getElementById('dados').textContent);
  var A = D.arvores, N = D.total, O = D.origem;
  var $ = function (id) { return document.getElementById(id); };
  var fmt = function (n) { return n.toLocaleString('pt-PT'); };
  var REDUZIDO = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- cores (tokens do site + uma cor por género em destaque) ----
  var VERDE = '#0B5232', PALIDO = '#AFBBB3', TINTA = '#1B2420';
  var COR_GEN = { Quercus: '#8B5E34', Acer: '#A8324F', Platanus: '#6F9B2E', Pinus: '#1E6B8A', Populus: '#7A6BB0', Camellia: '#D9689A' };
  var COR_INV = '#A8324F';
  var INVASORAS = D.invasoras;                         // espécies do anexo II do Decreto-Lei 92/2019 presentes no inventário

  // ---- espécies e géneros por árvore ----
  var esp = D.especies;
  var genNomes = [], genIdx = {};
  var espGen = esp.map(function (e) {
    var g = e.nome.split(' ')[0];
    if (!(g in genIdx)) { genIdx[g] = genNomes.length; genNomes.push(g); }
    return genIdx[g];
  });
  var espInv = esp.map(function (e) {
    return INVASORAS.indexOf(e.nome) >= 0;
  });
  var tx = A.x, ty = A.y, te = A.esp, ti = A.idade, tf = A.fr, tr = A.rua;

  // ---- estado ----
  var estado = { nome: 'cidade', arg: null };
  var selEsp = -1;                                   // espécie isolada (passo «especies»)
  var idadesOn = D.idades.map(function () { return true; });
  var cls = new Uint8Array(N);                       // 0 oculta, 1 verde, 2 destaque, 3 pálida
  var corDestaque = VERDE;
  var nVis = N;

  // ---- vista ----
  var cv = $('mapa'), ctx = cv.getContext('2d');
  var W = 1, H = 1, DPR = 1;
  var vista = { s: 0.05, cx: O.largura / 2, cy: O.altura / 2 }, vista0 = null;
  var reveal = REDUZIDO ? 2 : 0;

  function ajustar() {
    var r = cv.getBoundingClientRect();
    DPR = Math.min(window.devicePixelRatio || 1, 2.5);
    W = Math.max(1, r.width); H = Math.max(1, r.height);
    cv.width = Math.round(W * DPR); cv.height = Math.round(H * DPR);
    var topo = 64, fundo = window.innerWidth > 820 ? 110 : 62;      // margens para a barra de partes e para o filtro
    var s = Math.min((W - 48) / O.largura, (H - topo - fundo - 24) / O.altura);
    var mudou = !vista0;
    vista0 = { s: s, cx: O.largura / 2, cy: O.altura / 2 - (fundo - topo) / (2 * s) };
    if (mudou) vista = { s: vista0.s, cx: vista0.cx, cy: vista0.cy };
    desenhar();
  }
  function paraEcra(X, Y) { return [(X - vista.cx) * vista.s + W / 2, H / 2 - (Y - vista.cy) * vista.s]; }
  function paraMundo(px, py) { return [(px - W / 2) / vista.s + vista.cx, vista.cy - (py - H / 2) / vista.s]; }
  function limitar() {
    vista.s = Math.max(vista0.s * 0.8, Math.min(vista0.s * 60, vista.s));
    vista.cx = Math.max(-500, Math.min(O.largura + 500, vista.cx));
    vista.cy = Math.max(-500, Math.min(O.altura + 500, vista.cy));
  }

  // ---- ruas e freguesias: Path2D em coordenadas do mundo ----
  function caminho(listas) {
    var p = new Path2D();
    listas.forEach(function (c) { p.moveTo(c[0], c[1]); for (var i = 2; i < c.length; i += 2) p.lineTo(c[i], c[i + 1]); });
    return p;
  }
  var R = D.ruas;
  var P = {
    pCom: caminho(R.principais_com), pSem: caminho(R.principais_sem),
    lCom: caminho(R.locais_com), lSem: caminho(R.locais_sem)
  };
  var nFreg = D.freguesias.length;
  var pFreg = [], centro = [];
  for (var f = 0; f < nFreg; f++) pFreg.push(new Path2D());
  var maior = []; D.fronteiras.forEach(function (b) {
    var c = b.c, p = pFreg[b.f];
    p.moveTo(c[0], c[1]); for (var i = 2; i < c.length; i += 2) p.lineTo(c[i], c[i + 1]); p.closePath();
    var area = 0; for (var j = 0; j + 3 < c.length; j += 2) area += c[j] * c[j + 3] - c[j + 2] * c[j + 1];
    area = Math.abs(area / 2);
    if (!maior[b.f] || area > maior[b.f]) {
      maior[b.f] = area; var sx = 0, sy = 0, k = c.length / 2;
      for (var m = 0; m < c.length; m += 2) { sx += c[m]; sy += c[m + 1]; } centro[b.f] = [sx / k, sy / k];
    }
  });
  var nomeCurto = D.freguesias.map(function (n) {
    var t = n.replace('União das freguesias de ', ''), partes = t.split(/, | e /);
    return partes.length > 1 ? partes[0] + ' e outras' : t;
  });
  var porFreg = {}; D.por_freguesia.forEach(function (r) { porFreg[r.freguesia] = r; });
  var dens = D.freguesias.map(function (n) { return porFreg[n].por_100m; });

  // ---- índice espacial (grelha de 80 m) para o rato ----
  var CEL = 80, GX = Math.ceil(O.largura / CEL) + 1, GY = Math.ceil(O.altura / CEL) + 1;
  var cInicio = new Int32Array(GX * GY + 1), cItens = new Int32Array(N);
  (function () {
    var cont = new Int32Array(GX * GY);
    for (var i = 0; i < N; i++) cont[Math.floor(ty[i] / CEL) * GX + Math.floor(tx[i] / CEL)]++;
    for (var c = 0; c < GX * GY; c++) cInicio[c + 1] = cInicio[c] + cont[c];
    var pos = cInicio.slice(0, GX * GY);
    for (var j = 0; j < N; j++) { var k = Math.floor(ty[j] / CEL) * GX + Math.floor(tx[j] / CEL); cItens[pos[k]++] = j; }
  })();
  function maisPerto(X, Y, raioM) {
    var gx0 = Math.floor((X - raioM) / CEL), gx1 = Math.floor((X + raioM) / CEL), gy0 = Math.floor((Y - raioM) / CEL), gy1 = Math.floor((Y + raioM) / CEL);
    var melhor = -1, d2m = raioM * raioM;
    for (var gy = Math.max(0, gy0); gy <= Math.min(GY - 1, gy1); gy++)
      for (var gx = Math.max(0, gx0); gx <= Math.min(GX - 1, gx1); gx++) {
        var c = gy * GX + gx;
        for (var q = cInicio[c]; q < cInicio[c + 1]; q++) {
          var i = cItens[q]; if (!cls[i]) continue;
          var dx = tx[i] - X, dy = ty[i] - Y, d2 = dx * dx + dy * dy;
          if (d2 < d2m) { d2m = d2; melhor = i; }
        }
      }
    return melhor;
  }

  // ---- classes de cada árvore segundo o estado ----
  function visivelIdade(i) {
    var a = ti[i];
    if (a === 255) return idadesOn.every(Boolean);
    return idadesOn[a];
  }
  function recalcular() {
    var nome = estado.nome, arg = estado.arg;
    var g = (nome === 'genero' && arg in genIdx) ? genIdx[arg] : -1;
    corDestaque = nome === 'genero' ? (COR_GEN[arg] || VERDE) : nome === 'invasoras' ? COR_INV : VERDE;
    var pale = ['freguesias', 'densidade', 'ruas', 'classif'].indexOf(nome) >= 0;
    nVis = 0;
    for (var i = 0; i < N; i++) {
      if (!visivelIdade(i)) { cls[i] = 0; continue; }
      var c = 1;
      if (pale) c = 3;
      else if (nome === 'especies' && selEsp >= 0) c = te[i] === selEsp ? 2 : 3;
      else if (g >= 0) c = espGen[te[i]] === g ? 2 : 3;
      else if (nome === 'invasoras') c = espInv[te[i]] ? 2 : 3;
      cls[i] = c; nVis++;
    }
    $('c-n').textContent = fmt(nVis);
    $('c-txt').textContent = nVis === N ? 'árvores' : 'árvores, com este filtro de idade';
  }

  // ---- desenho ----
  var pendente = false;
  function desenhar() { if (!pendente) { pendente = true; requestAnimationFrame(pintar); } }
  function pintar() {
    pendente = false;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, cv.width, cv.height);
    var s = vista.s;
    ctx.setTransform(s * DPR, 0, 0, -s * DPR, (W / 2 - vista.cx * s) * DPR, (H / 2 + vista.cy * s) * DPR);
    var px = 1 / s;                                    // 1 px do ecrã em metros
    var nome = estado.nome;
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';

    // freguesias (preenchimento)
    if (nome === 'freguesias' || nome === 'densidade') {
      var dmax = Math.max.apply(null, dens), dmin = Math.min.apply(null, dens);
      for (var f = 0; f < nFreg; f++) {
        var r = porFreg[D.freguesias[f]];
        ctx.globalAlpha = nome === 'freguesias' ? 0.34 : 0.08 + 0.62 * (r.por_100m - dmin) / (dmax - dmin || 1);
        ctx.fillStyle = nome === 'freguesias' ? (COR_GEN[r.genero_dominante] || '#8C9A91') : VERDE;
        ctx.fill(pFreg[f]);
      }
      ctx.globalAlpha = 1;
    }
    // ruas
    var ruasVivas = nome === 'ruas' || nome === 'densidade';
    ctx.lineWidth = (ruasVivas ? 1.5 : 0.8) * px;
    if (ruasVivas) {
      ctx.strokeStyle = '#B7ADA0'; ctx.lineWidth = 1.5 * px; ctx.stroke(P.lSem); ctx.lineWidth = 2.1 * px; ctx.stroke(P.pSem);
      ctx.strokeStyle = '#1F8A55'; ctx.lineWidth = 1.7 * px; ctx.stroke(P.lCom); ctx.lineWidth = 2.4 * px; ctx.stroke(P.pCom);
    } else {
      ctx.strokeStyle = '#CFD7D2'; ctx.lineWidth = 0.8 * px; ctx.stroke(P.lCom); ctx.stroke(P.lSem);
      ctx.strokeStyle = '#BBC5BF'; ctx.lineWidth = 1.3 * px; ctx.stroke(P.pCom); ctx.stroke(P.pSem);
    }
    // limites das freguesias
    if (nome === 'freguesias' || nome === 'densidade') {
      ctx.strokeStyle = 'rgba(27,36,32,.55)'; ctx.lineWidth = 1.2 * px;
      pFreg.forEach(function (p) { ctx.stroke(p); });
    }

    // árvores, por classe
    var raio = Math.max(0.95, Math.min(6, 0.95 + 0.9 * Math.log(Math.max(1, s / vista0.s)) / Math.LN2)) * px;
    var lim = reveal >= 1.001 ? 1e9 : reveal * O.largura;
    var estilos = [null, [VERDE, 0.62], [corDestaque, 0.9], [PALIDO, nome === 'classif' ? 0.55 : 0.5]];
    var xmin = paraMundo(-10, 0)[0], xmax = paraMundo(W + 10, 0)[0], ymin = paraMundo(0, H + 10)[1], ymax = paraMundo(0, -10)[1];
    for (var c = 3; c >= 1; c--) {
      ctx.fillStyle = estilos[c][0]; ctx.globalAlpha = estilos[c][1];
      ctx.beginPath();
      var d = raio * 2;
      for (var i = 0; i < N; i++) {
        if (cls[i] !== c) continue;
        var x = tx[i], y = ty[i];
        if (x > lim || x < xmin || x > xmax || y < ymin || y > ymax) continue;
        if (raio < 1.7 * px) ctx.rect(x - raio, y - raio, d, d);
        else { ctx.moveTo(x + raio, y); ctx.arc(x, y, raio, 0, 6.2832); }
      }
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    // classificadas (anéis)
    if (nome === 'classif') {
      D.classificadas.forEach(function (k) {
        if (k.idade && !visivelIdadeNome(k.idade)) return;
        var dentro = !estado.arg || k.especie.indexOf(estado.arg) === 0;
        ctx.globalAlpha = dentro ? 1 : 0.18;
        ctx.beginPath(); ctx.arc(k.x, k.y, 6.2 * px, 0, 6.2832); ctx.fillStyle = '#FAFAF7'; ctx.fill();
        ctx.beginPath(); ctx.arc(k.x, k.y, 4.2 * px, 0, 6.2832); ctx.fillStyle = VERDE; ctx.fill();
        if (ficha && ficha.k === k) { ctx.beginPath(); ctx.arc(k.x, k.y, 9 * px, 0, 6.2832); ctx.strokeStyle = TINTA; ctx.lineWidth = 2 * px; ctx.stroke(); }
      });
      ctx.globalAlpha = 1;
    }

    // etiquetas das freguesias (em ecrã, com halo)
    if (nome === 'freguesias' || nome === 'densidade') {
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      ctx.font = '600 ' + (W < 600 ? 10 : 12) + 'px "Schibsted Grotesk", system-ui, sans-serif'; ctx.textAlign = 'center';
      for (var q = 0; q < nFreg; q++) {
        var p2 = paraEcra(centro[q][0], centro[q][1]), r2 = porFreg[D.freguesias[q]];
        var txt = nome === 'densidade' ? nomeCurto[q] + ' · ' + String(r2.por_100m).replace('.', ',') : nomeCurto[q];
        ctx.lineWidth = 4; ctx.strokeStyle = 'rgba(250,250,247,.92)'; ctx.strokeText(txt, p2[0], p2[1]);
        ctx.fillStyle = TINTA; ctx.fillText(txt, p2[0], p2[1]);
      }
    }
  }
  function visivelIdadeNome(n) { var a = D.idades.indexOf(n); return a < 0 ? idadesOn.every(Boolean) : idadesOn[a]; }

  // ---- revelação inicial: a cidade desenha-se de poente para nascente ----
  function revelar(t0) {
    var t = (performance.now() - t0) / 2600;
    reveal = Math.min(1.01, 1 - Math.pow(1 - Math.min(1, t), 2.2) + (t >= 1 ? 0.01 : 0));
    desenhar();
    if (reveal < 1.001) requestAnimationFrame(function () { revelar(t0); });
  }

  // ---- interacção: arrastar, roda, pinça, teclado ----
  var ptrs = {}, arrasto = null, pinca = null;
  function pos(e) { var r = cv.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }
  function zoomEm(px, py, fator) {
    var m = paraMundo(px, py); vista.s *= fator; limitar();
    vista.cx = m[0] - (px - W / 2) / vista.s; vista.cy = m[1] + (py - H / 2) / vista.s; limitar(); desenhar();
  }
  cv.addEventListener('pointerdown', function (e) {
    cv.setPointerCapture(e.pointerId); ptrs[e.pointerId] = pos(e);
    var ids = Object.keys(ptrs);
    if (ids.length === 1) arrasto = { p: pos(e), cx: vista.cx, cy: vista.cy, moveu: false };
    else if (ids.length === 2) { var a = ptrs[ids[0]], b = ptrs[ids[1]]; pinca = { d: Math.hypot(a[0] - b[0], a[1] - b[1]) }; arrasto = null; }
  });
  cv.addEventListener('pointermove', function (e) {
    var p = pos(e);
    if (ptrs[e.pointerId]) ptrs[e.pointerId] = p;
    var ids = Object.keys(ptrs);
    if (pinca && ids.length === 2) {
      var a = ptrs[ids[0]], b = ptrs[ids[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]);
      zoomEm((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, d / pinca.d); pinca.d = d; esconderDica(); return;
    }
    if (arrasto && ptrs[e.pointerId]) {
      var dx = p[0] - arrasto.p[0], dy = p[1] - arrasto.p[1];
      if (Math.abs(dx) + Math.abs(dy) > 4) arrasto.moveu = true;
      if (arrasto.moveu) { vista.cx = arrasto.cx - dx / vista.s; vista.cy = arrasto.cy + dy / vista.s; limitar(); desenhar(); esconderDica(); }
    } else if (e.pointerType === 'mouse') dica(p);
  });
  function fim(e) {
    var moveu = arrasto && arrasto.moveu; delete ptrs[e.pointerId];
    if (Object.keys(ptrs).length < 2) pinca = null;
    if (e.type === 'pointerup' && arrasto && !moveu) tocar(pos(e));
    if (!Object.keys(ptrs).length) arrasto = null;
  }
  cv.addEventListener('pointerup', fim); cv.addEventListener('pointercancel', fim);
  cv.addEventListener('pointerleave', function () { esconderDica(); });
  cv.addEventListener('wheel', function (e) { e.preventDefault(); var p = pos(e); zoomEm(p[0], p[1], Math.exp(-e.deltaY * 0.0016)); }, { passive: false });
  cv.addEventListener('dblclick', function (e) { var p = pos(e); zoomEm(p[0], p[1], 2); });
  cv.addEventListener('keydown', function (e) {
    var passo = 60 / vista.s, k = e.key;
    if (k === '+' || k === '=') zoomEm(W / 2, H / 2, 1.5); else if (k === '-' || k === '−') zoomEm(W / 2, H / 2, 1 / 1.5);
    else if (k === 'ArrowLeft') vista.cx -= passo; else if (k === 'ArrowRight') vista.cx += passo;
    else if (k === 'ArrowUp') vista.cy += passo; else if (k === 'ArrowDown') vista.cy -= passo; else return;
    e.preventDefault(); limitar(); desenhar();
  });
  $('z-mais').onclick = function () { zoomEm(W / 2, H / 2, 1.6); };
  $('z-menos').onclick = function () { zoomEm(W / 2, H / 2, 1 / 1.6); };
  $('z-reset').onclick = function () { vista = { s: vista0.s, cx: vista0.cx, cy: vista0.cy }; desenhar(); };

  // ---- dica e ficha ----
  var elDica = $('dica'), elFicha = $('ficha'), ficha = null;
  function esconderDica() { elDica.hidden = true; }
  function escapar(t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function dica(p) {
    var m = paraMundo(p[0], p[1]), raio = 9 / vista.s;
    var k = classifPerto(m, raio), i = k ? -1 : maisPerto(m[0], m[1], raio);
    if (!k && i < 0) { esconderDica(); return; }
    var e = k ? { nome: k.especie, comum: k.comum, id: k.idade } : { nome: esp[te[i]].nome, comum: esp[te[i]].comum, id: ti[i] === 255 ? '' : D.idades[ti[i]] };
    elDica.innerHTML = '<i>' + escapar(e.nome) + '</i><span>' + escapar(e.comum || '') + (e.id ? ' · ' + escapar(e.id) + ' anos' : '') + '</span>';
    elDica.hidden = false;
    var pw = cv.getBoundingClientRect(); elDica.style.left = Math.min(p[0] + 14, pw.width - 190) + 'px'; elDica.style.top = Math.max(60, p[1] + 14) + 'px';
  }
  function classifPerto(m, raio) {
    if (estado.nome !== 'classif') return null;
    var best = null, d2m = raio * raio * 1.6;
    D.classificadas.forEach(function (k) { var dx = k.x - m[0], dy = k.y - m[1], d2 = dx * dx + dy * dy; if (d2 < d2m) { d2m = d2; best = k; } });
    return best;
  }
  function tocar(p) {
    var m = paraMundo(p[0], p[1]), raio = 14 / vista.s, k = classifPerto(m, raio);
    if (k) { ficha = { k: k }; abrirFicha(k); desenhar(); return; }
    if (ficha) { fecharFicha(); desenhar(); }
    if (estado.nome !== 'classif') dica(p);
  }
  function abrirFicha(k) {
    var d = k.data ? k.data.split('-').reverse().join('/') : '';
    elFicha.innerHTML = '<button type="button" aria-label="Fechar">×</button><h4>' + escapar(k.comum) + '</h4><p class="cient">' + escapar(k.especie) + '</p><dl>' +
      (k.idade ? '<dt>Idade</dt><dd>' + escapar(k.idade) + ' anos</dd>' : '') + '<dt>Tipo</dt><dd>' + escapar(k.tipologia) + '</dd>' +
      '<dt>Diploma</dt><dd>' + escapar(k.diploma) + '</dd>' + (d ? '<dt>Data</dt><dd>' + d + '</dd>' : '') + '<dt>Tutela</dt><dd>ICNF</dd></dl>';
    elFicha.hidden = false; elFicha.querySelector('button').onclick = function () { fecharFicha(); desenhar(); };
    esconderDica();
  }
  function fecharFicha() { ficha = null; elFicha.hidden = true; }

  // ---- legenda (por estado) ----
  var elLeg = $('legenda');
  function legenda() {
    var n = estado.nome, h = '';
    if (n === 'genero') {
      var g = estado.arg, tot = 0, cnt = 0; esp.forEach(function (e, j) { if (genNomes[espGen[j]] === g) cnt += e.n; tot += e.n; });
      h = '<h4>Género <i>' + g + '</i></h4><ul><li><span class="sw" style="background:' + COR_GEN[g] + '"></span><span>' + g + '</span><span class="v">' + fmt(cnt) + '</span></li>' +
        '<li><span class="sw" style="background:' + PALIDO + '"></span><span>Outros géneros</span><span class="v">' + fmt(tot - cnt) + '</span></li></ul>';
    } else if (n === 'freguesias') {
      h = '';
    } else if (n === 'invasoras') {
      h = '<h4>Invasoras (Decreto-Lei 92/2019)</h4><ul><li><span class="sw" style="background:' + COR_INV + '"></span><span>' + INVASORAS.length + ' espécies</span><span class="v">' + fmt(contarInv()) + '</span></li>' +
        '<li><span class="sw" style="background:' + PALIDO + '"></span><span>Restantes árvores</span><span class="v">' + fmt(N - contarInv()) + '</span></li></ul><p>Acácias, bordo-negundo, espanta-lobos, ailanto, robínia, falsa-acácia-de-três-espinhos e outras.</p>';
    } else if (n === 'ruas') {
      h = '<h4>Ruas</h4><ul><li><span class="sw sw--q" style="background:#1F8A55"></span><span>Com árvores a ≤ 15 m</span><span class="v">' + fmt1(D.rua_km_com_arvore) + ' km</span></li>' +
        '<li><span class="sw sw--q" style="background:#B7ADA0"></span><span>Sem árvores perto</span><span class="v">' + fmt1(D.rua_km_total - D.rua_km_com_arvore) + ' km</span></li></ul>';
    } else if (n === 'densidade') {
      h = '';
    } else if (n === 'classif') {
      h = '<h4>Árvores classificadas</h4><ul><li><span class="sw" style="background:' + VERDE + ';box-shadow:0 0 0 2px #FAFAF7,0 0 0 3px ' + VERDE + '"></span><span>Árvore classificada</span><span class="v">' + D.classificadas.length + '</span></li></ul><p>Toque num anel para ver o diploma.</p>';
    }
    elLeg.innerHTML = h; elLeg.hidden = !h;
  }
  function tabelas() {
    var tf = document.querySelector('.tab[data-tab="freguesias"]'), td = document.querySelector('.tab[data-tab="densidade"]');
    if (tf) tf.innerHTML = '<table><thead><tr><th></th><th>Género mais comum</th><th>Variedade</th><th>Árvores</th></tr></thead><tbody>' + D.freguesias.map(function (f, q) {
      var r = porFreg[f]; return '<tr><td><span class="sw sw--q" style="background:' + (COR_GEN[r.genero_dominante] || '#8C9A91') + '"></span></td><td>' + nomeCurto[q] +
        '<span class="sub"><i>' + r.genero_dominante + '</i>, ' + String(Math.round(r.quota_dominante * 1000) / 10).replace('.', ',') + ' %</span></td><td>' + String(r.simpson).replace('.', ',') + '</td><td>' + fmt(r.arvores) + '</td></tr>';
    }).join('') + '</tbody></table>';
    if (td) {
      var ord = D.freguesias.map(function (f, q) { return q; }).sort(function (a, b) { return dens[b] - dens[a]; }), mx = Math.max.apply(null, dens);
      td.innerHTML = '<table><thead><tr><th>Freguesia</th><th>Árvores por 100 m de rua</th></tr></thead><tbody>' + ord.map(function (q) {
        return '<tr><td>' + nomeCurto[q] + '</td><td><span class="bar" style="width:' + (dens[q] / mx * 100) + '%"></span><b>' + String(dens[q]).replace('.', ',') + '</b></td></tr>'; }).join('') + '</tbody></table>';
    }
  }
  function fmt1(n) { return n.toLocaleString('pt-PT', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }
  var _inv = -1; function contarInv() { if (_inv < 0) { _inv = 0; esp.forEach(function (e, j) { if (espInv[j]) _inv += e.n; }); } return _inv; }

  // ---- chips de espécies ----
  (function () {
    var box = $('chips-especies');
    esp.slice(0, 14).forEach(function (e, j) {
      var b = document.createElement('button'); b.type = 'button'; b.className = 'chip'; b.setAttribute('aria-pressed', 'false');
      b.innerHTML = escapar(e.comum.split(';')[0]) + ' <span>' + fmt(e.n) + '</span>'; b.title = e.nome;
      b.onclick = function () {
        selEsp = selEsp === j ? -1 : j;
        Array.prototype.forEach.call(box.children, function (c, q) { c.setAttribute('aria-pressed', String(q === selEsp)); });
        recalcular(); desenhar();
      };
      box.appendChild(b);
    });
  })();

  // ---- filtro de idades (histograma clicável) ----
  (function () {
    var cont = D.idades.map(function () { return 0; });
    for (var i = 0; i < N; i++) if (ti[i] !== 255) cont[ti[i]]++;
    var max = Math.max.apply(null, cont), box = $('i-barras');
    D.idades.forEach(function (nome, k) {
      var b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-pressed', 'true');
      b.setAttribute('aria-label', nome.replace('sup', 'mais de') + ' anos: ' + fmt(cont[k]) + ' árvores');
      var altura = 6 + 38 * cont[k] / max;
      b.innerHTML = '<span class="col" style="height:' + altura + 'px"></span><span>' + nome.replace('sup ', '>') + '</span>';
      b.onclick = function () { idadesOn[k] = !idadesOn[k]; if (!idadesOn.some(Boolean)) idadesOn[k] = true; b.setAttribute('aria-pressed', String(idadesOn[k])); recalcular(); desenhar(); };
      box.appendChild(b);
    });
    $('i-tudo').onclick = function () { idadesOn = idadesOn.map(function () { return true; }); Array.prototype.forEach.call(box.children, function (c) { c.setAttribute('aria-pressed', 'true'); }); recalcular(); desenhar(); };
  })();

  // ---- gráficos do palco: barras (prancha II) e faixas de 100 m (prancha III) ----
  var elPalco = $('palco'), elGraf = $('graf');
  var MODOS_GRAF = { barras: true, faixas: true };
  function pc(x, c) { return x.toLocaleString('pt-PT', { minimumFractionDigits: c, maximumFractionDigits: c }) + ' %'; }
  function desenharBarras() {
    var tot = {}, rua = {}, nRua = 0;
    for (var i = 0; i < N; i++) { var g = genNomes[espGen[te[i]]]; tot[g] = (tot[g] || 0) + 1; if (tr[i]) { rua[g] = (rua[g] || 0) + 1; nRua++; } }
    var lista = Object.keys(tot).sort(function (a, b) { return tot[b] - tot[a]; }).slice(0, 8);
    var NOME = { Quercus: 'Carvalhos e sobreiros', Acer: 'Bordos', Platanus: 'Plátanos', Pinus: 'Pinheiros', Populus: 'Choupos', Camellia: 'Cameleiras', Tilia: 'Tílias', Metrosideros: 'Metrósideros', Cupressus: 'Ciprestes', Celtis: 'Lódãos', Liquidambar: 'Liquidâmbares', Prunus: 'Prunus' };
    var ESC = 16;
    var h = '<div class="gv-cab"><span>% das árvores, por género</span><span>cheio = todas · contorno = junto a rua (≤ 15 m)</span></div><div class="gv-barras">';
    lista.forEach(function (g) {
      var a = tot[g] / N * 100, b = (rua[g] || 0) / nRua * 100;
      h += '<div class="gv-l"><span>' + (NOME[g] || g) + '</span><div class="gv-trilho"><i class="gv-todas" style="width:' + (a / ESC * 100) + '%;background:' + (COR_GEN[g] || '#8C9A91') + '"></i><i class="gv-rua" style="width:' + (b / ESC * 100) + '%"></i></div><b>' + pc(a, 1) + '</b></div>';
    });
    h += '<i class="gv-linha" style="left:calc(var(--gv-col) + .75rem + (100% - var(--gv-col) - var(--gv-val) - 1.5rem) * ' + (15 / ESC) + ')"></i></div>';
    h += '<div class="gv-ref">Tracejado: tecto de 15 % de Barcelona (o Plano do Porto não fixa tecto)</div>';
    h += '<div class="gv-rodape">Fonte: Câmara Municipal do Porto, inventário de 1 Out 2026; ' + fmt(N) + ' árvores dentro do concelho. «Junto a rua» = a 15 m ou menos de uma rua do OpenStreetMap. A barra de contorno é a quota entre as ' + fmt(nRua) + ' árvores de rua.</div>';
    return h;
  }
  function desenharFaixas() {
    var ord = D.freguesias.map(function (f, q) { return q; }).sort(function (a, b) { return dens[b] - dens[a]; });
    var mediana = ord[Math.floor(ord.length / 2)];
    var sel = [[ord[0], 'a mais arborizada'], [mediana, 'a do meio'], [ord[ord.length - 1], 'a menos arborizada']];
    var h = '<div class="gv-cab"><span>100 m de rua, à escala</span><span>uma bola = uma árvore</span></div>';
    sel.forEach(function (s) {
      var q = s[0], d = dens[q], esp = 100 / d, n = Math.floor(d), bolas = '';
      for (var k = 0; k < Math.max(1, Math.round(d)); k++) bolas += '<i style="left:' + Math.min(97, (k + 0.5) * esp) + '%"></i>';
      h += '<div class="gv-fx"><h5><span>' + nomeCurto[q] + '</span><em>' + s[1] + ' · 1 árvore a cada ' + Math.round(esp) + ' m</em></h5><div class="gv-faixa">' + bolas + '</div></div>';
    });
    h += '<div class="gv-rodape">Árvores do inventário a 15 m ou menos de ruas do OpenStreetMap, por 100 m de rua de cada freguesia (' + String(dens[ord[ord.length - 1]]).replace('.', ',') + ' a ' + String(dens[ord[0]]).replace('.', ',') + '). Média por freguesia, sem copa nem idade.</div>';
    return h;
  }
  var HTML_GRAF = { barras: null, faixas: null };
  function mostrarGraf() {
    var g = MODOS_GRAF[estado.nome];
    elPalco.classList.toggle('graf', !!g);
    if (g) { if (!HTML_GRAF[estado.nome]) HTML_GRAF[estado.nome] = estado.nome === 'barras' ? desenharBarras() : desenharFaixas(); elGraf.innerHTML = HTML_GRAF[estado.nome]; }
  }

  // ---- «Passo n de N» em cada passo de cada prancha ----
  Array.prototype.forEach.call(document.querySelectorAll('.parte'), function (parte) {
    var ps = Array.prototype.filter.call(parte.querySelectorAll('.passo'), function (q) { return !q.classList.contains('passo--titulo') && !q.classList.contains('passo--abertura') && !q.classList.contains('passo--fecho'); });
    ps.forEach(function (q, k) { var r = document.createElement('div'); r.className = 'rot'; r.textContent = 'Passo ' + (k + 1) + ' de ' + ps.length; q.insertBefore(r, q.firstChild); });
  });

  // ---- passos: o texto conduz o mapa ----
  var passos = Array.prototype.slice.call(document.querySelectorAll('.passo'));
  var partesLig = Array.prototype.slice.call(document.querySelectorAll('.partes a'));
  function activar(p) {
    passos.forEach(function (q) { q.classList.toggle('on', q === p); });
    var novo = { nome: p.dataset.estado, arg: p.dataset.arg || null };
    var parte = p.closest('.parte'); if (parte) partesLig.forEach(function (a) { a.classList.toggle('on', 'parte-' + a.dataset.parte === parte.id); });
    if (novo.nome === estado.nome && novo.arg === estado.arg) return;
    estado = novo; if (estado.nome !== 'classif') fecharFicha();
    if (estado.nome !== 'especies') { selEsp = -1; Array.prototype.forEach.call($('chips-especies').children, function (c) { c.setAttribute('aria-pressed', 'false'); }); }
    legenda(); mostrarGraf(); recalcular(); desenhar();
  }
  var movel = window.matchMedia('(max-width: 820px)');
  var io = null;
  function ligarObservador() {
    if (io) io.disconnect();
    var margem = movel.matches ? '-60% 0px -18% 0px' : '-42% 0px -42% 0px';
    io = new IntersectionObserver(function (es) { es.forEach(function (e) { if (e.isIntersecting) activar(e.target); }); }, { rootMargin: margem });
    passos.forEach(function (p) { io.observe(p); });
  }
  movel.addEventListener('change', ligarObservador);

  // ---- arranque ----
  function medirBarra() { var b = document.querySelector('.pv-barra'); if (b) document.documentElement.style.setProperty('--barra', b.offsetHeight + 'px'); }
  window.addEventListener('resize', function () { medirBarra(); ajustar(); });
  window.addEventListener('load', function () { medirBarra(); ajustar(); });
  medirBarra(); tabelas(); recalcular(); legenda(); ajustar(); ligarObservador();
  partesLig[0].classList.add('on'); passos[0].classList.add('on');
  if (!REDUZIDO) revelar(performance.now());
  window.__atlas = { estado: function () { return estado; }, nVis: function () { return nVis; } };   // para os testes
})();
