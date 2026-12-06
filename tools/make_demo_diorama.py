# -*- coding: utf-8 -*-
"""
make_demo_diorama.py — 把 seaside-sunset 背景包成「立体书 / 纸艺舞台」场景。

参考效果：桌面上的立体书舞台，四周是虚化的房间，中间是纸艺场景，
角色站在舞台里。生成 engine/scenes/seaside-diorama/background.png。
"""
from __future__ import annotations

import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720
S = 2
random.seed(8)

ROOT = Path(__file__).resolve().parent.parent
INNER = ROOT / "engine" / "scenes" / "seaside-sunset" / "background.png"
OUT_DIR = ROOT / "engine" / "scenes" / "seaside-diorama"


def p(v):
    return int(round(v * S))


def make_room():
    img = Image.new("RGB", (W * S, H * S), (205, 186, 165))
    d = ImageDraw.Draw(img)
    # 暖色渐变
    for y in range(H * S):
        t = y / (H * S - 1)
        c = tuple(int(205 + (236 - 205) * t - 18 * t * t) for _ in range(3))
        d.line([(0, y), (W * S, y)], fill=(c[0], int(c[1] * 0.96), int(c[2] * 0.90)))

    # 书架 / 房间杂物（会被模糊）
    for i in range(12):
        x = random.randint(p(-40), p(1240))
        y = random.randint(p(0), p(120))
        w = random.randint(p(20), p(70))
        h = random.randint(p(40), p(110))
        col = random.choice([(120, 96, 80), (150, 120, 96), (90, 110, 100),
                             (170, 130, 110), (100, 90, 120)])
        d.rectangle([x, y, x + w, y + h], fill=col)

    # 左右杂物
    for i in range(10):
        side = random.choice([0, 1])
        x = random.randint(p(-30), p(160)) if side == 0 else random.randint(p(1120), p(1280))
        y = random.randint(p(120), p(560))
        w = random.randint(p(30), p(90))
        h = random.randint(p(30), p(120))
        col = random.choice([(210, 160, 150), (160, 170, 140), (190, 170, 130)])
        d.rectangle([x, y, x + w, y + h], fill=col)

    # 桌面
    d.rectangle([0, p(610), W * S, H * S], fill=(180, 142, 105))
    for i in range(8):
        y = p(620 + i * 14)
        d.line([(0, y), (W * S, y)], fill=(166, 128, 92), width=p(2))

    # 左下书本 / 纸片
    d.rounded_rectangle([p(40), p(560), p(220), p(640)], radius=p(6), fill=(150, 180, 150))
    d.rounded_rectangle([p(50), p(545), p(200), p(610)], radius=p(5), fill=(235, 225, 205))
    d.polygon([(p(250), p(610)), (p(300), p(560)), (p(340), p(600)),
               (p(280), p(625))], fill=(240, 230, 210))

    return img.filter(ImageFilter.GaussianBlur(p(9)))


def make_stage():
    inner = Image.open(INNER).convert("RGB")
    # cover 到舞台内区（逻辑尺寸 932×562，按 2 倍超采样绘制）
    iw, ih = 932, 562
    scale = max(iw / inner.width, ih / inner.height)
    nw, nh = int(inner.width * scale), int(inner.height * scale)
    inner = inner.resize((nw, nh), Image.LANCZOS)
    left = (nw - iw) // 2
    top = (nh - ih) // 2
    inner = inner.crop((left, top, left + iw, top + ih))
    inner = inner.resize((p(iw), p(ih)), Image.LANCZOS)

    stage = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(stage)

    # 外阴影
    shadow = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([p(140), p(50), p(1140), p(650)], radius=p(8),
                         fill=(20, 12, 8, 120))
    shadow = shadow.filter(ImageFilter.GaussianBlur(p(18)))
    stage.alpha_composite(shadow)

    # 外框
    d.rounded_rectangle([p(160), p(52), p(1120), p(642)], radius=p(6),
                        fill=(72, 42, 34, 255), outline=(42, 24, 20, 255), width=p(3))
    # 内框浅色纸边
    d.rectangle([p(170), p(62), p(1110), p(632)], fill=(238, 224, 202, 255))
    d.rectangle([p(174), p(66), p(1106), p(628)], fill=(255, 246, 230, 255))

    inner = inner.convert("RGBA")
    stage.paste(inner, (p(174), p(66)))
    return stage


def main():
    room = make_room().convert("RGBA")
    stage = make_stage()
    img = Image.alpha_composite(room, stage)

    # 轻微纸纹
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(14000):
        x = random.randint(0, W * S - 1)
        y = random.randint(0, H * S - 1)
        a = random.randint(3, 10)
        d.point((x, y), fill=(255, 245, 225, a) if random.random() < 0.5
                else (30, 20, 16, a))

    # 柔和暗角
    vg = Image.new("L", (W * S, H * S), 0)
    vd = ImageDraw.Draw(vg)
    vd.ellipse([-p(260), -p(180), W * S + p(260), H * S + p(180)], fill=110)
    vg = vg.filter(ImageFilter.GaussianBlur(p(140)))
    dark = Image.new("RGBA", (W * S, H * S), (20, 12, 14, 255))
    dark.putalpha(vg.point(lambda v: int((255 - v) * 0.35)))
    img.alpha_composite(dark)

    out = img.convert("RGB").resize((W, H), Image.LANCZOS)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out.save(OUT_DIR / "background.png", optimize=True)
    print("wrote", OUT_DIR / "background.png", out.size)


if __name__ == "__main__":
    main()
