/* 完整 MV 渲染：统一画布绘制场景 + 角色 + 道具，虚拟相机，纸艺转场，固定底部歌词 */
(function () {
  const cv = document.getElementById('c');
  const ctx = cv.getContext('2d');

  /* ---------- 配置（由 storyboard.py 写入 window.MV_CONFIG） ---------- */
  const CFG = window.MV_CONFIG || {};
  const OUT = CFG.render || {};
  const SUB = CFG.subtitles || {};
  const STYLE = CFG.style || {};
  const CAM = CFG.camera || {};
  const TR = CFG.transitions || {};
  const PAL = STYLE.palette || {};

  const W = OUT.width || 1920;
  const H = OUT.height || 1080;
  if (cv.width !== W) cv.width = W;
  if (cv.height !== H) cv.height = H;
  const SX = W / (window.SceneLib ? window.SceneLib.CW : 360);
  const SY = H / (window.SceneLib ? window.SceneLib.CH : 203);
  const K = H / 1080;
  const BG = PAL.bg || '#1d1826';
  const AUDIO = window.MV_AUDIO || {};
  const BEATS = AUDIO.beats || [];

  const num = (v, d) => (typeof v === 'number' && isFinite(v)) ? v : d;
  const clamp01 = x => Math.max(0, Math.min(1, x));

  const ZOOM = num(CAM.zoom, 1.06);
  const PARALLAX = num(CAM.parallax, 18);
  const SHAKE = clamp01(num(CAM.shake, 0.15));
  const TR_DUR = Math.max(0.2, num(TR.duration, 0.5));
  const GRAIN = clamp01(num(STYLE.grain, 0.35));
  const VIGNETTE = clamp01(num(STYLE.vignette, 0.30));

  const ease = p => p * p * (3 - 2 * p);

  /* 离最近节拍越近，脉冲越强（0..1） */
  function beatPulse(t) {
    if (!BEATS.length) return 0;
    let lo = 0, hi = BEATS.length - 1;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (BEATS[mid] < t) lo = mid + 1; else hi = mid;
    }
    let d = Math.abs(BEATS[lo] - t);
    if (lo > 0) d = Math.min(d, Math.abs(BEATS[lo - 1] - t));
    return Math.exp(-(d / 0.14) * (d / 0.14));
  }

  const paperGrain = document.createElement('canvas');
  paperGrain.width = paperGrain.height = 256;
  {
    const g = paperGrain.getContext('2d');
    for (let i = 0; i < 5200; i++) {
      const a = Math.random() * 0.07;
      g.fillStyle = Math.random() < 0.5 ? `rgba(255,240,215,${a})` : `rgba(30,18,10,${a})`;
      g.fillRect(Math.random() * 256, Math.random() * 256, 1, 1);
    }
  }

  function specAt(t) {
    for (let i = 0; i < FRAMES.length; i++) {
      if (t >= FRAMES[i].start && t < FRAMES[i].end) return FRAMES[i];
    }
    return FRAMES[FRAMES.length - 1];
  }

  function camFor(spec, p, pulse) {
    let z0 = 1.0, z1 = 1.05;
    const s = spec.set;
    if (s === 'room') { z0 = 1.0; z1 = 1.055; }
    else if (s === 'window') { z0 = 1.0; z1 = 1.07; }
    else if (s === 'sea') { z0 = 1.0; z1 = 1.04; }
    else if (s === 'drop') { z0 = 1.04; z1 = 1.13; }
    else if (s === 'floor') { z0 = 1.0; z1 = 1.06; }
    else if (s === 'wall') { z0 = 1.0; z1 = 1.06; }
    else if (s === 'table') { z0 = 1.0; z1 = 1.07; }
    else if (s === 'empty') { z0 = 1.0; z1 = 1.03; }
    else if (s === 'split') { z0 = 1.0; z1 = 1.04; }
    else if (s === 'sill') { z0 = 1.0; z1 = 1.05; }
    else if (s === 'black') { z0 = 1.12; z1 = 1.0; }
    else if (s === 'chairs') { z0 = 1.0; z1 = 1.05; }
    else if (s === 'boxClose') { z0 = 1.08; z1 = 1.0; }
    else if (s === 'mirror') { z0 = 1.0; z1 = 1.05; }
    if (spec.crab && spec.crab.s >= 0.68) { z0 = Math.max(z0, 1.14); z1 = Math.max(z1, 1.2); }
    // zoom 以 1.06 为基准，等比放大各场景的推拉幅度
    z1 = 1 + (z1 - 1) * (ZOOM / 1.06);
    const e = ease(p);
    const en = num(spec.energy, 0.5);
    const boost = 1 + (pulse || 0) * 1.1 + en * 0.5;
    // 踩拍轻微推近，镜头更“跟拍”
    const z = (z0 + (z1 - z0) * e) * (1 + 0.006 * (pulse || 0) * (0.4 + en));
    const px = Math.sin(spec.n * 2.13) * PARALLAX;
    const py = Math.cos(spec.n * 1.37) * PARALLAX * 0.45;
    const jx = Math.sin(p * 37 + spec.n * 5.1) * SHAKE * 8 * boost;
    const jy = Math.cos(p * 43 + spec.n * 3.7) * SHAKE * 5 * boost;
    return { z, x: (px + jx) * (e - 0.5) * 2, y: (py + jy) * (e - 0.5) * 2 };
  }

  function rr(x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  /* ---------- 纸艺转场 ---------- */
  function drawTransition(t) {
    const half = TR_DUR / 2;
    let b = null;
    for (const x of BOUNDS) { if (Math.abs(t - x.t) <= half) { b = x; break; } }
    if (!b) return;
    const p = Math.max(0, Math.min(1, (t - (b.t - half)) / TR_DUR));
    const type = b.type;
    ctx.setTransform(1, 0, 0, 1, 0, 0);

    if (type === 'paper-burst' || type === 'paper-fall' || type === 'paper-peel') {
      const a = Math.max(0, 1 - Math.abs(p - 0.5) * 2);
      ctx.save();
      ctx.globalAlpha = a * 0.92;
      ctx.fillStyle = '#fbf3df';
      ctx.fillRect(0, 0, W, H);
      ctx.globalAlpha = a;
      for (let i = 0; i < 46; i++) {
        const ang = (i / 46) * Math.PI * 2 + 0.2;
        const d = (0.2 + p * 0.9) * (300 + (i * 97) % 900);
        const x = W / 2 + Math.cos(ang) * d;
        const y = H / 2 + Math.sin(ang) * d * 0.7;
        ctx.save();
        ctx.translate(x, y); ctx.rotate(ang);
        ctx.fillStyle = i % 3 ? '#f0e2c8' : '#e8d9b8';
        ctx.fillRect(-40, -10, 80, 20);
        ctx.restore();
      }
      ctx.restore();
      return;
    }

    const WIDTH = type === 'occlusion' ? 2850 : 2350;
    const x = -WIDTH + p * (W + WIDTH);
    ctx.save();
    ctx.shadowColor = 'rgba(20,12,8,.45)';
    ctx.shadowBlur = 34;
    ctx.shadowOffsetX = -16;
    ctx.fillStyle = type === 'page-turn' ? '#f0e2c8' : '#fbf3df';
    ctx.fillRect(x, -60, WIDTH, H + 120);
    // 纸边/彩边
    ctx.shadowColor = 'transparent';
    ctx.fillStyle = type === 'occlusion' ? '#e0b07a' : '#e8d9b8';
    ctx.fillRect(x, -60, 34, H + 120);
    ctx.fillStyle = 'rgba(60,40,25,.18)';
    ctx.fillRect(x + WIDTH - 10, -60, 10, H + 120);
    // 撕纸边
    ctx.beginPath();
    ctx.moveTo(x + 2, -10);
    for (let y = 0; y <= H + 20; y += 28) {
      ctx.lineTo(x + 2 + ((y / 28) % 3 === 0 ? 14 : 5), y);
    }
    ctx.lineTo(x + 2, H + 10);
    ctx.closePath();
    ctx.fillStyle = '#fbf3df';
    ctx.fill();
    ctx.restore();

    if (type === 'whip-pan') {
      ctx.save();
      ctx.globalAlpha = 0.35;
      ctx.strokeStyle = '#fbf3df';
      for (let i = 0; i < 12; i++) {
        ctx.lineWidth = 2 + (i % 3) * 2;
        ctx.beginPath();
        ctx.moveTo(x - 200, 80 + i * 80);
        ctx.lineTo(x + 300, 60 + i * 80);
        ctx.stroke();
      }
      ctx.restore();
    }
  }

  /* ---------- 歌词（最上层，可顶部/底部，可去掉纸片底） ---------- */
  function drawSubtitle(t) {
    if (SUB.show === false) return;
    let cue = null;
    for (const l of LYRICS) { if (t >= l.start && t < l.end) { cue = l; break; } }
    if (!cue) return;
    const FADE = Math.max(0, num(SUB.fade, 0.12));
    const a = FADE > 0
      ? Math.min(1, (t - cue.start) / FADE, (cue.end - t) / FADE)
      : 1;
    if (a <= 0) return;

    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.save();
    ctx.globalAlpha = a;

    const text = cue.text.trim();
    const base = Math.round(num(SUB.size, 40) * K);
    const family = `"${SUB.font || 'Microsoft YaHei'}","PingFang SC","KaiTi",sans-serif`;
    const ink = SUB.color || PAL.ink || '#2b1c14';
    const withPaper = SUB.paper !== false;
    const paperFill = (typeof SUB.paper === 'string' ? SUB.paper : SUB.paperColor) ||
      PAL.paper || '#fbf3df';
    const accent = PAL.accent || '#e07a5f';

    let fs = text.length > 18 ? Math.round(base * 0.87) : base;
    ctx.font = `bold ${fs}px ${family}`;
    let lines = [text];
    const maxw = W * 0.78;
    if (ctx.measureText(text).width > maxw) {
      const idx = text.indexOf(' ');
      if (idx > 0) lines = [text.slice(0, idx), text.slice(idx + 1)];
      else { const m = Math.ceil(text.length / 2); lines = [text.slice(0, m), text.slice(m)]; }
      fs = Math.round(base * 0.87);
      ctx.font = `bold ${fs}px ${family}`;
    }

    const lh = fs + 10;
    const ph = lines.length * lh + 26;
    const pos = SUB.position || 'bottom';
    const py = pos === 'top'
      ? Math.round(num(SUB.top, 56) * K)
      : H - Math.round(num(SUB.bottom, 38) * K) - ph;

    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';

    if (withPaper) {
      const bx = W * 0.078;
      const bw = W * 0.844;
      ctx.shadowColor = 'rgba(0,0,0,.45)';
      ctx.shadowBlur = 20 * K; ctx.shadowOffsetY = 8 * K;
      ctx.fillStyle = 'rgba(30,20,14,.55)';
      rr(bx, py, bw, ph, 16 * K); ctx.fill();
      ctx.shadowColor = 'transparent';
      ctx.fillStyle = paperFill;
      rr(bx, py, bw, ph, 16 * K); ctx.fill();
      ctx.fillStyle = accent;
      ctx.fillRect(bx, py, Math.max(3, 9 * K), ph);
      ctx.fillStyle = ink;
      lines.forEach((line, i) => ctx.fillText(line, W / 2, py + 13 * K + lh * (i + 0.5)));
    } else {
      // 参考 MV 的无纸片字幕：直接压在画面上，靠阴影保证可读
      ctx.shadowColor = 'rgba(20,12,8,.65)';
      ctx.shadowBlur = 18 * K;
      ctx.shadowOffsetY = 6 * K;
      ctx.fillStyle = ink;
      const baseY = pos === 'top' ? py + lh * 0.5 : H - Math.round(num(SUB.bottom, 38) * K) - lh * lines.length + lh * 0.5;
      lines.forEach((line, i) => ctx.fillText(line, W / 2, baseY + lh * i));
    }
    ctx.restore();
  }

  function render(t) {
    const spec = specAt(t);
    const local = t - spec.start;
    const dur = Math.max(0.001, spec.end - spec.start);
    const p = Math.max(0, Math.min(1, local / dur));
    const pulse = beatPulse(t);
    const cam = camFor(spec, p, pulse);
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.globalAlpha = 1;
    ctx.fillStyle = BG;
    ctx.fillRect(0, 0, W, H);
    ctx.save();
    ctx.translate(W / 2 + cam.x, H / 2 + cam.y);
    ctx.scale(cam.z, cam.z);
    ctx.translate(-W / 2, -H / 2);
    ctx.scale(SX, SY);
    try { window.SceneLib.drawShot(spec, ctx, local, pulse); } catch (e) { /* keep frame */ }
    ctx.restore();
    // paper grain + vignette (fixed to frame)
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.save(); ctx.globalAlpha = GRAIN; ctx.drawImage(paperGrain, 0, 0, W, H); ctx.restore();
    const vg = ctx.createRadialGradient(W / 2, H / 2, H * 0.42, W / 2, H / 2, H * 0.9);
    vg.addColorStop(0, 'rgba(15,10,8,0)');
    vg.addColorStop(1, `rgba(15,10,8,${VIGNETTE})`);
    ctx.fillStyle = vg; ctx.fillRect(0, 0, W, H);

    // 场景包粒子特效（爱心 / 星星 / 花瓣 / 烟花 / 闪光）
    try {
      const sceneMeta = (window.ScenePacks && window.ScenePacks.get(spec.set)) || null;
      const fxScene = spec.effects ? { effects: spec.effects } : sceneMeta;
      if (window.Effects) window.Effects.draw(ctx, fxScene, t, W, H, K);
    } catch (e) { /* keep frame */ }

    drawTransition(t);
    drawSubtitle(t);
  }

  let pendingT = parseFloat(new URLSearchParams(location.search).get('t') || '0');
  const renderAt = t => {
    pendingT = t;
    if (window.READY) render(t);
    return true;
  };
  window.renderAt = renderAt;
  window.MVP = {
    renderAt,
    get total() { return FRAMES.length ? FRAMES[FRAMES.length - 1].end : 0; },
    config: CFG
  };

  // 角色包和场景包的图片都是异步加载的：全部完成后再统一渲染并置 READY
  function finishReady() {
    window.READY = true;
    render(pendingT || 0);
  }
  let pending = 2;
  let finished = false;
  const step = () => {
    pending -= 1;
    if (pending <= 0 && !finished) {
      finished = true;
      finishReady();
    }
  };
  if (window.ScenePacks && window.ScenePacks.init) {
    window.ScenePacks.init(CFG, step);
  } else {
    step();
  }
  if (window.CharacterPacks && window.CharacterPacks.init) {
    window.CharacterPacks.init(CFG.character || {}, step);
  } else {
    step();
  }
})();
