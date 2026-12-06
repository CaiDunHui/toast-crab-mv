/**
 * character.js — 橘色吐司蟹 / Toast Crab（v2.0）
 * 参考角色样式：圆角矩形小吐司 + 豆豆眼 + 小短腿 + 帽子/配饰
 * 选定 MV 画风：纸艺拼贴（用手绘粗描边 + 纸纹表现，弱化白边，接近参考的扁平感）
 *
 * 统一接口：
 *   CrabCharacter.draw(ctx, {
 *     x, y,                 // 脚底中心（落地点）
 *     scale,                // 1 = 设计尺寸（约 300×250）
 *     facing: 'front' | 'side' | 'back' | 'left' | 'right',
 *     expression: 'happy' | 'shy' | 'sad' | 'surprised' | 'neutral',
 *     action: 'idle' | 'walk' | 'jump' | 'hug' | 'hold',
 *     accessory: 'none' | 'bow' | 'crown' | 'party' | 'sailor' | 'halo',
 *     prop: {type:'photo'|'star'|'shell'|'heart'},
 *     frame: 0..1,
 *     shadow: true
 *   });
 *
 * 分层：影子 → 腿 → 身体 → 脸 → 手臂/小钳 → 配饰 → 道具。
 * 每个镜头重新调用 draw()；纸边抖动用固定种子，造型前后一致。
 * 道具与手部分离，绘制在最上层，可遮住面部。
 */
