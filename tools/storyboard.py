# -*- coding: utf-8 -*-
"""
storyboard.py — 把「SRT + config」变成引擎能读的 `engine/data/mvdata.js`。

两种模式：
1. 自动分镜（默认）：一句歌词一个镜头，按关键词选场景 / 表情 / 动作 / 转场。
2. 手写分镜：config.project.storyboard 指向一个 storyboard.json，完全以它为准。

用法：
    python tools/storyboard.py --config config/config.json
    python tools/storyboard.py --config config/config.json --duration 240
    python tools/storyboard.py --config config/config.json --storyboard samples/storyboard.example.json
"""
from __future__ import annotations

import argparse
import bisect
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from statistics import median

import lyrics_semantics

ROOT = Path(__file__).resolve().parent.parent
ENGINE_DATA = ROOT / "engine" / "data" / "mvdata.js"


# 表情 / 动作关键词（按顺序匹配，先命中先用）
EXPR_RULES = [
    ("开心|快乐|笑|喜欢|爱|幸福|甜", "happy"),
    ("难过|伤心|哭|泪|遗憾|离开|再见|拜拜", "sad"),
    ("害羞|脸红|小心|偷偷", "shy"),
    ("惊|突然|醒|烟花|炸|亮", "surprised"),
]
ACT_RULES = [
    ("走|离开|出发|去", "walk"),
    ("跳|蹦|舞|飞", "jump"),
    ("抱|拥|靠", "hug"),
    ("手|拿|捧|照片|书|信|花", "hold"),
    ("坐|发呆|等", "sit"),
    ("挥手|再见|拜拜|告别", "wave"),
]
PROP_RULES = [
    ("照片|相片", "photo"),
    ("星", "star"),
    ("贝壳|海螺", "shell"),
    ("心|爱", "heart"),
]

# 每个场景的默认装饰
SCENE_FLAGS = {
    "room": {"photoWall": 1, "lamp": 1},
    "window": {"sea": 1},
    "wall": {"photoWall": 1},
    "table": {"note": 1, "photo": 1},
    "floor": {"boxes": 1, "photos": 1},
    "sill": {"photo": 1},
    "sea": {"boat": 1},
    "drop": {"wave": 1},
    "empty": {"footprints": 1},
    "split": {"clocks": 1},
    "black": {"seam": 1},
    "chairs": {"topdown": 1},
    "boxClose": {"knot": 1},
    "mirror": {"bow": 1},
}

# 角色在 360×203 设计画布里的默认位置 / 大小
CRAB_POS = {
    "room": (0.50, 0.86, 0.55),
    "window": (0.22, 0.86, 0.50),
    "table": (0.50, 0.88, 0.70),
    "floor": (0.50, 0.74, 0.50),
    "wall": (0.50, 0.86, 0.55),
    "sill": (0.50, 0.88, 0.55),
    "sea": (0.62, 0.72, 0.30),
    "drop": (0.50, 0.76, 0.50),
    "empty": (0.50, 0.84, 0.50),
    "split": (0.50, 0.86, 0.50),
    "chairs": (0.50, 0.78, 0.42),
    "mirror": (0.50, 0.84, 0.68),
    "boxClose": (0.50, 0.80, 0.50),
    "black": (0.50, 0.84, 0.50),
}
FACING = {"window": "side", "sea": "side", "sill": "side", "drop": "side", "mirror": "front"}


def pick(rules, text, default):
    for pat, val in rules:
        if re.search(pat, text):
            return val
    return default


