# -*- coding: utf-8 -*-
"""
ai_character.py — 用本地 ComfyUI 生成角色动作/表情单帧，打包成角色包。

用法（先在你自己的 ComfyUI 目录启动 start_comfyui.bat，默认 http://127.0.0.1:8188）：
  python tools/ai_character.py --id ai-girl --name "AI 女孩" \
    --kind girl --keywords "她,女孩,姑娘" --seed 777

  python tools/ai_character.py --id ai-boy --name "AI 男孩" \
    --kind boy --keywords "他,男孩,少年" --seed 778

每个表情/动作生成一张 768×1024 图，自动去白底、裁切、对齐到统一画布，
然后写 character.json（files 模式，一帧一个文件）。
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import types
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from ai_assets import comfyui_image  # noqa: E402

BASE = {
    "girl": (
        "flat vector illustration, cute chibi girl, black bob hair with a small pink bow, "
        "pink dress, big eyes, blush, full body from head to toe, entire figure visible, "
        "feet visible, standing, wide shot, empty space around the character, "
        "isolated on pure white background, no text, no shadow, 2D paper cutout character, "
        "clear outline, single character, front view only, original character design"
    ),
    "boy": (
        "flat vector illustration, cute chibi boy, short black hair, blue shirt, dark pants, "
        "big eyes, full body from head to toe, entire figure visible, feet visible, standing, "
        "wide shot, empty space around the character, isolated on pure white background, "
        "no text, no shadow, 2D paper cutout character, clear outline, single character, "
        "front view only, original character design, simple flat shapes, thick clean outline"
    ),
}

NEGATIVE = (
    "close-up, portrait, cropped, cut off, background, scenery, multiple characters, "
    "text, watermark, logo, signature, stock photo, stock vector, sample, freepik, "
    "multiple views, character sheet multiple angles, duplicate, side view, back view, "
    "3d, photorealistic, realistic, shadow, gradients"
)

POSES = [
    # file, label, category, role, pose text
    ("idle", "待机", "action", "idle", "neutral expression, arms down"),
    ("walk", "走路", "action", "walk", "walking, one leg forward, arms swinging, neutral expression"),
    ("wave", "挥手", "action", "wave", "happy smiling, one hand waving"),
    ("hug", "抱抱", "action", "hug", "arms open for a hug, happy smiling"),
    ("happy", "开心", "expression", "happy", "happy smiling, arms up, joyful"),
    ("sad", "难过", "expression", "sad", "sad crying, tears, head slightly down"),
    ("shy", "害羞", "expression", "shy", "shy, blushing, hands together"),
    ("surprised", "惊讶", "expression", "surprised", "surprised, mouth open, hands up"),
    ("neutral", "平静", "expression", "neutral", "calm neutral expression, arms down"),
]


def cutout(img_bytes: bytes, width: int = 512, height: int = 640, pad: int = 8) -> Image.Image:
    import io
    src = Image.open(io.BytesIO(img_bytes)).convert("RGB")
    a = np.asarray(src).astype(np.int16)
    mx = a.max(axis=2)
    mn = a.min(axis=2)
    # 纯白背景 + 浅灰阴影，只移除与画布边缘连通的区域
    mask = ((mn > 228) & ((mx - mn) < 18)) | ((mn > 190) & ((mx - mn) < 10))
    lab, _ = ndimage.label(mask)
    edge_labels = set(lab[0, :]) | set(lab[-1, :]) | set(lab[:, 0]) | set(lab[:, -1])
    bg = np.isin(lab, list(edge_labels)) & mask
    alpha = np.where(bg, 0, 255).astype(np.uint8)
    out = Image.fromarray(np.dstack([a.astype(np.uint8), alpha]))
    out = out.crop(out.getbbox())
    scale = min((width - 2 * pad) / out.width, (height - 2 * pad) / out.height)
    out = out.resize((max(1, int(out.width * scale)), max(1, int(out.height * scale))),
                     Image.LANCZOS)
    canvas = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    canvas.paste(out, ((width - out.width) // 2, height - out.height - pad), out)
    return canvas


def main() -> int:
    ap = argparse.ArgumentParser(description="用 ComfyUI 生成角色动作/表情角色包")
    ap.add_argument("--id", required=True, help="角色包目录名，如 ai-girl")
    ap.add_argument("--name", default=None, help="角色名")
    ap.add_argument("--kind", choices=["girl", "boy"], default="girl")
    ap.add_argument("--description", default=None, help="覆盖默认角色描述")
    ap.add_argument("--keywords", default="", help="逗号分隔的歌词关键词")
    ap.add_argument("--seed", type=int, default=777)
    ap.add_argument("--width", type=int, default=768)
    ap.add_argument("--height", type=int, default=1024)
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--cfg", type=float, default=1.0)
    ap.add_argument("--sampler", default="euler")
    ap.add_argument("--scheduler", default="simple")
    ap.add_argument("--comfy-server", default="http://127.0.0.1:8188")
    ap.add_argument("--comfy-unet", default="anima-turbo-v1.1.safetensors")
    ap.add_argument("--comfy-clip", default="qwen_3_06b_base.safetensors")
    ap.add_argument("--comfy-clip-type", default="stable_diffusion")
    ap.add_argument("--comfy-vae", default="qwen_image_vae.safetensors")
    ap.add_argument("--no-skip", action="store_true", help="已有图片也重新生成")
    args = ap.parse_args()

    outdir = ROOT / "engine" / "characters" / args.id
    outdir.mkdir(parents=True, exist_ok=True)
    base = args.description or BASE[args.kind]
    name = args.name or args.id

    comfy_args = types.SimpleNamespace(
        comfy_server=args.comfy_server,
        comfy_unet=args.comfy_unet,
        comfy_clip=args.comfy_clip,
        comfy_clip_type=args.comfy_clip_type,
        comfy_vae=args.comfy_vae,
        negative=NEGATIVE,
        seed=args.seed,
        steps=args.steps,
        cfg=args.cfg,
        sampler=args.sampler,
        scheduler=args.scheduler,
    )

    for file, label, category, role, pose in POSES:
        out = outdir / f"{file}.png"
        if out.exists() and not args.no_skip:
            print("[=] 已存在", out.name, flush=True)
            continue
        prompt = f"{base}, {pose}"
        print(f"[i] 生成 {label} ({file})…", flush=True)
        try:
            raw = comfyui_image(prompt, args.width, args.height, comfy_args)
            img = cutout(raw)
            img.save(out)
            print("[OK]", out.name, img.size, flush=True)
        except Exception as e:  # noqa: BLE001
            print("[!] 失败", file, e, flush=True)
            time.sleep(2)

    clips = {}
    for file, label, category, role, _ in POSES:
        if (outdir / f"{file}.png").exists():
            clips[label] = {
                "label": label,
                "category": category,
                "role": role,
                "files": [f"{file}.png"],
                "fps": 1,
            }

    meta = {
        "type": "sprite",
        "name": name,
        "version": 2,
        "keywords": [k.strip() for k in args.keywords.split(",") if k.strip()],
        "prompt": base,
        "designHeight": 230,
        "anchor": {"x": 0.5, "y": 0.96},
        "mirrorForSide": True,
        "default": "待机" if "待机" in clips else next(iter(clips), ""),
        "clips": clips,
    }
    (outdir / "character.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[OK] 角色包：", outdir, "clips:", len(clips))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
