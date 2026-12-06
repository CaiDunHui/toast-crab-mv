# -*- coding: utf-8 -*-
"""
server.py — ToastCrab MV 本地编辑器服务（纯标准库，无需 Flask/FastAPI）。

用法：
    python tools/server.py                 # http://127.0.0.1:8787 并自动打开浏览器
    python tools/server.py --port 9000 --no-browser

它负责四件事：
1. 接收上传的音频 + 歌词，建立 projects/<slug>/ 工程；
2. 调 analyze.py / storyboard.py 生成分镜，并把数据写到 engine/data/mvdata.js；
3. 接收编辑器的逐句修改，保存 storyboard.json 并重新生成预览数据；
4. 后台调 capture.py + encode.py 导出 MP4，前端轮询进度。

只监听 127.0.0.1，不要暴露到公网。
"""
from __future__ import annotations

import importlib.util
import io
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path, PurePosixPath
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
ENGINE = ROOT / "engine"
PROJECTS = ROOT / "projects"
CHARACTERS = ENGINE / "characters"
SCENES = ENGINE / "scenes"
PY = sys.executable

sys.path.insert(0, str(TOOLS))
import storyboard  # noqa: E402  （复用场景默认位置 / 转场规则）
import style_from_image  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:  # noqa: BLE001
    pass

HAS_LIBROSA = importlib.util.find_spec("librosa") is not None
HAS_FASTER_WHISPER = importlib.util.find_spec("faster_whisper") is not None

AUDIO_EXT = {".mp3", ".wav", ".flac", ".m4a", ".aac", ".ogg"}
LYRIC_EXT = {".srt", ".lrc"}
IMG_EXT = {".png", ".jpg", ".jpeg", ".webp"}
MAX_BODY = 200 * 1024 * 1024
MAX_PACK_BYTES = 80 * 1024 * 1024

SET_LABELS = {
    "room": "房间", "window": "窗边", "sea": "海", "drop": "落海",
    "floor": "地板", "wall": "照片墙", "table": "桌子", "sill": "窗台",
    "empty": "空房", "split": "分屏", "black": "黑场", "chairs": "椅子",
    "boxClose": "箱内", "mirror": "镜子",
}
EXPRESSIONS = ["neutral", "happy", "shy", "sad", "surprised"]
ACTIONS = ["idle", "walk", "jump", "hug", "hold", "sit", "wave"]
ACCESSORIES = ["none", "bow", "crown", "party", "sailor", "halo"]

JOBS: dict[str, dict] = {}
JOBS_LOCK = threading.Lock()
EXPORT_LOCK = threading.Lock()


class ApiError(Exception):
    def __init__(self, message: str, code: int = 400):
        super().__init__(message)
        self.code = code


# ---------------------------------------------------------------- 基础工具

def load_json(path: Path, default=None):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def resolve(path: str) -> Path:
    p = Path(path)
    return p if p.is_absolute() else (ROOT / p)


def slug_ok(slug: str) -> bool:
    return bool(re.fullmatch(r"[A-Za-z0-9_-]{1,64}", slug or ""))


def project_dir(slug: str) -> Path:
    if not slug_ok(slug):
        raise ApiError("非法工程名", 400)
    p = PROJECTS / slug
    if not p.is_dir():
        raise ApiError(f"工程不存在：{slug}", 404)
    return p


