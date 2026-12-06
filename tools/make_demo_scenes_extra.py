# -*- coding: utf-8 -*-
"""
make_demo_scenes_extra.py — 生成参考视频风格的额外场景包：
  星夜房间 / 摩天轮烟花 / 爱心房间

每个场景都是「模糊房间 + 立体书舞台 + 纸艺内景」。
prompt 会一起写进 scene.json，方便用户拿去做 AI 生图参考。
"""
from __future__ import annotations

import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 1280, 720
S = 2
random.seed(4)
ROOT = Path(__file__).resolve().parent.parent
IW, IH = 932, 562  # 舞台内区逻辑尺寸


def p(v):
    return int(round(v * S))


def inner_canvas():
    return Image.new("RGBA", (IW * S, IH * S), (0, 0, 0, 0))


def grad(img, top, bottom):
    d = ImageDraw.Draw(img)
    w, h = img.size
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
        d.line([(0, y), (w, y)], fill=c + (255,))
    return img


def starry_room():
    img = grad(inner_canvas(), (52, 42, 82), (32, 26, 52))
    d = ImageDraw.Draw(img, "RGBA")
    # 窗
    d.rounded_rectangle([p(60), p(40), p(540), p(375)], radius=p(6),
                        fill=(26, 30, 58, 255), outline=(238, 224, 202, 255), width=p(10))
    d.rectangle([p(290), p(40), p(300), p(375)], fill=(238, 224, 202, 255))
    d.rectangle([p(60), p(200), p(540), p(210)], fill=(238, 224, 202, 255))
    # 星星 / 月亮
    for i in range(70):
        x, y = random.randint(p(75), p(525)), random.randint(p(55), p(360))
        r = random.randint(p(1), p(3))
        d.ellipse([x, y, x + r, y + r], fill=(255, 240, 190, random.randint(120, 230)))
    d.ellipse([p(420), p(90), p(500), p(170)], fill=(255, 232, 150, 255))
    d.ellipse([p(436), p(78), p(516), p(158)], fill=(52, 42, 82, 255))
    # 窗帘
    d.polygon([(p(30), p(30)), (p(90), p(50)), (p(80), p(390)), (p(30), p(400))],
              fill=(214, 126, 140, 255), outline=(150, 80, 90, 255))
    d.polygon([(p(570), p(30)), (p(510), p(50)), (p(520), p(390)), (p(570), p(400))],
              fill=(214, 126, 140, 255), outline=(150, 80, 90, 255))
    # 床
    d.rounded_rectangle([p(590), p(300), p(920), p(540)], radius=p(18),
                        fill=(232, 172, 184, 255), outline=(120, 76, 86, 255), width=p(4))
    d.rounded_rectangle([p(610), p(280), p(790), p(360)], radius=p(16), fill=(255, 248, 236, 255))
    d.rounded_rectangle([p(620), p(292), p(780), p(350)], radius=p(12), fill=(246, 214, 222, 255))
    d.rounded_rectangle([p(590), p(420), p(920), p(540)], radius=p(12), fill=(206, 132, 150, 255))
    # 书架
    d.rectangle([p(20), p(80), p(190), p(330)], fill=(92, 62, 60, 255), outline=(60, 38, 38, 255), width=p(3))
    for i in range(4):
        y = p(110 + i * 55)
        d.line([(p(20), y), (p(190), y)], fill=(60, 38, 38, 255), width=p(4))
        for j in range(5):
            x = p(30 + j * 30)
            d.rectangle([x, y - p(30), x + p(20), y - p(2)],
                        fill=random.choice([(210, 120, 120), (110, 140, 120),
                                            (180, 160, 110), (120, 120, 160)]))
    # 小灯串
    d.line([(p(60), p(30)), (p(300), p(70)), (p(540), p(30))], fill=(70, 54, 48, 255), width=p(2))
    for i in range(9):
        t = i / 8
        x = p(60 + 480 * t)
        y = p(30 + 40 * math.sin(t * math.pi))
        d.ellipse([x - p(5), y - p(5), x + p(5), y + p(5)], fill=(255, 220, 140, 230))
    # 地毯
    d.ellipse([p(300), p(470), p(760), p(555)], fill=(96, 74, 96, 180))
    return img


