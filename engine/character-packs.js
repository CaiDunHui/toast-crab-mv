/**
 * character-packs.js — 角色包 v2 加载与绘制
 *
 * 角色包可以完全自定义动作和表情：
 *   {
 *     "type": "sprite",
 *     "name": "我的角色",
 *     "default": "待机",
 *     "designHeight": 280,
 *     "anchor": { "x": 0.5, "y": 0.94 },
 *     "clips": {
 *       "转圈": { "label": "转圈", "category": "action", "role": "jump",
 *                 "files": ["actions/spin/0.png", "actions/spin/1.png"], "fps": 8 },
 *       "开心": { "label": "开心", "category": "expression", "role": "happy",
 *                 "file": "expressions/happy.png", "frames": [0, 1], "fps": 4 }
 *     }
 *   }
 *
 * clip 的三种图源：
 *   1. files：每张图一帧；
 *   2. file：一张横向序列图，frames 是列号；
 *   3. 角色包级 sheet + row + frames。
 *
 * role 是可选语义（idle/walk/happy...），自动分镜用 role 找对应的自定义 clip。
 */
(function (global) {
  'use strict';

  const ACTIONS = ['idle', 'walk', 'jump', 'hug', 'hold', 'sit', 'wave'];
  const EXPRESSIONS = ['neutral', 'happy', 'shy', 'sad', 'surprised'];

  const packs = {};
  let defaultId = null;
  let ready = false;

  function procedural(meta) {
    return {
      meta: meta,
      draw(ctx, opts) {
        if (global.CrabCharacter) global.CrabCharacter.draw(ctx, opts);
      }
    };
  }

  function inferCategory(name, clip) {
    if (clip.category) return clip.category;
    const role = clip.role || name;
    if (EXPRESSIONS.indexOf(role) >= 0) return 'expression';
    return 'action';
  }

  function buildIndex(pack) {
    const raw = pack.clips || pack.animations || {};
    const clips = {};
    const byRole = {};
    const order = [];
    for (const name of Object.keys(raw)) {
      const clip = Object.assign({}, raw[name]);
      clip.category = inferCategory(name, clip);
      if (!clip.label) clip.label = name;
      clips[name] = clip;
      const role = clip.role || name;
      if (!byRole[role]) byRole[role] = name;
      order.push(name);
    }
    return { clips: clips, byRole: byRole, order: order };
  }

  function resolve(index, value) {
    if (!value) return null;
    if (index.clips[value]) return { name: value, clip: index.clips[value] };
    const name = index.byRole[value];
    if (name) return { name: name, clip: index.clips[name] };
    return null;
  }

  function pickClip(pack, index, action, expression) {
    const a = resolve(index, action);
    const e = resolve(index, expression);
    const actionRole = a ? (a.clip.role || a.name) : '';
    const actionIsIdle = !action || action === 'idle' || actionRole === 'idle';

    if (actionIsIdle) {
      if (e) return e;
      if (a) return a;
    } else {
      if (a) return a;
      if (e) return e;
    }

    const d = resolve(index, pack.default);
    if (d) return d;
    const idleName = index.byRole.idle || index.order[0];
    return idleName ? { name: idleName, clip: index.clips[idleName] } : null;
  }

  function joinUrl(base, file) {
    if (!file) return '';
    if (/^(https?:|data:|file:)/i.test(file)) return file;
    base = (base || '').replace(/\/+$/, '');
    return base ? base + '/' + file : file;
  }

  function imagePaths(pack) {
    const paths = [];
    const seen = {};
    const add = p => {
      if (p && !seen[p]) { seen[p] = 1; paths.push(p); }
    };
    if (pack.sheet) add(pack.sheet);
    const clips = pack.clips || {};
    for (const name of Object.keys(clips)) {
      const clip = clips[name];
      if (clip.file) add(clip.file);
      if (Array.isArray(clip.files)) clip.files.forEach(add);
    }
    return paths;
  }

  function loadImages(base, paths, done) {
    const images = {};
    if (!paths.length) { done(images); return; }
    let left = paths.length;
    let finished = false;
    const finish = () => {
      if (finished) return;
      finished = true;
      done(images);
    };
    paths.forEach(path => {
      const img = new Image();
      const settle = ok => {
        if (ok) images[path] = img;
        else console.warn('[CharacterPacks] 图片加载失败：', joinUrl(base, path));
        left -= 1;
        if (left <= 0) finish();
      };
      img.onload = () => settle(true);
      img.onerror = () => settle(false);
      img.src = joinUrl(base, path);
    });
    setTimeout(finish, 10000);
  }

  function frameAt(pack, index, images, clip, t) {
    const frames = Array.isArray(clip.frames) && clip.frames.length ? clip.frames : null;
    const files = Array.isArray(clip.files) && clip.files.length ? clip.files : null;
    const count = files ? files.length : (frames ? frames.length : 1);
    const fps = Number(clip.fps) > 0 ? Number(clip.fps) : 6;
    const idx = ((Math.floor((t || 0) * fps) % count) + count) % count;

    if (files) {
      const key = files[frames ? (frames[idx] % files.length) : idx];
      const img = images[key];
      if (!img) return null;
      const fw = (clip.frame && clip.frame.w) || img.width;
      const fh = (clip.frame && clip.frame.h) || img.height;
      return { img: img, sx: 0, sy: 0, fw: fw, fh: fh };
    }

    if (clip.file) {
      const img = images[clip.file];
      if (!img) return null;
      const fw = (clip.frame && clip.frame.w) || (pack.frame && pack.frame.w) || img.height;
      const fh = (clip.frame && clip.frame.h) || (pack.frame && pack.frame.h) || img.height;
      const col = frames ? frames[idx] : 0;
      if (col * fw + fw > img.width + 0.5) return null;
      return { img: img, sx: col * fw, sy: 0, fw: fw, fh: fh };
    }

    const img = images[pack.sheet];
    if (!img) return null;
    const cols = pack.columns || 1;
    const fw = (clip.frame && clip.frame.w) || (pack.frame && pack.frame.w) || img.width / cols;
    const fh = (clip.frame && clip.frame.h) || (pack.frame && pack.frame.h) ||
      (pack.rows ? img.height / pack.rows : img.height);
    const col = frames ? frames[idx] : 0;
    const row = clip.row || 0;
    if (col * fw + fw > img.width + 0.5 || row * fh + fh > img.height + 0.5) return null;
    return { img: img, sx: col * fw, sy: row * fh, fw: fw, fh: fh };
  }

  function sprite(pack, index, images) {
    const designH = Number(pack.designHeight) > 0 ? Number(pack.designHeight) : 280;
    const anchor = pack.anchor || { x: 0.5, y: 0.94 };

    return {
      meta: pack,
      draw(ctx, opts) {
        const action = opts.action || '';
        const expression = opts.expression || '';
        const found = pickClip(pack, index, action, expression);
        if (!found) return;
        const frame = frameAt(pack, index, images, found.clip, opts.time || 0);
        if (!frame) return;

        const scale = (opts.scale || 1) * (designH / frame.fh);
        const w = frame.fw * scale;
        const h = frame.fh * scale;
        const x = opts.x || 0;
        const y = opts.y || 0;
        const pulse = Math.max(0, Math.min(1, opts.pulse || 0));

        ctx.save();
        ctx.translate(x, y);

        if (opts.shadow !== false) {
          ctx.save();
          ctx.globalAlpha = actionRole(found) === 'jump' ? 0.10 : 0.18;
          ctx.fillStyle = '#5a3a22';
          ctx.beginPath();
          ctx.ellipse(0, 0, Math.max(10, w * 0.30), Math.max(3, h * 0.035), 0, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }

        if (pulse > 0.01) {
          ctx.scale(1 + 0.018 * pulse, 1 - 0.018 * pulse);
        }

        const facing = opts.facing || 'front';
        const mirror = pack.mirrorForSide !== false &&
          (facing === 'left' || facing === 'right' || facing === 'side');
        if (mirror) ctx.scale(-1, 1);

        ctx.drawImage(
          frame.img,
          frame.sx, frame.sy, frame.fw, frame.fh,
          -w * anchor.x, -h * anchor.y, w, h
        );
        ctx.restore();
      }
    };
  }

  function actionRole(found) {
    return found && found.clip ? (found.clip.role || found.name) : '';
  }

  function loadPack(id, meta, cb) {
    if (meta.type === 'procedural' || meta.id === 'toast-crab') {
      packs[id] = procedural(meta);
      cb();
      return;
    }
    if (meta.type !== 'sprite' || !meta.clips || !Object.keys(meta.clips).length) {
      packs[id] = procedural(meta);
      cb();
      return;
    }
    const index = buildIndex(meta);
    loadImages(meta.packUrl || '', imagePaths(meta), images => {
      packs[id] = sprite(meta, index, images);
      cb();
    });
  }

  function init(cfg, done) {
    done = done || function () {};
    const map = global.MV_CHARACTERS;
    const defaultMeta = global.MV_CHARACTER || cfg || {};
    defaultId = global.MV_DEFAULT_CHARACTER ||
      defaultMeta.packUrl || defaultMeta.id || 'default';

    let entries;
    if (map && typeof map === 'object' && Object.keys(map).length) {
      entries = Object.entries(map);
      if (!map[defaultId]) defaultId = entries[0][0];
    } else {
      entries = [[defaultId, defaultMeta]];
    }

    let left = entries.length;
    let finished = false;
    if (!left) {
      ready = true;
      done();
      return;
    }
    const step = () => {
      left -= 1;
      if (left <= 0 && !finished) {
        finished = true;
        ready = true;
        done();
      }
    };
    entries.forEach(([id, meta]) => loadPack(id, meta, step));
    setTimeout(() => {
      if (!finished) {
        finished = true;
        ready = true;
        done();
      }
    }, 12000);
  }

  global.CharacterPacks = {
    init: init,
    draw(ctx, opts) {
      const id = (opts && opts.pack) || defaultId;
      const pack = packs[id] || packs[defaultId] || packs[Object.keys(packs)[0]];
      if (pack) pack.draw(ctx, opts);
    },
    get ready() { return ready; },
    get meta() { return (packs[defaultId] && packs[defaultId].meta) || null; },
    get packs() { return packs; }
  };
})(window);