def ffprobe_duration(path: Path) -> float:
    exe = shutil.which("ffprobe")
    if not exe or not path.exists():
        return 0.0
    r = subprocess.run(
        [exe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        return round(float(json.loads(r.stdout)["format"]["duration"]), 3)
    except Exception:  # noqa: BLE001
        return 0.0


def run_tool(cmd: list, timeout: float | None = None) -> tuple[int, str]:
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        r = subprocess.run(
            [str(c) for c in cmd], cwd=ROOT, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout, env=env,
        )
        out = (r.stdout or "") + (r.stderr or "")
        return r.returncode, out.strip()
    except subprocess.TimeoutExpired:
        return 124, "执行超时"


def project_summary(pdir: Path) -> dict:
    meta = load_json(pdir / "project.json", {}) or {}
    cfg = load_json(pdir / "config.json", {}) or {}
    latest = load_json(pdir / "latest.json", {}) or {}
    proj = cfg.get("project") or {}
    audio = (latest.get("audio") or {}).get("duration") or meta.get("duration") or 0
    return {
        "slug": pdir.name,
        "title": meta.get("title") or proj.get("title") or pdir.name,
        "artist": meta.get("artist") or proj.get("artist") or "",
        "duration": audio,
        "created": meta.get("created", ""),
        "updated": int(pdir.stat().st_mtime),
        "hasStoryboard": (pdir / "storyboard.json").exists(),
    }


def list_projects() -> list[dict]:
    if not PROJECTS.exists():
        return []
    items = [project_summary(p) for p in PROJECTS.iterdir() if p.is_dir()]
    items.sort(key=lambda x: x["updated"], reverse=True)
    return items


def options_payload() -> dict:
    return {
        "sets": [{"id": k, "label": SET_LABELS.get(k, k)} for k in storyboard.SCENE_FLAGS],
        "expressions": EXPRESSIONS,
        "actions": ACTIONS,
        "accessories": ACCESSORIES,
        "transitions": ["paper-wipe", "occlusion", "page-turn", "paper-burst", "whip-pan"],
        "labels": {
            "expressions": {"neutral": "平静", "happy": "开心", "shy": "害羞",
                            "sad": "难过", "surprised": "惊讶"},
            "actions": {"idle": "待机", "walk": "走", "jump": "跳", "hug": "抱",
                        "hold": "手持", "sit": "坐", "wave": "挥手"},
            "transitions": {"paper-wipe": "纸片擦除", "occlusion": "遮挡",
                            "page-turn": "翻页", "paper-burst": "爆纸", "whip-pan": "甩镜"},
        },
        "sceneDefaults": {
            k: {"x": v[0], "y": v[1], "s": v[2], "facing": storyboard.FACING.get(k, "front"),
                "flags": storyboard.SCENE_FLAGS.get(k, {})}
            for k, v in storyboard.CRAB_POS.items()
        },
    }


def normalized_clips(meta: dict) -> dict:
    raw = meta.get("clips") or {}
    out = {}
    for name, clip in raw.items():
        if not isinstance(clip, dict):
            continue
        c = dict(clip)
        c.setdefault("label", name)
        if not c.get("category"):
            role = c.get("role") or name
            c["category"] = "expression" if role in EXPRESSIONS else "action"
        out[name] = c
    return out


def list_character_packs() -> list[dict]:
    items = []
    if not CHARACTERS.exists():
        return items
    for p in sorted(CHARACTERS.iterdir()):
        if not p.is_dir():
            continue
        meta = load_json(p / "character.json", {}) or {}
        if not meta:
            continue
        items.append({
            "pack": f"characters/{p.name}",
            "name": meta.get("name") or p.name,
            "type": meta.get("type") or ("sprite" if meta.get("sheet") else "procedural"),
            "builtin": p.name in ("toast-crab", "demo-blob", "paper-girl", "paper-boy"),
            "default": meta.get("default") or "",
            "clips": normalized_clips(meta),
            "keywords": meta.get("keywords") or [],
            "prompt": meta.get("prompt") or "",
        })
    return items


def list_scene_packs() -> list[dict]:
    items = []
    if not SCENES.exists():
        return items
    for p in sorted(SCENES.iterdir()):
        if not p.is_dir():
            continue
        meta = load_json(p / "scene.json", {}) or {}
        if not meta:
            continue
        sid = str(meta.get("id") or p.name)
        items.append({
            "pack": f"scenes/{p.name}",
            "id": sid,
            "name": meta.get("name") or sid,
            "keywords": meta.get("keywords") or [],
            "prompt": meta.get("prompt") or "",
            "image": meta.get("image") or "",
            "crab": meta.get("crab") or {},
            "flags": meta.get("flags") or {},
            "builtin": not p.name.startswith("upload_"),
        })
    return items


def normalize_pack_paths(meta: dict) -> None:
    if isinstance(meta.get("sheet"), str):
        meta["sheet"] = meta["sheet"].replace("\\", "/")
    for clip in (meta.get("clips") or {}).values():
        if not isinstance(clip, dict):
            continue
        if isinstance(clip.get("file"), str):
            clip["file"] = clip["file"].replace("\\", "/")
        if isinstance(clip.get("files"), list):
            clip["files"] = [str(f).replace("\\", "/") for f in clip["files"]]


def _safe_rel(name: str) -> Path:
    p = PurePosixPath(str(name).replace("\\", "/"))
    if p.is_absolute() or ".." in p.parts or any(":" in part for part in p.parts):
        raise ApiError("角色包里有非法路径：" + str(name), 400)
    return Path(*p.parts)


def validate_character_pack(meta: dict, root: Path | None = None) -> None:
    if not isinstance(meta, dict):
        raise ApiError("character.json 不是对象", 400)
    if meta.get("type") != "sprite":
        raise ApiError("character.json 的 type 必须是 sprite", 400)
    clips = meta.get("clips")
    if not isinstance(clips, dict) or not clips:
        raise ApiError("character.json 缺少 clips", 400)
    for name, clip in clips.items():
        if not isinstance(clip, dict):
            raise ApiError(f"clip「{name}」格式不对", 400)
        files = clip.get("files")
        file = clip.get("file")
        frames = clip.get("frames")
        if files is not None:
            if not isinstance(files, list) or not files or any(not isinstance(f, str) or not f for f in files):
                raise ApiError(f"clip「{name}」的 files 必须是非空路径数组", 400)
            if root:
                for f in files:
                    if not (root / _safe_rel(f)).is_file():
                        raise ApiError(f"clip「{name}」引用的图片不存在：{f}", 400)
        elif file is not None:
            if not isinstance(file, str) or not file:
                raise ApiError(f"clip「{name}」的 file 必须是路径", 400)
            if root and not (root / _safe_rel(file)).is_file():
                raise ApiError(f"clip「{name}」引用的图片不存在：{file}", 400)
        else:
            if not isinstance(frames, list) or not frames:
                raise ApiError(f"clip「{name}」需要 frames（sheet 模式）或 file/files", 400)
            if any(not isinstance(i, int) or i < 0 for i in frames):
                raise ApiError(f"clip「{name}」的 frames 必须是非负整数", 400)
            if not meta.get("sheet"):
                raise ApiError(f"clip「{name}」使用 frames，但角色包没有 sheet", 400)
        fps = clip.get("fps")
        if fps is not None and (not isinstance(fps, (int, float)) or fps <= 0):
            raise ApiError(f"clip「{name}」的 fps 必须是正数", 400)
    frame = meta.get("frame") or {}
    for k in ("w", "h"):
        if k in frame and (not isinstance(frame[k], (int, float)) or frame[k] <= 0):
            raise ApiError(f"frame.{k} 必须是正数", 400)
    cols = meta.get("columns")
    rows = meta.get("rows")
    if cols is not None:
        for name, clip in clips.items():
            if isinstance(clip, dict) and isinstance(clip.get("frames"), list):
                if any(int(i) >= int(cols) for i in clip["frames"]):
                    raise ApiError(f"clip「{name}」的 frame 索引超出 columns", 400)
    if rows is not None:
        for name, clip in clips.items():
            if isinstance(clip, dict) and int(clip.get("row") or 0) >= int(rows):
                raise ApiError(f"clip「{name}」的 row 超出 rows", 400)


def validate_pack_assets(meta: dict, root: Path) -> None:
    try:
        from PIL import Image
    except Exception:  # noqa: BLE001
        return

    def check(rel: str) -> tuple[int, int]:
        p = root / _safe_rel(rel)
        if not p.is_file():
            raise ApiError(f"找不到图片：{rel}", 400)
        try:
            im = Image.open(p)
            im.verify()
            im = Image.open(p)
            return im.size
        except Exception:  # noqa: BLE001
            raise ApiError(f"不是有效图片：{rel}", 400)

    sheet = meta.get("sheet")
    if sheet:
        w, h = check(sheet)
        cols = meta.get("columns")
        rows = meta.get("rows")
        frame = meta.get("frame") or {}
        fw, fh = frame.get("w"), frame.get("h")
        if cols and fw and w < int(cols) * int(fw):
            raise ApiError(f"图片宽度 {w} 小于 columns×frame.w（{int(cols) * int(fw)}）", 400)
        if rows and fh and h < int(rows) * int(fh):
            raise ApiError(f"图片高度 {h} 小于 rows×frame.h（{int(rows) * int(fh)}）", 400)

    for name, clip in (meta.get("clips") or {}).items():
        if not isinstance(clip, dict):
            continue
        if clip.get("file"):
            check(clip["file"])
        for f in clip.get("files") or []:
            check(f)


def set_project_character(slug: str, pack: str) -> dict:
    pdir = project_dir(slug)
    available = {p["pack"] for p in list_character_packs()}
    if pack not in available:
        raise ApiError("角色包不存在：" + pack, 404)
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)
    cfg.setdefault("character", {})["pack"] = pack
    chars = cfg.setdefault("characters", {})
    chars["default"] = pack
    packs = chars.setdefault("packs", [])
    if pack not in packs:
        packs.append(pack)
    save_json(pdir / "config.json", cfg)
    return regenerate_manual(slug)


def set_project_scene_pack(slug: str, pack: str) -> dict:
    pdir = project_dir(slug)
    list_scene_packs()  # 确保目录可读
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)
    scenes = cfg.setdefault("scenes", {})
    packs = scenes.setdefault("packs", [])
    if pack not in packs:
        packs.append(pack)
    save_json(pdir / "config.json", cfg)
    return regenerate_manual(slug)