(function (global) {
  'use strict';

  const PAL = {
    body: '#d9773f',
    bodyLight: '#e8955a',
    crust: '#a94f2a',
    ink: '#2b1c14',
    cream: '#fbf3df',
    blush: '#e89aa0',
    tear: '#8fb8c9',
    gold: '#f2c14e',
    pink: '#f2a6b3',
    teal: '#3d7a74'
  };

  // 配置覆盖身体主色（并推导高光 / 描边）
  (function () {
    const c = window.MV_CONFIG && window.MV_CONFIG.character;
    if (!c || !c.bodyColor) return;
    const adjust = (hex, f) => {
      const n = parseInt(String(hex).replace('#', ''), 16);
      if (!isFinite(n)) return hex;
      let r = (n >> 16) & 255, g = (n >> 8) & 255, b = n & 255;
      r = Math.max(0, Math.min(255, Math.round(r * f)));
      g = Math.max(0, Math.min(255, Math.round(g * f)));
      b = Math.max(0, Math.min(255, Math.round(b * f)));
      return '#' + ((1 << 24) | (r << 16) | (g << 8) | b).toString(16).slice(1);
    };
    PAL.body = c.bodyColor;
    PAL.bodyLight = adjust(c.bodyColor, 1.16);
    PAL.crust = adjust(c.bodyColor, 0.74);
  })();

  let _seed = 1;
  function mulberry32(a) {
    return function () {
      a |= 0; a = a + 0x6D2B79F5 | 0;
      let t = Math.imul(a ^ a >>> 15, 1 | a);
      t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t;
      return ((t ^ t >>> 14) >>> 0) / 4294967296;
    };
  }
  let rnd = mulberry32(1);
  function seed(s) { _seed = s; rnd = mulberry32(s); }
  const TAU = Math.PI * 2;

  /* ---------- 几何 ---------- */
  function roundRectPts(x0, y0, w, h, r, n) {
    n = n || 6;
    r = Math.min(r, w / 2, h / 2);
    const pts = [];
    const corners = [
      [x0 + w - r, y0 + r, -Math.PI / 2, 0],
      [x0 + w - r, y0 + h - r, 0, Math.PI / 2],
      [x0 + r, y0 + h - r, Math.PI / 2, Math.PI],
      [x0 + r, y0 + r, Math.PI, Math.PI * 1.5]
    ];
    for (const c of corners) {
      for (let i = 0; i <= n; i++) {
        const a = c[2] + (c[3] - c[2]) * i / n;
        pts.push([c[0] + Math.cos(a) * r, c[1] + Math.sin(a) * r]);
      }
    }
    return pts;
  }
  function roughPts(pts, amp, step) {
    const out = [];
    for (let i = 0; i < pts.length; i++) {
      const a = pts[i], b = pts[(i + 1) % pts.length];
      const dx = b[0] - a[0], dy = b[1] - a[1];
      const len = Math.hypot(dx, dy) || 1;
      const n = Math.max(1, Math.round(len / step));
      for (let k = 0; k < n; k++) {
        const t = k / n, x = a[0] + dx * t, y = a[1] + dy * t;
        const nx = -dy / len, ny = dx / len, j = (rnd() * 2 - 1) * amp;
        out.push([x + nx * j, y + ny * j]);
      }
    }
    return out;
  }
  function trace(ctx, pts) {
    ctx.beginPath();
    ctx.moveTo(pts[0][0], pts[0][1]);
    for (let i = 1; i < pts.length; i++) ctx.lineTo(pts[i][0], pts[i][1]);
    ctx.closePath();
  }
  function flat(ctx, pts, fill, o) {
    o = o || {};
    const P = roughPts(pts, o.amp === undefined ? 1.1 : o.amp, o.step || 16);
    ctx.save();
    ctx.globalAlpha = o.alpha === undefined ? 1 : o.alpha;
    if (o.shadow !== false) {
      ctx.shadowColor = 'rgba(80,45,22,0.16)';
      ctx.shadowBlur = 8;
      ctx.shadowOffsetY = 5;
    }
    trace(ctx, P);
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.shadowColor = 'transparent';
    if (o.stroke !== false) {
      ctx.lineJoin = 'round';
      ctx.lineCap = 'round';
      ctx.lineWidth = o.lw === undefined ? 6 : o.lw;
      ctx.strokeStyle = o.strokeColor || PAL.crust;
      ctx.stroke();
    }
    ctx.restore();
    return P;
  }

  /* 纸张颗粒 */
  let _tex = null;
  function texPattern(ctx) {
    if (typeof document === 'undefined') return null;
    if (!_tex) {
      const c = document.createElement('canvas'); c.width = c.height = 160;
      const g = c.getContext('2d');
      g.fillStyle = '#ffffff'; g.fillRect(0, 0, 160, 160);
      for (let i = 0; i < 1200; i++) {
        const v = rnd() < 0.5 ? 0 : 255, a = rnd() * 0.07;
        g.fillStyle = `rgba(${v},${v},${v},${a})`;
        g.fillRect(rnd() * 160, rnd() * 160, 1, 1);
      }
      _tex = c;
      seed(0x7A0C7);
    }
    return ctx.createPattern(_tex, 'repeat');
  }
  function grain(ctx, P, alpha) {
    const pat = texPattern(ctx);
    if (!pat) return;
    ctx.save();
    trace(ctx, P); ctx.clip();
    ctx.globalCompositeOperation = 'multiply';
    ctx.globalAlpha = alpha === undefined ? 0.10 : alpha;
    ctx.fillStyle = pat;
    ctx.translate(-160, -160);
    ctx.fillRect(0, 0, 700, 600);
    ctx.restore();
  }

  /* ---------- 身体 ---------- */
  function body(ctx, w, h, view) {
    const P = flat(ctx, roundRectPts(-w / 2, -h / 2, w, h, 30), PAL.body,
      { stroke: true, lw: 7, amp: 0.6, step: 10 });
    // 顶部高光
    ctx.save();
    ctx.globalAlpha = 0.55;
    ctx.strokeStyle = PAL.bodyLight;
    ctx.lineWidth = 3;
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(-w / 2 + 24, -h / 2 + 12);
    ctx.lineTo(w / 2 - 24, -h / 2 + 12);
    ctx.stroke();
    ctx.restore();
    // 吐司气孔/碎屑
    const crumbs = [[-w * 0.28, -h * 0.22], [w * 0.16, -h * 0.30], [w * 0.30, -h * 0.08], [-w * 0.05, -h * 0.10], [-w * 0.34, h * 0.10]];
    ctx.save();
    ctx.fillStyle = PAL.crust;
    ctx.globalAlpha = 0.25;
    for (const c of crumbs) {
      ctx.beginPath(); ctx.ellipse(c[0], c[1], 3.2, 2.2, 0.4, 0, TAU); ctx.fill();
    }
    ctx.restore();
    grain(ctx, P, 0.10);
    return P;
  }

  /* ---------- 脸 ---------- */
  function beanEye(ctx, cx, cy, w, h, expr) {
    if (expr === 'happy') {
      ctx.save();
      ctx.strokeStyle = PAL.ink; ctx.lineWidth = 5; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.moveTo(cx - w / 2 - 2, cy + 5);
      ctx.quadraticCurveTo(cx, cy - 12, cx + w / 2 + 2, cy + 5);
      ctx.stroke(); ctx.restore();
      return;
    }
    const big = expr === 'surprised' ? 1.18 : 1;
    flat(ctx, roundRectPts(cx - w * big / 2, cy - h * big / 2, w * big, h * big, w * big / 2),
      PAL.ink, { stroke: false, shadow: false, amp: 0.5, step: 10 });
    // 高光
    ctx.save();
    ctx.fillStyle = PAL.cream;
    ctx.globalAlpha = 0.95;
    ctx.beginPath();
    ctx.ellipse(cx - w * 0.18, cy - h * 0.22, 2.2, 3.4, 0, 0, TAU);
    ctx.fill();
    ctx.restore();
    if (expr === 'sad') {
      // 下垂的上眼睑
      ctx.save();
      ctx.strokeStyle = PAL.ink; ctx.lineWidth = 4; ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(cx - w / 2 - 1, cy - h * 0.22);
      ctx.lineTo(cx + w / 2 + 1, cy - h * 0.05);
      ctx.stroke(); ctx.restore();
    }
  }

  function mouth(ctx, expr, cx, cy) {
    ctx.save();
    ctx.strokeStyle = PAL.ink;
    ctx.lineWidth = 4;
    ctx.lineCap = 'round';
    if (expr === 'happy') {
      ctx.beginPath();
      ctx.moveTo(cx - 12, cy - 3);
      ctx.quadraticCurveTo(cx, cy + 12, cx + 12, cy - 3);
      ctx.stroke();
    } else if (expr === 'shy') {
      ctx.beginPath();
      ctx.moveTo(cx - 7, cy - 1);
      ctx.quadraticCurveTo(cx, cy + 6, cx + 7, cy - 1);
      ctx.stroke();
    } else if (expr === 'sad') {
      ctx.beginPath();
      ctx.moveTo(cx - 9, cy + 4);
      ctx.quadraticCurveTo(cx, cy - 6, cx + 9, cy + 4);
      ctx.stroke();
    } else if (expr === 'surprised') {
      ctx.beginPath(); ctx.ellipse(cx, cy, 5, 7, 0, 0, TAU); ctx.fillStyle = PAL.ink; ctx.fill();
    } else {
      ctx.beginPath(); ctx.moveTo(cx - 7, cy); ctx.lineTo(cx + 7, cy); ctx.stroke();
    }
    ctx.restore();
  }

  function blush(ctx, expr) {
    const a = expr === 'shy' ? 0.75 : 0.35;
    ctx.save();
    ctx.globalAlpha = a;
    ctx.fillStyle = PAL.blush;
    ctx.beginPath(); ctx.ellipse(-66, 8, 11, 7, 0, 0, TAU); ctx.fill();
    ctx.beginPath(); ctx.ellipse(66, 8, 11, 7, 0, 0, TAU); ctx.fill();
    ctx.restore();
  }

  function tear(ctx) {
    flat(ctx, [[60, 8], [68, 24], [60, 32], [52, 24]], PAL.tear, { stroke: true, lw: 3, strokeColor: '#5f8fa5', shadow: false });
  }

  /* ---------- 腿 ---------- */
  function legs(ctx, view, action, frame) {
    let xs;
    if (view === 'side') xs = [-22, 16, 52];
    else xs = [-60, -22, 22, 60];
    const jump = action === 'jump', sit = action === 'sit';
    for (let i = 0; i < xs.length; i++) {
      const x = xs[i];
      let y0 = 70, y1 = jump ? 94 : (sit ? 93 : 103);
      if (action === 'walk') {
        const s = Math.sin(frame * TAU + i * Math.PI);
        y1 += s * 4;
      }
      ctx.save();
      ctx.strokeStyle = PAL.ink;
      ctx.lineWidth = 5;
      ctx.lineCap = 'round';
      ctx.beginPath();
      ctx.moveTo(x, y0);
      ctx.lineTo(x + (action === 'walk' ? Math.sin(frame * TAU + i * Math.PI) * 3 : 0), y1);
      ctx.stroke();
      // 小脚
      ctx.fillStyle = PAL.ink;
      ctx.beginPath();
      ctx.roundRect(x - 7, y1 - 3, 16, 7, 3);
      ctx.fill();
      ctx.restore();
    }
  }

  /* ---------- 小钳/手臂 ---------- */
  function claw(ctx, side, opt) {
    opt = opt || {};
    const raise = opt.raise || 0, inward = opt.inward || 0;
    const sx = side * (112 - inward);
    const sy = -6 - raise;
    // 手臂
    const ax = side > 0 ? sx : sx - 26;
    flat(ctx, roundRectPts(ax, sy - 7, 22, 14, 7), PAL.body, { stroke: true, lw: 5, amp: 0.8, shadow: false });
    // 小钳（两瓣，圆润）
    const tx = sx + side * 22;
    const lx = side > 0 ? tx - 4 : tx - 12;
    flat(ctx, roundRectPts(lx, sy - 15, 16, 13, 6), PAL.body, { stroke: true, lw: 4, amp: 0.5, shadow: false });
    flat(ctx, roundRectPts(lx, sy + 2, 16, 13, 6), PAL.body, { stroke: true, lw: 4, amp: 0.5, shadow: false });
  }

  /* ---------- 配饰 ---------- */
  function accessory(ctx, type, view, cy) {
    if (!type || type === 'none') return;
    const ox = view === 'side' ? 6 : 0;
    const y = cy === undefined ? -75 : cy;
    ctx.save();
    ctx.translate(ox, y);
    if (type === 'bow') {
      flat(ctx, [[-4, -4], [-24, -16], [-26, 4], [-4, 8]], PAL.blush, { stroke: true, lw: 5, amp: 0.8, shadow: false });
      flat(ctx, [[4, -4], [24, -16], [26, 4], [4, 8]], PAL.blush, { stroke: true, lw: 5, amp: 0.8, shadow: false });
      flat(ctx, roundRectPts(-6, -8, 12, 16, 5), PAL.crust, { stroke: true, lw: 4, amp: 0.6, shadow: false });
    } else if (type === 'crown') {
      flat(ctx, [[-30, 0], [-20, -30], [-8, -12], [0, -36], [8, -12], [20, -30], [30, 0]],
        PAL.gold, { stroke: true, lw: 5, amp: 0.9, shadow: false });
      ctx.fillStyle = PAL.crust;
      for (const x of [-16, 0, 16]) { ctx.beginPath(); ctx.arc(x, -6, 2.6, 0, TAU); ctx.fill(); }
    } else if (type === 'party') {
      flat(ctx, [[-26, 0], [0, -58], [26, 0]], PAL.pink, { stroke: true, lw: 5, amp: 0.9, shadow: false });
      ctx.save();
      ctx.strokeStyle = PAL.crust; ctx.lineWidth = 3; ctx.globalAlpha = 0.5;
      for (let i = -2; i <= 2; i++) { ctx.beginPath(); ctx.moveTo(i * 9, -4); ctx.lineTo(i * 4, -50); ctx.stroke(); }
      ctx.restore();
      flat(ctx, roundRectPts(-6, -64, 12, 12, 6), PAL.cream, { stroke: true, lw: 3, strokeColor: PAL.crust, shadow: false });
    } else if (type === 'sailor') {
      flat(ctx, [[-34, -8], [-30, -28], [-12, -40], [12, -40], [30, -28], [34, -8]],
        PAL.cream, { stroke: true, lw: 5, strokeColor: '#3a5a72', amp: 0.9, shadow: false });
      flat(ctx, roundRectPts(-38, -10, 76, 12, 6), '#3a5a72', { stroke: true, lw: 4, strokeColor: '#2b4658', amp: 0.7, shadow: false });
      ctx.save(); ctx.fillStyle = '#f2c14e'; ctx.beginPath(); ctx.arc(0, -24, 4, 0, TAU); ctx.fill(); ctx.restore();
    } else if (type === 'halo') {
      ctx.save();
      ctx.strokeStyle = PAL.gold; ctx.lineWidth = 7; ctx.lineCap = 'round';
      ctx.beginPath(); ctx.ellipse(0, -16, 30, 9, 0, 0, TAU); ctx.stroke();
      ctx.restore();
    }
    ctx.restore();
  }

  /* ---------- 道具 ---------- */
  function prop(ctx, p, action) {
    if (!p) return;
    const hold = action === 'hold';
    const hug = action === 'hug';
    const type = p.type || 'photo';
    ctx.save();
    ctx.translate(0, hold ? -22 : (hug ? 28 : 0));
    if (hold) ctx.rotate(-0.08);
    if (type === 'photo') {
      flat(ctx, roundRectPts(-58, -46, 116, 92, 4), PAL.cream, { stroke: true, lw: 5, amp: 0.9 });
      flat(ctx, [[-45, -32], [45, -32], [45, 2], [-45, 2]], '#c96f7b', { stroke: false, shadow: false, amp: 0.5 });
      flat(ctx, [[-45, 0], [45, 0], [45, 30], [-45, 30]], PAL.teal, { stroke: false, shadow: false, amp: 0.5 });
      flat(ctx, [[-8, -30], [8, -30], [8, -14], [-8, -14]], PAL.gold, { stroke: true, lw: 3, amp: 0.4, shadow: false });
      flat(ctx, [[-14, -50], [16, -50], [16, -36], [-14, -36]], '#e8d9a8', { stroke: false, shadow: false, amp: 0.4, alpha: 0.9 });
    } else if (type === 'heart') {
      const h = [];
      for (let i = 0; i < 40; i++) {
        const t = i / 40 * TAU;
        const x = 16 * Math.pow(Math.sin(t), 3);
        const y = -(13 * Math.cos(t) - 5 * Math.cos(2 * t) - 2 * Math.cos(3 * t) - Math.cos(4 * t));
        h.push([x * 1.8, y * 1.8]);
      }
      flat(ctx, h, PAL.blush, { stroke: true, lw: 5, amp: 0.8 });
    } else if (type === 'star') {
      const pts = [];
      for (let i = 0; i < 10; i++) {
        const a = i / 10 * TAU - Math.PI / 2, r = i % 2 ? 14 : 34;
        pts.push([Math.cos(a) * r, Math.sin(a) * r]);
      }
      flat(ctx, pts, PAL.gold, { stroke: true, lw: 5, amp: 0.7 });
    } else if (type === 'shell') {
      const pts = [];
      for (let i = 0; i <= 16; i++) {
        const t = Math.PI + i / 16 * Math.PI;
        pts.push([Math.cos(t) * 38, Math.sin(t) * 32]);
      }
      flat(ctx, pts, PAL.bodyLight, { stroke: true, lw: 5, amp: 0.8 });
    }
    ctx.restore();
  }

  /* ---------- 视图 ---------- */
  function drawFront(ctx, p) {
    const bob = p.action === 'walk' ? Math.abs(Math.sin(p.frame * TAU * 2)) * -3 : 0;
    const jump = p.action === 'jump' ? -26 : 0;
    const sit = p.action === 'sit' ? 10 : 0;
    ctx.save();
    ctx.translate(0, bob + jump + sit);
    legs(ctx, 'front', p.action, p.frame);
    body(ctx, 230, 150, 'front');
    beanEye(ctx, -46, -18, 12, 22, p.expression);
    beanEye(ctx, 46, -18, 12, 22, p.expression);
    mouth(ctx, p.expression, 0, 24);
    blush(ctx, p.expression);
    if (p.expression === 'sad') tear(ctx);
    // 手臂
    if (p.action === 'hug') {
      claw(ctx, -1, { inward: 34, raise: 8 });
      claw(ctx, 1, { inward: 34, raise: 8 });
    } else if (p.action === 'hold') {
      claw(ctx, -1, {});
      claw(ctx, 1, { raise: 22, inward: 26 });
    } else if (p.action === 'wave') {
      claw(ctx, -1, {});
      claw(ctx, 1, { raise: 36, inward: 6 });
    } else {
      const lift = p.action === 'jump' ? 12 : (p.action === 'walk' ? Math.sin(p.frame * TAU) * 3 : 0);
      claw(ctx, -1, { raise: lift });
      claw(ctx, 1, { raise: lift });
    }
    accessory(ctx, p.accessory, 'front');
    prop(ctx, p.prop || (p.action === 'hug' ? { type: 'heart' } : null), p.action);
    ctx.restore();
  }

  function drawSide(ctx, p) {
    const bob = p.action === 'walk' ? Math.abs(Math.sin(p.frame * TAU * 2)) * -3 : 0;
    const jump = p.action === 'jump' ? -26 : 0;
    const sit = p.action === 'sit' ? 10 : 0;
    ctx.save();
    ctx.translate(0, bob + jump + sit);
    legs(ctx, 'side', p.action, p.frame);
    body(ctx, 170, 150, 'side');
    beanEye(ctx, 30, -18, 12, 22, p.expression);
    mouth(ctx, p.expression, 50, 24);
    ctx.save(); ctx.globalAlpha = p.expression === 'shy' ? 0.7 : 0.3; ctx.fillStyle = PAL.blush;
    ctx.beginPath(); ctx.ellipse(58, 8, 10, 6, 0, 0, TAU); ctx.fill(); ctx.restore();
    if (p.expression === 'sad') tear(ctx);
    if (p.action === 'hug') claw(ctx, 1, { inward: 55, raise: 8 });
    else if (p.action === 'hold') claw(ctx, 1, { raise: 22, inward: 46 });
    else if (p.action === 'wave') claw(ctx, 1, { raise: 36, inward: 30 });
    else claw(ctx, 1, { raise: p.action === 'jump' ? 12 : 0, inward: 30 });
    accessory(ctx, p.accessory, 'side');
    prop(ctx, p.prop || (p.action === 'hug' ? { type: 'heart' } : null), p.action);
    ctx.restore();
  }

  function drawBack(ctx, p) {
    const bob = p.action === 'walk' ? Math.abs(Math.sin(p.frame * TAU * 2)) * -3 : 0;
    const jump = p.action === 'jump' ? -26 : 0;
    const sit = p.action === 'sit' ? 10 : 0;
    ctx.save();
    ctx.translate(0, bob + jump + sit);
    legs(ctx, 'front', p.action, p.frame);
    body(ctx, 230, 150, 'back');
    // 背面的小吐司纹路
    ctx.save(); ctx.globalAlpha = 0.25; ctx.strokeStyle = PAL.crust; ctx.lineWidth = 3;
    ctx.beginPath(); ctx.moveTo(-60, -30); ctx.lineTo(-20, -30); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(20, -12); ctx.lineTo(60, -12); ctx.stroke();
    ctx.restore();
    if (p.action === 'hug') {
      claw(ctx, -1, { inward: 34, raise: 8 });
      claw(ctx, 1, { inward: 34, raise: 8 });
    } else if (p.action === 'wave') {
      claw(ctx, -1, {});
      claw(ctx, 1, { raise: 36, inward: 6 });
    } else {
      claw(ctx, -1, { raise: p.action === 'jump' ? 12 : 0 });
      claw(ctx, 1, { raise: p.action === 'jump' ? 12 : 0 });
    }
    accessory(ctx, p.accessory, 'back');
    prop(ctx, p.prop, p.action);
    ctx.restore();
  }

  /* ---------- 入口 ---------- */
  function draw(ctx, opts) {
    opts = opts || {};
    const x = opts.x === undefined ? 0 : opts.x;
    const y = opts.y === undefined ? 0 : opts.y;
    const scale = opts.scale === undefined ? 1 : opts.scale;
    const facing = opts.facing || 'front';
    const expression = opts.expression || 'neutral';
    const action = opts.action || 'idle';
    const accessory = opts.accessory || 'none';
    const frame = opts.frame === undefined ? 0 : opts.frame;
    const shadow = opts.shadow !== false;
    const prop = opts.prop || null;
    const pulse = Math.max(0, Math.min(1, opts.pulse || 0));

    seed(0x7A0C7);
    ctx.save();
    ctx.translate(x, y);
    ctx.scale(scale, scale);
    ctx.translate(0, -105);
    if (pulse > 0.01) {
      // 踩拍时以脚底为支点轻微下压，让角色跟着音乐动
      ctx.translate(0, 105);
      ctx.scale(1 + 0.018 * pulse, 1 - 0.018 * pulse);
      ctx.translate(0, -105);
    }
    if (facing === 'left') ctx.scale(-1, 1);

    if (shadow) {
      ctx.save();
      ctx.globalAlpha = action === 'jump' ? 0.10 : 0.18;
      ctx.fillStyle = '#5a3a22';
      ctx.beginPath();
      ctx.ellipse(0, 105, action === 'jump' ? 70 : 96, action === 'jump' ? 8 : 11, 0, 0, TAU);
      ctx.fill();
      ctx.restore();
    }

    const p = { expression, action, frame, accessory, prop };
    if (facing === 'back') drawBack(ctx, p);
    else if (facing === 'side' || facing === 'left' || facing === 'right') drawSide(ctx, p);
    else drawFront(ctx, p);
    ctx.restore();
  }

  const API = {
    draw,
    expressions: ['happy', 'shy', 'sad', 'surprised', 'neutral'],
    actions: ['idle', 'walk', 'jump', 'hug', 'hold', 'sit', 'wave'],
    accessories: ['none', 'bow', 'crown', 'party', 'sailor', 'halo'],
    views: ['front', 'side', 'back'],
    palette: PAL,
    version: '2.0.0'
  };
  global.CrabCharacter = API;
  if (typeof module !== 'undefined' && module.exports) module.exports = API;
})(typeof window !== 'undefined' ? window : globalThis);
