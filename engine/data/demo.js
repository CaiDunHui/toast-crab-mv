/*
 * demo.js — 预览用示例数据（无版权）
 *
 * 只演示引擎能力，不是真实歌曲。结构说明：
 *   FRAMES  镜头列表：n / start / end / title / lyric / set / flags / crab
 *   LYRICS  歌词时间轴：start / end / text
 *   BOUNDS  转场点：t / type
 *
 * 实际工程由 tools/storyboard.py 根据 SRT + config 自动生成 mvdata.js。
 */
window.MV_TITLE = 'ToastCrab MV 示例';
window.MV_ARTIST = 'Demo';
window.MV_CHARACTER = { type: 'procedural', id: 'toast-crab', name: '吐司蟹' };

window.MV_CONFIG = {
  style: {
    palette: { paper: '#fbf3df', ink: '#2b1c14', accent: '#e07a5f', bg: '#1d1826' },
    grain: 0.35,
    vignette: 0.30
  },
  character: { bodyColor: '#d9773f', scale: 1.0, accessory: 'none' },
  camera: { zoom: 1.06, parallax: 18, shake: 0.15 },
  transitions: { duration: 0.5 },
  subtitles: {
    font: 'Microsoft YaHei', size: 40, bottom: 38,
    color: '#2b1c14', paper: '#fbf3df', fade: 0.12, show: true
  },
  render: { width: 1920, height: 1080 }
};

window.FRAMES = [
  {
    n: 1, start: 0, end: 2.5,
    title: "开场", lyric: "这是一句示例歌词",
    set: "room", flags: { photoWall: 1, lamp: 1 },
    crab: { x: 0.5, y: 0.86, s: 0.6, facing: "front", expr: "neutral", action: "idle", acc: "none", prop: null }
  },
  {
    n: 2, start: 2.5, end: 5,
    title: "窗边", lyric: "窗外有一片海",
    set: "window", flags: { sea: 1 },
    crab: { x: 0.22, y: 0.86, s: 0.5, facing: "side", expr: "happy", action: "idle", acc: "none", prop: null }
  },
  {
    n: 3, start: 5, end: 7.5,
    title: "桌子", lyric: "把照片一张张拼好",
    set: "table", flags: { note: 1, photo: 1 },
    crab: { x: 0.5, y: 0.88, s: 0.7, facing: "front", expr: "shy", action: "hold", acc: "none", prop: "photo" }
  },
  {
    n: 4, start: 7.5, end: 10,
    title: "窗台", lyric: "然后轻轻说声再见",
    set: "sill", flags: { boat: 1, photo: 1 },
    crab: { x: 0.44, y: 0.88, s: 0.55, facing: "side", expr: "happy", action: "wave", acc: "bow", prop: null }
  }
];

window.LYRICS = [
  { start: 0.2, end: 2.4, text: "这是一句示例歌词" },
  { start: 2.6, end: 4.9, text: "窗外有一片海" },
  { start: 5.1, end: 7.4, text: "把照片一张张拼好" },
  { start: 7.6, end: 9.9, text: "然后轻轻说声再见" }
];

window.BOUNDS = [
  { t: 2.5, type: "paper-wipe" },
  { t: 5, type: "occlusion" },
  { t: 7.5, type: "page-turn" }
];