def set_project_style_from_image(slug: str, image_bytes: bytes, filename: str) -> tuple[dict, dict]:
    pdir = project_dir(slug)
    try:
        style = style_from_image.extract_style(image_bytes, Path(filename).stem or "reference")
    except Exception:  # noqa: BLE001
        raise ApiError("参考图不是有效图片", 400)
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)
    st = cfg.setdefault("style", {})
    st["preset"] = "custom"
    st["palette"] = style["palette"]
    st["grain"] = style["grain"]
    st["vignette"] = style["vignette"]
    save_json(pdir / "style.json", style)
    save_json(pdir / "config.json", cfg)
    return regenerate_manual(slug), style


def set_project_mapping(slug: str, scene_mapping=None, character_mapping=None) -> dict:
    pdir = project_dir(slug)
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)

    if scene_mapping is not None:
        if not isinstance(scene_mapping, dict):
            raise ApiError("场景映射必须是对象", 400)
        valid = set(storyboard.SCENE_FLAGS) | {s["id"] for s in list_scene_packs()}
        for k, v in scene_mapping.items():
            if not isinstance(k, str) or not isinstance(v, str) or v not in valid:
                raise ApiError(f"场景映射目标不存在：{k} → {v}", 400)
        cfg.setdefault("scenes", {})["mapping"] = dict(scene_mapping)

    if character_mapping is not None:
        if not isinstance(character_mapping, dict):
            raise ApiError("角色映射必须是对象", 400)
        valid = {p["pack"] for p in list_character_packs()}
        for k, v in character_mapping.items():
            if not isinstance(k, str) or not isinstance(v, str) or v not in valid:
                raise ApiError(f"角色映射目标不存在：{k} → {v}", 400)
        cfg.setdefault("characters", {})["mapping"] = dict(character_mapping)

    save_json(pdir / "config.json", cfg)
    return regenerate_manual(slug)


def ensure_used_packs(cfg: dict, frames: list[dict]) -> None:
    """把镜头里实际用到的场景/角色包补进工程配置。"""
    scene_packs = cfg.setdefault("scenes", {}).setdefault("packs", [])
    available = {s["id"]: s["pack"] for s in list_scene_packs()}
    for f in frames:
        sid = f.get("set")
        pack = available.get(sid)
        if pack and pack not in scene_packs:
            scene_packs.append(pack)

    char_packs = cfg.setdefault("characters", {}).setdefault("packs", [])
    for f in frames:
        for key in ("crab", "crab2"):
            pack = (f.get(key) or {}).get("pack")
            if pack and pack not in char_packs:
                char_packs.append(pack)


def normalize_frames(frames: list[dict], scene_packs: dict | None = None,
                     duo: tuple[float, float] = (0.16, 0.9)) -> None:
    """场景变化后，把角色落点和默认装饰拉回该场景的标准值。"""
    gap, dscale = duo
    for f in frames:
        setname = f.get("set") or "room"
        f["set"] = setname
        title = (f.get("flags") or {}).get("title")
        x, y, s, facing, flags = storyboard.frame_defaults(setname, scene_packs or {})
        if title:
            flags["title"] = title
        f["flags"] = flags
        crab = f.get("crab")
        crab2 = f.get("crab2")
        if crab:
            if crab2:
                crab["x"] = max(0.12, min(0.88, x - gap))
                crab["s"] = s * dscale
            else:
                crab["x"], crab["s"] = x, s
            crab["y"] = y
            crab["facing"] = facing
        if crab2:
            crab2["x"] = max(0.12, min(0.88, x + gap))
            crab2["y"] = y
            crab2["s"] = s * dscale
            crab2["facing"] = facing


def write_storyboard(pdir: Path, frames: list[dict], bounds: list[dict]) -> None:
    save_json(pdir / "storyboard.json", {"frames": frames, "transitions": bounds})


def read_latest(pdir: Path) -> dict:
    data = load_json(pdir / "latest.json")
    if not isinstance(data, dict) or not data.get("frames"):
        raise ApiError("还没有分镜数据，请先生成", 409)
    return data


def storyboard_cmd(pdir: Path, manual: bool) -> list:
    cfg_path = pdir / "config.json"
    cmd = [
        PY, TOOLS / "storyboard.py",
        "--config", cfg_path,
        "--out", ENGINE / "data" / "mvdata.js",
        "--json-out", pdir / "latest.json",
    ]
    analysis = pdir / "analysis.json"
    if analysis.exists():
        cmd += ["--analysis", analysis]
    if manual:
        cmd += ["--storyboard", pdir / "storyboard.json"]
    else:
        cfg = load_json(cfg_path, {}) or {}
        lp = (cfg.get("project") or {}).get("lyrics") or ""
        lyrics = resolve(lp) if lp else None
        if lyrics and lyrics.is_file() and lyrics.stat().st_size > 0:
            cmd += ["--srt", lyrics]
        else:
            cmd += ["--no-lyrics"]
    return cmd


def write_generate_status(pdir: Path, stage: str, message: str) -> None:
    save_json(pdir / "generate_status.json", {
        "stage": stage, "message": message, "ts": round(time.time(), 3),
    })


def local_model_sizes() -> list[str]:
    out = []
    root = ROOT / "models"
    if not root.exists():
        return out
    for d in root.iterdir():
        if d.is_dir() and d.name.startswith("faster-whisper-"):
            if (d / "model.bin").exists() and (d / "model.bin").stat().st_size > 1024 * 1024:
                out.append(d.name[len("faster-whisper-"):])
    return out


