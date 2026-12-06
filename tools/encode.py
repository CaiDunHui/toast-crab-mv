# -*- coding: utf-8 -*-
"""
encode.py — 把帧序列 + 音频编码成 MP4，并对齐原曲响度。

用法：
    python tools/encode.py --frames frames --audio assets/audio/song.mp3 --out out/mv.mp4
    python tools/encode.py --frames frames --out out/mv.mp4 --duration 30

依赖：ffmpeg（命令行）。响度对齐在 --loudness match-source 时启用。
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path


# 让 Windows 终端正常显示中文（setup.bat 已 chcp 65001，这里兜底）
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
except Exception:  # noqa: BLE001
    pass


def need_ffmpeg() -> str:
    p = shutil.which("ffmpeg")
    if not p:
        raise SystemExit(
            "[X] 没找到 ffmpeg。\n"
            "    Windows: 下载 ffmpeg 后把 bin 目录加入 PATH。\n"
            "    或用 --ffmpeg 指定 ffmpeg.exe 路径。"
        )
    return p


def run(cmd: list[str], quiet: bool = True) -> subprocess.CompletedProcess:
    if not quiet:
        print("RUN", " ".join(cmd))
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def probe_duration(ffprobe: str, path: Path) -> float | None:
    r = run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)])
    try:
        return float(json.loads(r.stdout)["format"]["duration"])
    except Exception:  # noqa: BLE001
        return None


def measure_lufs(ffmpeg: str, path: Path) -> float | None:
    r = run([
        ffmpeg, "-hide_banner", "-nostats", "-i", str(path),
        "-af", "ebur128=peak=true", "-f", "null", "-",
    ])
    vals = re.findall(r"I:\s+(-?\d+(?:\.\d+)?)\s+LUFS", r.stderr)
    return float(vals[-1]) if vals else None


def main() -> int:
    ap = argparse.ArgumentParser(description="帧序列 + 音频 → MP4")
    ap.add_argument("--frames", default="frames", help="帧目录（f00000.jpg 起）")
    ap.add_argument("--audio", default=None, help="音频文件；不给则导出无声视频")
    ap.add_argument("--out", default="out/mv.mp4")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--crf", type=int, default=19, help="画质 0-51，越小越清晰（默认 19）")
    ap.add_argument("--preset", default="medium", help="x264 preset（默认 medium）")
    ap.add_argument("--duration", type=float, default=0.0, help="截取时长秒；0 = 按帧数")
    ap.add_argument("--loudness", choices=["match-source", "off"], default="match-source")
    ap.add_argument("--ffmpeg", default=None)
    args = ap.parse_args()

    ffmpeg = args.ffmpeg or need_ffmpeg()
    ffprobe = shutil.which("ffprobe") or str(Path(ffmpeg).with_name("ffprobe.exe"))
    frames = Path(args.frames).resolve()
    if not frames.is_dir():
        raise SystemExit(f"[X] 帧目录不存在：{frames}")
    first = frames / "f00000.jpg"
    if not first.exists():
        raise SystemExit(f"[X] 找不到 {first}，请先运行 tools/capture.py")
    out = Path(args.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)

    audio = Path(args.audio).resolve() if args.audio else None
    if audio and not audio.exists():
        raise SystemExit(f"[X] 音频不存在：{audio}")

    pattern = frames / "f%05d.jpg"
    cmd = [
        ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
        "-framerate", str(args.fps), "-start_number", "0", "-i", str(pattern),
    ]
    if audio:
        cmd += ["-i", str(audio), "-map", "0:v:0", "-map", "1:a:0"]
    cmd += [
        "-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
        "-pix_fmt", "yuv420p",
    ]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "192k", "-ar", "44100"]
    else:
        cmd += ["-an"]
    if args.duration > 0:
        cmd += ["-t", f"{args.duration:.3f}"]
    cmd += ["-movflags", "+faststart", str(out)]

    print(f"[i] 编码 → {out}")
    r = run(cmd)
    if r.returncode != 0:
        print(r.stderr[-1500:])
        raise SystemExit("[X] ffmpeg 编码失败")

    # 响度对齐
    if audio and args.loudness == "match-source":
        src = measure_lufs(ffmpeg, audio)
        dst = measure_lufs(ffmpeg, out)
        print(f"[i] LUFS 原曲={src} 成片={dst}")
        if src is not None and dst is not None and abs(dst - src) > 0.4:
            delta = dst - src
            tmp = out.with_name(out.stem + "_loud" + out.suffix)
            cmd2 = [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(out),
                "-c:v", "copy", "-af", f"volume={-delta:.2f}dB",
                "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
                "-movflags", "+faststart", str(tmp),
            ]
            r2 = run(cmd2)
            if r2.returncode == 0:
                tmp.replace(out)
                print(f"[i] 已校正 { -delta:+.2f} dB → {measure_lufs(ffmpeg, out)} LUFS")
            else:
                print("[!] 响度校正失败，保留原编码")

    # 摘要
    if Path(ffprobe).exists():
        r = run([
            ffprobe, "-v", "error", "-show_entries",
            "format=duration,size:stream=codec_type,codec_name,width,height,avg_frame_rate,sample_rate,channels",
            "-of", "json", str(out),
        ])
        try:
            info = json.loads(r.stdout)
            dur = float(info["format"]["duration"])
            size = int(info["format"]["size"]) / 1024 / 1024
            print(f"[OK] {out.name} · {dur:.2f}s · {size:.1f} MB")
            for s in info.get("streams", []):
                if s.get("codec_type") == "video":
                    print(f"     视频 {s.get('codec_name')} {s.get('width')}x{s.get('height')} {s.get('avg_frame_rate')}")
                elif s.get("codec_type") == "audio":
                    print(f"     音频 {s.get('codec_name')} {s.get('sample_rate')}Hz {s.get('channels')}ch")
        except Exception:  # noqa: BLE001
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
