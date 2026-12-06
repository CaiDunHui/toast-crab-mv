/**
 * effects.js — 场景粒子特效（爱心 / 星星 / 花瓣 / 烟花 / 闪光）
 *
 * 场景包 scene.json 里可以写：
 * "effects": {
 *   "type": "hearts" | "stars" | "petals" | "fireworks" | "sparkles",
 *   "density": 14,
 *   "speed": 1.0,
 *   "color": "#f6c1c8",
 *   "seed": 7
 * }
 *
 * 所有粒子位置由固定哈希 + 时间推导，保证同样参数每次渲染一致。
 */
(function (global) {
  'use strict';

  function hash(n) {
    const x = Math.sin(n * 127.1 + 311.7) * 43758.5453;
    return x - Math.floor(x);
  }

  function defaultColor(type) {
    if (type === 'hearts') return '#f6c1c8';
    if (type === 'petals') return '#f3b8c8';
    if (type === 'fireworks') return '#ffd27a';
    if (type === 'stars') return '#fff2c4';
    return '#ffe9b8';
  }

  function drawHeart(ctx, x, y, s, rot, color, alpha) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.scale(s / 18, s / 18);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(0, 6);
    ctx.bezierCurveTo(-18, -8, -8, -22, 0, -10);
    ctx.bezierCurveTo(8, -22, 18, -8, 0, 6);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function drawStar(ctx, x, y, s, rot, color, alpha, points) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.beginPath();
    const n = points || 4;
    for (let i = 0; i < n * 2; i++) {
      const a = (i / (n * 2)) * Math.PI * 2 - Math.PI / 2;
      const r = i % 2 ? s * 0.32 : s;
      const px = Math.cos(a) * r;
      const py = Math.sin(a) * r;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    }
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }

  function drawSpark(ctx, x, y, s, color, alpha) {
    ctx.save();
    ctx.globalAlpha = alpha;
    ctx.strokeStyle = color;
    ctx.lineWidth = Math.max(1, s * 0.18);
    ctx.lineCap = 'round';
    ctx.beginPath();
    ctx.moveTo(x - s, y); ctx.lineTo(x + s, y);
    ctx.moveTo(x, y - s); ctx.lineTo(x, y + s);
    ctx.stroke();
    ctx.restore();
  }

  function drawPetal(ctx, x, y, s, rot, color, alpha) {
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(rot);
    ctx.scale(1, 0.62);
    ctx.globalAlpha = alpha;
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.ellipse(0, 0, s, s * 0.55, 0, 0, Math.PI * 2);
    ctx.fill();
    ctx.restore();
  }

  function draw(ctx, scene, t, W, H, K) {
    const fx = scene && scene.effects;
    if (!fx || !fx.type || fx.type === 'none') return;

    const type = fx.type;
    const count = Math.max(1, Math.min(80, Number(fx.density) || 14));
    const speed = Number(fx.speed) > 0 ? Number(fx.speed) : 1;
    const color = fx.color || defaultColor(type);
    const seed = Number(fx.seed) || 7;
    const scale = K || 1;

    ctx.save();
    for (let i = 0; i < count; i++) {
      const h1 = hash(seed + i * 3.17);
      const h2 = hash(seed + i * 7.31);
      const h3 = hash(seed + i * 11.73);
      const h4 = hash(seed + i * 17.97);
      const h5 = hash(seed + i * 23.41);

      if (type === 'hearts') {
        const x = (h1 * W + Math.sin(t * 0.55 * speed + h2 * 6.28) * W * 0.035 + W) % W;
        const y = H - ((t * speed * (18 + h3 * 26) * scale + h2 * H * 1.25) % (H * 1.35)) - H * 0.08;
        const a = 0.25 + 0.55 * Math.abs(Math.sin(t * 0.8 * speed + h3 * 6.28));
        drawHeart(ctx, x, y, (6 + h4 * 10) * scale, Math.sin(t * 0.4 + h5 * 6.28) * 0.35, color, a);
      } else if (type === 'petals') {
        const x = (h1 * W + Math.sin(t * 0.7 * speed + h2 * 6.28) * W * 0.05 + W) % W;
        const y = ((t * speed * (24 + h3 * 34) * scale + h2 * H * 1.2) % (H * 1.25)) - H * 0.1;
        const a = 0.35 + 0.4 * Math.abs(Math.sin(t * 0.9 + h4 * 6.28));
        drawPetal(ctx, x, y, (4 + h4 * 7) * scale, t * 1.2 * speed + h5 * 6.28, color, a);
      } else if (type === 'stars') {
        const x = h1 * W;
        const y = h2 * H * 0.82;
        const a = 0.25 + 0.7 * Math.abs(Math.sin(t * (0.8 + h3 * 1.5) + h4 * 6.28));
        drawStar(ctx, x, y, (2.5 + h5 * 5) * scale, t * 0.15 + h4 * 6.28, color, a, 4);
      } else if (type === 'fireworks') {
        const cycle = 2.0 + h1 * 2.2;
        const age = ((t * speed + h1 * cycle * 4) % cycle);
        if (age > 1.15) continue;
        const cx = (0.12 + h2 * 0.76) * W;
        const cy = (0.10 + h3 * 0.48) * H;
        const ang = h4 * Math.PI * 2;
        const dist = (12 + age * 130) * scale;
        const x = cx + Math.cos(ang) * dist;
        const y = cy + Math.sin(ang) * dist * 0.72;
        const a = Math.max(0, 1 - age / 1.15);
        drawSpark(ctx, x, y, (1.5 + h5 * 2.5) * scale, color, a * 0.9);
      } else if (type === 'sparkles') {
        const x = (h1 * W + Math.sin(t * 0.4 + h2 * 6.28) * W * 0.02 + W) % W;
        const y = (h2 * H + Math.cos(t * 0.35 + h3 * 6.28) * H * 0.02 + H) % H;
        const a = 0.15 + 0.75 * Math.abs(Math.sin(t * (1.2 + h4 * 1.4) + h5 * 6.28));
        drawSpark(ctx, x, y, (1.5 + h3 * 3.5) * scale, color, a);
      }
    }
    ctx.restore();
  }

  global.Effects = { draw: draw };
})(window);
