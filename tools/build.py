# -*- coding: utf-8 -*-
"""
build.py — 一键出片：音频分析 → 歌词（可选转写）→ 自动分镜 → 逐帧抓取 → 编码。

用法：
    python tools/build.py --config config/config.json
    python tools/build.py --wizard
    python tools/build.py --config config/config.json --duration 30   # 先渲 30 秒试效果
    python tools/build.py --config config/config.json --dry-run       # 只打印将执行的命令

依赖：
    必需：Python、Chrome/Edge、ffmpeg
    可选：librosa（音频分析）、faster-whisper（自动转写）
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
PY = sys.executable


def say(msg: str = "") -> None:
    print(msg, flush=True)


def resolve(path: str | None) -> Path | None:
    if not path:
        return None
    p = Path(path)
    return p if p.is_absolute() else (ROOT / p)


def has_module(name: str) -> bool:
    try:
        __import__(name)
        return True
    except Exception:  # noqa: BLE001
        return False


def load_cfg(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


def save_cfg(cfg: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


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


def run(cmd: list, name: str, required: bool = True, dry: bool = False) -> int:
    say(f"\n>>> {name}")
    say("    " + " ".join(str(c) for c in cmd))
    if dry:
        return 0
    r = subprocess.run([str(c) for c in cmd], cwd=ROOT)
    if r.returncode != 0:
        if required:
            raise SystemExit(f"[X] {name} 失败（退出码 {r.returncode}）")
        say(f"[!] {name} 失败，但它是可选项，继续")
    return r.returncode


def ask(label: str, default: str) -> str:
    v = input(f"{label} [{default}]: ").strip().strip('"').strip("'")
    return v or default


def wizard(cfg: dict) -> None:
    proj = cfg.setdefault("project", {})
    say("=" * 48)
    say(" ToastCrab MV · 五问向导")
    say("=" * 48)

    proj["song"] = ask("1/5 歌曲路径", proj.get("song", "assets/audio/song.mp3"))
    proj["lyrics"] = ask("2/5 歌词 SRT（留空 = 自动转写）", proj.get("lyrics", "assets/lyrics.srt"))
    proj["title"] = ask("3/5 片名", proj.get("title", "我的第一支 MV"))

    cfg.setdefault("style", {})
    cfg["style"]["preset"] = ask("4/5 风格 paper / pixel / crayon", cfg["style"].get("preset", "paper"))

    cfg.setdefault("character", {})
    cfg["character"]["bodyColor"] = ask("5/5 主角颜色（十六进制）", cfg["character"].get("bodyColor", "#d9773f"))

    res = ask("分辨率 1920x1080 / 1280x720", "1920x1080")
    m = re.match(r"\s*(\d+)\s*[x×*]\s*(\d+)\s*", res)
    if m:
        cfg.setdefault("render", {})
        cfg["render"]["width"] = int(m.group(1))
        cfg["render"]["height"] = int(m.group(2))

    proj["output"] = ask("输出文件", proj.get("output", "out/my-mv.mp4"))


def main() -> int:
    ap = argparse.ArgumentParser(description="ToastCrab MV 一键出片")
    ap.add_argument("--config", default=str(ROOT / "config" / "config.json"))
    ap.add_argument("--wizard", action="store_true", help="交互式生成 config/config.json")
    ap.add_argument("--dry-run", action="store_true", help="只打印命令，不执行")
    ap.add_argument("--skip-analyze", action="store_true", help="跳过音频分析")
    ap.add_argument("--duration", type=float, default=0.0, help="只渲染前 N 秒（调试用）")
    ap.add_argument("--fps", type=int, default=0, help="覆盖配置里的帧率")
    ap.add_argument("--crf", type=int, default=0, help="覆盖配置里的画质")
    args = ap.parse_args()

    cfg_path = Path(args.config)
    cfg_path = cfg_path if cfg_path.is_absolute() else (ROOT / cfg_path)

    if not cfg_path.exists():
        example = ROOT / "config" / "config.example.json"
        if not example.exists():
            raise SystemExit("[X] 找不到 config/config.example.json")
        cfg_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(example, cfg_path)
        say(f"[i] 已从示例生成 {cfg_path}")

    cfg = load_cfg(cfg_path)

    if args.wizard:
        wizard(cfg)
        save_cfg(cfg, cfg_path)
        say(f"\n[OK] 配置已写入 {cfg_path}")

    project = cfg.get("project") or {}
    song = resolve(project.get("song"))
    if not song or not song.exists():
        raise SystemExit(
            f"[X] 找不到歌曲：{song}\n"
            "    1. 把歌放进 assets/audio/\n"
            "    2. 修改 config/config.json 里的 project.song\n"
            "    3. 或运行 python tools/build.py --wizard"
        )

    lyrics = resolve(project.get("lyrics"))
    out = resolve(project.get("output") or "out/my-mv.mp4")
    out.parent.mkdir(parents=True, exist_ok=True)

    render = cfg.get("render") or {}
    fps = args.fps or int(render.get("fps", 30))
    crf = args.crf or int(render.get("crf", 19))
    loudness = render.get("loudness", "match-source")
    width = int(render.get("width", 1920))
    height = int(render.get("height", 1080))

    duration = args.duration or ffprobe_duration(song)
    say(f"[i] 歌曲：{song}")
    say(f"[i] 总长：{duration:.2f}s · {fps}fps · CRF {crf}")
    say(f"[i] 输出：{out}")

    # 1. 音频分析（可选）
    analysis_path = ROOT / "out" / "analysis.json"
    analysis_path.parent.mkdir(parents=True, exist_ok=True)
    if not args.skip_analyze:
        if has_module("librosa"):
            run([PY, TOOLS / "analyze.py", song, analysis_path],
                "音频分析", required=False, dry=args.dry_run)
        else:
            say("\n[i] 未安装 librosa，跳过音频分析（自动分镜仍可用，但不跟节拍）")

    # 2. 歌词（可选；缺失则尝试 Whisper，失败则生成无歌词分镜）
    lyrics_ready = bool(lyrics and lyrics.exists() and lyrics.stat().st_size > 0)
    if not lyrics_ready:
        if lyrics is None:
            lyrics = ROOT / "assets" / "lyrics.srt"
        if has_module("faster_whisper"):
            model = project.get("transcribeModel", "small")
            run([PY, TOOLS / "transcribe.py", song, ROOT / "out" / "whisper.json", lyrics, model],
                f"歌词转写（Whisper {model}）", required=False, dry=args.dry_run)
            lyrics_ready = bool(not args.dry_run and lyrics.exists() and lyrics.stat().st_size > 0)
        else:
            say("\n[i] 没有歌词且未安装 faster-whisper：将生成无歌词分镜")

    if not args.dry_run and not lyrics_ready:
        say("[i] 没有可用歌词：按音乐段落 / 节拍生成无歌词分镜")
        try:
            if lyrics.exists():
                lyrics.unlink()
        except Exception:  # noqa: BLE001
            pass

    # 3. 分镜
    story_cmd = [
        PY, TOOLS / "storyboard.py",
        "--config", cfg_path,
        "--out", ROOT / "engine" / "data" / "mvdata.js",
    ]
    if lyrics_ready:
        story_cmd += ["--srt", lyrics]
    else:
        story_cmd += ["--no-lyrics"]
    if not (project.get("analysis")) and analysis_path.exists():
        story_cmd += ["--analysis", analysis_path]
    if duration > 0:
        story_cmd += ["--duration", f"{duration:.3f}"]
    run(story_cmd, "生成分镜", dry=args.dry_run)

    # 4. 逐帧抓取
    frames_dir = ROOT / "out" / "frames"
    cap_cmd = [
        PY, TOOLS / "capture.py",
        "--page", ROOT / "engine" / "index.html",
        "--out", frames_dir,
        "--fps", fps,
        "--width", width,
        "--height", height,
    ]
    if duration > 0:
        cap_cmd += ["--duration", f"{duration:.3f}"]
    run(cap_cmd, "逐帧抓取（Chrome CDP）", dry=args.dry_run)

    # 5. 编码
    enc_cmd = [
        PY, TOOLS / "encode.py",
        "--frames", frames_dir,
        "--audio", song,
        "--out", out,
        "--fps", fps,
        "--crf", crf,
        "--loudness", loudness,
    ]
    if duration > 0:
        enc_cmd += ["--duration", f"{duration:.3f}"]
    run(enc_cmd, "编码 MP4（ffmpeg）", dry=args.dry_run)

    if args.dry_run:
        say("\n[OK] dry-run 结束，未实际执行。")
        return 0

    if out.exists():
        mb = out.stat().st_size / 1024 / 1024
        say("\n" + "=" * 48)
        say(f" 完成：{out}")
        say(f" 大小：{mb:.1f} MB")
        say("=" * 48)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
