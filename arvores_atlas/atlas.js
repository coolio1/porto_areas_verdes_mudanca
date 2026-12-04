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
  var NOME_GEN = { Quercus: 'Carvalhos e sobreiros', Acer: 'Bordos', Platanus: 'Plátanos', Pinus: 'Pinheiros', Populus: 'Choupos', Camellia: 'Cameleiras', Tilia: 'Tílias', Metrosideros: 'Metrósideros', Cupressus: 'Ciprestes', Celtis: 'Lódãos', Liquidambar: 'Liquidâmbares', Prunus: 'Prunus' };
  var COR_GEN = { Quercus: '#8B5E34', Acer: '#A8324F', Platanus: '#3E9467', Pinus: '#1E6B8A', Populus: '#6B8E23', Camellia: '#D9689A', Tilia: '#C28A1E', Metrosideros: '#B8472B' };
  var COR_INV = '#5B3A8C';
  var X = D.extras || {};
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
  var corGenLista = Object.keys(COR_GEN), corGenIdx = [];   // género em destaque → classe 4+k (vista Espécies sem filtro)
  genNomes.forEach(function (g, k) { corGenIdx[k] = corGenLista.indexOf(g); });
  var tx = A.x, ty = A.y, te = A.esp, ti = A.idade, tf = A.fr, tr = A.rua;

  // ---- estado ----
  var estado = { nome: 'cidade', arg: null };
  var selEsp = -1, selGen = -1, selInv = false;      // um só filtro de conjunto: espécie, género ou invasoras
  var idadesOn = D.idades.map(function () { return true; });
  var IDADE_COR = ['#B3D633', '#7BC043', '#3DAA4B', '#118A5A', '#0E7B86', '#2468B0', '#3A4FA8', '#5B3E9B', '#7A2A7E', '#4A1250'];   // novas (verde-claro) → antigas (violeta-escuro)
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
    return partes.length > 2 ? partes[0] + ' e outras' : t;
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
  function temSel() { return selEsp >= 0 || selGen >= 0 || selInv; }
  function casa(i) { return selEsp >= 0 ? te[i] === selEsp : selGen >= 0 ? espGen[te[i]] === selGen : espInv[te[i]]; }
  function corSel() { return selInv ? COR_INV : selGen >= 0 ? (COR_GEN[genNomes[selGen]] || '#3E9467') : selEsp >= 0 ? (COR_GEN[esp[selEsp].nome.split(' ')[0]] || '#3E9467') : VERDE; }
  function recalcular() {
    var nome = estado.nome, sel = temSel();
    corDestaque = corSel();
    var pale = ['densidade', 'ruas', 'classif', 'plantar'].indexOf(nome) >= 0;
    nVis = 0;
    for (var i = 0; i < N; i++) {
      if (!visivelIdade(i)) { cls[i] = 0; continue; }
      var c = 1;
      if (sel) { if (casa(i)) { c = 2; nVis++; } else if (pale) { cls[i] = 0; continue; } else c = 3; }
      else { if (pale) c = 3; else if (nome === 'idades') { if (ti[i] === 255) c = 3; else c = 20 + ti[i]; } else if (nome === 'especies') { var gc = corGenIdx[espGen[te[i]]]; if (gc >= 0) c = 4 + gc; } nVis++; }
      cls[i] = c;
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
    if (nome === 'calor' && calorImg) {
      var Gc = D.calor.grelha;
      ctx.save(); ctx.translate(Gc.ox, Gc.oy + Gc.nr * Gc.cel); ctx.scale(Gc.cel, -Gc.cel); ctx.imageSmoothingEnabled = false; ctx.globalAlpha = 0.88; ctx.drawImage(calorImg, 0, 0); ctx.restore(); ctx.globalAlpha = 1;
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
    var estilos = [null, [PALIDO, 0.55], [corDestaque, 0.95], [PALIDO, nome === 'classif' ? 0.55 : 0.5]];
    if (nome !== 'especies' || temSel()) estilos[1] = [VERDE, 0.62];
    else corGenLista.forEach(function (g, k) { estilos[4 + k] = [COR_GEN[g], 0.85]; });
    if (nome === 'idades' && !temSel()) IDADE_COR.forEach(function (c2, k) { estilos[20 + k] = [c2, 0.92]; });
    var xmin = paraMundo(-10, 0)[0], xmax = paraMundo(W + 10, 0)[0], ymin = paraMundo(0, H + 10)[1], ymax = paraMundo(0, -10)[1];
    for (var c = nome === 'calor' ? 0 : estilos.length - 1; c >= 1; c--) {
      if (!estilos[c]) continue;
      ctx.fillStyle = estilos[c][0]; ctx.globalAlpha = estilos[c][1];
      ctx.beginPath();
      var d = raio * 2;
      var dd = (c === 2 && temSel()) ? d * 1.5 : d, rr = dd / 2;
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
        if (selGen >= 0 && k.especie.split(' ')[0] !== genNomes[selGen]) return;
        if (selInv && INVASORAS.indexOf(k.especie) < 0) return;
        var dentro = true;
        ctx.globalAlpha = dentro ? 1 : 0.18;
        ctx.beginPath(); ctx.arc(k.x, k.y, 6.2 * px, 0, 6.2832); ctx.fillStyle = '#FAFAF7'; ctx.fill();
        ctx.beginPath(); ctx.arc(k.x, k.y, 4.2 * px, 0, 6.2832); ctx.fillStyle = VERDE; ctx.fill();
        if (ficha && ficha.k === k) { ctx.beginPath(); ctx.arc(k.x, k.y, 9 * px, 0, 6.2832); ctx.strokeStyle = TINTA; ctx.lineWidth = 2 * px; ctx.stroke(); }
      });
      ctx.globalAlpha = 1;
    }

    if (nome === 'plantar' && D.plano) {
      ctx.lineCap = 'round';
      D.plano.forEach(function (r) {
        var sel = plantarSel === r.rua;
        ctx.lineWidth = (sel ? 6 : 4) * px; ctx.strokeStyle = '#FAFAF7'; ctx.beginPath();
        r.linhas.forEach(function (l) { ctx.moveTo(l[0], l[1]); for (var i = 2; i < l.length; i += 2) ctx.lineTo(l[i], l[i + 1]); }); ctx.stroke();
        ctx.lineWidth = (sel ? 4 : 2.6) * px; ctx.strokeStyle = corPlantar(r.copa_pct); ctx.stroke();
      });
      ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
      ctx.font = '600 ' + (W < 600 ? 10 : 11.5) + 'px "IBM Plex Sans", system-ui, sans-serif'; ctx.textAlign = 'center';
      D.plano.forEach(function (r) {
        var l = r.linhas.reduce(function (a, b) { return b.length > a.length ? b : a; }, r.linhas[0]), k = Math.floor(l.length / 4) * 2;
        if (vista.s < vista0.s * 2.2 && plantarSel !== r.rua) return;
        var p3 = paraEcra(l[k], l[k + 1]); if (p3[0] < -50 || p3[0] > W + 50 || p3[1] < -20 || p3[1] > H + 20) return;
        var tx2 = r.rua.replace(/^(Rua|Avenida) (do|da|de) /, '');
        ctx.lineWidth = 4; ctx.strokeStyle = 'rgba(250,250,247,.95)'; ctx.strokeText(tx2, p3[0], p3[1] - 7);
        ctx.fillStyle = TINTA; ctx.fillText(tx2, p3[0], p3[1] - 7);
      });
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
    if (estado.nome === 'calor') { if (D.calor) dicaCalor(p); return; }
    if (estado.nome === 'plantar') { if (D.plano) dicaPlantar(p); return; }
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
    var fo = k.foto ? '<figure class="ficha__foto"><img src="fotos/' + k.foto.id + '.jpg" alt="Foto de rua perto desta árvore" loading="lazy" width="320"><figcaption>Foto de rua ' + (k.foto.data ? k.foto.data.slice(0, 4) : '') + ' · <a href="https://www.mapillary.com/app/?pKey=' + k.foto.id + '" target="_blank" rel="noopener">' + escapar(k.foto.autor) + ', Mapillary</a> (CC BY-SA 4.0). ' + (k.foto.aprox ? 'Foto da rua ao pé: a árvore pode não aparecer.' : 'A árvore pode estar fora do enquadramento.') + '</figcaption></figure>' : '';
    elFicha.innerHTML = '<button type="button" aria-label="Fechar">×</button><h4>' + escapar(k.comum) + '</h4><p class="cient">' + escapar(k.especie) + '</p><dl>' +
      (k.idade ? '<dt>Idade</dt><dd>' + escapar(k.idade) + ' anos</dd>' : '') + '<dt>Tipo</dt><dd>' + escapar(k.tipologia) + '</dd>' +
      '<dt>Diploma</dt><dd>' + escapar(k.diploma) + '</dd>' + (d ? '<dt>Data</dt><dd>' + d + '</dd>' : '') + '<dt>Tutela</dt><dd>ICNF</dd></dl>' + fo;
    elFicha.hidden = false; elFicha.querySelector('button').onclick = function () { fecharFicha(); desenhar(); };
    esconderDica();
  }
  function fecharFicha() { ficha = null; elFicha.hidden = true; }

  // ---- calor: células de 90 m coloridas pela temperatura de superfície ----
  var CALOR_PARAS = [[30, [59, 111, 160]], [34, [232, 227, 200]], [37, [240, 160, 80]], [40, [180, 47, 47]]];
  function corCalor(t) {
    var P = CALOR_PARAS, k = 0; if (t <= P[0][0]) return P[0][1]; if (t >= P[3][0]) return P[3][1];
    while (t > P[k + 1][0]) k++;
    var u = (t - P[k][0]) / (P[k + 1][0] - P[k][0]);
    return P[k][1].map(function (v, q) { return Math.round(v + (P[k + 1][1][q] - v) * u); });
  }
  var calorImg = null;
  (function () {
    var G = D.calor && D.calor.grelha; if (!G) return;
    var off = document.createElement('canvas'); off.width = G.nc; off.height = G.nr;
    var c2 = off.getContext('2d'), im = c2.createImageData(G.nc, G.nr);
    for (var r = 0; r < G.nr; r++) for (var q = 0; q < G.nc; q++) {
      var v = G.lst[r * G.nc + q], o = ((G.nr - 1 - r) * G.nc + q) * 4;
      if (v < 0) { im.data[o + 3] = 0; continue; }
      var col = corCalor(v / 10); im.data[o] = col[0]; im.data[o + 1] = col[1]; im.data[o + 2] = col[2]; im.data[o + 3] = 255;
    }
    c2.putImageData(im, 0, 0); calorImg = off;
  })();
  function dicaCalor(p) {
    var G = D.calor.grelha, m = paraMundo(p[0], p[1]), q = Math.floor((m[0] - G.ox) / G.cel), r = Math.floor((m[1] - G.oy) / G.cel);
    if (q < 0 || r < 0 || q >= G.nc || r >= G.nr || G.lst[r * G.nc + q] < 0) { esconderDica(); return; }
    var k = r * G.nc + q, f1 = function (n) { return n.toLocaleString('pt-PT', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); };
    elDica.innerHTML = '<i>' + f1(G.lst[k] / 10) + ' °C</i><span>copa em parques e ruas ' + Math.round(G.pub[k]) + ' % · fora ' + Math.round(G.priv[k]) + ' % · edificado ' + Math.round(G.edif[k]) + ' %</span>';
    elDica.hidden = false;
    var pw = cv.getBoundingClientRect(); elDica.style.left = Math.min(p[0] + 14, pw.width - 260) + 'px'; elDica.style.top = Math.max(60, p[1] + 14) + 'px';
  }

  // ---- plantar: ruas que o Plano de Arborização nomeia ----
  var plantarSel = null;
  function corPlantar(c) { return c < 5 ? '#8E1B1B' : c < 10 ? '#D2691E' : c < 20 ? '#D9A521' : '#2E7D4F'; }
  function plantarPerto(m, raio) {
    var best = null, d2m = raio * raio;
    (D.plano || []).forEach(function (r) { r.linhas.forEach(function (l) {
      for (var i = 0; i + 3 < l.length; i += 2) {
        var ax = l[i], ay = l[i + 1], bx = l[i + 2], by = l[i + 3], vx = bx - ax, vy = by - ay, t = vx * vx + vy * vy ? ((m[0] - ax) * vx + (m[1] - ay) * vy) / (vx * vx + vy * vy) : 0;
        t = Math.max(0, Math.min(1, t)); var dx = ax + t * vx - m[0], dy = ay + t * vy - m[1], q = dx * dx + dy * dy; if (q < d2m) { d2m = q; best = r; }
      }
    }); });
    return best;
  }
  function dicaPlantar(p) {
    var r = plantarPerto(paraMundo(p[0], p[1]), 12 / vista.s);
    if (!r) { esconderDica(); return; }
    var f1 = function (n) { return n.toLocaleString('pt-PT', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); };
    elDica.innerHTML = '<i>' + escapar(r.rua) + '</i><span>copa ' + f1(r.copa_pct) + ' % · ' + f1(r.lst) + ' °C · ' + f1(r.km) + ' km · ' + escapar(r.origem) + '</span>';
    elDica.hidden = false;
    var pw = cv.getBoundingClientRect(); elDica.style.left = Math.min(p[0] + 14, pw.width - 300) + 'px'; elDica.style.top = Math.max(60, p[1] + 14) + 'px';
  }
  Array.prototype.forEach.call(document.querySelectorAll('.plano-tab tbody tr'), function (tr) {
    tr.addEventListener('mouseenter', function () { plantarSel = tr.dataset.rua; desenhar(); });
    tr.addEventListener('mouseleave', function () { plantarSel = null; desenhar(); });
    tr.addEventListener('click', function () {
      var r = D.plano.filter(function (q) { return q.rua === tr.dataset.rua; })[0]; if (!r) return;
      var xs = [], ys = []; r.linhas.forEach(function (l) { for (var i = 0; i < l.length; i += 2) { xs.push(l[i]); ys.push(l[i + 1]); } });
      var minx = Math.min.apply(null, xs), maxx = Math.max.apply(null, xs), miny = Math.min.apply(null, ys), maxy = Math.max.apply(null, ys);
      vista.cx = (minx + maxx) / 2; vista.cy = (miny + maxy) / 2; vista.s = Math.min(vista0.s * 8, 0.8 * Math.min(W / Math.max(maxx - minx, 200), H / Math.max(maxy - miny, 200))); limitar(); desenhar();
    });
  });

  // ---- legenda (por estado) ----
  var elLeg = $('legenda');
  function nomeSel() {
    return selInv ? 'Invasoras' : selGen >= 0 ? (NOME_GEN[genNomes[selGen]] || genNomes[selGen]) : selEsp >= 0 ? (esp[selEsp].comum.split(';')[0] || esp[selEsp].nome) : '';
  }
  function legenda() {
    var n = estado.nome, h = '';
    if (n === 'ruas') {
      h = '<h4>Ruas</h4><ul><li><span class="sw sw--q" style="background:#1F8A55"></span><span>Com árvores a ≤ 15 m</span><span class="v">' + fmt1(D.rua_km_com_arvore) + ' km</span></li>' +
        '<li><span class="sw sw--q" style="background:#B7ADA0"></span><span>Sem árvores perto</span><span class="v">' + fmt1(D.rua_km_total - D.rua_km_com_arvore) + ' km</span></li></ul>';
    } else if (n === 'calor' && D.calor) {
      h = '<h4>Temperatura de superfície, no verão</h4><div style="height:9px;background:linear-gradient(90deg,#3B6FA0,#E8E3C8 40%,#F0A050 70%,#B42F2F)"></div><p>De 30 °C (azul) a 40 °C (vermelho). Células de 90 m. Passe o rato (ou toque) para ver a copa de cada uma.</p>';
    } else if (n === 'plantar' && D.plano) {
      h = '<h4>Ruas do Plano, por copa de hoje</h4><ul>' + [['#8E1B1B', 'menos de 5 %'], ['#D2691E', '5 a 10 %'], ['#D9A521', '10 a 20 %'], ['#2E7D4F', '20 % ou mais (já arborizada)']].map(function (c) { return '<li><span class="sw sw--q" style="background:' + c[0] + '"></span><span>' + c[1] + '</span></li>'; }).join('') + '</ul><p>Toque numa rua, ou passe o rato numa linha da tabela. Aproxime para ler os nomes.</p>';
    } else if (n === 'classif') {
      h = '<h4>Árvores classificadas</h4><ul><li><span class="sw" style="background:' + VERDE + ';box-shadow:0 0 0 2px #FAFAF7,0 0 0 3px ' + VERDE + '"></span><span>Árvore classificada</span><span class="v">' + D.classificadas.length + '</span></li></ul><p>Toque num anel para ver o diploma.</p>';
    } else if (temSel() && n !== 'densidade') {
      h = '<h4>' + escapar(nomeSel()) + '</h4><ul><li><span class="sw" style="background:' + corSel() + '"></span><span>Escolhidas</span><span class="v">' + fmt(nVis) + '</span></li>' +
        '<li><span class="sw" style="background:' + PALIDO + '"></span><span>Outras árvores</span><span class="v">' + fmt(N - nVis) + '</span></li></ul>';
    }
    elLeg.innerHTML = h; elLeg.hidden = !h;
  }
  function tabelas() {
    var td = document.querySelector('.tab[data-tab="densidade"]');
    var cop = {}; (X.copa ? X.copa.por_freguesia : []).forEach(function (r) { cop[r.freguesia] = r.copa_pct; });
    var nov = {}; (X.novas ? X.novas.por_freguesia : []).forEach(function (r) { nov[r.freguesia] = r.pct; });
    function p1(v) { return v == null ? '–' : String(v.toFixed(0)) + ' %'; }
    if (td) {
      var ord = D.freguesias.map(function (f, q) { return q; }).sort(function (a, b) { return dens[b] - dens[a]; }), mx = Math.max.apply(null, dens);
      td.innerHTML = '<table><thead><tr><th>Freguesia</th><th>Árvores por 100 m</th><th>Copa</th><th>Novas</th></tr></thead><tbody>' + ord.map(function (q) {
        var f = D.freguesias[q];
        return '<tr><td>' + nomeCurto[q] + '</td><td><span class="bar" style="width:' + (dens[q] / mx * 3.2) + 'rem"></span><b>' + String(dens[q]).replace('.', ',') + '</b></td><td>' + p1(cop[f]) + '</td><td>' + p1(nov[f]) + '</td></tr>'; }).join('') + '</tbody></table>';
    }
  }
  function fmt1(n) { return n.toLocaleString('pt-PT', { minimumFractionDigits: 1, maximumFractionDigits: 1 }); }
  var _inv = -1; function contarInv() { if (_inv < 0) { _inv = 0; esp.forEach(function (e, j) { if (espInv[j]) _inv += e.n; }); } return _inv; }

  // ---- filtro de conjunto (um só): género, espécie ou invasoras; réguas, atalhos, pesquisa e ficha automática ----
  var elEsp = $('f-esp'), elEspX = $('f-esp-x'), boxChips = $('chips-especies'), boxGen = $('lista-gen'), elFS = $('ficha-sel'), rotEsp = {}, rotLista = [], btsGen = [], btsEsp = [], btInv;
  var nGenero = genNomes.map(function () { return 0; }); for (var q0 = 0; q0 < N; q0++) nGenero[espGen[te[q0]]]++;
  var ordGen = genNomes.map(function (g, k) { return k; }).sort(function (a, b) { return nGenero[b] - nGenero[a]; });
  function rotuloEsp(j) { return (esp[j].comum.split(';')[0] || esp[j].nome) + ' · ' + esp[j].nome; }
  function rotuloGen(k) { return (NOME_GEN[genNomes[k]] || genNomes[k]) + ' · género ' + genNomes[k]; }
  function pcN(x, c) { return x.toLocaleString('pt-PT', { minimumFractionDigits: c || 0, maximumFractionDigits: c || 0 }) + ' %'; }
  (function () {
    var dl = $('l-esp'), h = '';
    esp.forEach(function (e, j) { var r = rotuloEsp(j); rotEsp[r.toLowerCase()] = ['esp', j]; rotLista.push(r.toLowerCase()); h += '<option value="' + escapar(r).replace(/"/g, '&quot;') + '">'; });
    genNomes.forEach(function (g, k) { var r = rotuloGen(k); rotEsp[r.toLowerCase()] = ['gen', k]; rotLista.push(r.toLowerCase()); h += '<option value="' + escapar(r).replace(/"/g, '&quot;') + '">'; });
    dl.innerHTML = h;
    var mx = nGenero[ordGen[0]];
    ordGen.slice(0, 8).forEach(function (k) {
      var g = genNomes[k], bt = document.createElement('button'); bt.type = 'button'; bt.setAttribute('aria-pressed', 'false'); bt.style.setProperty('--c', COR_GEN[g] || '#8C9A91');
      bt.innerHTML = '<span class="sw"></span><span class="nm"><i>' + g + '</i></span><span class="b"><span style="width:' + (nGenero[k] / mx * 100) + '%"></span></span><span class="v">' + pcN(nGenero[k] / N * 100, 1) + '</span>';
      bt.title = NOME_GEN[g] || g; bt.onclick = function () { definirSel(selGen === k ? null : 'gen', k); };
      bt.dataset.k = k; boxGen.appendChild(bt); btsGen.push(bt);
    });
    var ni = contarInv();
    btInv = document.createElement('button'); btInv.type = 'button'; btInv.setAttribute('aria-pressed', 'false'); btInv.style.setProperty('--c', COR_INV);
    btInv.innerHTML = '<span class="sw"></span><span class="nm">Invasoras</span><span class="b"><span style="width:' + (ni / mx * 100) + '%"></span></span><span class="v">' + pcN(ni / N * 100, 1) + '</span>';
    btInv.title = 'Espécies do anexo II do Decreto-Lei 92/2019'; btInv.onclick = function () { definirSel(selInv ? null : 'inv', 0); };
    boxGen.appendChild(btInv);
    esp.slice(0, 8).forEach(function (e, j) {
      var bt = document.createElement('button'); bt.type = 'button'; bt.className = 'chip'; bt.setAttribute('aria-pressed', 'false');
      bt.innerHTML = '<b>' + escapar(e.comum.split(';')[0]) + '</b><span>' + fmt(e.n) + '</span>'; bt.title = e.nome;
      bt.onclick = function () { definirSel(selEsp === j ? null : 'esp', j); };
      boxChips.appendChild(bt); btsEsp.push(bt);
    });
  })();
  function definirSel(tipo, i) {
    selEsp = tipo === 'esp' ? i : -1; selGen = tipo === 'gen' ? i : -1; selInv = tipo === 'inv';
    btsGen.forEach(function (b) { b.setAttribute('aria-pressed', String(+b.dataset.k === selGen)); });
    btInv.setAttribute('aria-pressed', String(selInv));
    btsEsp.forEach(function (c, q) { c.setAttribute('aria-pressed', String(q === selEsp)); });
    elEsp.value = selEsp >= 0 ? rotuloEsp(selEsp) : selGen >= 0 ? rotuloGen(selGen) : selInv ? 'Invasoras' : ''; elEsp.classList.toggle('on', temSel()); elEspX.hidden = !temSel();
    fichaSel(); recalcular(); legenda(); desenhar();
  }
  function definirEsp(j) { if (j >= 0) definirSel('esp', j); else definirSel(null, 0); }
  function fichaSel() {
    $('nota-esp').hidden = temSel();
    if (!temSel()) { elFS.hidden = true; return; }
    var n = 0, rua = 0, novas = 0, porF = D.freguesias.map(function () { return 0; });
    var ruaT = 0, novasT = 0;
    for (var i = 0; i < N; i++) {
      if (tr[i]) ruaT++; if (ti[i] === 0) novasT++;
      if (!casa(i)) continue;
      n++; if (tr[i]) rua++; if (ti[i] === 0) novas++; porF[tf[i]]++;
    }
    var ord = porF.map(function (v, q) { return q; }).sort(function (a, b) { return porF[b] - porF[a]; });
    var topo = ord[0], parte = porF[topo] / n * 100;
    var tit = selInv ? 'Invasoras (DL 92/2019)' : selGen >= 0 ? '<i>' + genNomes[selGen] + '</i>' + (NOME_GEN[genNomes[selGen]] ? ' · ' + NOME_GEN[genNomes[selGen]].toLowerCase() : '') : escapar(nomeSel()) + ' · <i>' + escapar(esp[selEsp].nome) + '</i>';
    var h = '<div class="rot">' + tit + ' · ' + fmt(n) + ' árvores</div>';
    h += '<p>' + (parte >= 40 ? 'Cerca de ' + pcN(parte) + ' está' : 'A maior parte, ' + pcN(parte) + ', está') + ' em ' + escapar(nomeCurto[topo]) + '. ' +
      pcN(rua / n * 100) + ' estão junto a uma rua (no total, ' + pcN(ruaT / N * 100) + '); ' + pcN(novas / n * 100) + ' têm até 10 anos (no total, ' + pcN(novasT / N * 100) + ').</p><ul>';
    ord.slice(0, 4).forEach(function (q) {
      h += '<li>' + escapar(nomeCurto[q]) + '<span>' + fmt(porF[q]) + ' · ' + pcN(porF[q] / porFreg[D.freguesias[q]].arvores * 100, 1) + ' das árvores da freguesia</span></li>';
    });
    elFS.innerHTML = h + '</ul>'; elFS.hidden = false;
  }
  function lerEsp() {
    var t = elEsp.value.trim().toLowerCase();
    if (!t) { if (temSel()) definirSel(null, 0); return; }
    if (t === 'invasoras') { definirSel('inv', 0); return; }
    var r = rotEsp[t];
    if (!r) { var k = rotLista.findIndex(function (x) { return x.indexOf(t) === 0; }); if (k < 0) k = rotLista.findIndex(function (x) { return x.indexOf(t) >= 0; }); if (k >= 0) r = rotEsp[rotLista[k]]; }
    if (r) definirSel(r[0], r[1]);
  }
  elEsp.addEventListener('change', lerEsp);
  elEsp.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); lerEsp(); elEsp.blur(); } });
  elEsp.addEventListener('input', function () { if (rotEsp[elEsp.value.trim().toLowerCase()] !== undefined) lerEsp(); else if (!elEsp.value) lerEsp(); });
  elEspX.onclick = function () { definirSel(null, 0); };

  // ---- filtro de idades: toque alterna uma classe; arrastar escolhe um intervalo ----
  (function () {
    var cont = D.idades.map(function () { return 0; });
    for (var i = 0; i < N; i++) if (ti[i] !== 255) cont[ti[i]]++;
    var max = Math.max.apply(null, cont), box = $('i-barras'), bts = [];
    function pintarBarras() { bts.forEach(function (b, k) { b.setAttribute('aria-pressed', String(idadesOn[k])); }); }
    function aplicar() { pintarBarras(); recalcular(); desenhar(); }
    // 1.º toque = ficar só com essa classe; toques seguintes juntam ou tiram classes (também não seguidas); sem nenhuma = todas
    function soEsta(k) {
      if (idadesOn.every(Boolean)) idadesOn = idadesOn.map(function (_, q) { return q === k; });                 // de «todas» para só esta
      else { idadesOn[k] = !idadesOn[k]; if (!idadesOn.some(Boolean)) idadesOn = idadesOn.map(function () { return true; }); }   // depois, cada toque junta ou tira uma classe
    }
    D.idades.forEach(function (nome, k) {
      var b = document.createElement('button'); b.type = 'button'; b.setAttribute('aria-pressed', 'true');
      var rot = nome.replace('sup', 'mais de') + ' anos: ' + fmt(cont[k]) + ' árvores';
      b.setAttribute('aria-label', rot); b.title = rot;
      b.style.setProperty('--ic', IDADE_COR[k]); b.innerHTML = '<span class="col" style="height:' + (6 + 38 * cont[k] / max) + 'px"></span><span>' + nome.replace('sup ', '>') + '</span>';
      b.addEventListener('click', function (e) {          // teclado (detail 0); o rato e o toque tratam-se abaixo
        if (e.detail !== 0) return;
        soEsta(k); aplicar();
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
      if (ini >= 0 && !moveu) { soEsta(ini); aplicar(); }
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
    fe.hidden = !temSel(); fi.hidden = !ni;
    if (temSel()) fe.innerHTML = escapar(nomeSel()) + ' <span aria-hidden="true">×</span>';
    if (ni) fi.innerHTML = escapar(ni) + ' <span aria-hidden="true">×</span>';
    fe.setAttribute('aria-label', 'Tirar o filtro de espécies'); fi.setAttribute('aria-label', 'Tirar o filtro de idade');
    $('filtros').hidden = !temSel() && !ni;
    $('f-esp-x').hidden = !temSel(); $('i-tudo').hidden = !ni;
  }
  $('ff-esp').onclick = function () { definirSel(null, 0); };
  $('ff-ida').onclick = function () { $('i-tudo').click(); };
  // ---- gráficos do palco: barras (prancha II) e faixas de 100 m (prancha III) ----
  var elPalco = $('palco'), elGraf = $('graf');
  function pc(x, c) { return x.toLocaleString('pt-PT', { minimumFractionDigits: c, maximumFractionDigits: c }) + ' %'; }
  function curtoF(n) { var t = n.replace('União das freguesias de ', ''), p = t.split(/, | e /); return p.length > 2 ? p[0] + ' e outras' : t; }
  function esc(t) { return String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;'); }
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
  var FAB_GRAF = {};
  if (X.equipamentos) FAB_GRAF.equip = desenharEquip;
  var HTML_GRAF = {};
  function mostrarGraf() {
    var g = FAB_GRAF[estado.nome];
    elPalco.classList.toggle('graf', !!g); elPalco.classList.toggle('calor', estado.nome === 'calor' || estado.nome === 'plantar');
    if (g) { if (!HTML_GRAF[estado.nome]) HTML_GRAF[estado.nome] = g(); elGraf.innerHTML = HTML_GRAF[estado.nome]; elGraf.scrollTop = 0; }
  }

  // ---- painel: menu secundário (.menu2) com 8 vistas; cada uma é uma só secção, sem sub-níveis ----
  var partes = Array.prototype.slice.call(document.querySelectorAll('.parte'));
  var tabs = Array.prototype.slice.call(document.querySelectorAll('#menu button'));
  var ids = partes.map(function (p) { return p.dataset.id; });
  var parteActual = -1, anterior = 0, btFontes = $('b-fontes');
  function activar(p) {
    var novo = { nome: p.dataset.estado, arg: null };
    if (novo.nome === estado.nome) return;
    estado = novo; if (estado.nome !== 'classif') fecharFicha();
    legenda(); mostrarGraf(); recalcular(); desenhar();
  }
  function ir(pi, k, semHash) {
    if (typeof pi === 'string') pi = ids.indexOf(pi);
    if (pi < 0 || pi >= partes.length) return;
    if (pi < tabs.length) anterior = pi;
    partes.forEach(function (q, i) { q.classList.toggle('on', i === pi); });
    tabs.forEach(function (t, i) { t.setAttribute('aria-selected', String(i === pi)); t.tabIndex = i === pi ? 0 : -1; });
    var p = partes[pi].querySelector('.passo'); p.classList.add('on'); p.scrollTop = 0;
    btFontes.textContent = pi === ids.length - 1 ? '← Voltar ao atlas' : 'Fontes e método';
    parteActual = pi; activar(p);
    if (!semHash && history.replaceState) history.replaceState(null, '', '#' + ids[pi]);
  }
  tabs.forEach(function (t, i) {
    t.onclick = function () { ir(i); };
    t.addEventListener('keydown', function (e) {
      var d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (!d) return;
      var j = (i + d + tabs.length) % tabs.length; ir(j); tabs[j].focus(); e.preventDefault();
    });
  });
  btFontes.onclick = function () { ir(parteActual === ids.length - 1 ? anterior : ids.length - 1); };
  Array.prototype.forEach.call(document.querySelectorAll('a[data-fonte]'), function (a) { a.addEventListener('click', function (e) { e.preventDefault(); ir(ids.length - 1); var n = $('nota-plano'); if (n) n.scrollIntoView(); }); });
  var movel = window.matchMedia('(max-width: 820px)');
  movel.addEventListener('change', function () { ajustar(); });

  // ---- arranque ----
  function medirBarra() { var b = document.querySelector('.pv-barra'); if (b) document.documentElement.style.setProperty('--barra', b.offsetHeight + 'px'); }
  window.addEventListener('resize', function () { medirBarra(); ajustar(); });
  window.addEventListener('load', function () { medirBarra(); ajustar(); });
  medirBarra(); tabelas(); recalcular(); legenda(); ajustar();
  (function () { var m = location.hash.slice(1), k = ids.indexOf(m); ir(k >= 0 ? k : 0, 0, k < 0); })();
  if (!REDUZIDO) revelar(performance.now());
  window.__atlas = { estado: function () { return estado; }, nVis: function () { return nVis; }, ir: ir, esp: definirEsp, sel: definirSel, ficha: function (i) { abrirFicha(D.classificadas[i]); } };   // para os testes
})();