def auto_transcribe_lyrics(pdir: Path, song: Path, cfg: dict):
    """没有歌词时用 faster-whisper 自动识别；失败返回 None。"""
    if not HAS_FASTER_WHISPER:
        write_generate_status(pdir, "no_whisper", "未安装 faster-whisper，改用无歌词分镜")
        print("[!] 未安装 faster-whisper，跳过自动识别歌词")
        return None
    out_srt = pdir / "auto_lyrics.srt"
    if out_srt.exists() and out_srt.stat().st_size > 10:
        return out_srt

    requested = (cfg.get("project") or {}).get("transcribeModel") or "small"
    model = requested
    local = ROOT / "models" / f"faster-whisper-{model}"
    timeout = 1800
    if not (local / "model.bin").exists():
        candidates = local_model_sizes()
        if candidates:
            model = max(candidates, key=lambda m: (
                ROOT / "models" / f"faster-whisper-{m}" / "model.bin").stat().st_size)
            write_generate_status(
                pdir, "transcribe",
                f"{requested} 模型未下载，改用本机已有的 {model} 模型识别…")
        else:
            timeout = 600
            write_generate_status(
                pdir, "download",
                "没有本地 Whisper 模型，正在下载（首次可能几分钟）…")

    out_json = pdir / "whisper.json"
    write_generate_status(pdir, "transcribe", f"正在识别歌词（model={model}）…")
    print(f"[i] 没有歌词，开始 Whisper 自动识别（model={model}）…", flush=True)
    rc, out = run_tool(
        [PY, TOOLS / "transcribe.py", song, out_json, out_srt, model],
        timeout=timeout,
    )
    if rc != 0 or not out_srt.exists() or out_srt.stat().st_size < 10:
        write_generate_status(pdir, "fallback", "识别失败或超时，改用无歌词分镜")
        print("[!] 自动识别歌词失败，将生成无歌词分镜")
        if out:
            print(out[-800:])
        return None
    return out_srt


def regenerate_manual(slug: str) -> dict:
    pdir = project_dir(slug)
    if not (pdir / "storyboard.json").exists():
        raise ApiError("还没有保存过分镜，请先生成", 409)
    rc, out = run_tool(storyboard_cmd(pdir, manual=True), timeout=120)
    if rc != 0:
        raise ApiError("重新生成预览失败：" + out[-800:], 500)
    return read_latest(pdir)


def generate_project(slug: str) -> dict:
    pdir = project_dir(slug)
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)
    proj = cfg.get("project") or {}
    song = resolve(proj.get("song", ""))
    if not song.exists():
        raise ApiError("找不到音频文件，请重新上传", 400)

    write_generate_status(pdir, "analyze", "正在分析音频…")
    analysis = pdir / "analysis.json"
    if HAS_LIBROSA:
        # 分析失败不阻断：分镜会回退到纯歌词 / 纯音乐模式
        run_tool([PY, TOOLS / "analyze.py", song, analysis], timeout=900)

    lp = proj.get("lyrics") or ""
    lyrics = resolve(lp) if lp else None
    source = "file" if lyrics and lyrics.is_file() and lyrics.stat().st_size > 0 else "none"
    if source == "none" and proj.get("autoTranscribe"):
        auto_srt = auto_transcribe_lyrics(pdir, song, cfg)
        if auto_srt:
            proj["lyrics"] = auto_srt.relative_to(ROOT).as_posix()
            cfg["project"] = proj
            save_json(pdir / "config.json", cfg)
            source = "whisper"
        else:
            # 识别失败也继续：生成无歌词分镜
            source = "none"

    write_generate_status(pdir, "storyboard", "正在生成分镜…")
    rc, out = run_tool(storyboard_cmd(pdir, manual=False), timeout=300)
    if rc != 0:
        write_generate_status(pdir, "error", "分镜生成失败")
        raise ApiError("分镜生成失败：" + out[-1200:], 500)
    latest = read_latest(pdir)
    write_storyboard(pdir, latest.get("frames") or [], latest.get("bounds") or [])
    latest["lyricsSource"] = source
    write_generate_status(pdir, "done", "完成")
    return latest


def run_project_asr(slug: str, model: str | None = None) -> dict:
    if not HAS_FASTER_WHISPER:
        raise ApiError(
            "本地 Whisper 未安装。\n"
            "pip install -r requirements-whisper.txt\n"
            "然后重新点「识别歌词」", 400)
    pdir = project_dir(slug)
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)
    proj = cfg.setdefault("project", {})
    proj["autoTranscribe"] = True
    if model in ("tiny", "base", "small", "medium", "large-v3"):
        proj["transcribeModel"] = model
    for name in ("auto_lyrics.srt", "whisper.json"):
        p = pdir / name
        if p.exists():
            p.unlink()
    save_json(pdir / "config.json", cfg)
    return generate_project(slug)


def open_project(slug: str) -> dict:
    pdir = project_dir(slug)
    if (pdir / "storyboard.json").exists():
        try:
            return regenerate_manual(slug)
        except ApiError:
            pass
    return generate_project(slug)


def save_project(slug: str, frames: list[dict]) -> dict:
    pdir = project_dir(slug)
    cfg = load_json(pdir / "config.json")
    if not cfg:
        raise ApiError("工程配置损坏", 500)
    if not isinstance(frames, list) or not frames:
        raise ApiError("分镜数据为空", 400)
    frames = [dict(f) for f in frames]
    ensure_used_packs(cfg, frames)
    normalize_frames(frames, storyboard.scene_packs_payload(cfg),
                     storyboard.duo_params(cfg))
    save_json(pdir / "config.json", cfg)
    bounds = storyboard.make_bounds(frames, cfg)
    write_storyboard(pdir, frames, bounds)
    rc, out = run_tool(storyboard_cmd(pdir, manual=True), timeout=120)
    if rc != 0:
        raise ApiError("保存分镜失败：" + out[-800:], 500)
    return read_latest(pdir)


def project_audio(slug: str) -> Path:
    pdir = project_dir(slug)
    cfg = load_json(pdir / "config.json", {}) or {}
    song = resolve((cfg.get("project") or {}).get("song", ""))
    if not song.exists():
        raise ApiError("找不到音频", 404)
    return song


# ---------------------------------------------------------------- 导出任务

def job_snapshot(job_id: str) -> dict:
    with JOBS_LOCK:
        job = JOBS.get(job_id)
        if not job:
            raise ApiError("任务不存在", 404)
        return dict(job)


def _job_log(job: dict, line: str) -> None:
    job.setdefault("log", []).append(line)
    if len(job["log"]) > 60:
        del job["log"][:-60]


def start_export(slug: str, opts: dict) -> str:
    project_dir(slug)  # 校验存在
    job_id = uuid.uuid4().hex[:10]
    with JOBS_LOCK:
        JOBS[job_id] = {
            "id": job_id, "slug": slug, "status": "queued", "stage": "排队",
            "progress": 0.0, "log": [], "url": "", "error": "",
        }
    t = threading.Thread(target=run_export, args=(job_id, slug, opts), daemon=True)
    t.start()
    return job_id


