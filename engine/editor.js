/* ToastCrab MV · 编辑器前端（纯原生 JS，无框架） */
(function () {
  'use strict';

  const $ = id => document.getElementById(id);
  const els = {
    projectSelect: $('projectSelect'), newBtn: $('newBtn'),
    generateBtn: $('generateBtn'), saveBtn: $('saveBtn'),
    uploadCard: $('uploadCard'), uploadForm: $('uploadForm'), createBtn: $('createBtn'),
    titleInput: $('titleInput'), artistInput: $('artistInput'),
    audioFile: $('audioFile'), lyricsFile: $('lyricsFile'),
    resSelect: $('resSelect'), fpsSelect: $('fpsSelect'), modelSelect: $('modelSelect'),
    projectCard: $('projectCard'), projectTitle: $('projectTitle'), projectMeta: $('projectMeta'),
    asrBtn: $('asrBtn'),
    charSelect: $('charSelect'), charZip: $('charZip'), charZipBtn: $('charZipBtn'),
    charJson: $('charJson'), charSheet: $('charSheet'), charUploadBtn: $('charUploadBtn'),
    sceneZip: $('sceneZip'), sceneZipBtn: $('sceneZipBtn'),
    charMap: $('charMap'), sceneMap: $('sceneMap'), mappingSaveBtn: $('mappingSaveBtn'),
    promptPick: $('promptPick'), promptText: $('promptText'), promptCopy: $('promptCopy'),
    styleImage: $('styleImage'), styleBtn: $('styleBtn'), styleSwatches: $('styleSwatches'),
    expRes: $('expRes'), expFps: $('expFps'), exportBtn: $('exportBtn'),
    jobBox: $('jobBox'), jobBar: $('jobBar'), jobStage: $('jobStage'),
    jobLog: $('jobLog'), downloadLink: $('downloadLink'),
    previewFrame: $('previewFrame'), emptyStage: $('emptyStage'),
    playBtn: $('playBtn'), timeline: $('timeline'),
    curTime: $('curTime'), totalTime: $('totalTime'), status: $('statusLine'),
    shots: $('shots'), shotCount: $('shotCount'), audio: $('audio'),
  };

  const state = {
    options: null, slug: null, project: null, data: null,
    current: 0, playing: false, dirty: false, previewReady: false,
    duration: 0, busy: false, timers: {}, characters: [], scenes: [], promptEntries: [],
  };

  /* ---------------- HTTP ---------------- */
  async function request(url, opts = {}) {
    const r = await fetch(url, opts);
    let body = null;
    try { body = await r.json(); } catch (e) { /* non-json */ }
    if (!r.ok) throw new Error((body && body.error) || `HTTP ${r.status}`);
    if (body && body.ok === false) throw new Error(body.error || '请求失败');
    return body;
  }
  const apiGet = url => request(url);
  const apiPost = (url, data) => request(url, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data),
  });

  /* ---------------- 小工具 ---------------- */
  let statusTimer = null;
  function status(msg, kind = '') {
    els.status.textContent = String(msg || '').slice(0, 500);
    els.status.className = 'status-line ' + kind;
    clearTimeout(statusTimer);
    if (kind === 'ok') statusTimer = setTimeout(() => { if (!state.busy) status('就绪'); }, 4000);
  }

  function fmt(t) {
    t = Math.max(0, Number(t) || 0);
    const m = Math.floor(t / 60);
    const s = t - m * 60;
    return `${m}:${s.toFixed(1).padStart(4, '0')}`;
  }
  function clamp(t) { return Math.max(0, Math.min(state.duration || 0, Number(t) || 0)); }

  function refreshButtons() {
    const has = !!state.slug;
    els.generateBtn.disabled = state.busy || !has;
    els.saveBtn.disabled = state.busy || !has || !state.dirty;
    els.exportBtn.disabled = state.busy || !has;
    els.createBtn.disabled = state.busy;
    els.playBtn.disabled = !has;
  }
  function setBusy(busy, text) {
    state.busy = busy;
    if (text) status(text);
    refreshButtons();
  }

  function lastEnd(frames) {
    return frames && frames.length ? Number(frames[frames.length - 1].end) || 0 : 0;
  }

  function firstCharacterStart(frames) {
    const hit = (frames || []).find(f => f.crab);
    if (!hit) return 0;
    const start = Number(hit.start) || 0;
    const dur = Math.max(0, (Number(hit.end) || start) - start);
    // 稍微进入镜头一点，避开开场转场的遮挡
    return start + Math.min(0.8, dur * 0.3);
  }

  /* ---------------- 项目列表 ---------------- */
  async function refreshProjects(keep) {
    const res = await apiGet('/api/projects');
    const list = res.projects || [];
    els.projectSelect.innerHTML = '';
    if (!list.length) {
      const o = document.createElement('option');
      o.value = ''; o.textContent = '（暂无工程）';
      els.projectSelect.appendChild(o);
      return list;
    }
    for (const p of list) {
      const o = document.createElement('option');
      o.value = p.slug;
      o.textContent = `${p.title}${p.duration ? ' · ' + fmt(p.duration) : ''}`;
      els.projectSelect.appendChild(o);
    }
    if (keep) els.projectSelect.value = keep;
    return list;
  }

  function fillCharacterSelect(list) {
    if (list) state.characters = list;
    els.charSelect.innerHTML = '';
    for (const c of state.characters) {
      const o = document.createElement('option');
      o.value = c.pack;
      o.textContent = c.name + (c.builtin ? '' : ' · 自定义');
      els.charSelect.appendChild(o);
    }
    syncCharacterSelect();
  }

  function syncCharacterSelect() {
    const cfg = (state.data && state.data.config) || {};
    const pack = (cfg.character && cfg.character.pack) || 'characters/toast-crab';
    if ([...els.charSelect.options].some(o => o.value === pack)) {
      els.charSelect.value = pack;
    }
  }

  function currentPack() {
    const cfg = (state.data && state.data.config) || {};
    const pack = (cfg.character && cfg.character.pack) || 'characters/toast-crab';
    return (state.characters || []).find(c => c.pack === pack) || null;
  }

  function clipCategory(name, clip) {
    if (clip && clip.category) return clip.category;
    const role = (clip && clip.role) || name;
    return ['neutral', 'happy', 'shy', 'sad', 'surprised'].includes(role)
      ? 'expression' : 'action';
  }

  function resolveClipName(pack, value) {
    if (!value || !pack || !pack.clips) return '';
    if (pack.clips[value]) return value;
    for (const [name, clip] of Object.entries(pack.clips)) {
      if (((clip && clip.role) || name) === value) return name;
    }
    return '';
  }

  function packClipOptions(pack, category, fallback) {
    const out = [];
    if (pack && pack.clips) {
      for (const [name, clip] of Object.entries(pack.clips)) {
        if (clipCategory(name, clip || {}) !== category) continue;
        out.push({ value: name, label: (clip && clip.label) || name });
      }
    }
    if (!out.length && (!pack || !pack.clips) && fallback) return [{ value: '', label: '默认' }].concat(fallback);
    return [{ value: '', label: '默认' }].concat(out);
  }

  function sceneOptions() {
    const opt = state.options || {};
    const builtin = (opt.sets || []).map(s => ({ value: s.id, label: `${s.label} (${s.id})` }));
    const seen = new Set(builtin.map(x => x.value));
    const custom = (state.scenes || [])
      .filter(s => !seen.has(s.id))
      .map(s => ({ value: s.id, label: `${s.name} · 场景包` }));
    return builtin.concat(custom);
  }

  function sceneDefault(id) {
    const opt = state.options || {};
    const d = (opt.sceneDefaults || {})[id];
    if (d) return d;
    const s = (state.scenes || []).find(x => x.id === id);
    if (!s) return null;
    const c = s.crab || {};
    return {
      x: typeof c.x === 'number' ? c.x : 0.5,
      y: typeof c.y === 'number' ? c.y : 0.86,
      s: typeof c.s === 'number' ? c.s : 0.55,
      facing: c.facing || 'front',
      flags: s.flags || {},
    };
  }

  function mapToLines(obj) {
    return Object.entries(obj || {}).map(([k, v]) => `${k}=${v}`).join('\n');
  }

  function linesToMap(text) {
    const out = {};
    for (const line of String(text || '').split('\n')) {
      const i = line.indexOf('=');
      if (i < 0) continue;
      const k = line.slice(0, i).trim();
      const v = line.slice(i + 1).trim();
      if (k && v) out[k] = v;
    }
    return out;
  }

  function fillPromptPick() {
    const entries = [];
    for (const c of state.characters || []) {
      if (c.prompt) entries.push({ value: 'character:' + c.pack, label: '角色：' + c.name, prompt: c.prompt });
    }
    for (const s of state.scenes || []) {
      if (s.prompt) entries.push({ value: 'scene:' + s.id, label: '场景：' + s.name, prompt: s.prompt });
    }
    state.promptEntries = entries;
    els.promptPick.innerHTML = '';
    if (!entries.length) {
      const o = document.createElement('option');
      o.value = '';
      o.textContent = '（当前素材没有提示词）';
      els.promptPick.appendChild(o);
      els.promptText.textContent = '';
      return;
    }
    for (const e of entries) {
      const o = document.createElement('option');
      o.value = e.value;
      o.textContent = e.label;
      els.promptPick.appendChild(o);
    }
    const cfg = (state.data && state.data.config) || {};
    const defaultPack = (cfg.characters && cfg.characters.default) ||
      (cfg.character && cfg.character.pack);
    if (defaultPack && entries.some(e => e.value === 'character:' + defaultPack)) {
      els.promptPick.value = 'character:' + defaultPack;
    }
    showPrompt();
  }

  function showPrompt() {
    const e = (state.promptEntries || []).find(x => x.value === els.promptPick.value);
    els.promptText.textContent = e ? e.prompt : '';
  }

  /* ---------------- 打开 / 渲染 ---------------- */
  async function openProject(slug) {
    if (!slug) return;
    if (state.dirty && !confirm('当前工程有未保存的修改，切换会丢失。继续？')) {
      els.projectSelect.value = state.slug || '';
      return;
    }
    setBusy(true, '正在加载工程…');
    try {
      const res = await apiPost('/api/open', { slug });
      applyProject(res.project, res.data, res.audioUrl);
      status('工程已打开', 'ok');
    } catch (e) {
      status('打开失败：' + e.message, 'error');
    } finally {
      setBusy(false);
    }
  }

  function applyProject(project, data, audioUrl) {
    state.project = project;
    state.data = data;
    state.slug = project.slug;
    state.duration = Number((data.audio || {}).duration) || Number(project.duration) || lastEnd(data.frames);
    // 打开工程时直接停在第一个有角色的镜头，避免用户只看到空镜不知道下一步
    state.current = clamp(firstCharacterStart(data.frames));
    state.dirty = false;
    state.playing = false;
    els.playBtn.textContent = '▶';

    if (audioUrl) {
      els.audio.src = audioUrl;
      els.audio.load();
    }
    els.projectSelect.value = state.slug;
    renderProject();
    renderShots();
    setTimeline();
    loadPreview();
    refreshButtons();
  }

  function renderProject() {
    const p = state.project;
    if (!p) return;
    els.projectCard.hidden = false;
    els.emptyStage.hidden = true;
    els.projectTitle.textContent = p.title || '未命名 MV';

    const cfg = (state.data && state.data.config) || {};
    const render = cfg.render || {};
    const rows = [
      ['时长', state.duration ? fmt(state.duration) : '—'],
      ['镜头', `${(state.data.frames || []).length} 个`],
      ['音频', p.artist ? `已上传 · ${p.artist}` : '已上传'],
      ['工程', `projects/${p.slug}`],
    ];
    els.projectMeta.innerHTML = '';
    for (const [k, v] of rows) {
      const d = document.createElement('div');
      const b = document.createElement('b');
      b.textContent = v;
      d.append(k + '：', b);
      els.projectMeta.appendChild(d);
    }
    if (render.width && render.height) {
      els.expRes.value = `${render.width}x${render.height}`;
      if (!els.expRes.value) els.expRes.value = '1280x720';
    }
    if (render.fps) {
      els.expFps.value = String(render.fps);
      if (!els.expFps.value) els.expFps.value = '30';
    }
    syncCharacterSelect();

    const c = cfg || {};
    const charMap = (c.characters && c.characters.mapping) || {};
    const sceneMap = (c.scenes && c.scenes.mapping) || {};
    if (document.activeElement !== els.charMap) els.charMap.value = mapToLines(charMap);
    if (document.activeElement !== els.sceneMap) els.sceneMap.value = mapToLines(sceneMap);
    fillPromptPick();
    renderSwatches();
  }

  function renderSwatches() {
    const cfg = (state.data && state.data.config) || {};
    const pal = (cfg.style && cfg.style.palette) || {};
    els.styleSwatches.innerHTML = '';
    for (const key of ['paper', 'ink', 'accent', 'bg']) {
      if (!pal[key]) continue;
      const i = document.createElement('i');
      i.style.background = pal[key];
      i.title = `${key} ${pal[key]}`;
      els.styleSwatches.appendChild(i);
    }
  }

  function setTimeline() {
    els.timeline.max = String(state.duration || 0);
    els.timeline.value = String(state.current || 0);
    els.curTime.textContent = fmt(state.current);
    els.totalTime.textContent = fmt(state.duration);
  }

  function loadPreview() {
    state.previewReady = false;
    els.emptyStage.hidden = true;
    els.previewFrame.onload = () => {
      state.previewReady = true;
      seek(state.current, { silent: true });
    };
    els.previewFrame.src = `/engine/index.html?capture=1&v=${Date.now()}`;
  }

  function highlight(t) {
    const frames = (state.data && state.data.frames) || [];
    let idx = frames.findIndex(f => t >= f.start && t < f.end);
    if (idx < 0) idx = frames.length - 1;
    const cards = els.shots.querySelectorAll('.shot');
    cards.forEach((c, i) => c.classList.toggle('active', i === idx));
  }

  function seek(t, opts = {}) {
    state.current = clamp(t);
    els.timeline.value = String(state.current);
    els.curTime.textContent = fmt(state.current);
    if (state.previewReady) {
      try { els.previewFrame.contentWindow.renderAt(state.current); } catch (e) { /* iframe not ready */ }
    }
    if (!opts.silent) highlight(state.current);
  }

  function selectShot(index) {
    const f = (state.data && state.data.frames || [])[index];
    if (!f) return;
    seek(f.start);
    try { els.audio.currentTime = f.start; } catch (e) { /* metadata not ready */ }
    highlight(f.start);
    const card = els.shots.querySelectorAll('.shot')[index];
    if (card) card.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
  }

  /* ---------------- 分镜卡片 ---------------- */
  function optionList(select, items, value) {
    select.innerHTML = '';
    for (const it of items) {
      const o = document.createElement('option');
      o.value = it.value;
      o.textContent = it.label;
      select.appendChild(o);
    }
    if (items.some(it => it.value === value)) select.value = value;
  }

  function addField(grid, labelText, items, value, onChange, full) {
    const lab = document.createElement('label');
    if (full) lab.className = 'full';
    const span = document.createElement('span');
    span.textContent = labelText;
    const sel = document.createElement('select');
    optionList(sel, items, value);
    sel.addEventListener('change', () => {
      onChange(sel.value);
      state.dirty = true;
      refreshButtons();
    });
    lab.append(span, sel);
    grid.appendChild(lab);
  }

  function renderShots() {
    const frames = (state.data && state.data.frames) || [];
    els.shots.innerHTML = '';
    els.shotCount.textContent = frames.length ? `${frames.length} 个镜头` : '';
    const opt = state.options || {};
    const pack = currentPack();
    const cfg = (state.data && state.data.config) || {};
    const sets = sceneOptions();
    const fallbackExprs = (opt.expressions || []).map(v => ({ value: v, label: (opt.labels && opt.labels.expressions[v]) || v }));
    const fallbackActs = (opt.actions || []).map(v => ({ value: v, label: (opt.labels && opt.labels.actions[v]) || v }));
    const trans = [{ value: '', label: '自动 / 轮换' }].concat(
      (opt.transitions || []).map(v => ({ value: v, label: (opt.labels && opt.labels.transitions[v]) || v }))
    );

    frames.forEach((f, i) => {
      const card = document.createElement('div');
      card.className = 'shot';
      card.dataset.index = String(i);

      const top = document.createElement('div');
      top.className = 'shot-top';
      const num = document.createElement('span'); num.className = 'num'; num.textContent = '#' + (f.n || i + 1);
      const time = document.createElement('span'); time.textContent = `${fmt(f.start)} – ${fmt(f.end)}`;
      const badge = document.createElement('span');
      badge.className = 'badge' + (f.drop ? ' drop' : '');
      badge.textContent = f.drop ? '鼓点' : (f.line != null ? '歌词' : '空镜');
      top.append(num, time, badge);

      const lyric = document.createElement('textarea');
      lyric.className = 'shot-lyric shot-lyric-edit';
      lyric.value = f.lyric || '';
      lyric.placeholder = f.line != null ? '歌词 / 字幕（可修改）' : '空镜标题 / 备注';
      lyric.addEventListener('input', () => {
        f.lyric = lyric.value;
        state.dirty = true;
        refreshButtons();
      });

      const grid = document.createElement('div');
      grid.className = 'shot-grid';

      addField(grid, '场景', sets, f.set, val => {
        f.set = val;
        const d = sceneDefault(val);
        if (d) {
          f.flags = Object.assign({}, d.flags || {});
          if (f.crab) Object.assign(f.crab, { x: d.x, y: d.y, s: d.s, facing: d.facing });
        }
      });

      if (f.crab) {
        const defaultPack = (cfg.characters && cfg.characters.default) ||
          (cfg.character && cfg.character.pack) || 'characters/toast-crab';
        const defaultName = (state.characters.find(c => c.pack === defaultPack) || {}).name || '默认';
        const charOpts = [{ value: '', label: `默认（${defaultName}）` }].concat(
          (state.characters || []).map(c => ({ value: c.pack, label: c.name }))
        );
        if (charOpts.length > 2 || f.crab.pack) {
          addField(grid, '角色', charOpts, f.crab.pack || '', val => {
            if (val) f.crab.pack = val; else delete f.crab.pack;
          }, true);
        }

        const framePack = f.crab.pack
          ? ((state.characters || []).find(c => c.pack === f.crab.pack) || pack)
          : pack;
        const fexprs = packClipOptions(framePack, 'expression', fallbackExprs);
        const facts = packClipOptions(framePack, 'action', fallbackActs);
        const exprVal = resolveClipName(framePack, f.crab.expr);
        const actVal = resolveClipName(framePack, f.crab.action);
        addField(grid, '表情', fexprs, exprVal, val => {
          if (val) f.crab.expr = val; else delete f.crab.expr;
        });
        addField(grid, '动作', facts, actVal, val => {
          if (val) f.crab.action = val; else delete f.crab.action;
        });

        if (charOpts.length > 2) {
          const duoOpts = [{ value: '', label: '无' }].concat(
            (state.characters || []).map(c => ({ value: c.pack, label: c.name }))
          );
          const duoVal = (f.crab2 && f.crab2.pack) || '';
          addField(grid, '同框角色', duoOpts, duoVal, val => {
            if (val) {
              const baseS = Number(f.crab.s) || 0.3;
              const s2 = baseS * 0.9;
              const baseX = Number(f.crab.x) || 0.5;
              f.crab2 = {
                x: Math.min(0.88, baseX + 0.16),
                y: Number(f.crab.y) || 0.8,
                s: s2,
                facing: f.crab.facing || 'front',
                expr: 'neutral',
                action: 'idle',
                acc: 'none',
                prop: null,
                pack: val,
              };
              f.crab.x = Math.max(0.12, baseX - 0.16);
              f.crab.s = s2;
            } else {
              delete f.crab2;
            }
            state.dirty = true;
            refreshButtons();
            renderShots();
          }, true);
        }

        if (f.crab2) {
          const pack2 = (state.characters.find(c => c.pack === f.crab2.pack) || pack);
          const fexprs2 = packClipOptions(pack2, 'expression', fallbackExprs);
          const facts2 = packClipOptions(pack2, 'action', fallbackActs);
          addField(grid, '同框表情', fexprs2, resolveClipName(pack2, f.crab2.expr), val => {
            if (val) f.crab2.expr = val; else delete f.crab2.expr;
          });
          addField(grid, '同框动作', facts2, resolveClipName(pack2, f.crab2.action), val => {
            if (val) f.crab2.action = val; else delete f.crab2.action;
          });
        }
      }

      if (i > 0) {
        addField(grid, '转场', trans, f.transition || '', val => {
          if (val) f.transition = val; else delete f.transition;
        }, true);
      }

      card.append(top);
      const m = f.match || {};
      const hits = [m.scene, m.expr, m.action, m.prop].filter(Boolean);
      if (hits.length) {
        const why = document.createElement('div');
        why.className = 'shot-match';
        why.textContent = '匹配：' + hits.join(' · ');
        card.append(why);
      }
      card.append(lyric, grid);
      card.addEventListener('click', ev => {
        if (ev.target.closest('select, option, label, textarea, input')) return;
        selectShot(i);
      });
      els.shots.appendChild(card);
    });
    highlight(state.current);
  }

  /* ---------------- 生成 / 保存 ---------------- */
  async function generate() {
    if (!state.slug) return;
    if (state.dirty && !confirm('有未保存的修改，重新自动分镜会覆盖它们。继续？')) return;
    setBusy(true, '正在分析音频；没有歌词会自动识别（首次可能需要几分钟）…');
    startGeneratePoll(state.slug);
    try {
      const res = await apiPost('/api/generate', { slug: state.slug });
      applyProject(res.project || state.project, res.data,
        `/api/audio?slug=${state.slug}&v=${Date.now()}`);
      await refreshProjects(state.slug);
      if (res.data.lyricsSource === 'whisper') {
        status('已自动识别歌词', 'ok');
      } else if (!(res.data.lyrics || []).length) {
        status('无歌词：已按音乐段落生成画面', 'ok');
      } else {
        status('自动分镜完成', 'ok');
      }
    } catch (e) {
      status('生成失败：' + e.message, 'error');
    } finally {
      stopGeneratePoll();
      setBusy(false);
    }
  }

  async function save(silent) {
    if (!state.slug) return false;
    if (!state.dirty) { status('没有需要保存的修改'); return true; }
    setBusy(true, '保存分镜…');
    try {
      const res = await apiPost('/api/save', { slug: state.slug, frames: state.data.frames });
      state.data = res.data;
      state.dirty = false;
      state.duration = Number((res.data.audio || {}).duration) || state.duration;
      renderShots();
      setTimeline();
      loadPreview();
      if (!silent) status('已保存，预览已刷新', 'ok');
      return true;
    } catch (e) {
      status('保存失败：' + e.message, 'error');
      return false;
    } finally {
      setBusy(false);
    }
  }

  /* ---------------- 导出 ---------------- */
  async function exportVideo() {
    if (!state.slug) return;
    if (state.dirty && !(await save(true))) return;
    const [w, h] = els.expRes.value.split('x').map(Number);
    const fps = Number(els.expFps.value);
    els.jobBox.hidden = false;
    els.downloadLink.hidden = true;
    els.jobBar.style.width = '0%';
    els.jobLog.textContent = '';
    setBusy(true, '正在启动导出任务…');
    try {
      const res = await apiPost('/api/export', { slug: state.slug, width: w, height: h, fps, crf: 19 });
      status('导出中，可以继续看日志…');
      pollJob(res.jobId);
    } catch (e) {
      status('导出失败：' + e.message, 'error');
      setBusy(false);
    }
  }

  function stopGeneratePoll() {
    if (state.timers.gen) {
      clearInterval(state.timers.gen);
      state.timers.gen = null;
    }
  }

  function startGeneratePoll(slug) {
    stopGeneratePoll();
    const tick = async () => {
      try {
        const res = await apiGet('/api/generate/status?slug=' + encodeURIComponent(slug));
        const s = res.status || {};
        if (s.message) status(s.message);
        if (s.stage === 'done' || s.stage === 'error') stopGeneratePoll();
      } catch (e) { /* ignore */ }
    };
    state.timers.gen = setInterval(tick, 1500);
    tick();
  }

  function pollJob(id) {
    clearInterval(state.timers.job);
    state.timers.job = setInterval(async () => {
      try {
        const res = await apiGet('/api/job?id=' + encodeURIComponent(id));
        const j = res.job;
        const pct = Math.round((j.progress || 0) * 100);
        els.jobBar.style.width = pct + '%';
        els.jobStage.textContent = `${j.stage || ''} · ${pct}%`;
        if (j.log && j.log.length) els.jobLog.textContent = j.log.slice(-14).join('\n');
        if (j.status === 'done') {
          clearInterval(state.timers.job);
          els.downloadLink.href = j.url;
          els.downloadLink.hidden = false;
          status('导出完成', 'ok');
          setBusy(false);
        } else if (j.status === 'error') {
          clearInterval(state.timers.job);
          status('导出失败：' + (j.error || '未知错误'), 'error');
          setBusy(false);
        }
      } catch (e) {
        clearInterval(state.timers.job);
        status('查询任务失败：' + e.message, 'error');
        setBusy(false);
      }
    }, 800);
  }

  /* ---------------- 上传 ---------------- */
  els.uploadForm.addEventListener('submit', async ev => {
    ev.preventDefault();
    if (!els.audioFile.files.length) {
      status('请选择音频文件（歌词可选）', 'error');
      return;
    }
    const fd = new FormData(els.uploadForm);
    const [w, h] = els.resSelect.value.split('x');
    fd.set('width', w);
    fd.set('height', h);
    fd.set('fps', els.fpsSelect.value);
    fd.set('transcribeModel', els.modelSelect.value);
    setBusy(true, '上传中…');
    try {
      const up = await request('/api/upload', { method: 'POST', body: fd });
      const slug = up.project.slug;
      status('正在分析音频；没有歌词时会自动识别，首次可能需要几分钟…');
      startGeneratePoll(slug);
      const res = await apiPost('/api/generate', { slug });
      applyProject(res.project || up.project, res.data,
        `/api/audio?slug=${slug}&v=${Date.now()}`);
      await refreshProjects(slug);
      els.uploadForm.reset();
      if (res.data.lyricsSource === 'whisper') {
        status('已自动识别歌词，可以逐句修改了', 'ok');
      } else if (!(res.data.lyrics || []).length) {
        status('没有识别到歌词：已按音乐段落生成画面，可上传歌词后重新生成', 'ok');
      } else {
        status('工程已创建，可以逐句修改了', 'ok');
      }
    } catch (e) {
      status('创建失败：' + e.message, 'error');
    } finally {
      stopGeneratePoll();
      setBusy(false);
    }
  });

  /* ---------------- 事件 ---------------- */
  els.projectSelect.addEventListener('change', () => openProject(els.projectSelect.value));
  els.newBtn.addEventListener('click', () => {
    els.uploadCard.scrollIntoView({ behavior: 'smooth', block: 'start' });
    els.titleInput.focus();
  });
  els.generateBtn.addEventListener('click', generate);
  els.saveBtn.addEventListener('click', () => save(false));
  els.exportBtn.addEventListener('click', exportVideo);

  function applyCharacterResult(res) {
    state.data = res.data;
    state.duration = Number((res.data.audio || {}).duration) || state.duration;
    if (res.characters) fillCharacterSelect(res.characters);
    if (res.pack) els.charSelect.value = res.pack;
    renderProject();
    renderShots();
    setTimeline();
    loadPreview();
  }

  els.charSelect.addEventListener('change', async () => {
    if (!state.slug || state.busy) return;
    const pack = els.charSelect.value;
    setBusy(true, '切换角色…');
    try {
      const res = await apiPost('/api/character/select', { slug: state.slug, pack });
      applyCharacterResult(res);
      status('角色已切换', 'ok');
    } catch (e) {
      status('切换失败：' + e.message, 'error');
      syncCharacterSelect();
    } finally {
      setBusy(false);
    }
  });

  els.asrBtn.addEventListener('click', async () => {
    if (!state.slug) return;
    if (!confirm('将使用本地 Whisper 识别歌词；首次可能下载模型。继续？')) return;
    setBusy(true, '正在识别歌词…');
    startGeneratePoll(state.slug);
    try {
      const res = await apiPost('/api/asr', { slug: state.slug });
      applyProject(res.project || state.project, res.data,
        `/api/audio?slug=${state.slug}&v=${Date.now()}`);
      await refreshProjects(state.slug);
      if (res.data.lyricsSource === 'whisper' && (res.data.lyrics || []).length) {
        status('已识别歌词，可以逐句修改了', 'ok');
      } else {
        status('没有识别到歌词，已保留无歌词分镜', 'ok');
      }
    } catch (e) {
      status('识别失败：' + e.message, 'error');
    } finally {
      stopGeneratePoll();
      setBusy(false);
    }
  });

  els.charZipBtn.addEventListener('click', async () => {
    if (!state.slug) return;
    if (!els.charZip.files.length) {
      status('请选择 .zip 角色包', 'error');
      return;
    }
    const fd = new FormData();
    fd.set('slug', state.slug);
    fd.set('package', els.charZip.files[0]);
    setBusy(true, '导入角色包并应用…');
    try {
      const res = await request('/api/character/upload', { method: 'POST', body: fd });
      applyCharacterResult(res);
      els.charZip.value = '';
      status('角色包已导入并应用', 'ok');
    } catch (e) {
      status('导入失败：' + e.message, 'error');
    } finally {
      setBusy(false);
    }
  });

  els.charUploadBtn.addEventListener('click', async () => {
    if (!state.slug) return;
    if (!els.charJson.files.length || !els.charSheet.files.length) {
      status('请选择 character.json 和 sheet 图片', 'error');
      return;
    }
    const fd = new FormData();
    fd.set('slug', state.slug);
    fd.set('config', els.charJson.files[0]);
    fd.set('sheet', els.charSheet.files[0]);
    setBusy(true, '上传并应用角色包…');
    try {
      const res = await request('/api/character/upload', { method: 'POST', body: fd });
      applyCharacterResult(res);
      els.charJson.value = '';
      els.charSheet.value = '';
      status('角色包已应用', 'ok');
    } catch (e) {
      status('上传失败：' + e.message, 'error');
    } finally {
      setBusy(false);
    }
  });

  els.sceneZipBtn.addEventListener('click', async () => {
    if (!state.slug) return;
    if (!els.sceneZip.files.length) {
      status('请选择 .zip 场景包', 'error');
      return;
    }
    const fd = new FormData();
    fd.set('slug', state.slug);
    fd.set('package', els.sceneZip.files[0]);
    setBusy(true, '导入场景包并应用…');
    try {
      const res = await request('/api/scene/upload', { method: 'POST', body: fd });
      state.data = res.data;
      state.scenes = res.scenes || state.scenes;
      state.duration = Number((res.data.audio || {}).duration) || state.duration;
      renderProject();
      renderShots();
      setTimeline();
      loadPreview();
      els.sceneZip.value = '';
      status('场景包已导入并加入工程', 'ok');
    } catch (e) {
      status('导入失败：' + e.message, 'error');
    } finally {
      setBusy(false);
    }
  });

  els.mappingSaveBtn.addEventListener('click', async () => {
    if (!state.slug) return;
    const sceneMapping = linesToMap(els.sceneMap.value);
    const characterMapping = linesToMap(els.charMap.value);
    setBusy(true, '保存自动映射…');
    try {
      const res = await apiPost('/api/mapping', {
        slug: state.slug, sceneMapping, characterMapping,
      });
      state.data = res.data;
      state.duration = Number((res.data.audio || {}).duration) || state.duration;
      renderProject();
      renderShots();
      setTimeline();
      loadPreview();
      status('映射已保存，预览已重新生成', 'ok');
    } catch (e) {
      status('保存失败：' + e.message, 'error');
    } finally {
      setBusy(false);
    }
  });

  els.promptPick.addEventListener('change', showPrompt);
  els.promptCopy.addEventListener('click', async () => {
    const text = els.promptText.textContent.trim();
    if (!text) {
      status('没有可复制的提示词', 'error');
      return;
    }
    try {
      await navigator.clipboard.writeText(text);
      status('提示词已复制', 'ok');
    } catch (e) {
      const ta = document.createElement('textarea');
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      try {
        document.execCommand('copy');
        status('提示词已复制', 'ok');
      } catch (_) {
        status('复制失败，请手动选中', 'error');
      }
      ta.remove();
    }
  });

  els.styleBtn.addEventListener('click', async () => {
    if (!state.slug) return;
    if (!els.styleImage.files.length) {
      status('请选择一张参考图', 'error');
      return;
    }
    const fd = new FormData();
    fd.set('slug', state.slug);
    fd.set('image', els.styleImage.files[0]);
    setBusy(true, '从参考图提取画风…');
    try {
      const res = await request('/api/style/from-image', { method: 'POST', body: fd });
      state.data = res.data;
      state.duration = Number((res.data.audio || {}).duration) || state.duration;
      renderProject();
      renderShots();
      setTimeline();
      loadPreview();
      els.styleImage.value = '';
      const p = (res.style && res.style.palette) || {};
      status(`画风已应用：${p.paper || ''} / ${p.ink || ''} / ${p.accent || ''}`, 'ok');
    } catch (e) {
      status('提取失败：' + e.message, 'error');
    } finally {
      setBusy(false);
    }
  });

  els.playBtn.addEventListener('click', () => {
    if (!state.slug) return;
    if (els.audio.paused) {
      if (els.audio.currentTime >= state.duration - 0.05) els.audio.currentTime = 0;
      els.audio.play().then(() => {
        state.playing = true;
        els.playBtn.textContent = '❚❚';
        tick();
      }).catch(e => status('无法播放音频：' + e.message, 'error'));
    } else {
      els.audio.pause();
      state.playing = false;
      els.playBtn.textContent = '▶';
    }
  });

  function tick() {
    if (!state.playing) return;
    seek(els.audio.currentTime);
    requestAnimationFrame(tick);
  }

  els.audio.addEventListener('ended', () => {
    state.playing = false;
    els.playBtn.textContent = '▶';
    seek(state.duration);
  });
  els.audio.addEventListener('pause', () => {
    if (!els.audio.ended) {
      state.playing = false;
      els.playBtn.textContent = '▶';
    }
  });

  els.timeline.addEventListener('input', () => {
    const t = Number(els.timeline.value);
    if (!els.audio.paused) els.audio.pause();
    try { els.audio.currentTime = t; } catch (e) { /* ignore */ }
    seek(t);
  });

  document.addEventListener('keydown', ev => {
    if (ev.code === 'Space' && ev.target === document.body) {
      ev.preventDefault();
      els.playBtn.click();
    }
  });

  /* ---------------- 启动 ---------------- */
  (async function boot() {
    try {
      const opt = await apiGet('/api/options');
      state.options = opt.options;
      try {
        const ch = await apiGet('/api/characters');
        fillCharacterSelect(ch.characters || []);
      } catch (e) {
        // 角色包列表失败不阻断编辑器启动
      }
      try {
        const sc = await apiGet('/api/scenes');
        state.scenes = sc.scenes || [];
      } catch (e) {
        // 场景包列表失败不阻断编辑器启动
      }
      const list = await refreshProjects();
      if (list.length) {
        els.projectSelect.value = list[0].slug;
        await openProject(list[0].slug);
      } else {
        els.projectCard.hidden = true;
        refreshButtons();
      }
    } catch (e) {
      status('初始化失败：' + e.message, 'error');
    }
  })();
})();
