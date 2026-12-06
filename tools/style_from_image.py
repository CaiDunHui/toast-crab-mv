# -*- coding: utf-8 -*-
"""
style_from_image.py — 从参考图离线提取画风参数（不调用 AI、不上传图片）。

提取：
  - 主色 / 浅色纸张 / 深色墨线 / 强调色
  - 纸纹强度（按边缘密度估算）
  - 暗角强度

用法：
  python tools/style_from_image.py --image ref.jpg --out style.json
"""
from __future__ import annotations

import argparse
import io
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter


def _hex(c) -> str:
    return "#{:02x}{:02x}{:02x}".format(*[max(0, min(255, int(x))) for x in c])


def _mix(a, b, t: float):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


def _lum(c) -> float:
    r, g, b = c
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _sat(c) -> float:
    mx, mn = max(c), min(c)
    return 0.0 if mx <= 0 else (mx - mn) / mx


def extract_style(image_bytes: bytes, name: str = "reference") -> dict:
    img = Image.open(io.BytesIO(image_bytes)).convert("RGB")
    img.thumbnail((256, 256))

    # 量化取主色
    q = img.quantize(colors=12, method=Image.MEDIANCUT).convert("RGB")
    counts = sorted((q.getcolors(1 << 20) or []), key=lambda x: -x[0])
    colors = [c for _, c in counts if c != (255, 255, 255)]
    if not colors:
        colors = [(200, 190, 175), (40, 30, 30), (200, 100, 90)]

    light = max(colors, key=_lum)
    dark = min(colors, key=_lum)
    accent = max(colors, key=_sat)

    paper = _mix(light, (251, 243, 223), 0.35) if _lum(light) > 220 else light
    ink = _mix(dark, (20, 14, 12), 0.25)
    bg = _mix(dark, (20, 14, 18), 0.35)
    if _sat(accent) < 0.12:
        accent = _mix(accent, (224, 122, 95), 0.35)

    # 边缘密度 → 纸纹/暗角
    gray = img.convert("L").filter(ImageFilter.FIND_EDGES)
    edge = float(np.asarray(gray).mean()) / 255.0
    grain = round(min(0.55, max(0.12, 0.18 + edge * 0.9)), 2)
    vignette = round(min(0.45, max(0.15, 0.18 + edge * 0.5)), 2)

    return {
        "name": name,
        "palette": {
            "paper": _hex(paper),
            "ink": _hex(ink),
            "accent": _hex(accent),
            "bg": _hex(bg),
        },
        "grain": grain,
        "vignette": vignette,
        "source_prompt": "",
    }


def extract_file(path: Path) -> dict:
    return extract_style(path.read_bytes(), path.stem)


def main() -> int:
    ap = argparse.ArgumentParser(description="从参考图提取画风参数")
    ap.add_argument("--image", required=True)
    ap.add_argument("--out", default=None, help="输出 style.json；默认打印")
    args = ap.parse_args()
    style = extract_file(Path(args.image))
    text = json.dumps(style, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
        print("[OK]", args.out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
