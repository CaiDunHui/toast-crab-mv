# -*- coding: utf-8 -*-
"""
make_demo_people.py — 生成两个示例角色包：纸片女孩 / 纸片男孩。

只是示例素材，证明「角色包可以任意自定义」。用户可以用 AI 生图或自己画，
按 docs/07-角色包.md 打包即可。

输出：
  engine/characters/paper-girl/sheet.png
  engine/characters/paper-boy/sheet.png
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

CELL = 160
S = 2
COLS, ROWS = 5, 2

OUT = (74, 53, 43, 255)
SKIN = (255, 227, 207, 255)
INK = (43, 28, 20, 255)
CREAM = (255, 248, 236, 255)
BLUSH = (232, 154, 156, 255)
WHITE = (255, 252, 244, 255)

random.seed(21)


def p(v):
    return int(round(v * S))


def draw_person(action: str, expr: str, palette: dict) -> Image.Image:
    img = Image.new("RGBA", (CELL * S, CELL * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    hair = palette["hair"]
    cloth = palette["cloth"]
    cloth2 = palette["cloth2"]
    shoes = palette["shoes"]

    dy = 0
    if action == "idle1":
        dy = 2
    elif action == "wave":
        dy = -1

    # 影子
    d.ellipse([p(48), p(143), p(112), p(151)], fill=(90, 58, 34, 38))

    # 腿 / 脚
    if action in ("walk0", "walk1"):
        fwd = -1 if action == "walk0" else 1
        d.line([(p(74), p(128 + dy)), (p(70 + fwd * 8), p(144))], fill=OUT, width=p(5))
        d.line([(p(86), p(128 + dy)), (p(90 - fwd * 8), p(144))], fill=OUT, width=p(5))
        d.ellipse([p(62 + fwd * 8), p(141), p(76 + fwd * 8), p(149)], fill=shoes)
        d.ellipse([p(84 - fwd * 8), p(141), p(98 - fwd * 8), p(149)], fill=shoes)
    else:
        d.line([(p(74), p(128 + dy)), (p(73), p(144))], fill=OUT, width=p(5))
        d.line([(p(86), p(128 + dy)), (p(87), p(144))], fill=OUT, width=p(5))
        d.ellipse([p(64), p(141), p(80), p(149)], fill=shoes)
        d.ellipse([p(80), p(141), p(96), p(149)], fill=shoes)

    # 手臂
    def arm(x0, y0, x1, y1):
        d.line([(p(x0), p(y0)), (p(x1), p(y1))], fill=OUT, width=p(6))
        d.ellipse([p(x1 - 5), p(y1 - 5), p(x1 + 5), p(y1 + 5)],
                  fill=cloth, outline=OUT, width=p(2))

    if action in ("walk0", "walk1"):
        fwd = -1 if action == "walk0" else 1
        arm(62, 112 + dy, 50 + fwd * 6, 130 + dy)
        arm(98, 112 + dy, 110 - fwd * 6, 98 + dy)
    elif action == "wave":
        arm(62, 112 + dy, 52, 132 + dy)
        arm(98, 112 + dy, 120, 82 + dy)
    else:
        arm(62, 112 + dy, 52, 132 + dy)
        arm(98, 112 + dy, 108, 132 + dy)

    # 身体 / 裙子或衬衫
    if palette["kind"] == "girl":
        d.polygon([(p(58), p(103 + dy)), (p(102), p(103 + dy)),
                   (p(112), p(140 + dy)), (p(48), p(140 + dy))],
                  fill=cloth, outline=OUT)
        d.line([(p(58), p(103 + dy)), (p(102), p(103 + dy))], fill=cloth2, width=p(4))
    else:
        d.rounded_rectangle([p(58), p(102 + dy), p(102), p(132 + dy)], radius=p(8),
                            fill=cloth, outline=OUT, width=p(3))
        d.rectangle([p(64), p(130 + dy), p(96), p(144 + dy)], fill=cloth2, outline=OUT, width=p(2))

    # 头发（后层）
    if palette["kind"] == "girl":
        d.ellipse([p(44), p(28), p(116), p(104)], fill=hair, outline=OUT, width=p(3))
    else:
        d.ellipse([p(46), p(30), p(114), p(86)], fill=hair, outline=OUT, width=p(3))
    # 脸
    d.ellipse([p(52), p(46), p(108), p(108)], fill=SKIN, outline=OUT, width=p(2.4))
    # 刘海
    d.polygon([(p(52), p(62)), (p(58), p(42)), (p(80), p(38)),
               (p(102), p(42)), (p(108), p(62)), (p(98), p(57)),
               (p(80), p(52)), (p(62), p(57))], fill=hair)
    # 两侧头发（女孩长发；男孩短发）
    if palette["kind"] == "girl":
        d.ellipse([p(44), p(56), p(58), p(104)], fill=hair)
        d.ellipse([p(102), p(56), p(116), p(104)], fill=hair)

    if palette["kind"] == "girl":
        # 小蝴蝶结
        d.polygon([(p(104), p(42)), (p(114), p(35)), (p(116), p(48))], fill=BLUSH, outline=OUT)
        d.polygon([(p(104), p(42)), (p(96), p(34)), (p(94), p(47))], fill=BLUSH, outline=OUT)
        d.ellipse([p(101), p(38), p(108), p(45)], fill=cloth2, outline=OUT, width=p(1.4))

    # 发丝高光
    d.arc([p(58), p(42), p(102), p(78)], 200, 340, fill=(255, 255, 255, 50), width=p(3))

    # 五官
    ey = 76 + dy
    mx = 80
    my = 94 + dy

    if expr == "happy":
        for x in (69, 91):
            d.line([(p(x - 6), p(ey)), (p(x), p(ey - 5)), (p(x + 6), p(ey))],
                   fill=INK, width=p(2.8), joint="curve")
        d.line([(p(73), p(my - 1)), (p(80), p(my + 5)), (p(87), p(my - 1))],
               fill=INK, width=p(2.6), joint="curve")
    elif expr == "sad":
        for x in (69, 91):
            d.ellipse([p(x - 3), p(ey - 3.5), p(x + 3), p(ey + 3.5)], fill=INK)
            d.line([(p(x - 7), p(ey - 8)), (p(x + 6), p(ey - 5))], fill=INK, width=p(2))
        d.line([(p(74), p(my + 3)), (p(80), p(my - 2)), (p(86), p(my + 3))],
               fill=INK, width=p(2.4), joint="curve")
    elif expr == "shy":
        for x in (69, 91):
            d.ellipse([p(x - 3), p(ey - 3.5), p(x + 3), p(ey + 3.5)], fill=INK)
        d.ellipse([p(56), p(ey + 7), p(66), p(ey + 12)], fill=BLUSH)
        d.ellipse([p(94), p(ey + 7), p(104), p(ey + 12)], fill=BLUSH)
        d.line([(p(76), p(my)), (p(80), p(my + 3)), (p(84), p(my))],
               fill=INK, width=p(2.2), joint="curve")
    elif expr == "surprised":
        for x in (69, 91):
            d.ellipse([p(x - 4.5), p(ey - 5), p(x + 4.5), p(ey + 6)], fill=INK)
            d.ellipse([p(x - 1.8), p(ey - 3.4), p(x + 1), p(ey - 1)], fill=CREAM)
        d.ellipse([p(76), p(my - 1), p(84), p(my + 7)], outline=INK, width=p(2.4))
    else:
        for x in (69, 91):
            d.ellipse([p(x - 3.2), p(ey - 4), p(x + 3.2), p(ey + 4)], fill=INK)
            d.ellipse([p(x - 1.4), p(ey - 2.4), p(x + 0.6), p(ey - 0.4)], fill=CREAM)
        d.line([(p(75), p(my)), (p(85), p(my))], fill=INK, width=p(2.2))

    # 纸纹
    for _ in range(14):
        x = random.uniform(56, 104)
        y = random.uniform(50, 136)
        d.point((p(x), p(y)), fill=(120, 90, 60, random.randint(6, 16)))

    return img.resize((CELL, CELL), Image.LANCZOS)


def make_pack(folder: str, name: str, palette: dict, keywords: list[str], prompt: str, root: Path):
    sheet = Image.new("RGBA", (CELL * COLS, CELL * ROWS), (0, 0, 0, 0))
    layout = [
        [("idle0", "neutral"), ("idle1", "neutral"), ("walk0", "neutral"),
         ("walk1", "neutral"), ("wave", "happy")],
        [("idle0", "happy"), ("idle0", "sad"), ("idle0", "shy"),
         ("idle0", "surprised"), ("idle0", "neutral")],
    ]
    for r, row in enumerate(layout):
        for c, (action, expr) in enumerate(row):
            sheet.paste(draw_person(action, expr, palette), (c * CELL, r * CELL))

    out = root / folder
    out.mkdir(parents=True, exist_ok=True)
    sheet.save(out / "sheet.png")
    import json
    meta = {
        "type": "sprite",
        "name": name,
        "version": 2,
        "keywords": keywords,
        "prompt": prompt,
        "sheet": "sheet.png",
        "frame": {"w": CELL, "h": CELL},
        "columns": COLS,
        "rows": ROWS,
        "designHeight": 220,
        "anchor": {"x": 0.5, "y": 0.94},
        "mirrorForSide": True,
        "default": "待机",
        "clips": {
            "待机": {"label": "待机", "category": "action", "role": "idle", "row": 0, "frames": [0, 1], "fps": 2},
            "走路": {"label": "走路", "category": "action", "role": "walk", "row": 0, "frames": [2, 3], "fps": 8},
            "挥手": {"label": "挥手", "category": "action", "role": "wave", "row": 0, "frames": [4], "fps": 1},
            "开心": {"label": "开心", "category": "expression", "role": "happy", "row": 1, "frames": [0], "fps": 1},
            "难过": {"label": "难过", "category": "expression", "role": "sad", "row": 1, "frames": [1], "fps": 1},
            "害羞": {"label": "害羞", "category": "expression", "role": "shy", "row": 1, "frames": [2], "fps": 1},
            "惊讶": {"label": "惊讶", "category": "expression", "role": "surprised", "row": 1, "frames": [3], "fps": 1},
            "平静": {"label": "平静", "category": "expression", "role": "neutral", "row": 1, "frames": [4], "fps": 1},
        },
    }
    (out / "character.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("wrote", out)


def main():
    root = Path(__file__).resolve().parent.parent / "engine" / "characters"
    make_pack(
        "paper-girl", "纸片女孩",
        {"kind": "girl", "hair": (58, 42, 42, 255), "cloth": (232, 154, 160, 255),
         "cloth2": (201, 111, 123, 255), "shoes": (74, 53, 43, 255)},
        ["她", "女孩", "姑娘", "女生"],
        "paper cutout chibi girl, black bob hair, pink dress, big eyes, blush, flat colors, thick outline, transparent background, idle walk wave happy sad shy surprised expression sheet",
        root,
    )
    make_pack(
        "paper-boy", "纸片男孩",
        {"kind": "boy", "hair": (42, 38, 46, 255), "cloth": (95, 134, 160, 255),
         "cloth2": (58, 74, 90, 255), "shoes": (52, 46, 44, 255)},
        ["他", "男孩", "少年", "男生"],
        "paper cutout chibi boy, short black hair, blue shirt, dark pants, big eyes, flat colors, thick outline, transparent background, idle walk wave happy sad shy surprised expression sheet",
        root,
    )


if __name__ == "__main__":
    main()
