/* 场景库：14 个纸艺场景 + 角色绘制 + drawShot 组合接口 */
(function () {
  const CW = 360, CH = 203;          // 设计坐标（16:9）
  const TAU = Math.PI * 2;
  const FAST = !!window.MV_FAST;
  const TITLE = window.MV_TITLE || '';
  const ARTIST = window.MV_ARTIST || '';

  const cv = document.getElementById('c');
  const ctx = cv.getContext('2d');
  let rs = 20261129;
  const R = () => { rs = (rs * 1664525 + 1013904223) >>> 0; return rs / 4294967296; };

  // 纸张颗粒（一次性生成）
  const grainCv = document.createElement('canvas');
  grainCv.width = grainCv.height = 256;
  const gctx = grainCv.getContext('2d');
  for (let i = 0; i < 5000; i++) {
    const a = Math.random() * 0.07;
    gctx.fillStyle = Math.random() < 0.5 ? `rgba(255,240,210,${a})` : `rgba(40,25,12,${a})`;
    gctx.fillRect(Math.random() * 256, Math.random() * 256, 1, 1);
  }

  const C = {
    wall: '#3a3555', wall2: '#332e4d', wall3: '#4a4266',
    floor: '#8a6a4f', floor2: '#6b4c36',
    sky1: '#34426e', sky2: '#5c4a7d', sky3: '#9a6070', sky4: '#c9805f',
    sea: '#2a5660', sea2: '#4d7f7a', foam: '#cdd8c9',
    cream: '#fbf3df', paper: '#f0e2c8', ink: '#3a2b26',
    window: '#a8794a', window2: '#8a6a4f',
    gold: '#f2c14e', coral: '#e07a5f', pink: '#f2a6b3', teal: '#3d7a74',
    plum: '#4a3550', night: '#242036', dim: '#2a2438'
  };

  // 配置色板覆盖（paper / ink / accent）
  (function () {
    const p = window.MV_CONFIG && window.MV_CONFIG.style && window.MV_CONFIG.style.palette;
    if (!p) return;
    if (p.paper) { C.cream = p.paper; C.paper = p.paper; }
    if (p.ink) { C.ink = p.ink; }
    if (p.accent) { C.coral = p.accent; }
  })();

  function roundPath(c, x, y, w, h, r) {
    r = Math.min(r || 0, w / 2, h / 2);
    c.beginPath();
    c.moveTo(x + r, y);
    c.arcTo(x + w, y, x + w, y + h, r);
    c.arcTo(x + w, y + h, x, y + h, r);
    c.arcTo(x, y + h, x, y, r);
    c.arcTo(x, y, x + w, y, r);
    c.closePath();
  }
  function rect(c, x, y, w, h, color, o) {
    o = o || {};
    c.save();
    c.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    if (o.shadow !== false && !FAST) {
      c.shadowColor = 'rgba(30,18,10,0.28)';
      c.shadowBlur = o.blur === undefined ? 4 : o.blur;
      c.shadowOffsetY = o.oy === undefined ? 2 : o.oy;
    }
    roundPath(c, x, y, w, h, o.r === undefined ? 3 : o.r);
    c.fillStyle = color; c.fill();
    if (o.border) {
      c.shadowColor = 'transparent';
      c.strokeStyle = o.border; c.lineWidth = o.bw || 1.5; c.stroke();
    }
    c.restore();
  }
  function poly(c, pts, color, o) {
    o = o || {};
    c.save();
    c.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    if (o.shadow !== false && !FAST) {
      c.shadowColor = 'rgba(30,18,10,0.28)';
      c.shadowBlur = o.blur === undefined ? 4 : o.blur;
      c.shadowOffsetY = o.oy === undefined ? 2 : o.oy;
    }
    c.beginPath(); c.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) c.lineTo(pts[i][0], pts[i][1]);
    c.closePath(); c.fillStyle = color; c.fill();
    if (o.border) { c.shadowColor = 'transparent'; c.strokeStyle = o.border; c.lineWidth = o.bw || 1.5; c.stroke(); }
    c.restore();
  }
  function circle(c, x, y, r, color, o) {
    o = o || {};
    c.save();
    c.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    if (o.shadow !== false && !FAST) {
      c.shadowColor = 'rgba(30,18,10,0.25)';
      c.shadowBlur = o.blur === undefined ? 4 : o.blur;
      c.shadowOffsetY = o.oy === undefined ? 2 : o.oy;
    }
    c.beginPath(); c.arc(x, y, r, 0, TAU); c.fillStyle = color; c.fill();
    if (o.border) { c.shadowColor = 'transparent'; c.strokeStyle = o.border; c.lineWidth = o.bw || 1.5; c.stroke(); }
    c.restore();
  }
  function line(c, x0, y0, x1, y1, color, w) {
    c.save(); c.strokeStyle = color; c.lineWidth = w || 1.5; c.lineCap = 'round';
    c.beginPath(); c.moveTo(x0, y0); c.lineTo(x1, y1); c.stroke(); c.restore();
  }
  function photoCard(c, x, y, w, h, rot, type) {
    c.save();
    c.translate(x + w / 2, y + h / 2); c.rotate(rot || 0); c.translate(-w / 2, -h / 2);
    rect(c, 0, 0, w, h, C.cream, { r: 2, shadow: true, blur: 4 });
    const ix = 3, iy = 3, iw = w - 6, ih = h - 9;
    c.save(); c.beginPath(); c.rect(ix, iy, iw, ih); c.clip();
    if (type === 'pair') {
      c.fillStyle = '#c9805f'; c.fillRect(ix, iy, iw, ih);
      c.fillStyle = C.cream;
      roundPath(c, ix + 5, iy + 6, iw * 0.32, ih * 0.55, 3); c.fill();
      roundPath(c, ix + iw * 0.55, iy + 7, iw * 0.3, ih * 0.52, 3); c.fill();
    } else if (type === 'firework') {
      c.fillStyle = C.sky1; c.fillRect(ix, iy, iw, ih);
      firework(c, ix + iw / 2, iy + ih * 0.42, Math.min(iw, ih) * 0.3, C.coral, C.pink);
    } else if (type === 'room') {
      c.fillStyle = C.cream; c.fillRect(ix, iy, iw, ih);
      c.fillStyle = C.floor; c.fillRect(ix, iy + ih * 0.55, iw, ih * 0.3);
      c.fillStyle = C.plum; c.fillRect(ix, iy, iw, ih * 0.2);
    } else {
      c.fillStyle = C.sky1; c.fillRect(ix, iy, iw, ih * 0.55);
      c.fillStyle = type === 'sunset' ? C.sky3 : C.sea; c.fillRect(ix, iy + ih * 0.55, iw, ih * 0.45);
      circle(c, ix + iw * (type === 'sunset' ? 0.62 : 0.28), iy + ih * 0.5, Math.min(iw, ih) * 0.13, C.gold, { blur: 2 });
    }
    c.restore();
    c.restore();
  }
  function stringLine(c, x0, y0, x1, y1, sag) {
    c.save(); c.strokeStyle = '#3a2d26'; c.lineWidth = 1.4;
    c.beginPath();
    for (let i = 0; i <= 18; i++) {
      const t = i / 18, x = x0 + (x1 - x0) * t;
      const y = y0 + (y1 - y0) * t + Math.sin(t * Math.PI) * (sag || 6);
      i ? c.lineTo(x, y) : c.moveTo(x, y);
    }
    c.stroke(); c.restore();
  }
  function firework(c, cx, cy, r, c1, c2) {
    c.save();
    for (let k = 0; k < 12; k++) {
      const a = k / 12 * TAU + 0.1;
      c.strokeStyle = k % 2 ? c2 : c1; c.lineWidth = 1.4;
      c.beginPath(); c.moveTo(cx + Math.cos(a) * 2, cy + Math.sin(a) * 2);
      c.lineTo(cx + Math.cos(a) * r, cy + Math.sin(a) * r); c.stroke();
      c.fillStyle = c2;
      c.beginPath(); c.arc(cx + Math.cos(a) * (r + 2), cy + Math.sin(a) * (r + 2), 1.4, 0, TAU); c.fill();
    }
    c.fillStyle = c2; c.beginPath(); c.arc(cx, cy, r * 0.16, 0, TAU); c.fill();
    c.restore();
  }
  function winView(c, x, y, w, h, flags) {
    flags = flags || {};
    // sky bands
    const bands = [[0, 0.34, C.sky1], [0.34, 0.52, C.sky2], [0.52, 0.66, C.sky3], [0.66, 0.73, C.sky4]];
    for (const b of bands) {
      c.fillStyle = b[2]; c.fillRect(x, y + b[0] * h, w, (b[1] - b[0]) * h + 1);
    }
    // sea
    c.fillStyle = C.sea; c.fillRect(x, y + 0.72 * h, w, h * 0.16);
    c.fillStyle = C.sea2; c.fillRect(x, y + 0.78 * h, w, h * 0.10);
    line(c, x, y + 0.72 * h, x + w, y + 0.72 * h, C.sky4, 1.2);
    // sun
    circle(c, x + w * 0.76, y + h * 0.7, Math.min(w, h) * 0.075, C.gold, { blur: 3 });
    if (flags.fireworks || flags.firework) {
      firework(c, x + w * 0.38, y + h * 0.3, Math.min(w, h) * 0.17, C.coral, C.pink);
      firework(c, x + w * 0.72, y + h * 0.38, Math.min(w, h) * 0.10, C.gold, C.cream);
    }
    if (flags.freeze) {
      circle(c, x + w * 0.38, y + h * 0.3, Math.min(w, h) * 0.12, C.cream, { alpha: 0.25, blur: 4 });
    }
    if (flags.reflection) {
      c.save(); c.globalAlpha = 0.18; c.fillStyle = C.cream;
      roundPath(c, x + w * 0.1, y + h * 0.55, w * 0.22, h * 0.35, 8); c.fill(); c.restore();
    }
  }
  function windowFrame(c, x, y, w, h, flags) {
    // outer wall frame
    rect(c, x - 6, y - 6, w + 12, 8, C.window, { shadow: true, r: 2 });
    rect(c, x - 6, y + h - 2, w + 12, 8, C.window, { shadow: true, r: 2 });
    rect(c, x - 6, y, 8, h, C.window, { shadow: true, r: 2 });
    rect(c, x + w - 2, y, 8, h, C.window, { shadow: true, r: 2 });
    rect(c, x + w * 0.5 - 2, y, 4, h, C.window2, { shadow: false });
    rect(c, x, y + h * 0.5 - 2, w, 4, C.window2, { shadow: false });
  }
  function paperScraps(c, n, x0, y0, x1, y1) {
    for (let i = 0; i < n; i++) {
      const x = x0 + R() * (x1 - x0), y = y0 + R() * (y1 - y0);
      c.save(); c.translate(x, y); c.rotate(R() * TAU);
      c.fillStyle = [C.cream, C.pink, C.gold, C.coral, C.teal][i % 5];
      c.globalAlpha = 0.55 + R() * 0.35;
      c.fillRect(-2 - R() * 3, -1.5, 4 + R() * 6, 3 + R() * 2);
      c.restore();
    }
  }
  function box(c, x, y, w, h, label) {
    rect(c, x, y, w, h, C.window, { r: 2, border: 'rgba(60,40,20,.25)', shadow: true });
    rect(c, x, y, w, h * 0.18, '#c19a6b', { r: 2, shadow: false });
    if (label) {
      c.save(); c.fillStyle = C.cream; c.globalAlpha = 0.9;
      c.fillRect(x + w * 0.15, y + h * 0.3, w * 0.7, h * 0.28);
      c.fillStyle = C.ink; c.font = 'bold 7px "Microsoft YaHei"'; c.textAlign = 'center';
      c.fillText(label, x + w / 2, y + h * 0.5); c.restore();
    }
  }
  function clock(c, x, y, r, stopped) {
    circle(c, x, y, r, C.cream, { border: C.window, bw: 2, blur: 3 });
    circle(c, x, y, r * 0.85, C.paper, { shadow: false });
    c.save(); c.strokeStyle = C.ink; c.lineWidth = 1.2;
    c.beginPath(); c.moveTo(x, y); c.lineTo(x, y - r * 0.55); c.stroke();
    c.beginPath(); c.moveTo(x, y); c.lineTo(x + r * 0.42, y + r * 0.15); c.stroke();
    if (stopped) { c.fillStyle = C.coral; c.beginPath(); c.arc(x, y, 2, 0, TAU); c.fill(); }
    c.restore();
  }
  function boat(c, x, y, s) {
    s = s || 1;
    poly(c, [[x - 18 * s, y], [x + 18 * s, y], [x + 11 * s, y + 9 * s], [x - 11 * s, y + 9 * s]], C.cream, { border: C.window, bw: 1.2 });
    poly(c, [[x - 10 * s, y], [x, y - 20 * s], [x + 10 * s, y]], C.paper, { border: C.window, bw: 1.2 });
    line(c, x, y - 20 * s, x, y - 3 * s, C.window, 1);
  }
  function chair(c, x, y, s) {
    s = s || 1;
    // 靠背（带一点厚度与镂空）
    rect(c, x - 5 * s, y - 36 * s, 10 * s, 26 * s, C.window, { r: 2, border: 'rgba(60,40,20,.25)', bw: 1 });
    rect(c, x - 2 * s, y - 32 * s, 4 * s, 14 * s, C.floor, { r: 1, shadow: false, alpha: 0.6 });
    // 坐垫
    rect(c, x - 13 * s, y - 13 * s, 26 * s, 7 * s, C.paper, { r: 2, shadow: false });
    // 座面
    rect(c, x - 14 * s, y - 7 * s, 28 * s, 6 * s, C.window2, { r: 2 });
    // 椅腿
    line(c, x - 10 * s, y - 1 * s, x - 12 * s, y + 14 * s, C.window2, 2.4);
    line(c, x + 10 * s, y - 1 * s, x + 12 * s, y + 14 * s, C.window2, 2.4);
    line(c, x - 11 * s, y + 8 * s, x + 11 * s, y + 8 * s, C.window2, 1.4);
  }
  function lamp(c, x, y) {
    line(c, x, y, x, y + 16, C.window2, 2);
    poly(c, [[x - 9, y - 2], [x + 9, y - 2], [x + 6, y + 6], [x - 6, y + 6]], C.gold, { border: C.window, bw: 1 });
    c.save(); c.globalAlpha = 0.16; c.fillStyle = C.gold;
    c.beginPath(); c.arc(x, y + 10, 18, 0, TAU); c.fill(); c.restore();
  }
  function shadowFigure(c, x, y, s) {
    c.save(); c.globalAlpha = 0.45; c.fillStyle = '#241b2e';
    roundPath(c, x - 16 * s, y - 55 * s, 32 * s, 62 * s, 10 * s); c.fill();
    circle(c, x, y - 62 * s, 13 * s, '#241b2e');
    roundPath(c, x + 10 * s, y - 55 * s, 18 * s, 8 * s, 4 * s); c.fill();
    c.restore();
  }
  function bubble(c, x, y, r) {
    circle(c, x, y, r, C.cream, { alpha: 0.92, border: C.window, bw: 1.5, blur: 5 });
    c.save(); c.globalAlpha = 0.35; c.strokeStyle = C.sky4; c.lineWidth = 2;
    c.beginPath(); c.arc(x - r * 0.2, y + r * 0.1, r * 0.55, 0, Math.PI); c.stroke(); c.restore();
    rect(c, x - r * 0.28, y - r * 0.1, r * 0.56, r * 0.28, C.window, { r: 2, shadow: false });
    poly(c, [[x - r * 0.34, y - r * 0.1], [x, y - r * 0.34], [x + r * 0.34, y - r * 0.1]], C.coral, { shadow: false });
  }
  function scrapbook(c, x, y, w, h) {
    rect(c, x, y, w, h, C.plum, { r: 3, border: C.cream, bw: 1.5 });
    rect(c, x + 4, y + 4, w - 8, h - 8, C.cream, { r: 2, shadow: false });
    photoCard(c, x + w * 0.18, y + h * 0.18, w * 0.38, h * 0.42, -0.08, 'firework');
    c.save(); c.strokeStyle = C.window; c.lineWidth = 1;
    for (let i = 0; i < 3; i++) { c.beginPath(); c.moveTo(x + w * 0.62, y + h * (0.25 + i * 0.12)); c.lineTo(x + w * 0.86, y + h * (0.25 + i * 0.12)); c.stroke(); }
    c.restore();
  }
  function note(c, x, y, w, h) {
    rect(c, x, y, w, h, C.paper, { r: 2, border: C.window, bw: 1 });
    c.save(); c.strokeStyle = 'rgba(70,55,40,.35)'; c.lineWidth = 1;
    for (let i = 0; i < 3; i++) { c.beginPath(); c.moveTo(x + 5, y + 6 + i * 5); c.lineTo(x + w - 5, y + 6 + i * 5); c.stroke(); }
    c.restore();
  }
  function glow(c, x, y, r, color) {
    const g = c.createRadialGradient(x, y, 0, x, y, r);
    g.addColorStop(0, color || 'rgba(242,193,78,.55)');
    g.addColorStop(1, 'rgba(242,193,78,0)');
    c.save(); c.fillStyle = g; c.beginPath(); c.arc(x, y, r, 0, TAU); c.fill(); c.restore();
  }
  function clawSketch(c, x, y, s, rot) {
    c.save(); c.translate(x, y); c.rotate(rot || 0); c.scale(s, s);
    // arm
    roundPath(c, -4, -5, 28, 10, 5); c.fillStyle = '#d9773f'; c.strokeStyle = '#a94f2a'; c.lineWidth = 2;
    c.fill(); c.stroke();
    roundPath(c, 20, -13, 14, 11, 5); c.fill(); c.stroke();
    roundPath(c, 20, 2, 14, 11, 5); c.fill(); c.stroke();
    c.restore();
  }
  function footprints(c) {
    for (let i = 0; i < 7; i++) {
      const x = 90 + i * 26, y = 160 + (i % 2 ? 6 : -4);
      c.save(); c.globalAlpha = 0.35; c.fillStyle = C.window2;
      c.beginPath(); c.ellipse(x, y, 3, 4.5, 0, 0, TAU); c.fill();
      c.beginPath(); c.ellipse(x + 4, y + 1, 1.6, 1.6, 0, 0, TAU); c.fill();
      c.restore();
    }
  }

  /* ---------- sets ---------- */
  function sceneRoom(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = f.night ? C.night : C.wall; c.fillRect(0, 0, CW, CH);
    for (let i = 0; i < 5; i++) { c.fillStyle = f.night ? '#2c2740' : C.wall2; c.fillRect(i * 76, 0, 38, CH * 0.78); }
    // floor
    c.fillStyle = f.night ? '#5a4230' : C.floor; c.fillRect(0, CH * 0.78, CW, CH * 0.22);
    c.fillStyle = f.night ? '#4a3528' : C.floor2; c.fillRect(0, CH * 0.78, CW, 3);
    for (let i = 0; i < 4; i++) line(c, 0, CH * 0.82 + i * 9, CW, CH * 0.82 + i * 9, 'rgba(90,60,40,.25)', 1);
    // window
    const wx = 232, wy = 24, ww = 106, wh = 122;
    rect(c, wx - 7, wy - 7, ww + 14, wh + 14, C.window, { r: 2, shadow: true });
    winView(c, wx, wy, ww, wh, { fireworks: f.fireworks });
    windowFrame(c, wx, wy, ww, wh);
    rect(c, wx - 10, wy + wh + 5, ww + 20, 6, C.window2, { r: 2 });
    // curtain
    if (f.curtain) {
      poly(c, [[wx - 14, wy - 2], [wx - 4, wy - 2], [wx - 6, wy + wh * 0.5], [wx - 2, wy + wh], [wx - 16, wy + wh], [wx - 12, wy + wh * 0.5]], C.plum, { border: C.cream, bw: 1 });
    }
    // light beam
    if (f.lightBeam) {
      c.save(); c.globalAlpha = 0.2; c.fillStyle = C.gold;
      poly(c, [[wx, wy + wh], [wx + ww, wy + wh], [wx + ww - 40, CH], [wx - 60, CH]], C.gold, { shadow: false, alpha: 0.2 }); c.restore();
    }
    // photo strings
    stringLine(c, 24, 46, 190, 52, 10);
    stringLine(c, 18, 74, 196, 80, 8);
    photoCard(c, 34, 48, 18, 23, -0.08, 'pair');
    photoCard(c, 72, 52, 18, 23, 0.06, 'sea');
    photoCard(c, 112, 53, 18, 23, -0.04, 'firework');
    photoCard(c, 152, 50, 18, 23, 0.1, 'sunset');
    if (f.photoWall) {
      photoCard(c, 40, 78, 18, 23, 0.05, 'sea');
      photoCard(c, 84, 81, 18, 23, -0.06, 'pair');
      photoCard(c, 128, 79, 18, 23, 0.08, 'room');
    }
    if (f.lastPhoto) photoCard(c, 160, 82, 18, 23, -0.1, 'pair');
    if (f.box) box(c, 28, CH - 42, 38, 30, '回忆');
    if (f.lamp) lamp(c, 28, CH - 76);
    if (f.dim) { c.save(); c.globalAlpha = 0.35; c.fillStyle = '#1a1620'; c.fillRect(0, 0, CW, CH); c.restore(); }
    if (f.shadowFigure) shadowFigure(c, 168, CH - 30, 0.85);
    if (f.shadowHand) {
      c.save(); c.globalAlpha = 0.4; c.fillStyle = '#241b2e';
      roundPath(c, 130, 40, 64, 66, 14); c.fill();
      roundPath(c, 150, 96, 26, 9, 4); c.fill(); c.restore();
    }
    if (f.dreamBubble) bubble(c, 150, 88, 34);
    if (f.fallingPhoto) {
      photoCard(c, 168, 84, 22, 28, 0.35, 'pair');
      line(c, 150, 60, 168, 84, '#3a2d26', 1);
    }
    if (f.scraps) paperScraps(c, 26, 20, 20, 340, CH - 20);
    if (f.glowingPhoto) photoCard(c, 96, 96, 18, 23, -0.05, 'pair');
    if (f.book) {
      rect(c, 44, CH - 54, 54, 34, C.plum, { r: 3, border: C.cream, bw: 1 });
      rect(c, 48, CH - 50, 46, 26, C.cream, { r: 2, shadow: false });
      photoCard(c, 60, CH - 48, 14, 18, -0.04, 'pair');
    }
    if (f.photo) photoCard(c, 128, CH - 52, 28, 36, -0.08, 'pair');
    if (f.thanksTag) {
      c.save(); c.translate(160, 116); c.rotate(0.18);
      rect(c, -22, -10, 44, 20, C.cream, { r: 2, border: C.window, bw: 1 });
      c.fillStyle = C.ink; c.font = 'bold 9px "Microsoft YaHei"'; c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText('谢谢', 0, 0); c.restore();
    }
    if (f.glow) glow(c, 180, 104, 60, 'rgba(242,193,78,.5)');
    if (f.ripple) {
      c.save(); c.strokeStyle = C.cream; c.globalAlpha = 0.5;
      for (let i = 1; i <= 3; i++) { c.beginPath(); c.arc(180, 100, i * 12, 0, TAU); c.stroke(); }
      c.restore();
    }
    if (f.photosRise) {
      for (let i = 0; i < 8; i++) photoCard(c, 20 + i * 36, 90 - i * 7, 14, 18, (i % 3 - 1) * 0.15, ['sea', 'pair', 'firework'][i % 3]);
    }
    if (f.peel) {
      poly(c, [[0, 0], [90, 0], [70, 19], [0, 26]], C.cream, { alpha: 0.85, border: C.window, bw: 1 });
      poly(c, [[260, 0], [CW, 0], [CW, 22], [280, 16]], C.cream, { alpha: 0.8, border: C.window, bw: 1 });
    }
    if (f.doorLight) {
      c.save(); c.globalAlpha = 0.35; c.fillStyle = C.gold;
      poly(c, [[300, 0], [360, 0], [360, CH], [250, CH]], C.gold, { shadow: false, alpha: 0.3 }); c.restore();
    }
    return { wx, wy, ww, wh };
  }

  function sceneWindow(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = C.night; c.fillRect(0, 0, CW, CH);
    const wx = 10, wy = 6, ww = 340, wh = 172;
    winView(c, wx, wy, ww, wh, { fireworks: f.fireworks || f.firework, freeze: f.freeze, reflection: f.reflection });
    windowFrame(c, wx, wy, ww, wh);
    if (f.curtain) poly(c, [[0, 0], [26, 0], [20, 80], [28, 170], [0, 170]], C.plum, { border: C.cream, bw: 1 });
    if (f.sill) { rect(c, 0, 178, CW, 25, C.window2, { shadow: true }); }
    if (f.boat) boat(c, 90, 150, 0.8);
    if (f.spark) { glow(c, 300, 150, 26, 'rgba(242,193,78,.55)'); firework(c, 300, 150, 12, C.gold, C.cream); }
    if (f.horizon) { c.fillStyle = C.sea; c.fillRect(0, 160, CW, 20); }
    if (f.sill && f.floatingPhoto) photoCard(c, 150, 130, 22, 28, 0.2, 'pair');
  }

  function sceneSea(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = C.sky1; c.fillRect(0, 0, CW, CH);
    c.fillStyle = C.sky2; c.fillRect(0, CH * 0.2, CW, CH * 0.22);
    c.fillStyle = C.sky3; c.fillRect(0, CH * 0.42, CW, CH * 0.14);
    c.fillStyle = C.sky4; c.fillRect(0, CH * 0.56, CW, CH * 0.1);
    c.fillStyle = C.sea; c.fillRect(0, CH * 0.66, CW, CH * 0.34);
    c.fillStyle = C.sea2; c.fillRect(0, CH * 0.74, CW, CH * 0.26);
    circle(c, 270, 132, 16, C.gold, { blur: 4 });
    for (let i = 0; i < 5; i++) line(c, 20, 150 + i * 10, 340, 150 + i * 10, 'rgba(205,216,201,.35)', 2);
    if (f.boat) boat(c, 180, 160, 1);
    if (f.window) {
      rect(c, 250, 60, 110, 80, 'rgba(0,0,0,0)');
      windowFrame(c, 250, 60, 110, 80);
    }
    if (f.sill) rect(c, 0, 180, CW, 23, C.window2, { shadow: true });
  }

  function sceneDrop(c, spec) {
    const f = spec.flags || {};
    const bg = c.createLinearGradient(0, 0, 0, CH);
    bg.addColorStop(0, f.under ? '#142a44' : '#1d2c52');
    bg.addColorStop(1, f.under ? '#0d1b30' : '#2a5660');
    c.fillStyle = bg; c.fillRect(0, 0, CW, CH);
    // layered paper waves
    for (let i = 0; i < 5; i++) {
      const y = 90 + i * 18;
      poly(c, [[-20, y], [80, y - 14], [180, y + 4], [280, y - 10], [380, y + 6], [380, CH], [-20, CH]],
        i % 2 ? C.sea : C.teal, { alpha: 0.75 - i * 0.08, border: C.foam, bw: 1, shadow: false });
    }
    if (f.under) {
      c.save(); c.globalAlpha = 0.5; c.fillStyle = '#0d1b30'; c.fillRect(0, 0, CW, CH); c.restore();
      for (let i = 0; i < 5; i++) photoCard(c, 30 + i * 62, 50 + (i % 2) * 30, 14, 18, 0.2, ['sea', 'pair'][i % 2]);
    }
    if (f.burst) {
      for (let i = 0; i < 30; i++) {
        c.save(); c.translate(180, 90); c.rotate(R() * TAU);
        c.fillStyle = C.cream; c.globalAlpha = 0.5 + R() * 0.4;
        c.fillRect(20 + R() * 90, -2, 10 + R() * 16, 3 + R() * 3); c.restore();
      }
    }
    if (f.calm) { c.save(); c.globalAlpha = 0.2; c.fillStyle = C.cream; c.fillRect(0, 110, CW, 60); c.restore(); }
    if (f.floatingPhoto) photoCard(c, 160, 118, 22, 28, 0.15, 'pair');
    for (let i = 0; i < 10; i++) photoCard(c, 10 + R() * 330, 20 + R() * 120, 11, 14, R() * 0.6 - 0.3, ['sea', 'pair', 'firework'][i % 3]);
    if (f.ride) line(c, 0, 120, CW, 100, 'rgba(251,243,223,.35)', 4);
  }

  function sceneFloor(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = C.floor; c.fillRect(0, 0, CW, CH);
    for (let i = 0; i < 8; i++) line(c, 0, 16 + i * 24, CW, 16 + i * 24, 'rgba(90,60,40,.3)', 1.5);
    if (f.boxes || f.box) {
      box(c, 40, 60, 62, 48, '快乐');
      box(c, 250, 96, 58, 44, '不开心');
    }
    if (f.photos) {
      for (let i = 0; i < 9; i++) photoCard(c, 110 + (i % 4) * 34, 80 + Math.floor(i / 4) * 34, 24, 30, (i % 3 - 1) * 0.2, ['sea', 'pair', 'sunset'][i % 3]);
    }
    if (f.card) {
      rect(c, 150, 100, 60, 36, C.cream, { r: 2, border: C.window, bw: 1 });
      for (let i = 0; i < 3; i++) line(c, 158, 110 + i * 7, 202, 110 + i * 7, 'rgba(70,55,40,.4)', 1);
      line(c, 205, 104, 222, 124, C.coral, 3);
    }
    if (f.pencil) line(c, 210, 100, 235, 125, C.gold, 4);
    if (f.topdown) { c.save(); c.globalAlpha = 0.08; c.fillStyle = C.cream; c.fillRect(0, 0, CW, CH); c.restore(); }
  }

  function sceneWall(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = C.wall; c.fillRect(0, 0, CW, CH);
    for (let i = 0; i < 6; i++) { c.fillStyle = C.wall2; c.fillRect(i * 64, 0, 30, CH); }
    stringLine(c, 10, 38, 350, 44, 10);
    stringLine(c, 10, 84, 350, 90, 8);
    const types = ['pair', 'sea', 'firework', 'sunset', 'room', 'pair', 'sea', 'firework'];
    for (let i = 0; i < 8; i++) {
      photoCard(c, 18 + i * 41, 36 + (i % 2) * 46 + (i > 3 ? 8 : 0), 26, 33, (i % 3 - 1) * 0.12, types[i]);
    }
    if (f.lastPhoto) photoCard(c, 160, 120, 26, 33, 0.1, 'pair');
    if (f.flipbook) {
      rect(c, 230, 120, 90, 58, C.cream, { r: 2, border: C.window, bw: 1.5 });
      for (let i = 0; i < 3; i++) photoCard(c, 238 + i * 26, 126, 20, 26, (i - 1) * 0.15, types[i]);
      poly(c, [[230, 120], [250, 120], [242, 132], [230, 136]], C.paper, { border: C.window, bw: 1 });
    }
    if (f.clocks) {
      clock(c, 110, 140, 22, false);
      clock(c, 176, 146, 22, f.stopped);
    }
    if (f.glow) {
      glow(c, 180, 110, 80, 'rgba(242,193,78,.45)');
      for (let i = 0; i < 4; i++) photoCard(c, 60 + i * 60, 60 + (i % 2) * 20, 18, 23, 0, 'pair');
    }
  }

  function sceneTable(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = C.floor; c.fillRect(0, 0, CW, CH);
    for (let i = 0; i < 6; i++) line(c, 0, 20 + i * 34, CW, 20 + i * 34, 'rgba(90,60,40,.22)', 1.5);
    rect(c, 0, 0, CW, 14, C.floor2, { shadow: false });
    if (f.note) {
      note(c, 90, 78, 90, 46);
      c.save(); c.strokeStyle = C.coral; c.lineWidth = 2; c.beginPath(); c.moveTo(150, 96); c.lineTo(168, 110); c.stroke(); c.restore();
    }
    if (f.noteBubble) {
      note(c, 108, 82, 90, 46);
      circle(c, 250, 66, 26, C.cream, { alpha: 0.9, border: C.window, bw: 1 });
      c.save(); c.fillStyle = C.pink; c.beginPath(); c.arc(250, 66, 7, 0, TAU); c.fill(); c.restore();
      for (let i = 0; i < 3; i++) circle(c, 240 + i * 10, 60 + (i % 2) * 8, 2, C.coral, { shadow: false });
    }
    if (f.scrapbook) scrapbook(c, 40, 70, 120, 84);
    if (f.photo) photoCard(c, 200, 74, 54, 68, f.faceDown ? 0.02 : -0.06, 'pair');
    if (f.faceDown) { c.save(); c.globalAlpha = 0.75; rect(c, 200, 74, 54, 68, C.paper, { r: 2, border: C.window, bw: 1 }); c.restore(); }
    if (f.tear) {
      c.save(); c.fillStyle = 'rgba(120,180,200,.85)';
      c.beginPath(); c.ellipse(230, 130, 4, 7, 0, 0, TAU); c.fill(); c.restore();
    }
    if (f.hand) { c.save(); c.globalAlpha = 0.7; clawSketch(c, 210, 140, 0.8, -0.2); c.restore(); }
  }

  function sceneEmpty(c, spec) {
    c.fillStyle = '#6b6070'; c.fillRect(0, 0, CW, CH);
    for (let i = 0; i < 5; i++) { c.fillStyle = '#62586a'; c.fillRect(i * 76, 0, 38, CH * 0.78); }
    c.fillStyle = '#7a6a5a'; c.fillRect(0, CH * 0.78, CW, CH * 0.22);
    stringLine(c, 20, 45, 340, 52, 10);
    stringLine(c, 20, 92, 340, 98, 8);
    for (let i = 0; i < 5; i++) { c.strokeStyle = C.window; c.lineWidth = 2; c.beginPath(); c.arc(50 + i * 60, 46, 4, 0, TAU); c.stroke(); }
    const wx = 232, wy = 24, ww = 106, wh = 122;
    rect(c, wx - 7, wy - 7, ww + 14, wh + 14, C.window, { r: 2 });
    winView(c, wx, wy, ww, wh, {});
    windowFrame(c, wx, wy, ww, wh);
    footprints(c);
    c.save(); c.globalAlpha = 0.15; c.fillStyle = C.cream; c.fillRect(0, 0, CW, CH); c.restore();
  }

  function sceneSplit(c, spec) {
    c.fillStyle = '#c9805f'; c.fillRect(0, 0, CW / 2, CH);
    c.fillStyle = '#2a3550'; c.fillRect(CW / 2, 0, CW / 2, CH);
    c.fillStyle = '#8a6040'; c.fillRect(0, CH * 0.7, CW, CH * 0.3);
    line(c, CW / 2, 0, CW / 2, CH, C.cream, 2);
    clock(c, 110, 80, 26, false);
    clock(c, 250, 80, 26, true);
    c.save(); c.globalAlpha = 0.15; c.fillStyle = C.cream; c.fillRect(0, 0, CW, CH); c.restore();
  }

  function sceneSill(c, spec) {
    const f = spec.flags || {};
    c.fillStyle = C.sky1; c.fillRect(0, 0, CW, CH * 0.7);
    c.fillStyle = C.sky3; c.fillRect(0, CH * 0.2, CW, CH * 0.22);
    c.fillStyle = C.sea; c.fillRect(0, CH * 0.52, CW, CH * 0.22);
    c.fillStyle = C.sea2; c.fillRect(0, CH * 0.6, CW, CH * 0.14);
    circle(c, 280, 110, 15, C.gold, { blur: 4 });
    // window frame
    rect(c, 0, 0, CW, 8, C.window, { shadow: false });
    rect(c, 0, 0, 8, CH * 0.7, C.window, { shadow: false });
    rect(c, CW - 8, 0, 8, CH * 0.7, C.window, { shadow: false });
    rect(c, 0, CH * 0.68, CW, 8, C.window, { shadow: false });
    // sill
    rect(c, 0, CH * 0.72, CW, CH * 0.28, C.window2, { shadow: true });
    for (let i = 0; i < 3; i++) line(c, 0, CH * 0.78 + i * 14, CW, CH * 0.78 + i * 14, 'rgba(80,55,35,.25)', 1);
    if (f.photo) photoCard(c, 240, 150, 34, 42, -0.06, 'pair');
    if (f.box) box(c, 30, 150, 46, 36, '回忆');
    if (f.boat) boat(c, 150, 168, 0.8);
    if (f.claw) clawSketch(c, 190, 160, 0.9, -0.1);
    if (f.title && TITLE) {
      rect(c, 72, 56, 216, 86, C.cream, { r: 5, border: C.window, bw: 2, blur: 8 });
      c.save();
      c.fillStyle = C.coral; c.font = 'bold 24px "KaiTi","Microsoft YaHei"';
      c.textAlign = 'center'; c.textBaseline = 'middle';
      c.fillText(TITLE, 180, 88);
      c.fillStyle = C.ink; c.font = '10px "Microsoft YaHei"';
      c.fillText(ARTIST ? ARTIST + '  /  END' : 'END', 180, 116);
      c.restore();
    }
  }

  function sceneBlack(c, spec) {
    c.fillStyle = '#121018'; c.fillRect(0, 0, CW, CH);
    c.save(); c.globalAlpha = 0.8; c.fillStyle = C.window;
    roundPath(c, 40, 50, 280, 140, 6); c.fill(); c.restore();
    c.save(); c.globalAlpha = 0.95; c.fillStyle = '#1a1620';
    roundPath(c, 46, 56, 268, 128, 4); c.fill(); c.restore();
    // light seam
    c.save(); c.strokeStyle = C.gold; c.lineWidth = 3; c.shadowColor = C.gold; c.shadowBlur = 12;
    c.beginPath(); c.moveTo(46, 120); c.lineTo(314, 112); c.stroke(); c.restore();
    photoCard(c, 150, 70, 50, 64, 0.12, 'pair');
    if (TITLE) {
      c.save(); c.globalAlpha = 0.5; c.fillStyle = C.cream;
      c.font = 'bold 22px "KaiTi","Microsoft YaHei"'; c.textAlign = 'center';
      c.fillText(TITLE, 180, 186); c.restore();
    }
  }

  function sceneChairs(c, spec) {
    c.fillStyle = C.floor; c.fillRect(0, 0, CW, CH);
    for (let i = 0; i < 7; i++) line(c, 0, 14 + i * 28, CW, 14 + i * 28, 'rgba(90,60,40,.3)', 1.5);
    // 两把背对背的纸椅子，放在画面两侧
    chair(c, 70, 140, 1.45);
    c.save(); c.translate(290, 140); c.rotate(Math.PI); c.translate(-290, -140); chair(c, 290, 140, 1.45); c.restore();
    paperScraps(c, 8, 150, 40, 220, 90);
  }

  function sceneBox(c, spec) {
    c.fillStyle = C.window; c.fillRect(0, 0, CW, CH);
    rect(c, 20, 20, 320, 163, C.window2, { r: 4, shadow: false });
    rect(c, 32, 30, 296, 143, '#8a5a3a', { r: 3, shadow: false });
    // photos inside
    for (let i = 0; i < 4; i++) photoCard(c, 50 + i * 52, 60 + (i % 2) * 18, 44, 55, (i - 1.5) * 0.08, ['pair', 'sea', 'firework', 'pair'][i]);
    // string knot
    c.save(); c.strokeStyle = '#e8d9a8'; c.lineWidth = 2;
    c.beginPath(); c.arc(180, 110, 14, 0, TAU); c.stroke();
    c.beginPath(); c.moveTo(180, 96); c.lineTo(180, 84); c.stroke(); c.restore();
    if (spec.flags.claw) clawSketch(c, 245, 120, 0.9, -0.2);
  }

  function sceneMirror(c, spec) {
    c.fillStyle = C.night; c.fillRect(0, 0, CW, CH);
    rect(c, 40, 20, 280, 170, C.sky1, { r: 3, border: C.window, bw: 3 });
    c.save(); c.globalAlpha = 0.25; c.fillStyle = C.cream; c.fillRect(40, 20, 280, 170); c.restore();
    // glass lines
    line(c, 180, 20, 180, 190, C.cream, 1);
    line(c, 40, 105, 320, 105, C.cream, 1);
    c.save(); c.globalAlpha = 0.18; c.fillStyle = C.sky4; c.fillRect(40, 20, 280, 170); c.restore();
  }

  /* ---------- crab ---------- */
  function drawOneCrab(c, k, localTime, pulse) {
    if (!k) return;
    const CC = (window.MV_CONFIG && window.MV_CONFIG.character) || {};
    const sMul = typeof CC.scale === 'number' ? CC.scale : 1;
    const opts = {
      x: k.x * CW, y: k.y * CH, scale: k.s * (CW / 360) * sMul,
      facing: k.facing, expression: k.expr, action: k.action,
      accessory: k.acc || CC.accessory || 'none', shadow: true,
      pulse: pulse || 0,
      time: localTime || 0,
      pack: k.pack || null,
      frame: k.action === 'walk' ? ((localTime || 0) / 0.8) % 1 : 0
    };
    if (k.prop) opts.prop = { type: k.prop };
    if (window.CharacterPacks && window.CharacterPacks.ready) {
      window.CharacterPacks.draw(c, opts);
    } else if (window.CrabCharacter) {
      window.CrabCharacter.draw(c, opts);
    }
  }

  function drawCrab(c, spec, localTime, pulse) {
    drawOneCrab(c, spec.crab, localTime, pulse);
    drawOneCrab(c, spec.crab2, localTime, pulse);
  }

  /* ---------- compose ---------- */
  const SETS = {
    room: sceneRoom, window: sceneWindow, sea: sceneSea, drop: sceneDrop,
    floor: sceneFloor, wall: sceneWall, table: sceneTable, empty: sceneEmpty,
    split: sceneSplit, sill: sceneSill, black: sceneBlack, chairs: sceneChairs,
    boxClose: sceneBox, mirror: sceneMirror
  };

  function drawShot(spec, c, localTime, pulse) {
    c.save();
    const custom = window.ScenePacks && window.ScenePacks.get(spec.set);
    if (custom) {
      window.ScenePacks.draw(c, spec);
    } else {
      const fn = SETS[spec.set] || sceneRoom;
      fn(c, spec);
    }
    drawCrab(c, spec, localTime, pulse);
    c.restore();
  }

  function tc(t) {
    const m = Math.floor(t / 60), s = t - m * 60;
    return m + ':' + s.toFixed(2).padStart(5, '0');
  }

  function trunc(s, n) {
    return s.length > n ? s.slice(0, n) + '…' : s;
  }

  /* ---------- export ---------- */
  window.SceneLib = { SETS, drawShot, drawCrab, C, CW, CH };
})();