def ferris_wheel():
    img = grad(inner_canvas(), (42, 32, 78), (72, 44, 84))
    d = ImageDraw.Draw(img, "RGBA")
    # 城市剪影
    for i in range(18):
        x = p(i * 56)
        h = random.randint(p(50), p(170))
        d.rectangle([x, p(430) - h, x + p(46), p(440)], fill=(34, 28, 54, 255))
        for j in range(5):
            if random.random() < 0.6:
                wx = x + p(8 + (j % 2) * 20)
                wy = p(430) - h + p(20 + j * 24)
                d.rectangle([wx, wy, wx + p(8), wy + p(10)], fill=(255, 210, 130, 160))
    # 摩天轮
    cx, cy, r = p(520), p(270), p(190)
    d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(238, 224, 202, 255), width=p(6))
    d.ellipse([cx - p(16), cy - p(16), cx + p(16), cy + p(16)], fill=(238, 224, 202, 255))
    for i in range(12):
        a = i / 12 * math.tau
        x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
        d.line([(cx, cy), (x, y)], fill=(238, 224, 202, 210), width=p(3))
        col = [(232, 154, 160), (120, 160, 170), (226, 190, 110), (150, 130, 190)][i % 4]
        d.rounded_rectangle([x - p(18), y - p(12), x + p(18), y + p(12)],
                            radius=p(6), fill=col, outline=(60, 40, 50, 255), width=p(2))
    d.line([(cx, cy), (cx - p(90), p(540))], fill=(238, 224, 202, 255), width=p(8))
    d.line([(cx, cy), (cx + p(90), p(540))], fill=(238, 224, 202, 255), width=p(8))
    # 烟花
    for bx, by, col in [(760, 110, (255, 210, 120)), (220, 140, (255, 160, 190)),
                        (850, 230, (170, 220, 255))]:
        for i in range(36):
            a = i / 36 * math.tau
            r1, r2 = p(12), p(75 + random.randint(-12, 18))
            d.line([(p(bx) + math.cos(a) * r1, p(by) + math.sin(a) * r1),
                    (p(bx) + math.cos(a) * r2, p(by) + math.sin(a) * r2)],
                   fill=col + (220,), width=p(2))
            d.ellipse([p(bx) + math.cos(a) * r2 - p(3), p(by) + math.sin(a) * r2 - p(3),
                       p(bx) + math.cos(a) * r2 + p(3), p(by) + math.sin(a) * r2 + p(3)],
                      fill=col + (230,))
    # 售票亭
    d.rectangle([p(70), p(360), p(250), p(520)], fill=(190, 120, 140, 255),
                outline=(80, 50, 60, 255), width=p(4))
    d.polygon([(p(60), p(360)), (p(130), p(300)), (p(200), p(360)), (p(330), p(360)),
               (p(330), p(520)), (p(60), p(520))], fill=(200, 140, 160, 255))
    d.rectangle([p(110), p(410), p(210), p(470)], fill=(255, 238, 160, 255))
    # 树
    for x in (300, 820):
        d.line([(p(x), p(520)), (p(x), p(430))], fill=(60, 40, 40, 255), width=p(8))
        d.ellipse([p(x - 55), p(350), p(x + 55), p(460)], fill=(70, 110, 90, 255))
    # 地面
    d.rectangle([0, p(520), IW * S, IH * S], fill=(40, 30, 48, 255))
    for i in range(10):
        d.line([(p(i * 100), p(520)), (p(i * 100 + 30), p(562))], fill=(70, 50, 70, 255), width=p(3))
    return img


