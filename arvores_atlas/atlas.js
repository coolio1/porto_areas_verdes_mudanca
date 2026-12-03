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
  var FORMA_GEN = { Pinus: 'conica', Cedrus: 'conica', Abies: 'conica', Picea: 'conica', Araucaria: 'conica',
    Phoenix: 'palma', Washingtonia: 'palma', Trachycarpus: 'palma', Butia: 'palma', Chamaerops: 'palma', Cycas: 'palma',
    Populus: 'colunar', Cupressus: 'colunar', Taxus: 'colunar', Thuja: 'colunar',
    Camellia: 'arbusto', Magnolia: 'arbusto', Laurus: 'arbusto', Prunus: 'arbusto', Citrus: 'arbusto', Nerium: 'arbusto',
    Quercus: 'ampla', Platanus: 'ampla', Tilia: 'ampla', Ulmus: 'ampla', Celtis: 'ampla', Fraxinus: 'ampla', Ficus: 'ampla' };
  var TRONCO = '#6B4F3A';
  function iconeSVG(forma, cor) {
    var c = 'fill="' + cor + '"', t = 'fill="' + TRONCO + '"', f;
    if (forma === 'conica') f = '<rect x="11" y="19" width="2" height="3" ' + t + '/><path d="M12 2 18.5 11H15l5 7H4l5-7H5.5z" ' + c + '/>';
    else if (forma === 'palma') f = '<path d="M11 22q.6-8 1-12h1q-.4 4 0 12z" ' + t + '/><path d="M12 10Q5 4 2 9q5-3 10 1zM12 10q7-6 10-1-5-3-10 1zM12 10Q8 2 5 3q5 0 7 7zM12 10q4-8 7-7-5 0-7 7z" ' + c + '/>';
    else if (forma === 'colunar') f = '<rect x="11" y="18" width="2" height="4" ' + t + '/><ellipse cx="12" cy="10" rx="3.6" ry="9" ' + c + '/>';
    else if (forma === 'arbusto') f = '<rect x="11" y="16" width="2" height="5" ' + t + '/><ellipse cx="12" cy="12" rx="8.5" ry="5.5" ' + c + '/>';
    else if (forma === 'ampla') f = '<rect x="11" y="15" width="2" height="7" ' + t + '/><ellipse cx="12" cy="10" rx="9.5" ry="7" ' + c + '/>';
    else f = '<rect x="11" y="14" width="2" height="8" ' + t + '/><circle cx="12" cy="9" r="6.5" ' + c + '/>';
    return '<svg class="ico" viewBox="0 0 24 24" aria-hidden="true">' + f + '</svg>';
  }
  function formaGenero(g) { return FORMA_GEN[g] || 'redonda'; }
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
    var movelAgora = window.innerWidth <= 820;
    var topo = movelAgora ? 56 : 78, fundo = 28;      // margens para o contador e para a borda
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
      if (selEsp >= 0) { if (te[i] === selEsp) c = 2; else if (pale) { cls[i] = 0; continue; } else c = 3; }
      else if (pale) c = 3;
      else if (g >= 0) c = espGen[te[i]] === g ? 2 : 3;
      else if (nome === 'invasoras') c = espInv[te[i]] ? 2 : 3;
      cls[i] = c; if (selEsp < 0 || te[i] === selEsp) nVis++;
    }
    $('c-n').textContent = fmt(nVis);
    $('c-txt').textContent = nVis === N ? 'árvores' : (nVis === 1 ? 'árvore' : 'árvores') + ' com os filtros';
    var tit = $('i-tit'); if (tit) tit.textContent = idadesOn.every(Boolean) ? 'Idade estimada, em anos' : 'Idade estimada: ' + fmt(contarIdade()) + ' árvores';
    resumoFiltros();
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
    var estilos = [null, [VERDE, 0.62], [corDestaque, 0.95], [PALIDO, nome === 'classif' ? 0.55 : 0.5]];
    var xmin = paraMundo(-10, 0)[0], xmax = paraMundo(W + 10, 0)[0], ymin = paraMundo(0, H + 10)[1], ymax = paraMundo(0, -10)[1];
    for (var c = 3; c >= 1; c--) {
      ctx.fillStyle = estilos[c][0]; ctx.globalAlpha = estilos[c][1];
      ctx.beginPath();
      var d = raio * 2;
      var dd = (c === 2 && selEsp >= 0) ? d * 1.7 : d, rr = dd / 2;
      for (var i = 0; i < N; i++) {
        if (cls[i] !== c) continue;
        var x = tx[i], y = ty[i];
        if (x > lim || x < xmin || x > xmax || y < ymin || y > ymax) continue;
        if (rr < 1.7 * px) ctx.rect(x - rr, y - rr, dd, dd);
        else { ctx.moveTo(x + rr, y); ctx.arc(x, y, rr, 0, 6.2832); }
      }
      ctx.fill();
    }
    ctx.globalAlpha = 1;

    // classificadas (anéis)
    if (nome === 'classif') {
      D.classificadas.forEach(function (k) {
        if (k.idade && !visivelIdadeNome(k.idade)) return;
        if (selEsp >= 0 && k.especie.indexOf(esp[selEsp].nome) !== 0 && esp[selEsp].nome.indexOf(k.especie) !== 0) return;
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
      ctx.font = '600 ' + (W < 600 ? 10 : 12) + 'px "IBM Plex Sans", system-ui, sans-serif'; ctx.textAlign = 'center';
      for (var q = 0; q < nFreg; q++) {
        var p2 = paraEcra(centro[q][0], centro[q][1]), r2 = porFreg[D.freguesias[q]];
        var txt = nome === 'densidade' ? nomeCurto[q] + ' · ' + String(r2.por_100m).replace('.', ',') : nomeCurto[q];
        ctx.lineWidth = 4; ctx.strokeStyle = 'rgba(250,250,247,.92)'; ctx.strokeText(txt, p2[0], p2[1]);
        ctx.fillStyle = TINTA; ctx.fillText(txt, p2[0], p2[1]);
      }
    }
  }
  function contarIdade() { var c = 0; for (var i = 0; i < N; i++) if (visivelIdade(i)) c++; return c; }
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
      h = '<h4>Género <i>' + g + '</i></h4><ul><li>' + iconeSVG(formaGenero(g), COR_GEN[g]) + '<span>' + g + '</span><span class="v">' + fmt(cnt) + '</span></li>' +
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

  // ---- filtro de espécie: pesquisa + atalhos (as mais comuns), um só estado ----
  var elEsp = $('f-esp'), elEspX = $('f-esp-x'), boxChips = $('chips-especies'), rotEsp = {}, rotLista = [];
  function rotuloEsp(j) { return (esp[j].comum.split(';')[0] || esp[j].nome) + ' · ' + esp[j].nome; }
  (function () {
    var dl = $('l-esp'), h = '';
    esp.forEach(function (e, j) { var r = rotuloEsp(j); rotEsp[r.toLowerCase()] = j; rotLista.push(r.toLowerCase()); h += '<option value="' + escapar(r).replace(/"/g, '&quot;') + '">'; });
    dl.innerHTML = h;
    esp.slice(0, 14).forEach(function (e, j) {
      var bt = document.createElement('button'); bt.type = 'button'; bt.className = 'chip'; bt.setAttribute('aria-pressed', 'false');
      var gn = e.nome.split(' ')[0], ft = (D.fotos || {})[e.nome];
      bt.innerHTML = (ft ? '<img class="foto" src="../assets/images/arvores/' + ft + '" alt="" loading="lazy" width="28" height="28">' : iconeSVG(formaGenero(gn), COR_GEN[gn] || '#3E9467')) + '<b>' + escapar(e.comum.split(';')[0]) + '</b><span>' + fmt(e.n) + '</span>'; bt.title = e.nome;
      bt.onclick = function () { definirEsp(selEsp === j ? -1 : j); };
      boxChips.appendChild(bt);
    });
  })();
  function definirEsp(j) {
    selEsp = j;
    Array.prototype.forEach.call(boxChips.children, function (c, q) { c.setAttribute('aria-pressed', String(q === j)); });
    elEsp.value = j >= 0 ? rotuloEsp(j) : ''; elEsp.classList.toggle('on', j >= 0); elEspX.hidden = j < 0;
    recalcular(); desenhar();
  }
  function lerEsp() {
    var t = elEsp.value.trim().toLowerCase();
    if (!t) { if (selEsp >= 0) definirEsp(-1); return; }
    var j = rotEsp[t];
    if (j === undefined) { var k = rotLista.findIndex(function (r) { return r.indexOf(t) === 0; }); if (k < 0) k = rotLista.findIndex(function (r) { return r.indexOf(t) >= 0; }); if (k >= 0) j = k; }
    if (j !== undefined) definirEsp(j);
  }
  elEsp.addEventListener('change', lerEsp);
  elEsp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); lerEsp(); elEsp.blur(); } });
  elEsp.addEventListener('input', function () { if (rotEsp[elEsp.value.trim().toLowerCase()] !== undefined) lerEsp(); else if (!elEsp.value) lerEsp(); });
  elEspX.onclick = function () { definirEsp(-1); };

  // ---- filtro de idades: toque alterna uma classe; arrastar escolhe um intervalo ----
  (function () {
    var cont = D.idades.map(function () { return 0; });
    for (var i = 0; i < N; i++) if (ti[i] !== 255) cont[ti[i]]++;
    var max = Math.max.apply(null, cont), box = $('i-barras'), bts = [];
    function pintarBarras() { bts.forEach(function (b, k) { b.setAttribute('aria-pressed', String(idadesOn[k])); }); }
    function aplicar() { pintarBarras(); recalcular(); desenhar(); }
    D.idades.forEach(function (nome, k) {
      var b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-pressed', 'true');
      var rot = nome.replace('sup', 'mais de') + ' anos: ' + fmt(cont[k]) + ' árvores';
      b.setAttribute('aria-label', rot); b.title = rot;
      b.innerHTML = '<span class="col" style="height:' + (6 + 38 * cont[k] / max) + 'px"></span><span>' + nome.replace('sup ', '>') + '</span>';
      b.addEventListener('click', function (e) {          // teclado (detail 0); o rato e o toque tratam-se abaixo
        if (e.detail !== 0) return;
        idadesOn[k] = !idadesOn[k]; if (!idadesOn.some(Boolean)) idadesOn[k] = true; aplicar();
      });
      box.appendChild(b); bts.push(b);
    });
    function indice(e) { var r = box.getBoundingClientRect(); return Math.max(0, Math.min(bts.length - 1, Math.floor((e.clientX - r.left) / r.width * bts.length))); }
    var ini = -1, moveu = false;
    box.addEventListener('pointerdown', function (e) { ini = indice(e); moveu = false; box.setPointerCapture(e.pointerId); });
    box.addEventListener('pointermove', function (e) {
      if (ini < 0) return;
      var k = indice(e); if (k === ini && !moveu) return;
      moveu = true; var a = Math.min(ini, k), z = Math.max(ini, k);
      idadesOn = idadesOn.map(function (_, q) { return q >= a && q <= z; }); aplicar();
    });
    function largar() {
      if (ini >= 0 && !moveu) { var k = ini; idadesOn[k] = !idadesOn[k]; if (!idadesOn.some(Boolean)) idadesOn[k] = true; aplicar(); }
      ini = -1;
    }
    box.addEventListener('pointerup', largar); box.addEventListener('pointercancel', function () { ini = -1; });
    $('i-tudo').onclick = function () { idadesOn = idadesOn.map(function () { return true; }); aplicar(); };
  })();

  // ---- barra de filtros: cada filtro abre numa janela só ao clicar; o resumo fica no botão ----
  function nomeIdades() {
    var on = [], k; for (k = 0; k < idadesOn.length; k++) if (idadesOn[k]) on.push(k);
    if (on.length === idadesOn.length) return '';
    var a = on[0], z = on[on.length - 1];
    if (z - a + 1 !== on.length) return on.length + ' classes';
    var lo = D.idades[a].split('-')[0].replace('sup ', ''), hi = D.idades[z];
    if (a === z) return D.idades[a].replace('sup ', '>') + ' anos';
    if (/^sup/.test(hi)) return 'mais de ' + (a === 0 ? '0' : lo) + ' anos';
    return a === 0 ? 'até ' + hi.split('-')[1] + ' anos' : lo + '–' + hi.split('-')[1] + ' anos';
  }
  function resumoFiltros() {
    var ni = nomeIdades(), fe = $('ff-esp'), fi = $('ff-ida');
    fe.hidden = selEsp < 0; fi.hidden = !ni;
    if (selEsp >= 0) fe.innerHTML = escapar(esp[selEsp].comum.split(';')[0] || esp[selEsp].nome) + ' <span aria-hidden="true">×</span>';
    if (ni) fi.innerHTML = escapar(ni) + ' <span aria-hidden="true">×</span>';
    fe.setAttribute('aria-label', 'Tirar o filtro de espécie'); fi.setAttribute('aria-label', 'Tirar o filtro de idade');
    $('filtros').hidden = selEsp < 0 && !ni;
    $('f-esp-x').hidden = selEsp < 0; $('i-tudo').hidden = !ni;
  }
  $('ff-esp').onclick = function () { definirEsp(-1); };
  $('ff-ida').onclick = function () { $('i-tudo').click(); };
  // ---- gráficos do palco: barras (prancha II) e faixas de 100 m (prancha III) ----
  var elPalco = $('palco'), elGraf = $('graf');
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
  // ---- gráficos novos (extras.json): diversidade 30-20-10, árvores novas, copa, equipamentos ----
  var X = D.extras || {};
  function curtoF(n) { var t = n.replace('União das freguesias de ', ''), p = t.split(/, | e /); return p.length > 1 ? p[0] + ' e outras' : t; }
  function esc(t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
  function linhaBarra(nome, valor, escala, cor, txt, rot) {
    var w = Math.min(100, valor / escala * 100);
    return '<div class="gv-l"><span>' + esc(nome) + (rot ? '<small>' + esc(rot) + '</small>' : '') + '</span><div class="gv-trilho"><i class="gv-todas" style="width:' + w + '%;background:' + cor + '"></i></div><b>' + txt + '</b></div>';
  }
  function marca(v, escala, rot) {
    return '<i class="gv-linha" title="' + esc(rot) + '" style="left:calc(var(--gv-col) + .75rem + (100% - var(--gv-col) - var(--gv-val) - 1.5rem) * ' + (v / escala) + ')"></i>';
  }
  function desenharDiversidade() {
    var f = X.diversidade.por_freguesia, c = X.diversidade.cidade, VERDE = '#3E9467', ALERTA = '#A8324F';
    function bloco(tit, lim, esc_, chave, rotulo) {
      var h = '<div class="gv-cab"><span>' + tit + '</span><span>tracejado = limite ' + lim + ' %</span></div><div class="gv-barras">';
      f.slice().sort(function (a, b) { return b[chave] - a[chave]; }).forEach(function (r) {
        h += linhaBarra(curtoF(r.freguesia), r[chave], esc_, r[chave] > lim ? ALERTA : VERDE, pc(r[chave], 1), rotulo(r));
      });
      return h + marca(lim, esc_, 'limite ' + lim + ' %') + '</div>';
    }
    return bloco('Espécie mais comum, % das árvores da freguesia', 10, 14, 'esp_top_pct', function (r) { return r.esp_top_comum; }) +
      '<div style="height:1.1rem"></div>' +
      bloco('Género mais comum, % das árvores da freguesia', 20, 28, 'gen_top_pct', function (r) { return r.gen_top; }) +
      '<div class="gv-rodape">Concelho: espécie mais comum ' + pc(c.esp_top_pct, 1) + ', género mais comum ' + pc(c.gen_top_pct, 1) + '. Vermelho = acima do limite. Família não calculada (sem fonte). Fonte: inventário da Câmara, 1 Out 2026.</div>';
  }
  function desenharNovas() {
    var f = X.novas.por_freguesia, c = X.novas.cidade, ESC = 45;
    var h = '<div class="gv-cab"><span>% das árvores com 0 a 10 anos</span><span>tracejado = concelho (' + pc(c.pct, 1) + ')</span></div><div class="gv-barras">';
    f.slice().sort(function (a, b) { return b.pct - a.pct; }).forEach(function (r) {
      h += linhaBarra(curtoF(r.freguesia), r.pct, ESC, '#7DBF9A', pc(r.pct, 1), fmt(r.novas) + ' árvores');
    });
    return h + marca(c.pct, ESC, 'concelho') + '</div><div class="gv-rodape">' + fmt(c.novas) + ' árvores novas no concelho' + (c.sem_classe ? '; ' + c.sem_classe + ' sem classe de idade' : '') + '. O inventário só tem a classe de idade, não o ano de plantação.</div>';
  }
  function desenharCopa() {
    var f = X.copa.por_freguesia, ESC = 40, L = X.copa.limites;
    var h = '<div class="gv-cab"><span>% da freguesia coberta por copas (≥ 3 m)</span><span>tracejado = 30 % (regra 3-30-300)</span></div><div class="gv-barras">';
    f.slice().sort(function (a, b) { return b.copa_pct - a.copa_pct; }).forEach(function (r) {
      h += linhaBarra(curtoF(r.freguesia) + (r.cobertura_dados_pct < 95 ? '*' : ''), r.copa_pct, ESC, '#2F7D52', pc(r.copa_pct, 1), '');
    });
    h += marca(L[1], ESC, '30 %') + '</div><div class="gv-ref">Ruas: ' + pc(X.copa.ruas_pct[0], 0) + ' com menos de 10 % de copa, ' + pc(X.copa.ruas_pct[1], 0) + ' entre 10 e 30 %, ' + pc(X.copa.ruas_pct[2], 0) + ' com 30 % ou mais (janela de 10 m)</div>';
    return h + '<div class="gv-rodape">Copa = vegetação acima de 3 m (LiDAR, Direcção-Geral do Território), fora das pegadas de edifícios. * Só com dados LiDAR fiáveis em parte da freguesia (ver texto). Concelho: ' + pc(X.copa.cidade_pct, 1) + ', com dados em ' + pc(X.copa.cobertura_dados_pct, 0) + ' do território.</div>';
  }
  function desenharEquip() {
    var t = X.equipamentos.por_tipo, ordem = ['Escola', 'Jardim de infância', 'Creche', 'Escola superior', 'Hospital'];
    var h = '<div class="gv-cab"><span>Árvores públicas a ' + X.equipamentos.raio + ' m do recinto</span><span>copa = % do raio coberto</span></div>' +
      '<table class="gv-tab"><thead><tr><th>Tipo</th><th>Total</th><th>Sem árvore</th><th>Até 5</th><th>Copa mediana</th><th>Copa &lt; 10 %</th></tr></thead><tbody>';
    var tot = { n: 0, s: 0, c: 0, b: 0 };
    ordem.forEach(function (k) {
      var r = t[k]; if (!r) return;
      tot.n += r.n; tot.s += r.sem_arvore; tot.c += r.ate_5; tot.b += r.abaixo_10;
      h += '<tr><td>' + k + '</td><td>' + r.n + '</td><td>' + r.sem_arvore + '</td><td>' + r.ate_5 + '</td><td>' + pc(r.copa_mediana_50, 0) + '</td><td>' + r.abaixo_10 + '</td></tr>';
    });
    h += '<tr class="gv-tot"><td>Todos</td><td>' + tot.n + '</td><td>' + tot.s + '</td><td>' + tot.c + '</td><td></td><td>' + tot.b + '</td></tr></tbody></table>';
    return h + '<div class="gv-rodape">Escolas, jardins de infância, creches e hospitais do OpenStreetMap (ODbL); árvores do inventário da Câmara (só domínio público: o pátio do recinto não entra). Creches incompletas no OpenStreetMap. Raio de ' + X.equipamentos.raio + ' m: escolha nossa.</div>';
  }
  var FAB_GRAF = { barras: desenharBarras, faixas: desenharFaixas };
  if (X.diversidade) { FAB_GRAF.diversidade = desenharDiversidade; FAB_GRAF.novas = desenharNovas; FAB_GRAF.copa = desenharCopa; FAB_GRAF.equip = desenharEquip; }
  var HTML_GRAF = {};
  function mostrarGraf() {
    var g = FAB_GRAF[estado.nome];
    elPalco.classList.toggle('graf', !!g);
    if (g) { if (!HTML_GRAF[estado.nome]) HTML_GRAF[estado.nome] = g(); elGraf.innerHTML = HTML_GRAF[estado.nome]; elGraf.scrollTop = 0; }
  }

  // ---- painel: 5 separadores; em cada um, botões de vista (uma vista de cada vez, sem rolar) ----
  var partes = Array.prototype.slice.call(document.querySelectorAll('.parte'));
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.partes button'));
  var passos = [], parteActual = -1, vistaActual = -1, vistaDe = [];
  partes.forEach(function (parte, pi) {
    var ps = Array.prototype.slice.call(parte.querySelectorAll('.passo'));
    ps.forEach(function (p) { passos.push(p); });
    vistaDe[pi] = 0;
    if (!ps.length) return;
    var nav = document.createElement('div'); nav.className = 'vistas'; nav.setAttribute('role', 'group'); nav.setAttribute('aria-label', 'Vistas desta prancha');
    var tit = document.createElement('span'); tit.className = 'vistas__t'; nav.appendChild(tit);
    var pts = document.createElement('span'); pts.className = 'dots'; nav.appendChild(pts);
    ps.forEach(function (p, k) {
      var bt = document.createElement('button'); bt.type = 'button'; bt.className = 'vista'; bt.title = p.dataset.r || ('Vista ' + (k + 1)); bt.setAttribute('aria-label', bt.title); bt.setAttribute('aria-pressed', 'false');
      bt.onclick = function () { ir(pi, k); };
      pts.appendChild(bt);
    });
    parte.insertBefore(nav, ps[0]);
  });
  // sequência única de vistas (e das fontes), para «Anterior» e «Seguinte» atravessarem as pranchas
  var seq = []; partes.forEach(function (parte, pi) { var n = parte.querySelectorAll('.passo').length; if (!n) seq.push([pi, 0]); for (var k = 0; k < n; k++) seq.push([pi, k]); });
  function rotuloSeq(q) {
    var parte = partes[q[0]], ps = parte.querySelectorAll('.passo'), nome = tabs[q[0]].textContent.replace(/^[IV]+/, '');
    return ps.length ? (q[1] === 0 ? nome + ' · ' : '') + ps[q[1]].dataset.r : nome;
  }
  function posSeq() { for (var i = 0; i < seq.length; i++) if (seq[i][0] === parteActual && (seq[i][1] === vistaActual || !partes[parteActual].querySelector('.passo'))) return i; return 0; }
  function passo(d) { var i = posSeq() + d; if (i < 0 || i >= seq.length) return; ir(seq[i][0], seq[i][1]); }
  partes.forEach(function (parte, pi) {
    if (!parte.querySelector('.passo')) return;
    var nav = document.createElement('div'); nav.className = 'vnav';
    nav.innerHTML = '<button type="button" class="vnav__a"></button><button type="button" class="vnav__s"></button>';
    nav.firstChild.onclick = function () { passo(-1); }; nav.lastChild.onclick = function () { passo(1); };
    parte.appendChild(nav);
  });
  function actualizarNav() {
    var i = posSeq(), nav = partes[parteActual].querySelector('.vnav'); if (!nav) return;
    var a = nav.firstChild, s = nav.lastChild;
    a.hidden = i === 0; s.hidden = i === seq.length - 1;
    if (i > 0) a.innerHTML = '<span aria-hidden="true">←</span> ' + escapar(rotuloSeq(seq[i - 1]));
    if (i < seq.length - 1) s.innerHTML = escapar(rotuloSeq(seq[i + 1])) + ' <span aria-hidden="true">→</span>';
  }
  var passoGen = document.querySelector('.passo[data-estado="genero"]'), generoActual = 'Quercus';
  function escolherGenero(g) {
    generoActual = g;
    Array.prototype.forEach.call(passoGen.querySelectorAll('.gsel__b'), function (b) { b.setAttribute('aria-pressed', String(b.dataset.g === g)); });
    Array.prototype.forEach.call(passoGen.querySelectorAll('.sub'), function (q) { q.hidden = q.dataset.g !== g; });
    activar(passoGen);
  }
  if (passoGen) Array.prototype.forEach.call(passoGen.querySelectorAll('.gsel__b'), function (b) {
    var g = b.dataset.g; b.querySelector('.ico-l').innerHTML = iconeSVG(formaGenero(g), COR_GEN[g]);
    b.onclick = function () { escolherGenero(g); };
  });
  function activar(p) {
    var novo = { nome: p.dataset.estado, arg: p === passoGen ? generoActual : (p.dataset.arg || null) };
    if (novo.nome === estado.nome && novo.arg === estado.arg) return;
    estado = novo; if (estado.nome !== 'classif') fecharFicha();
    legenda(); mostrarGraf(); recalcular(); desenhar();
  }
  function ir(pi, k, semHash) {
    if (pi < 0 || pi >= partes.length) return;
    var ps = partes[pi].querySelectorAll('.passo');
    if (ps.length) { k = Math.max(0, Math.min(ps.length - 1, k == null ? vistaDe[pi] : k)); vistaDe[pi] = k; }
    partes.forEach(function (q, i) { q.classList.toggle('on', i === pi); });
    tabs.forEach(function (t, i) { t.setAttribute('aria-selected', String(i === pi)); t.tabIndex = i === pi ? 0 : -1; });
    Array.prototype.forEach.call(partes[pi].querySelectorAll('.passo'), function (p, i) { p.classList.toggle('on', i === k); });
    Array.prototype.forEach.call(partes[pi].querySelectorAll('.vista'), function (b, i) { b.setAttribute('aria-pressed', String(i === k)); });
    var vt = partes[pi].querySelector('.vistas__t'); if (vt && ps.length) vt.textContent = ps[k].dataset.r + ' · ' + (k + 1) + ' de ' + ps.length;
    parteActual = pi; vistaActual = k; actualizarNav();
    if (ps.length) { ps[k].scrollTop = 0; if (ps[k] === passoGen) escolherGenero(generoActual); else activar(ps[k]); }
    if (!semHash && history.replaceState) history.replaceState(null, '', '#p' + (pi + 1) + (ps.length ? 'v' + (k + 1) : ''));
  }
  tabs.forEach(function (t, i) {
    t.onclick = function () { ir(i, null); };
    t.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (!d) return;
      var j = (i + d + tabs.length) % tabs.length; ir(j, null); tabs[j].focus(); e.preventDefault();
    });
  });
  // setas ← → trocam de vista quando o foco não está num campo
  document.addEventListener('keydown', function (e) {
    var t = e.target && e.target.tagName; if (t === 'INPUT' || t === 'SELECT' || t === 'TEXTAREA' || e.target === cv || e.altKey || e.ctrlKey || e.metaKey) return;
    if (e.target && e.target.closest && e.target.closest('.partes')) return;
    if (e.key === 'ArrowRight') { passo(1); e.preventDefault(); }
    else if (e.key === 'ArrowLeft') { passo(-1); e.preventDefault(); }
  });
  var movel = window.matchMedia('(max-width: 820px)');
  movel.addEventListener('change', function () { ajustar(); });

  // ---- arranque ----
  function medirBarra() { var b = document.querySelector('.pv-barra'); if (b) document.documentElement.style.setProperty('--barra', b.offsetHeight + 'px'); }
  window.addEventListener('resize', function () { medirBarra(); ajustar(); });
  window.addEventListener('load', function () { medirBarra(); ajustar(); });
  medirBarra(); tabelas(); recalcular(); legenda(); ajustar();
  (function () { var m = /^#p(\d)(?:v(\d+))?$/.exec(location.hash); ir(m ? +m[1] - 1 : 0, m && m[2] ? +m[2] - 1 : 0, !m); })();
  if (!REDUZIDO) revelar(performance.now());
  window.__atlas = { estado: function () { return estado; }, nVis: function () { return nVis; }, ir: ir, esp: definirEsp };   // para os testes
})();