def run_export(job_id: str, slug: str, opts: dict) -> None:
    job = JOBS[job_id]

    def set_state(**kw):
        with JOBS_LOCK:
            job.update(kw)

    try:
        with EXPORT_LOCK:
            set_state(status="running", stage="准备数据", progress=0.02)
            latest = open_project(slug)
            pdir = project_dir(slug)
            cfg = load_json(pdir / "config.json", {}) or {}
            render = cfg.get("render") or {}
            proj = cfg.get("project") or {}
            song = resolve(proj.get("song", ""))
            duration = float((latest.get("audio") or {}).get("duration") or 0)
            if duration <= 0:
                duration = ffprobe_duration(song)

            fps = int(opts.get("fps") or render.get("fps") or 30)
            width = int(opts.get("width") or render.get("width") or 1920)
            height = int(opts.get("height") or render.get("height") or 1080)
            crf = int(opts.get("crf") or render.get("crf") or 19)
            fps = max(5, min(60, fps))
            width = max(320, min(3840, width))
            height = max(240, min(2160, height))
            crf = max(0, min(51, crf))

            frames_dir = pdir / "out" / "frames"
            out_mp4 = pdir / "out" / "final.mp4"
            frames_dir.mkdir(parents=True, exist_ok=True)
            out_mp4.parent.mkdir(parents=True, exist_ok=True)

            cap_cmd = [
                PY, TOOLS / "capture.py", "--page", ENGINE / "index.html",
                "--out", frames_dir, "--fps", fps, "--width", width, "--height", height,
            ]
            if duration > 0:
                cap_cmd += ["--duration", f"{duration:.3f}"]

            set_state(stage="逐帧抓取", progress=0.05)
            _job_log(job, f"抓帧：{width}x{height} @ {fps}fps")

            env = os.environ.copy()
            env["PYTHONIOENCODING"] = "utf-8"
            proc = subprocess.Popen(
                [str(c) for c in cap_cmd], cwd=ROOT, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                errors="replace", bufsize=1, env=env,
            )
            total_frames = max(1, int(round(duration * fps)))
            for line in proc.stdout:
                line = line.rstrip()
                if not line:
                    continue
                _job_log(job, line)
                m = re.search(r"(\d+)\s*/\s*(\d+)", line)
                if m:
                    done, total = int(m.group(1)), int(m.group(2))
                    total_frames = max(1, total)
                    set_state(progress=0.05 + 0.80 * min(1.0, done / total_frames))
            rc = proc.wait()
            if rc != 0:
                raise RuntimeError("逐帧抓取失败，查看日志")

            set_state(stage="编码 MP4", progress=0.88)
            enc_cmd = [
                PY, TOOLS / "encode.py", "--frames", frames_dir, "--audio", song,
                "--out", out_mp4, "--fps", fps, "--crf", crf,
                "--loudness", "match-source",
            ]
            if duration > 0:
                enc_cmd += ["--duration", f"{duration:.3f}"]
            _job_log(job, "编码：" + " ".join(str(c) for c in enc_cmd))
            rc, out = run_tool(enc_cmd, timeout=3600)
            if rc != 0:
                for ln in out.splitlines()[-12:]:
                    _job_log(job, ln)
                raise RuntimeError("ffmpeg 编码失败")

            set_state(status="done", stage="完成", progress=1.0,
                      url=f"/api/download?slug={slug}&v={int(time.time())}")
            _job_log(job, f"完成：{out_mp4}")
    except Exception as e:  # noqa: BLE001
        set_state(status="error", stage="失败", error=str(e))
        _job_log(job, "错误：" + str(e))


# ---------------------------------------------------------------- 上传解析

def _decode_text(raw: bytes) -> str:
    for enc in ("utf-8", "gb18030"):
        try:
            return raw.decode(enc)
        except Exception:  # noqa: BLE001
            continue
    return raw.decode("utf-8", "replace")


def parse_multipart(content_type: str, body: bytes) -> dict:
    m = re.search(r'boundary=("?)([^";]+)\1', content_type or "")
    if not m:
        raise ApiError("上传格式不是 multipart", 400)
    boundary = ("--" + m.group(2)).encode()
    fields: dict = {}
    for chunk in body.split(boundary):
        chunk = chunk.strip(b"\r\n")
        if not chunk or chunk == b"--" or b"\r\n\r\n" not in chunk:
            continue
        head, data = chunk.split(b"\r\n\r\n", 1)
        head_s = head.decode("utf-8", "replace")
        name_m = re.search(r'name="([^"]*)"', head_s)
        if not name_m:
            continue
        name = name_m.group(1)
        file_m = re.search(r'filename="([^"]*)"', head_s)
        if file_m:
            # 只去掉 multipart 分隔符前的一个 CRLF，避免误伤二进制尾部
            if data.endswith(b"\r\n"):
                data = data[:-2]
            fields[name] = (file_m.group(1), data)
        else:
            fields[name] = _decode_text(data).strip()
    return fields


def create_project(fields: dict) -> dict:
    audio = fields.get("audio")
    if not isinstance(audio, tuple) or not audio[1]:
        raise ApiError("请上传音频文件", 400)

    audio_name, audio_bytes = audio
    a_ext = Path(audio_name).suffix.lower()
    if a_ext not in AUDIO_EXT:
        raise ApiError(f"不支持的音频格式：{a_ext or '未知'}（支持 mp3/wav/flac/m4a/aac/ogg）", 400)

    lyrics = fields.get("lyrics")
    lyrics_name = lyrics_bytes = None
    l_ext = ""
    if isinstance(lyrics, tuple) and lyrics[1]:
        lyrics_name, lyrics_bytes = lyrics
        l_ext = Path(lyrics_name).suffix.lower()
        if l_ext not in LYRIC_EXT:
            raise ApiError("歌词支持 SRT / LRC；也可以不传，自动用 Whisper 识别", 400)

    PROJECTS.mkdir(parents=True, exist_ok=True)
    slug = "mv_" + time.strftime("%Y%m%d_%H%M%S")
    while (PROJECTS / slug).exists():
        slug += "_1"
    pdir = PROJECTS / slug
    pdir.mkdir(parents=True, exist_ok=True)

    audio_path = pdir / ("audio" + a_ext)
    audio_path.write_bytes(audio_bytes)
    lyrics_path = None
    if lyrics_bytes is not None:
        lyrics_path = pdir / ("lyrics" + l_ext)
        lyrics_path.write_bytes(lyrics_bytes)

    title = (fields.get("title") or "我的 MV").strip()[:60]
    artist = (fields.get("artist") or "").strip()[:60]
    try:
        width = int(fields.get("width") or 1920)
        height = int(fields.get("height") or 1080)
        fps = int(fields.get("fps") or 30)
    except ValueError:
        width, height, fps = 1920, 1080, 30
    width = max(320, min(3840, width))
    height = max(240, min(2160, height))
    fps = max(5, min(60, fps))
    model = (fields.get("transcribeModel") or "small").strip()
    if model not in ("tiny", "base", "small", "medium", "large-v3"):
        model = "small"
    auto_asr = str(fields.get("autoAsr") or "").lower() in ("1", "true", "on", "yes")

    example = load_json(ROOT / "config" / "config.example.json", {}) or {}
    cfg = json.loads(json.dumps(example))
    cfg.setdefault("project", {}).update({
        "name": slug,
        "title": title,
        "artist": artist,
        "song": f"projects/{slug}/{audio_path.name}",
        "lyrics": f"projects/{slug}/{lyrics_path.name}" if lyrics_path else "",
        "transcribeModel": model,
        "autoTranscribe": auto_asr,
        "storyboard": "",
        "output": f"projects/{slug}/out/final.mp4",
    })
    cfg.setdefault("render", {}).update({"width": width, "height": height, "fps": fps})
    save_json(pdir / "config.json", cfg)
    save_json(pdir / "project.json", {
        "slug": slug, "title": title, "artist": artist,
        "audio": audio_path.name, "lyrics": lyrics_path.name if lyrics_path else "",
        "created": time.strftime("%Y-%m-%d %H:%M:%S"),
        "duration": ffprobe_duration(audio_path),
    })
    return project_summary(pdir)


