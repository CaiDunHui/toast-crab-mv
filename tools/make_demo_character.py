# -*- coding: utf-8 -*-
"""
make_demo_character.py — 生成示例角色包 engine/characters/demo-blob/sheet.png。

角色包格式见 docs/07-角色包.md。这个脚本只是示例，用户可以用任何绘图工具
或 AI 生图工具做自己的精灵图，不需要运行它。
"""
from __future__ import annotations

import math
import random
from pathlib import Path

from PIL import Image, ImageDraw

CELL = 160          # 单帧逻辑尺寸
S = 2               # 超采样倍数
COLS, ROWS = 5, 3

BODY = (244, 227, 195, 255)
BODY_DARK = (226, 203, 164, 255)
OUT = (91, 67, 50, 255)
INK = (43, 28, 20, 255)
CREAM = (255, 248, 236, 255)
SCARF = (217, 119, 63, 255)
SCARF_DARK = (176, 84, 46, 255)
BLUSH = (232, 154, 156, 255)
GOLD = (242, 193, 78, 255)
PHOTO = (201, 111, 123, 255)
TEAL = (61, 122, 116, 255)

random.seed(7)


def p(v):
    return int(round(v * S))


def draw_char(action: str, expr: str) -> Image.Image:
    cell = Image.new("RGBA", (CELL * S, CELL * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(cell)

    dy = 0
    if action == "jump":
        dy = -14
    elif action == "sit":
        dy = 8
    elif action == "idle1":
        dy = 2

    # 影子
    sw = 26 if action == "jump" else 36
    d.ellipse([p(80 - sw), p(142), p(80 + sw), p(150)],
              fill=(90, 58, 34, 40 if action != "jump" else 22))

    # 腿 / 脚
    leg = OUT
    if action in ("walk0", "walk1"):
        fwd = -1 if action == "walk0" else 1
        d.line([(p(68), p(132)), (p(68 + fwd * 10), p(144))], fill=leg, width=p(5))
        d.line([(p(92), p(132)), (p(92 - fwd * 10), p(144))], fill=leg, width=p(5))
        d.ellipse([p(58 + fwd * 10 - 8), p(140), p(58 + fwd * 10 + 10), p(150)], fill=OUT)
        d.ellipse([p(82 - fwd * 10 - 8), p(140), p(82 - fwd * 10 + 10), p(150)], fill=OUT)
    elif action == "jump":
        d.ellipse([p(48), p(124 + dy), p(70), p(136 + dy)], fill=OUT)
        d.ellipse([p(90), p(124 + dy), p(112), p(136 + dy)], fill=OUT)
    elif action == "sit":
        d.line([(p(58), p(136)), (p(44), p(146))], fill=leg, width=p(5))
        d.line([(p(102), p(136)), (p(116), p(146))], fill=leg, width=p(5))
        d.ellipse([p(34), p(142), p(56), p(152)], fill=OUT)
        d.ellipse([p(104), p(142), p(126), p(152)], fill=OUT)
    else:
        d.line([(p(68), p(132)), (p(66), p(144))], fill=leg, width=p(5))
        d.line([(p(92), p(132)), (p(94), p(144))], fill=leg, width=p(5))
        d.ellipse([p(56), p(140), p(78), p(150)], fill=OUT)
        d.ellipse([p(82), p(140), p(104), p(150)], fill=OUT)

    # 手臂（画在身体后面）
    def arm(x0, y0, x1, y1):
        d.line([(p(x0), p(y0)), (p(x1), p(y1))], fill=OUT, width=p(6))
        d.ellipse([p(x1 - 6), p(y1 - 6), p(x1 + 6), p(y1 + 6)], fill=BODY, outline=OUT, width=p(2.5))

    if action == "jump":
        arm(44, 100 + dy, 22, 74 + dy)
        arm(116, 100 + dy, 138, 74 + dy)
    elif action == "wave0":
        arm(42, 106 + dy, 30, 126 + dy)
        arm(118, 102 + dy, 138, 70 + dy)
    elif action == "wave1":
        arm(42, 106 + dy, 30, 126 + dy)
        arm(118, 102 + dy, 150, 82 + dy)
    elif action == "hold":
        arm(42, 110 + dy, 64, 120 + dy)
        arm(118, 110 + dy, 96, 120 + dy)
    elif action == "hug":
        arm(42, 110 + dy, 68, 104 + dy)
        arm(118, 110 + dy, 92, 104 + dy)
    elif action in ("walk0", "walk1"):
        fwd = -1 if action == "walk0" else 1
        arm(42, 108 + dy, 28 + fwd * 6, 124 + dy)
        arm(118, 108 + dy, 132 - fwd * 6, 96 + dy)
    else:
        arm(42, 108 + dy, 32, 126 + dy)
        arm(118, 108 + dy, 128, 126 + dy)

    # 身体
    d.rounded_rectangle([p(38), p(62 + dy), p(122), p(140 + dy)], radius=p(30),
                        fill=BODY, outline=OUT, width=p(3.2))
    # 纸纹
    for _ in range(26):
        x = random.uniform(48, 112)
        y = random.uniform(72 + dy, 132 + dy)
        a = random.randint(8, 20)
        d.ellipse([p(x), p(y), p(x + 1.4), p(y + 1.4)], fill=(120, 90, 60, a))

    # 围巾（放在身体下缘，避免挡住脸）
    d.rounded_rectangle([p(46), p(120 + dy), p(114), p(131 + dy)], radius=p(5),
                        fill=SCARF, outline=SCARF_DARK, width=p(2))
    d.polygon([(p(100), p(127 + dy)), (p(118), p(145 + dy)), (p(106), p(147 + dy)),
               (p(94), p(130 + dy))], fill=SCARF)

    # 脸
    eye_y = 92 + dy
    mouth_y = 114 + dy
    ex = expr or "neutral"

    if ex == "happy":
        for x in (64, 96):
            d.line([(p(x - 7), p(eye_y)), (p(x), p(eye_y - 5)), (p(x + 7), p(eye_y))],
                   fill=INK, width=p(3), joint="curve")
        d.line([(p(72), p(mouth_y)), (p(80), p(mouth_y + 6)), (p(88), p(mouth_y))],
               fill=INK, width=p(3), joint="curve")
    elif ex == "sad":
        for x in (64, 96):
            d.ellipse([p(x - 3.4), p(eye_y - 3.4), p(x + 3.4), p(eye_y + 3.4)], fill=INK)
            d.line([(p(x - 8), p(eye_y - 9)), (p(x + 7), p(eye_y - 6))], fill=INK, width=p(2.4))
        d.line([(p(72), p(mouth_y + 4)), (p(80), p(mouth_y - 3)), (p(88), p(mouth_y + 4))],
               fill=INK, width=p(3), joint="curve")
    elif ex == "shy":
        for x in (64, 96):
            d.ellipse([p(x - 3.4), p(eye_y - 3.4), p(x + 3.4), p(eye_y + 3.4)], fill=INK)
        d.ellipse([p(46), p(eye_y + 6), p(58), p(eye_y + 12)], fill=BLUSH)
        d.ellipse([p(102), p(eye_y + 6), p(114), p(eye_y + 12)], fill=BLUSH)
        d.line([(p(75), p(mouth_y)), (p(80), p(mouth_y + 4)), (p(85), p(mouth_y))],
               fill=INK, width=p(2.6), joint="curve")
    elif ex == "surprised":
        for x in (64, 96):
            d.ellipse([p(x - 5), p(eye_y - 6), p(x + 5), p(eye_y + 6)], fill=INK)
            d.ellipse([p(x - 2), p(eye_y - 4), p(x + 1), p(eye_y - 1)], fill=CREAM)
        d.ellipse([p(74), p(mouth_y - 2), p(86), p(mouth_y + 10)], outline=INK, width=p(3))
    else:
        for x in (64, 96):
            d.ellipse([p(x - 3.6), p(eye_y - 4.2), p(x + 3.6), p(eye_y + 4.2)], fill=INK)
            d.ellipse([p(x - 1.6), p(eye_y - 2.6), p(x + 0.4), p(eye_y - 0.6)], fill=CREAM)
        d.line([(p(74), p(mouth_y)), (p(86), p(mouth_y))], fill=INK, width=p(2.8))

    # 道具
    if action == "hold":
        d.rounded_rectangle([p(64), p(110), p(96), p(134)], radius=p(2),
                            fill=CREAM, outline=OUT, width=p(2.4))
        d.rectangle([p(68), p(114), p(92), p(124)], fill=PHOTO)
        d.rectangle([p(68), p(124), p(92), p(130)], fill=TEAL)
    elif action == "hug":
        pts = []
        for i in range(40):
            t = i / 40 * 6.28318
            x = 16 * (math.sin(t) ** 3)
            y = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
            pts.append((p(80 + x * 1.1), p(104 + y * 1.1)))
        d.polygon(pts, fill=BLUSH, outline=OUT)

    return cell.resize((CELL, CELL), Image.LANCZOS)


def main():
    sheet = Image.new("RGBA", (CELL * COLS, CELL * ROWS), (0, 0, 0, 0))
    layout = [
        [("idle0", "neutral"), ("idle1", "neutral"), ("walk0", "neutral"),
         ("walk1", "neutral"), ("jump", "neutral")],
        [("wave0", "happy"), ("wave1", "happy"), ("hold", "neutral"),
         ("hug", "happy"), ("sit", "neutral")],
        [("idle0", "happy"), ("idle0", "sad"), ("idle0", "shy"),
         ("idle0", "surprised"), ("idle0", "neutral")],
    ]
    for r, row in enumerate(layout):
        for c, (action, expr) in enumerate(row):
            sheet.paste(draw_char(action, expr), (c * CELL, r * CELL))

    out = Path(__file__).resolve().parent.parent / "engine" / "characters" / "demo-blob" / "sheet.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print("wrote", out, sheet.size)


if __name__ == "__main__":
    main()
