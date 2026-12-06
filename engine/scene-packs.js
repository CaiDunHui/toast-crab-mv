/**
 * scene-packs.js — 自定义场景包（图片背景）
 *
 * window.MV_SCENES 由 storyboard.py 写入：
 * {
 *   "seaside-sunset": {
 *     "id": "seaside-sunset",
 *     "name": "海边晚霞",
 *     "keywords": ["海", "海边", "晚霞"],
 *     "prompt": "paper collage sunset seaside ...",
 *     "image": "background.png",
 *     "packUrl": "scenes/seaside-sunset",
 *     "palette": { "bg": "#2b1d33" },
 *     "overlay": { "color": "#f6b26b", "alpha": 0.10 },
 *     "crab": { "x": 0.62, "y": 0.86, "s": 0.5, "facing": "side" }
 *   }
 * }
 *
 * 图片按 cover 方式铺满 360×203 设计画布；角色仍然由 character-packs.js 绘制。
 */
(function (global) {
  'use strict';

  const CW = 360;
  const CH = 203;
  const PACKS = global.MV_SCENES || {};
  const images = {};
  let ready = false;

  function joinUrl(base, file) {
    if (!file) return '';
    if (/^(https?:|data:|file:)/i.test(file)) return file;
    base = (base || '').replace(/\/+$/, '');
    return base ? base + '/' + file : file;
  }

  function init(cfg, done) {
    done = done || function () {};
    const ids = Object.keys(PACKS);
    if (!ids.length) {
      ready = true;
      done();
      return;
    }
    let left = 0;
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      ready = true;
      done();
    };

    ids.forEach(id => {
      const meta = PACKS[id] || {};
      if (!meta.image) return;
      left += 1;
      const img = new Image();
      const settle = ok => {
        if (ok && img.width) images[id] = img;
        else console.warn('[ScenePacks] 背景图加载失败：', joinUrl(meta.packUrl, meta.image));
        left -= 1;
        if (left <= 0) finish();
      };
      img.onload = () => settle(true);
      img.onerror = () => settle(false);
      img.src = joinUrl(meta.packUrl, meta.image);
    });

    if (left === 0) finish();
    setTimeout(finish, 10000);
  }

  function get(id) {
    return PACKS[id] || null;
  }

  function draw(ctx, spec) {
    const meta = PACKS[spec.set];
    if (!meta) return false;
    const img = images[spec.set];
    ctx.save();
    if (img) {
      const s = Math.max(CW / img.width, CH / img.height);
      const w = img.width * s;
      const h = img.height * s;
      ctx.drawImage(img, (CW - w) / 2, (CH - h) / 2, w, h);
    } else {
      const bg = (meta.palette && meta.palette.bg) || '#1d1826';
      ctx.fillStyle = bg;
      ctx.fillRect(0, 0, CW, CH);
    }
    if (meta.overlay) {
      ctx.globalAlpha = Math.max(0, Math.min(1, meta.overlay.alpha || 0.12));
      ctx.fillStyle = meta.overlay.color || '#fbf3df';
      ctx.fillRect(0, 0, CW, CH);
    }
    ctx.restore();
    return true;
  }

  global.ScenePacks = {
    init: init,
    get: get,
    draw: draw,
    get ready() { return ready; },
    get packs() { return PACKS; }
  };
})(window);