def create_character_pack(fields: dict) -> tuple[dict, str]:
    """单个 character.json + 一张 sheet.png（兼容旧流程）。"""
    slug = (fields.get("slug") or "").strip()
    cfg_file = fields.get("config")
    sheet = fields.get("sheet")
    if not (isinstance(cfg_file, tuple) and isinstance(sheet, tuple)):
        raise ApiError("请同时上传 character.json 和 sheet 图片", 400)
    project_dir(slug)  # 校验工程存在

    try:
        meta = json.loads(cfg_file[1].decode("utf-8-sig"))
    except Exception:  # noqa: BLE001
        raise ApiError("character.json 不是合法 JSON", 400)
    meta["sheet"] = "sheet.png"
    meta.setdefault("name", "我的角色")
    meta.setdefault("version", 2)
    normalize_pack_paths(meta)
    validate_character_pack(meta)

    try:
        from PIL import Image
        img = Image.open(io.BytesIO(sheet[1])).convert("RGBA")
    except Exception:  # noqa: BLE001
        raise ApiError("sheet 不是有效图片，建议用 PNG（透明背景）", 400)

    CHARACTERS.mkdir(parents=True, exist_ok=True)
    base = f"upload_{slug}_{time.strftime('%H%M%S')}"
    for old in CHARACTERS.glob(f"upload_{slug}_*"):
        shutil.rmtree(old, ignore_errors=True)
    dest = CHARACTERS / base
    dest.mkdir(parents=True, exist_ok=True)

    try:
        buf = io.BytesIO()
        img.save(buf, "PNG")
        (dest / "sheet.png").write_bytes(buf.getvalue())
        validate_character_pack(meta, root=dest)
        validate_pack_assets(meta, dest)
        save_json(dest / "character.json", meta)
        pack = f"characters/{base}"
        latest = set_project_character(slug, pack)
        return latest, pack
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise


def _zip_name(info: zipfile.ZipInfo) -> str:
    """Windows 打包的中文 ZIP 经常不是 UTF-8，尝试用 GB18030 还原。"""
    name = info.filename.replace("\\", "/")
    if info.flag_bits & 0x800:
        return name
    try:
        raw = name.encode("cp437")
        for enc in ("utf-8", "gb18030"):
            try:
                fixed = raw.decode(enc)
                if "�" not in fixed:
                    return fixed.replace("\\", "/")
            except Exception:  # noqa: BLE001
                continue
    except Exception:  # noqa: BLE001
        pass
    return name


def _extract_zip_pack(zip_bytes: bytes, dest: Path, manifest: str = "character.json") -> None:
    try:
        zf = zipfile.ZipFile(io.BytesIO(zip_bytes))
    except zipfile.BadZipFile:
        raise ApiError("不是有效的 ZIP 文件", 400)

    infos = []
    for info in zf.infolist():
        if info.is_dir():
            continue
        if info.flag_bits & 0x1:
            raise ApiError("不支持加密 ZIP", 400)
        mode = (info.external_attr >> 16) & 0o170000
        if mode == 0o120000:
            raise ApiError("ZIP 里不能有符号链接", 400)
        name = _zip_name(info)
        if name.startswith("__MACOSX/") or "/__MACOSX/" in name:
            continue
        infos.append((info, name))
    if len(infos) > 800:
        raise ApiError("ZIP 文件数量过多", 400)

    json_names = [n for _, n in infos if n.split("/")[-1] == manifest]
    prefix = ""
    if json_names:
        if manifest in json_names:
            prefix = ""
        else:
            tops = set()
            for n in json_names:
                parts = n.split("/")
                if len(parts) == 2 and parts[1] == manifest:
                    tops.add(parts[0] + "/")
            if len(tops) != 1:
                raise ApiError(f"ZIP 里只能有一个 {manifest}（根目录或一层文件夹内）", 400)
            prefix = tops.pop()

    total = 0
    extracted = 0
    dest.mkdir(parents=True, exist_ok=True)
    for info, name in infos:
        rel = name[len(prefix):] if prefix and name.startswith(prefix) else ("" if prefix else name)
        if not rel:
            continue
        safe = _safe_rel(rel)
        if safe.suffix.lower() not in IMG_EXT | {".json"}:
            continue
        data = zf.read(info)
        if len(data) > 20 * 1024 * 1024:
            raise ApiError(f"角色包单个文件过大：{rel}", 400)
        total += len(data)
        if total > MAX_PACK_BYTES:
            raise ApiError("角色包解压后超过 80 MB", 400)
        target = dest / safe
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        extracted += 1
    if not extracted:
        raise ApiError("ZIP 里没有可用文件（需要图片或 character.json）", 400)


def _auto_pack_from_folders(dest: Path, fallback_name: str) -> dict:
    """没有 character.json 时，按 actions/<动作名>/*.png、expressions/<表情名>/*.png 生成。"""
    candidates = [dest]
    subs = [p for p in dest.iterdir() if p.is_dir() and not p.name.startswith(".")]
    if len(subs) == 1:
        candidates.append(subs[0])

    root = None
    for c in candidates:
        if (c / "actions").is_dir() or (c / "expressions").is_dir():
            root = c
            break
    if root is None:
        raise ApiError("ZIP 里没有 character.json，也没有 actions/ 或 expressions/ 文件夹", 400)

    clips = {}
    for category, folder in (("action", "actions"), ("expression", "expressions")):
        base = root / folder
        if not base.is_dir():
            continue
        for sub in sorted(base.iterdir()):
            if not sub.is_dir():
                continue
            imgs = sorted(
                p for p in sub.iterdir()
                if p.is_file() and p.suffix.lower() in IMG_EXT
            )
            if not imgs:
                continue
            name = sub.name
            if name in clips:
                name = f"{category}:{name}"
            clips[name] = {
                "label": sub.name,
                "category": category,
                "files": [p.relative_to(dest).as_posix() for p in imgs],
                "fps": 8 if category == "action" else 4,
            }
    if not clips:
        raise ApiError("actions/ 和 expressions/ 里没有找到图片帧", 400)

    meta = load_json(root / "meta.json", {}) or load_json(dest / "meta.json", {}) or {}
    roles = meta.get("roles") or {}
    for name, clip in clips.items():
        role = roles.get(name) or roles.get(clip.get("label"))
        if isinstance(role, str) and role:
            clip["role"] = role
    meta.update({
        "type": "sprite",
        "name": meta.get("name") or fallback_name or "我的角色",
        "version": 2,
        "clips": clips,
    })
    meta.setdefault("designHeight", 280)
    meta.setdefault("anchor", {"x": 0.5, "y": 0.94})
    meta.setdefault("default", next(iter(clips)))
    save_json(dest / "character.json", meta)
    return meta