def parse_srt(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8-sig")
    cues = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [ln for ln in block.splitlines() if ln.strip()]
        if len(lines) < 2:
            continue
        ti = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if ti is None:
            continue
        m = re.match(
            r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->\s*(\d+):(\d+):(\d+)[,.](\d+)",
            lines[ti],
        )
        if not m:
            continue
        g = [int(x) for x in m.groups()]
        start = g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000
        end = g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000
        body = " ".join(lines[ti + 1:]).strip()
        if body:
            cues.append({"start": round(start, 3), "end": round(end, 3), "text": body})

    cues.sort(key=lambda c: c["start"])
    # 修掉重叠 / 倒挂，避免出现非法镜头
    prev_end = 0.0
    fixed = []
    for c in cues:
        if c["end"] <= c["start"]:
            c["end"] = round(c["start"] + 1.0, 3)
        if c["start"] < prev_end - 0.001:
            c["start"] = round(prev_end, 3)
            if c["end"] <= c["start"]:
                c["end"] = round(c["start"] + 0.5, 3)
        fixed.append(c)
        prev_end = c["end"]
    return fixed


def parse_lrc(path: Path) -> list[dict]:
    """解析 LRC：[mm:ss.xx]歌词，结束时间取下一句，最长 6 秒。"""
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    rows = []
    for line in text.splitlines():
        m = re.match(r"\s*\[(\d{1,3}):(\d{1,2}(?:\.\d{1,3})?)\]\s*(.*)", line)
        if not m:
            continue
        start = int(m.group(1)) * 60 + float(m.group(2))
        body = m.group(3).strip()
        if body:
            rows.append({"start": round(start, 3), "text": body})
    rows.sort(key=lambda r: r["start"])

    cues = []
    for i, r in enumerate(rows):
        nxt = rows[i + 1]["start"] if i + 1 < len(rows) else r["start"] + 4.0
        end = min(nxt, r["start"] + 6.0)
        if end <= r["start"] + 0.05:
            end = r["start"] + 1.0
        cues.append({"start": r["start"], "end": round(end, 3), "text": r["text"]})

    # 同一时间戳往往是原文 + 翻译，只保留第一行
    dedup = []
    for c in cues:
        if dedup and abs(c["start"] - dedup[-1]["start"]) < 0.01:
            continue
        dedup.append(c)
    return dedup


def parse_lyrics(path: Path) -> list[dict]:
    if path.suffix.lower() == ".lrc":
        return parse_lrc(path)
    return parse_srt(path)


def ffprobe_duration(path: Path) -> float:
    exe = shutil.which("ffprobe")
    if not exe:
        return 0.0
    r = subprocess.run(
        [exe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        return 0.0


class AudioMap:
    """音频分析结果（out/analysis.json）的只读视图，供分镜使用。"""

    def __init__(self, data: dict | None, duration: float = 0.0):
        data = data or {}
        self.ok = bool(data)
        self.duration = float(data.get("duration") or duration or 0.0)
        self.beats = sorted(float(x) for x in (data.get("beat_times_sec") or []))
        self.sections = sorted(float(x) for x in (data.get("proposed_section_starts") or []))
        self.drops = sorted(float(x) for x in (data.get("drop_candidates") or []))
        self.curve = [
            row for row in (data.get("energy_curve_2s") or [])
            if isinstance(row, (list, tuple)) and len(row) >= 2
        ]
        vals = [float(row[1]) for row in self.curve]
        self.emin = min(vals) if vals else 0.0
        self.emax = max(vals) if vals else 0.0

    def near(self, arr, t: float, tol: float):
        """返回 arr 中与 t 相距不超过 tol 的最近点，否则 None。"""
        if not arr:
            return None
        i = bisect.bisect_left(arr, t)
        cands = arr[max(0, i - 1):i + 1]
        if not cands:
            return None
        b = min(cands, key=lambda x: abs(x - t))
        return b if abs(b - t) <= tol else None

    def beat_interval(self) -> float:
        if len(self.beats) < 2:
            return 0.5
        gaps = [b - a for a, b in zip(self.beats, self.beats[1:]) if 0.2 < b - a < 2.0]
        return median(gaps) if gaps else 0.5

    def energy(self, t0: float, t1: float) -> float:
        """镜头区间内的归一化能量 0..1；没有分析数据时返回 0.5。"""
        if not self.curve:
            return 0.5
        vals = [float(row[1]) for row in self.curve if t0 <= float(row[0]) < t1]
        if not vals:
            mid = (t0 + t1) / 2
            row = min(self.curve, key=lambda r: abs(float(r[0]) - mid))
            vals = [float(row[1])]
        m = sum(vals) / len(vals)
        span = self.emax - self.emin
        return 0.5 if span < 1e-6 else max(0.0, min(1.0, (m - self.emin) / span))


def load_analysis(path: Path | None) -> dict | None:
    if not path or not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:  # noqa: BLE001
        return None


def attach_audio(frame: dict, audio: AudioMap, tol: float = 0.45) -> dict:
    """给镜头补上能量 / 段落 / 鼓点标记。"""
    if not audio.ok:
        return frame
    frame["energy"] = round(audio.energy(frame["start"], frame["end"]), 3)
    if audio.near(audio.sections, frame["start"], tol) is not None:
        frame["section"] = True
    if audio.near(audio.drops, frame["start"], tol) is not None:
        frame["drop"] = True
    return frame


def choose_scene(text: str, cfg: dict, scene_packs: dict | None = None) -> str:
    scenes = cfg.get("scenes") or {}
    default = scenes.get("default") or "room"
    for key, val in (scenes.get("mapping") or {}).items():
        if key and key in text:
            return val
    for sid, meta in (scene_packs or {}).items():
        for kw in meta.get("keywords") or []:
            if kw and kw in text:
                return sid
    return default


def make_frame(n, start, end, title, lyric, setname, with_crab, cfg, line_idx=None,
               audio=None, scene_packs=None, char_mapping=None, default_pack="",
               semantic=None):
    x, y, s, facing, flags = frame_defaults(setname, scene_packs or {})
    frame = {
        "n": n,
        "start": round(float(start), 3),
        "end": round(float(end), 3),
        "title": title,
        "lyric": lyric,
        "set": setname,
        "flags": flags,
    }
    if line_idx is not None:
        frame["line"] = line_idx
    if with_crab:
        if semantic:
            action = semantic.get("action") or "idle"
            expr = semantic.get("expr") or "neutral"
            prop = semantic.get("prop") if action == "hold" else None
            frame["match"] = semantic.get("match") or {}
        else:
            action = pick(ACT_RULES, lyric, "idle")
            expr = pick(EXPR_RULES, lyric, "neutral")
            prop = pick(PROP_RULES, lyric, None) if action == "hold" else None
        packs = pick_characters(lyric, char_mapping or {})
        primary = packs[0] if packs else None
        second = packs[1] if len(packs) > 1 else None

        if second:
            gap, dscale = duo_params(cfg)
            x = max(0.12, min(0.88, x - gap))
            s2 = s * dscale
        else:
            s2 = s

        frame["crab"] = {
            "x": x, "y": y, "s": s2 if second else s,
            "facing": facing,
            "expr": expr,
            "action": action,
            "acc": "none",
            "prop": prop,
        }
        if primary:
            frame["crab"]["pack"] = primary

        if second:
            frame["crab2"] = {
                "x": max(0.12, min(0.88, x + gap * 2)),
                "y": y, "s": s2,
                "facing": facing,
                "expr": expr,
                "action": "idle",
                "acc": "none",
                "prop": None,
                "pack": second,
            }
    if audio is not None:
        attach_audio(frame, audio)
    return frame


def auto_storyboard(cues, cfg, duration, audio=None):
    scfg = cfg.get("scenes") or {}
    fill = scfg.get("fillGaps", True)
    default_set = scfg.get("default") or "room"
    scene_packs = scene_packs_payload(cfg)
    _, default_pack, char_mapping = character_packs_payload(cfg)
    frames = []
    n = 1
    prev_end = 0.0

    def add_frame(start, end, title, lyric, setname, with_crab, line_idx=None, semantic=None):
        nonlocal n
        frames.append(make_frame(n, start, end, title, lyric, setname, with_crab,
                                 cfg, line_idx, audio, scene_packs,
                                 char_mapping, default_pack, semantic))
        n += 1

    def add_gap(t0, t1, label):
        """空镜：长间奏按 8 拍 / 段落切开，避免一个镜头停十几秒。"""
        bounds = [t0]
        if audio and audio.ok and (t1 - t0) > 6.0:
            step = max(4.0, audio.beat_interval() * 8)
            t = t0 + step
            while t < t1 - 1.2:
                bounds.append(t)
                t += step
            for s in audio.sections:
                if t0 + 1.0 < s < t1 - 1.0:
                    bounds.append(s)
        bounds.append(t1)
        bounds = sorted(set(round(x, 3) for x in bounds))
        for a, b in zip(bounds, bounds[1:]):
            if b - a >= 0.4:
                add_frame(a, b, label, f"—（{label}）", default_set, False)

    # 前奏空镜
    if fill and cues and cues[0]["start"] > 0.6:
        add_gap(0.0, cues[0]["start"], "前奏")
        prev_end = cues[0]["start"]

    for idx, cue in enumerate(cues, start=1):
        # 歌词之间的空档补空镜
        if fill and frames and cue["start"] - prev_end > 0.6:
            add_gap(prev_end, cue["start"], "间奏")
        sem = lyrics_semantics.analyze(cue["text"], cfg, scene_packs)
        setname = sem["scene"]
        title = cue["text"][:10] + ("…" if len(cue["text"]) > 10 else "")
        add_frame(cue["start"], cue["end"], title, cue["text"], setname, True, idx,
                  semantic=sem)
        prev_end = cue["end"]

    # 尾奏
    if fill and duration and duration - prev_end > 0.6:
        add_gap(prev_end, duration, "尾奏")

    # 段首 / 鼓点决定转场类型
    for i, f in enumerate(frames):
        if i == 0 or f.get("transition"):
            continue
        if f.get("drop"):
            f["transition"] = "paper-burst"
        elif f.get("section"):
            f["transition"] = "page-turn"

    # 保证镜头首尾相接，避免时间轴空洞
    for i in range(len(frames) - 1):
        if frames[i]["end"] < frames[i + 1]["start"] - 0.001:
            frames[i]["end"] = frames[i + 1]["start"]

    # 以歌曲总时长收口
    if duration and frames:
        frames[-1]["end"] = round(max(frames[-1]["end"], duration), 3)

    # 逐句覆盖
    overrides = {int(o["line"]): o for o in (scfg.get("overrides") or []) if "line" in o}
    for f in frames:
        o = overrides.get(f.get("line"))
        if not o:
            continue
        if o.get("set"):
            f["set"] = o["set"]
            x, y, s, facing, flags = frame_defaults(o["set"], scene_packs)
            f["flags"] = flags
            if "crab" in f:
                f["crab"].update({"x": x, "y": y, "s": s, "facing": facing})

    # 结尾片名
    if scfg.get("endTitle", True) and frames:
        frames[-1].setdefault("flags", {})["title"] = 1

    return frames


def audio_only_storyboard(cfg, duration, audio, scene_packs=None):
    """没有歌词时，按段落 / 节拍 / 能量生成纯音乐分镜。"""
    scfg = cfg.get("scenes") or {}
    default_set = scfg.get("default") or "room"
    scene_packs = scene_packs or scene_packs_payload(cfg)
    _, default_pack, char_mapping = character_packs_payload(cfg)

    scene_ids = [default_set]
    for val in (scfg.get("mapping") or {}).values():
        sid = str(val)
        if sid not in scene_ids:
            scene_ids.append(sid)
    for sid in scene_packs:
        if sid not in scene_ids:
            scene_ids.append(sid)

    duration = float(duration or (audio.duration if audio and audio.ok else 0) or 0)
    if duration <= 0:
        raise SystemExit("[X] 没有歌词时，需要音频总时长或音频分析数据")

    bounds = {0.0, round(duration, 3)}
    if audio and audio.ok:
        for s in audio.sections:
            if 0.8 < s < duration - 0.8:
                bounds.add(round(s, 3))
        step = max(8.0, audio.beat_interval() * 16)
    else:
        step = 8.0

    if len(bounds) < 3:
        t = step
        while t < duration - 1.0:
            bounds.add(round(t, 3))
            t += step

    # 段落太长时再切几刀
    ordered = sorted(bounds)
    split = set(ordered)
    for a, b in zip(ordered, ordered[1:]):
        if b - a > 10.0:
            t = a + step
            while t < b - 1.0:
                split.add(round(t, 3))
                t += step

    cuts = sorted(split)
    frames = []
    n = 1
    for a, b in zip(cuts, cuts[1:]):
        if b - a < 0.6:
            continue
        idx = (n - 1) % len(scene_ids)
        setname = scene_ids[idx]
        f = make_frame(n, a, b, f"镜头 {n}", "", setname, True, cfg,
                       line_idx=None, audio=audio, scene_packs=scene_packs,
                       char_mapping=char_mapping, default_pack=default_pack)
        if f.get("crab"):
            energy = audio.energy(a, b) if audio and audio.ok else 0.5
            f["crab"]["expr"] = "happy" if energy > 0.7 else ("sad" if energy < 0.3 else "neutral")
            f["crab"]["action"] = "idle"
        frames.append(f)
        n += 1

    for i, f in enumerate(frames):
        if i == 0 or f.get("transition"):
            continue
        if f.get("drop"):
            f["transition"] = "paper-burst"
        elif f.get("section"):
            f["transition"] = "page-turn"

    if scfg.get("endTitle", True) and frames:
        frames[-1].setdefault("flags", {})["title"] = 1

    return frames, make_bounds(frames, cfg), []


def make_bounds(frames, cfg):
    types = (cfg.get("transitions") or {}).get("types") or []
    if not types:
        return []
    overrides = {}
    for f in frames:
        if f.get("transition"):
            overrides[f["start"]] = f["transition"]
    bounds = []
    for i, f in enumerate(frames[1:], start=1):
        bounds.append({"t": f["start"], "type": overrides.get(f["start"], types[(i - 1) % len(types)])})
    return bounds


def load_pack_meta(pack: str, filename: str) -> dict | None:
    if not pack:
        return None
    rel = str(pack).replace("\\", "/").strip("/")
    p = ROOT / "engine" / rel / filename
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else None
    except Exception:  # noqa: BLE001
        return None


def scene_packs_payload(cfg: dict, extra_ids=None) -> dict:
    packs = list((cfg.get("scenes") or {}).get("packs") or [])
    if extra_ids:
        # 镜头里用到、但还没写进 config.scenes.packs 的自定义场景，也一并带上
        known = set()
        for pack in packs:
            meta = load_pack_meta(pack, "scene.json")
            if meta:
                known.add(str(meta.get("id") or Path(str(pack)).name))
        scenes_root = ROOT / "engine" / "scenes"
        if scenes_root.exists():
            for d in sorted(scenes_root.iterdir()):
                if not d.is_dir():
                    continue
                meta = load_pack_meta(f"scenes/{d.name}", "scene.json")
                if not meta:
                    continue
                sid = str(meta.get("id") or d.name)
                if sid in extra_ids and sid not in known:
                    packs.append(f"scenes/{d.name}")
                    known.add(sid)
    out = {}
    for pack in packs:
        rel = str(pack).replace("\\", "/").strip("/")
        meta = load_pack_meta(rel, "scene.json")
        if not meta:
            continue
        meta = dict(meta)
        meta["packUrl"] = rel
        sid = str(meta.get("id") or Path(rel).name)
        meta["id"] = sid
        out[sid] = meta
    return out


def character_packs_payload(cfg: dict, extra_packs=None) -> tuple[dict, str, dict]:
    """返回 (packUrl→meta, 默认 packUrl, 关键词→packUrl 映射)。"""
    chs = cfg.get("characters") or {}
    ch = cfg.get("character") or {}
    default = str(chs.get("default") or ch.get("pack") or "characters/toast-crab")
    default = default.replace("\\", "/").strip("/")
    packs = []
    for p in list(chs.get("packs") or []) + [default] + list(extra_packs or []):
        p = str(p).replace("\\", "/").strip("/")
        if p and p not in packs:
            packs.append(p)
    mapping = dict(chs.get("mapping") or {})

    out = {}
    for pack in packs:
        meta = load_pack_meta(pack, "character.json")
        if not meta:
            if pack != default:
                continue
            meta = {"type": "procedural", "id": "toast-crab", "name": "吐司蟹"}
        meta = dict(meta)
        meta["packUrl"] = pack
        if pack == default:
            for key in ("bodyColor", "scale", "accessory"):
                if key in ch:
                    meta[key] = ch[key]
        out[pack] = meta

    if default not in out:
        out[default] = {"type": "procedural", "id": "toast-crab", "name": "吐司蟹",
                        "packUrl": default}

    # 角色包自己的 keywords 作为自动映射的兜底；config 里显式写的优先
    for pack, meta in out.items():
        for kw in meta.get("keywords") or []:
            if kw:
                mapping.setdefault(kw, pack)
    return out, default, mapping


def pick_characters(text: str, mapping: dict) -> list[str]:
    found = []
    for kw in sorted((k for k in mapping if k), key=lambda k: -len(k)):
        if kw in text:
            pack = str(mapping[kw]).replace("\\", "/").strip("/")
            if pack and pack not in found:
                found.append(pack)
    return found


def duo_params(cfg: dict) -> tuple[float, float]:
    duo = ((cfg.get("characters") or {}).get("duo") or {})
    try:
        gap = float(duo.get("gap", 0.16))
    except (TypeError, ValueError):
        gap = 0.16
    try:
        scale = float(duo.get("scale", 0.9))
    except (TypeError, ValueError):
        scale = 0.9
    return max(0.05, min(0.3, gap)), max(0.5, min(1.0, scale))


def frame_defaults(setname: str, scene_packs: dict):
    """自定义场景可以自带角色落点 / 装饰；否则回落到内置场景规则。"""
    meta = (scene_packs or {}).get(setname)
    if meta:
        c = meta.get("crab") or {}
        try:
            x = float(c.get("x", 0.5))
            y = float(c.get("y", 0.86))
            s = float(c.get("s", 0.55))
        except (TypeError, ValueError):
            x, y, s = 0.5, 0.86, 0.55
        return x, y, s, c.get("facing") or "front", dict(meta.get("flags") or {})
    x, y, s = CRAB_POS.get(setname, (0.5, 0.86, 0.55))
    return x, y, s, FACING.get(setname, "front"), dict(SCENE_FLAGS.get(setname, {}))


def write_js(frames, lyrics, bounds, cfg, out: Path, audio=None, json_out: Path | None = None):
    out.parent.mkdir(parents=True, exist_ok=True)
    audio_payload = {}
    if audio and audio.ok:
        audio_payload = {
            "duration": round(audio.duration, 3),
            "beats": [round(x, 3) for x in audio.beats],
            "sections": [round(x, 3) for x in audio.sections],
            "drops": [round(x, 3) for x in audio.drops],
        }
    used_sets = {str(f.get("set")) for f in frames if f.get("set")}
    used_chars = set()
    for f in frames:
        for key in ("crab", "crab2"):
            c = f.get(key) or {}
            if c.get("pack"):
                used_chars.add(str(c["pack"]))
    scenes_payload = scene_packs_payload(cfg, used_sets)
    chars_payload, default_char, _ = character_packs_payload(cfg, used_chars)
    default_char_meta = chars_payload.get(default_char) or {
        "type": "procedural", "id": "toast-crab", "name": "吐司蟹",
        "packUrl": default_char,
    }
    lines = [
        "/* 由 tools/storyboard.py 生成，请勿手改。改 config 或 storyboard.json 后重跑。 */",
        "window.MV_CONFIG = " + json.dumps(cfg, ensure_ascii=False) + ";",
        "window.MV_SCENES = " + json.dumps(scenes_payload, ensure_ascii=False) + ";",
        "window.MV_CHARACTERS = " + json.dumps(chars_payload, ensure_ascii=False) + ";",
        "window.MV_DEFAULT_CHARACTER = " + json.dumps(default_char, ensure_ascii=False) + ";",
        "window.MV_CHARACTER = " + json.dumps(default_char_meta, ensure_ascii=False) + ";",
        "window.MV_TITLE = " + json.dumps((cfg.get("project") or {}).get("title", ""), ensure_ascii=False) + ";",
        "window.MV_ARTIST = " + json.dumps((cfg.get("project") or {}).get("artist", ""), ensure_ascii=False) + ";",
        "window.FRAMES = " + json.dumps(frames, ensure_ascii=False) + ";",
        "window.LYRICS = " + json.dumps(lyrics, ensure_ascii=False) + ";",
        "window.BOUNDS = " + json.dumps(bounds, ensure_ascii=False) + ";",
        "window.MV_AUDIO = " + json.dumps(audio_payload, ensure_ascii=False) + ";",
        "",
    ]
    out.write_text("\n".join(lines), encoding="utf-8")

    if json_out is not None:
        payload = {
            "title": (cfg.get("project") or {}).get("title", ""),
            "artist": (cfg.get("project") or {}).get("artist", ""),
            "config": cfg,
            "frames": frames,
            "lyrics": lyrics,
            "bounds": bounds,
            "audio": audio_payload,
            "scenes": scenes_payload,
            "characters": chars_payload,
            "defaultCharacter": default_char,
        }
        json_out.parent.mkdir(parents=True, exist_ok=True)
        json_out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def load_manual(path: Path):
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    frames = data.get("frames") or []
    bounds = data.get("transitions") or []
    if not frames:
        raise SystemExit(f"[X] {path} 里没有 frames")
    for i, f in enumerate(frames, start=1):
        f.setdefault("n", i)
        f.setdefault("flags", {})
    return frames, bounds


def main() -> int:
    ap = argparse.ArgumentParser(description="SRT + config → engine/data/mvdata.js")
    ap.add_argument("--config", default=str(ROOT / "config" / "config.json"))
    ap.add_argument("--srt", default=None, help="覆盖 config.project.lyrics")
    ap.add_argument("--no-lyrics", action="store_true", help="没有歌词：按段落/节拍生成纯音乐分镜")
    ap.add_argument("--storyboard", default=None, help="手写分镜 JSON，优先于自动分镜")
    ap.add_argument("--analysis", default=None, help="音频分析 JSON；默认读 out/analysis.json")
    ap.add_argument("--duration", type=float, default=0.0, help="歌曲总时长秒；0 = 用 ffprobe 读")
    ap.add_argument("--out", default=str(ENGINE_DATA))
    ap.add_argument("--json-out", default=None, help="同时输出 JSON 工程数据（编辑器用）")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    if not cfg_path.is_absolute():
        cfg_path = ROOT / cfg_path
    if not cfg_path.exists():
        raise SystemExit(f"[X] 配置文件不存在：{cfg_path}\n    先复制 config/config.example.json 为 config/config.json")

    cfg = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
    project = cfg.get("project") or {}

    song_duration = 0.0
    song = project.get("song")
    if song:
        p = Path(song)
        p = p if p.is_absolute() else ROOT / p
        if p.exists():
            song_duration = ffprobe_duration(p)
    duration = args.duration or song_duration

    # 音频分析：用于空镜切分、转场选择、能量/节拍运镜
    analysis_path = args.analysis or project.get("analysis") or str(ROOT / "out" / "analysis.json")
    apath = Path(analysis_path)
    apath = apath if apath.is_absolute() else ROOT / apath
    audio = AudioMap(load_analysis(apath), song_duration)
    if audio.ok and song_duration > 0 and audio.duration > 0 and abs(audio.duration - song_duration) > 1.5:
        print(f"[!] 分析文件时长 {audio.duration:.1f}s 与歌曲 {song_duration:.1f}s 不符，忽略分析")
        audio = AudioMap(None, song_duration)
    if audio.ok:
        duration = duration or audio.duration

    manual_path = args.storyboard or project.get("storyboard")
    if manual_path:
        p = Path(manual_path)
        p = p if p.is_absolute() else ROOT / p
        if not p.exists():
            raise SystemExit(f"[X] 分镜文件不存在：{p}")
        frames, bounds = load_manual(p)
        if audio.ok:
            for f in frames:
                attach_audio(f, audio)
        lyrics = [
            {"start": f["start"], "end": f["end"], "text": f.get("lyric", "")}
            for f in frames
            if str(f.get("lyric", "")).strip() and not str(f.get("lyric", "")).startswith("—")
        ]
        mode = f"手写分镜 {p.name}"
    elif args.no_lyrics:
        frames, bounds, lyrics = audio_only_storyboard(cfg, duration, audio)
        mode = "纯音乐分镜（无歌词）"
    else:
        srt_path = args.srt or project.get("lyrics")
        if not srt_path:
            raise SystemExit(
                "[X] 没有歌词文件。\n"
                "    方案 A：加 --no-lyrics 按音乐段落生成无歌词分镜\n"
                "    方案 B：先运行 tools/transcribe.py 自动识别歌词")
        p = Path(srt_path)
        p = p if p.is_absolute() else ROOT / p
        if not p.exists():
            raise SystemExit(
                f"[X] 歌词文件不存在：{p}\n"
                "    加 --no-lyrics 可以生成无歌词分镜，或用 tools/transcribe.py 自动识别")
        cues = parse_lyrics(p)
        if not cues:
            raise SystemExit(f"[X] 没从 {p.name} 里读到歌词，检查 SRT / LRC 格式")
        frames = auto_storyboard(cues, cfg, duration, audio)
        bounds = make_bounds(frames, cfg)
        lyrics = [{"start": c["start"], "end": c["end"], "text": c["text"]} for c in cues]
        mode = f"自动分镜（{len(cues)} 句歌词）"

    out = Path(args.out)
    out = out if out.is_absolute() else ROOT / out
    json_out = Path(args.json_out) if args.json_out else None
    if json_out is not None and not json_out.is_absolute():
        json_out = ROOT / json_out
    write_js(frames, lyrics, bounds, cfg, out, audio, json_out)

    total = frames[-1]["end"] if frames else 0
    print(f"[OK] {mode}")
    print(f"     镜头 {len(frames)} · 歌词 {len(lyrics)} · 转场 {len(bounds)} · 总长 {total:.2f}s")
    if audio.ok:
        print(f"     音乐驱动：节拍 {len(audio.beats)} · 段落 {len(audio.sections)} · 鼓点 {len(audio.drops)}")
    else:
        print(f"     未读到音频分析（{apath}），回退到纯歌词分镜")
    print(f"     输出 {out}")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