def heart_room():
    img = grad(inner_canvas(), (248, 216, 222), (232, 170, 184))
    d = ImageDraw.Draw(img, "RGBA")
    # 大爱心
    cx, cy, s = p(466), p(250), p(3.4)
    pts = []
    for i in range(60):
        t = i / 60 * math.tau
        x = 16 * math.sin(t) ** 3
        y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        pts.append((cx + x * s, cy + y * s))
    d.polygon(pts, fill=(226, 122, 142, 255), outline=(150, 70, 90, 255))
    # 爱心内层
    pts2 = [(cx + (x - cx) * 0.82, cy + (y - cy) * 0.82) for x, y in pts]
    d.polygon(pts2, fill=(242, 168, 180, 255))
    # 飘浮小爱心
    for i in range(22):
        x, y = random.randint(p(40), p(880)), random.randint(p(40), p(500))
        s2 = random.randint(p(6), p(14))
        d.polygon([(x, y + s2), (x - s2, y - s2 // 2), (x, y - s2 * 1.6),
                   (x + s2, y - s2 // 2)], fill=(255, 190, 205, random.randint(150, 230)))
    # 地面
    d.rectangle([0, p(470), IW * S, IH * S], fill=(238, 204, 208, 255))
    d.ellipse([p(230), p(485), p(720), p(555)], fill=(214, 150, 166, 255))
    # 窗 / 相框
    d.rounded_rectangle([p(60), p(60), p(210), p(300)], radius=p(6),
                        fill=(250, 238, 220, 255), outline=(150, 100, 110, 255), width=p(5))
    d.rounded_rectangle([p(80), p(90), p(190), p(270)], radius=p(3), fill=(196, 226, 232, 255))
    return img


def make_room():
    img = Image.new("RGB", (W * S, H * S), (205, 186, 165))
    d = ImageDraw.Draw(img)
    for y in range(H * S):
        t = y / (H * S - 1)
        d.line([(0, y), (W * S, y)], fill=(int(205 + 31 * t - 18 * t * t),
                                           int(196 + 30 * t - 20 * t * t),
                                           int(180 + 22 * t - 18 * t * t)))
    for i in range(12):
        x = random.randint(p(-40), p(1240))
        y = random.randint(p(0), p(120))
        w = random.randint(p(20), p(70))
        h = random.randint(p(40), p(110))
        d.rectangle([x, y, x + w, y + h],
                    fill=random.choice([(120, 96, 80), (150, 120, 96), (90, 110, 100),
                                        (170, 130, 110), (100, 90, 120)]))
    for i in range(10):
        side = random.choice([0, 1])
        x = random.randint(p(-30), p(160)) if side == 0 else random.randint(p(1120), p(1280))
        y = random.randint(p(120), p(560))
        d.rectangle([x, y, x + random.randint(p(30), p(90)), y + random.randint(p(30), p(120))],
                    fill=random.choice([(210, 160, 150), (160, 170, 140), (190, 170, 130)]))
    d.rectangle([0, p(610), W * S, H * S], fill=(180, 142, 105))
    for i in range(8):
        d.line([(0, p(620 + i * 14)), (W * S, p(620 + i * 14))], fill=(166, 128, 92), width=p(2))
    d.rounded_rectangle([p(40), p(560), p(220), p(640)], radius=p(6), fill=(150, 180, 150))
    d.rounded_rectangle([p(50), p(545), p(200), p(610)], radius=p(5), fill=(235, 225, 205))
    return img.filter(ImageFilter.GaussianBlur(p(9)))


def wrap_stage(inner: Image.Image) -> Image.Image:
    inner = inner.convert("RGB")
    scale = max(IW / inner.width, IH / inner.height)
    img = inner.resize((int(inner.width * scale), int(inner.height * scale)), Image.LANCZOS)
    left = (img.width - IW) // 2
    top = (img.height - IH) // 2
    inner = img.crop((left, top, left + IW, top + IH)).resize((p(IW), p(IH)), Image.LANCZOS)

    stage = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(stage)
    shadow = Image.new("RGBA", (W * S, H * S), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([p(140), p(50), p(1140), p(650)], radius=p(8), fill=(20, 12, 8, 120))
    stage.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(p(18))))
    d.rounded_rectangle([p(160), p(52), p(1120), p(642)], radius=p(6),
                        fill=(72, 42, 34, 255), outline=(42, 24, 20, 255), width=p(3))
    d.rectangle([p(170), p(62), p(1110), p(632)], fill=(238, 224, 202, 255))
    d.rectangle([p(174), p(66), p(1106), p(628)], fill=(255, 246, 230, 255))
    stage.paste(inner, (p(174), p(66)))

    room = make_room().convert("RGBA")
    out = Image.alpha_composite(room, stage)
    d = ImageDraw.Draw(out, "RGBA")
    for _ in range(10000):
        x, y = random.randint(0, W * S - 1), random.randint(0, H * S - 1)
        a = random.randint(3, 9)
        d.point((x, y), fill=(255, 245, 225, a) if random.random() < 0.5 else (30, 20, 16, a))
    vg = Image.new("L", (W * S, H * S), 0)
    ImageDraw.Draw(vg).ellipse([-p(260), -p(180), W * S + p(260), H * S + p(180)], fill=110)
    vg = vg.filter(ImageFilter.GaussianBlur(p(140)))
    dark = Image.new("RGBA", (W * S, H * S), (20, 12, 14, 255))
    dark.putalpha(vg.point(lambda v: int((255 - v) * 0.32)))
    out.alpha_composite(dark)
    return out.convert("RGB").resize((W, H), Image.LANCZOS)


SCENES = {
    "starry-room": {
        "name": "星夜房间",
        "keywords": ["夜", "星", "星空", "房间", "窗"],
        "prompt": "paper collage diorama, cozy bedroom at night, big window with starry sky and moon, fairy lights, pink bed, bookshelf, pastel colors, no characters, 16:9",
        "effects": {"type": "stars", "density": 22, "speed": 0.7, "color": "#fff0b8"},
        "draw": starry_room,
    },
    "ferris-wheel": {
        "name": "摩天轮烟花",
        "keywords": ["烟花", "摩天轮", "游乐园", "旋转", "夜"],
        "prompt": "paper collage diorama, night amusement park, ferris wheel with colorful lights, fireworks in the sky, ticket booth, purple night, no characters, 16:9",
        "effects": {"type": "fireworks", "density": 26, "speed": 1.0, "color": "#ffd27a"},
        "draw": ferris_wheel,
    },
    "heart-room": {
        "name": "爱心房间",
        "keywords": ["爱", "心", "喜欢", "心动", "甜"],
        "prompt": "paper collage diorama, pink room with a giant heart on the wall, floating paper hearts, soft pastel colors, no characters, 16:9",
        "effects": {"type": "hearts", "density": 22, "speed": 0.9, "color": "#ffb8c8"},
        "draw": heart_room,
    },
}


def main():
    for sid, spec in SCENES.items():
        inner = spec["draw"]()
        bg = wrap_stage(inner)
        outdir = ROOT / "engine" / "scenes" / sid
        outdir.mkdir(parents=True, exist_ok=True)
        bg.save(outdir / "background.png", optimize=True)
        meta = {
            "id": sid,
            "name": spec["name"],
            "type": "image",
            "keywords": spec["keywords"],
            "prompt": spec["prompt"],
            "image": "background.png",
            "crab": {"x": 0.50, "y": 0.80, "s": 0.30, "facing": "front"},
            "effects": spec["effects"],
        }
        (outdir / "scene.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("wrote", outdir)


if __name__ == "__main__":
    main()