def create_character_pack_zip(fields: dict) -> tuple[dict, str]:
    slug = (fields.get("slug") or "").strip()
    package = fields.get("package")
    if not isinstance(package, tuple):
        raise ApiError("请上传 .zip 角色包", 400)
    filename, data = package
    project_dir(slug)
    if len(data) > MAX_BODY:
        raise ApiError("ZIP 太大（上限 200 MB）", 413)

    CHARACTERS.mkdir(parents=True, exist_ok=True)
    base = f"upload_{slug}_{time.strftime('%H%M%S')}"
    for old in CHARACTERS.glob(f"upload_{slug}_*"):
        shutil.rmtree(old, ignore_errors=True)
    dest = CHARACTERS / base
    dest.mkdir(parents=True, exist_ok=True)

    try:
        _extract_zip_pack(data, dest)
        cfg_path = dest / "character.json"
        if cfg_path.exists():
            meta = load_json(cfg_path)
            if not isinstance(meta, dict):
                raise ApiError("character.json 不是对象", 400)
            meta.setdefault("name", Path(filename).stem or "我的角色")
            meta.setdefault("version", 2)
            normalize_pack_paths(meta)
            validate_character_pack(meta, root=dest)
            validate_pack_assets(meta, dest)
            save_json(cfg_path, meta)
        else:
            meta = _auto_pack_from_folders(dest, Path(filename).stem or "我的角色")
            validate_character_pack(meta, root=dest)
            validate_pack_assets(meta, dest)

        pack = f"characters/{base}"
        latest = set_project_character(slug, pack)
        return latest, pack
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise


