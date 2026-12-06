# -*- coding: utf-8 -*-
"""
make_demo_scene.py — 生成示例场景包 engine/scenes/seaside-sunset/background.png。

纸艺拼贴风的海边晚霞背景：分层撕纸、落日、海面、纸纹。只是示例，
用户可以用 AI 生图或自己画任意背景，按 docs/08-场景包.md 打包。
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720
S = 2
random.seed(12)


def p(v):
    return int(round(v * S))


def gradient(size, top, bottom):
    w, h = size
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=c)
    return img


def torn_strip(img, y0, y1, color, jag=7):
    """横向撕纸条：上边缘不规则，向下填充。"""
    d = ImageDraw.Draw(img, "RGBA")
    pts = []
    x = 0
    while x <= W * S:
        pts.append((x, p(y0) + random.randint(-p(jag), p(jag))))
        x += random.randint(p(14), p(46))
    pts.append((W * S, p(y0)))
    pts.append((W * S, p(y1)))
    pts.append((0, p(y1)))
    d.polygon(pts, fill=color)
    # 纸边高光
    d.line(pts[:max(2, len(pts) - 3)], fill=(255, 245, 225, 45), width=p(2))
    return img


def main():
    img = gradient((W * S, H * S), (62, 46, 98), (248, 168, 128)).convert("RGBA")

    # 云带（单独图层做 alpha 混合，避免直接写 RGBA 变暗）
    clouds = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    cd = ImageDraw.Draw(clouds)
    for i in range(5):
        y = p(110 + i * 52 + random.randint(-8, 8))
        x0 = p(random.randint(-80, 200))
        x1 = p(random.randint(700, 1300))
        cd.rounded_rectangle([x0, y, x1, y + p(16 + random.randint(0, 12))],
                             radius=p(10), fill=(255, 236, 210, random.randint(26, 46)))
    img = Image.alpha_composite(img, clouds)
    d = ImageDraw.Draw(img, "RGBA")

    # 落日
    sun = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sun)
    cx, cy, r = p(1010), p(360), p(72)
    pts = []
    for i in range(64):
        a = i / 64 * math.tau
        rr = r + random.randint(-p(2), p(2))
        pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
    sd.polygon(pts, fill=(255, 208, 96, 255))
    sd.ellipse([cx - p(50), cy - p(50), cx + p(50), cy + p(50)], fill=(255, 226, 132, 255))
    sd.ellipse([cx - p(34), cy - p(34), cx + p(34), cy + p(34)], fill=(255, 238, 168, 255))
    img.alpha_composite(sun)

    # 海面：由远到近的分层撕纸
    img = torn_strip(img, 430, 470, (112, 86, 140, 255), 5)
    img = torn_strip(img, 462, 515, (72, 128, 130, 255), 6)
    img = torn_strip(img, 505, 566, (55, 106, 116, 255), 7)
    img = torn_strip(img, 556, 628, (42, 72, 92, 255), 6)

    # 海面反光
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(14):
        y = p(435 + i * 13)
        half = p(18 + i * 9)
        d.rounded_rectangle([p(1010) - half, y, p(1010) + half, y + p(3)],
                            radius=p(2), fill=(255, 220, 150, max(10, 48 - i * 2)))

    # 前景沙滩
    img = torn_strip(img, 618, 720, (43, 30, 38, 255), 5)
    d = ImageDraw.Draw(img, "RGBA")
    for i in range(9):
        x = p(random.randint(40, 1240))
        y = p(random.randint(650, 706))
        d.ellipse([x, y, x + p(5), y + p(3)], fill=(210, 180, 140, 40))

    # 远处的鸟
    for i in range(4):
        bx = p(180 + i * 55 + random.randint(-8, 8))
        by = p(180 + i * 14 + random.randint(-5, 5))
        d.arc([bx - p(10), by - p(5), bx, by + p(5)], 200, 340,
              fill=(40, 28, 36, 170), width=p(2))
        d.arc([bx, by - p(5), bx + p(10), by + p(5)], 200, 340,
              fill=(40, 28, 36, 170), width=p(2))

    # 纸纹
    for _ in range(22000):
        x = random.randint(0, W * S - 1)
        y = random.randint(0, H * S - 1)
        a = random.randint(4, 14)
        d.point((x, y), fill=(255, 245, 225, a) if random.random() < 0.5
                else (20, 14, 20, a))

    # 暗角
    vg = Image.new("L", (W * S, H * S), 0)
    vd = ImageDraw.Draw(vg)
    vd.ellipse([-p(260), -p(180), W * S + p(260), H * S + p(180)], fill=90)
    vg = vg.filter(ImageFilter.GaussianBlur(p(120)))
    dark = Image.new("RGBA", (W * S, H * S), (16, 10, 14, 255))
    dark.putalpha(vg.point(lambda v: int((255 - v) * 0.30)))
    img.alpha_composite(dark)

    img = img.convert("RGB").resize((W, H), Image.LANCZOS)
    out = Path(__file__).resolve().parent.parent / "engine" / "scenes" / "seaside-sunset" / "background.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out, optimize=True)
    print("wrote", out, img.size)


if __name__ == "__main__":
    main()