def validate_scene_pack(meta: dict, root: Path, existing_ids=None) -> None:
    if not isinstance(meta, dict):
        raise ApiError("scene.json 不是对象", 400)
    sid = str(meta.get("id") or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", sid):
        raise ApiError("scene.json 的 id 只能包含字母、数字、下划线、短横线", 400)
    if sid in storyboard.SCENE_FLAGS:
        raise ApiError(f"场景 id 与内置场景冲突：{sid}", 400)
    if existing_ids and sid in existing_ids:
        raise ApiError(f"场景 id 已存在：{sid}", 400)
    image = meta.get("image")
    if not isinstance(image, str) or not image:
        raise ApiError("scene.json 缺少 image（背景图）", 400)
    p = root / _safe_rel(image.replace("\\", "/"))
    if not p.is_file():
        raise ApiError(f"背景图不存在：{image}", 400)
    try:
        from PIL import Image
        im = Image.open(p)
        im.verify()
    except Exception:  # noqa: BLE001
        raise ApiError(f"背景图不是有效图片：{image}", 400)
    keywords = meta.get("keywords")
    if keywords is not None and (
        not isinstance(keywords, list) or any(not isinstance(k, str) for k in keywords)
    ):
        raise ApiError("keywords 必须是字符串数组", 400)
    if meta.get("prompt") is not None and not isinstance(meta.get("prompt"), str):
        raise ApiError("prompt 必须是字符串", 400)
    crab = meta.get("crab")
    if crab is not None:
        if not isinstance(crab, dict):
            raise ApiError("crab 必须是对象", 400)
        for key in ("x", "y", "s"):
            if key in crab and not isinstance(crab[key], (int, float)):
                raise ApiError(f"crab.{key} 必须是数字", 400)


def create_scene_pack_zip(fields: dict) -> tuple[dict, str]:
    slug = (fields.get("slug") or "").strip()
    package = fields.get("package")
    if not isinstance(package, tuple):
        raise ApiError("请上传 .zip 场景包", 400)
    _, data = package
    project_dir(slug)
    if len(data) > MAX_BODY:
        raise ApiError("ZIP 太大（上限 200 MB）", 413)

    existing = {s["id"] for s in list_scene_packs()}
    SCENES.mkdir(parents=True, exist_ok=True)
    base = f"upload_{slug}_{time.strftime('%H%M%S')}"
    for old in SCENES.glob(f"upload_{slug}_*"):
        shutil.rmtree(old, ignore_errors=True)
    dest = SCENES / base
    dest.mkdir(parents=True, exist_ok=True)

    try:
        _extract_zip_pack(data, dest, "scene.json")
        meta = load_json(dest / "scene.json")
        if not isinstance(meta, dict):
            raise ApiError("ZIP 里缺少 scene.json", 400)
        validate_scene_pack(meta, dest, existing)
        meta["image"] = str(meta["image"]).replace("\\", "/")
        save_json(dest / "scene.json", meta)
        pack = f"scenes/{base}"
        latest = set_project_scene_pack(slug, pack)
        return latest, pack
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise


# ---------------------------------------------------------------- HTTP

class Handler(BaseHTTPRequestHandler):
    server_version = "ToastCrabMV/0.3"

    def log_message(self, fmt, *args):  # noqa: A003
        print("[http]", fmt % args, flush=True)

    # ---- responses
    def _json(self, data, code: int = 200) -> None:
        raw = json.dumps(data, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(raw)

    def _error(self, message: str, code: int = 400) -> None:
        self._json({"ok": False, "error": message}, code)

    def _file(self, path: Path, ctype: str | None = None, download: bool = False) -> None:
        if not path.exists() or not path.is_file():
            self._error("文件不存在", 404)
            return
        ctype = ctype or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        size = path.stat().st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        partial = bool(m and size > 0)
        if partial:
            if m.group(1):
                start = int(m.group(1))
            if m.group(2):
                end = min(size - 1, int(m.group(2)))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
        length = end - start + 1
        self.send_response(206 if partial else 200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{path.name}"')
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            remain = length
            while remain > 0:
                block = f.read(min(65536, remain))
                if not block:
                    break
                self.wfile.write(block)
                remain -= len(block)

    def _body(self) -> bytes:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise ApiError("Content-Length 无效", 400)
        if length > MAX_BODY:
            raise ApiError("文件太大（上限 200 MB）", 413)
        return self.rfile.read(length) if length else b""

    def _json_body(self) -> dict:
        raw = self._body()
        try:
            return json.loads(raw.decode("utf-8")) if raw else {}
        except Exception:  # noqa: BLE001
            raise ApiError("请求体不是合法 JSON", 400)

    def _safe_engine(self, rel: str) -> Path | None:
        p = (ENGINE / rel).resolve()
        base = ENGINE.resolve()
        if p == base or base not in p.parents:
            return None
        return p if p.is_file() else None

    # ---- GET
    def do_GET(self):  # noqa: N802
        try:
            u = urlparse(self.path)
            path = u.path
            q = parse_qs(u.query)

            if path in ("/", "/editor.html"):
                return self._file(ENGINE / "editor.html", "text/html; charset=utf-8")
            if path in ("/editor.js", "/editor.css"):
                return self._file(ENGINE / path.lstrip("/"))
            if path == "/api/options":
                return self._json({"ok": True, "options": options_payload()})
            if path == "/api/projects":
                return self._json({"ok": True, "projects": list_projects()})
            if path == "/api/characters":
                return self._json({"ok": True, "characters": list_character_packs()})
            if path == "/api/scenes":
                return self._json({"ok": True, "scenes": list_scene_packs()})
            if path == "/api/state":
                slug = (q.get("slug") or [""])[0]
                pdir = project_dir(slug)
                latest = read_latest(pdir)
                return self._json({"ok": True, "project": project_summary(pdir),
                                   "data": latest,
                                   "audioUrl": f"/api/audio?slug={slug}&v={int(time.time())}"})
            if path == "/api/generate/status":
                slug = (q.get("slug") or [""])[0]
                pdir = project_dir(slug)
                status = load_json(pdir / "generate_status.json", {}) or {}
                return self._json({"ok": True, "status": status})
            if path == "/api/audio":
                return self._file(project_audio((q.get("slug") or [""])[0]))
            if path == "/api/download":
                pdir = project_dir((q.get("slug") or [""])[0])
                return self._file(pdir / "out" / "final.mp4", "video/mp4", download=True)
            if path == "/api/job":
                job_id = (q.get("id") or [""])[0]
                return self._json({"ok": True, "job": job_snapshot(job_id)})
            if path.startswith("/engine/"):
                rel = path[len("/engine/"):]
                p = self._safe_engine(rel)
                if not p:
                    return self._error("文件不存在", 404)
                return self._file(p)
            return self._error("Not Found", 404)
        except ApiError as e:
            self._error(str(e), e.code)
        except BrokenPipeError:
            pass
        except Exception as e:  # noqa: BLE001
            self._error(f"服务器错误：{e}", 500)

    # ---- POST
    def do_POST(self):  # noqa: N802
        try:
            u = urlparse(self.path)
            path = u.path

            if path == "/api/upload":
                fields = parse_multipart(self.headers.get("Content-Type", ""), self._body())
                project = create_project(fields)
                return self._json({"ok": True, "project": project})

            if path == "/api/generate":
                body = self._json_body()
                slug = body.get("slug") or ""
                latest = generate_project(slug)
                return self._json({"ok": True, "data": latest,
                                   "project": project_summary(project_dir(slug))})

            if path == "/api/asr":
                body = self._json_body()
                slug = body.get("slug") or ""
                latest = run_project_asr(slug, body.get("model"))
                return self._json({"ok": True, "data": latest,
                                   "project": project_summary(project_dir(slug))})

            if path == "/api/open":
                body = self._json_body()
                slug = body.get("slug") or ""
                latest = open_project(slug)
                return self._json({"ok": True, "data": latest,
                                   "project": project_summary(project_dir(slug)),
                                   "audioUrl": f"/api/audio?slug={slug}&v={int(time.time())}"})

            if path == "/api/save":
                body = self._json_body()
                slug = body.get("slug") or ""
                latest = save_project(slug, body.get("frames") or [])
                return self._json({"ok": True, "data": latest})

            if path == "/api/character/select":
                body = self._json_body()
                slug = body.get("slug") or ""
                pack = body.get("pack") or ""
                latest = set_project_character(slug, pack)
                return self._json({"ok": True, "data": latest, "pack": pack,
                                   "characters": list_character_packs()})

            if path == "/api/character/upload":
                fields = parse_multipart(self.headers.get("Content-Type", ""), self._body())
                if isinstance(fields.get("package"), tuple):
                    latest, pack = create_character_pack_zip(fields)
                else:
                    latest, pack = create_character_pack(fields)
                return self._json({"ok": True, "data": latest, "pack": pack,
                                   "characters": list_character_packs()})

            if path == "/api/scene/upload":
                fields = parse_multipart(self.headers.get("Content-Type", ""), self._body())
                latest, pack = create_scene_pack_zip(fields)
                return self._json({"ok": True, "data": latest, "pack": pack,
                                   "scenes": list_scene_packs()})

            if path == "/api/mapping":
                body = self._json_body()
                slug = body.get("slug") or ""
                latest = set_project_mapping(
                    slug, body.get("sceneMapping"), body.get("characterMapping"))
                return self._json({"ok": True, "data": latest})

            if path == "/api/style/from-image":
                fields = parse_multipart(self.headers.get("Content-Type", ""), self._body())
                slug = (fields.get("slug") or "").strip()
                img = fields.get("image")
                if not isinstance(img, tuple):
                    raise ApiError("请上传参考图", 400)
                latest, style = set_project_style_from_image(slug, img[1], img[0])
                return self._json({"ok": True, "data": latest, "style": style})

            if path == "/api/export":
                body = self._json_body()
                slug = body.get("slug") or ""
                job_id = start_export(slug, body)
                return self._json({"ok": True, "jobId": job_id})

            return self._error("Not Found", 404)
        except ApiError as e:
            self._error(str(e), e.code)
        except BrokenPipeError:
            pass
        except Exception as e:  # noqa: BLE001
            self._error(f"服务器错误：{e}", 500)


def main() -> int:
    import argparse

    ap = argparse.ArgumentParser(description="ToastCrab MV 本地编辑器服务")
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--no-browser", action="store_true")
    args = ap.parse_args()

    if not (ENGINE / "editor.html").exists():
        raise SystemExit("[X] 找不到 engine/editor.html")

    httpd = ThreadingHTTPServer((args.host, args.port), Handler)
    url = f"http://{args.host}:{args.port}/"
    print("=" * 52)
    print("  ToastCrab MV · 本地编辑器")
    print(f"  {url}")
    print("  按 Ctrl+C 停止")
    print("=" * 52)
    if not args.no_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已停止")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
