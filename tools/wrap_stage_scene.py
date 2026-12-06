# -*- coding: utf-8 -*-
"""
wrap_stage_scene.py — 把一张 AI 生成的「内景图」套进立体书舞台，生成场景包。

适合流程：
  1. tools/ai_assets.py 生成一张平涂内景（不要画角色/文字）；
  2. 用本脚本套上模糊房间 + 舞台框；
  3. 编辑器里导入场景包，或直接把 scenes/<id> 加进工程。

用法：
  python tools/wrap_stage_scene.py --image inner.png --id starry-room \
    --name "星夜房间" --keywords "夜,星,房间" --effects stars \
    --prompt "flat vector cozy bedroom at night, no humans"

  # 如果图片本身已经是完整 16:9 背景，不需要舞台框：
  python tools/wrap_stage_scene.py --image bg.png --id my-scene --no-stage
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from make_demo_scenes_extra import wrap_stage  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="把内景图套进立体书舞台并生成场景包")
    ap.add_argument("--image", required=True, help="内景图路径")
    ap.add_argument("--id", required=True, help="场景 id")
    ap.add_argument("--name", default=None, help="场景显示名")
    ap.add_argument("--keywords", default="", help="逗号分隔的歌词关键词")
    ap.add_argument("--prompt", default="", help="生图提示词，写进 scene.json")
    ap.add_argument("--effects", default="", help="hearts/stars/petals/fireworks/sparkles")
    ap.add_argument("--no-stage", action="store_true", help="不加立体书舞台，直接作为 16:9 背景")
    ap.add_argument("--out", default=None, help="输出图片路径；默认 engine/scenes/<id>/background.png")
    args = ap.parse_args()

    src = Path(args.image)
    if not src.exists():
        raise SystemExit(f"[X] 找不到图片：{src}")
    img = Image.open(src).convert("RGB")
    if args.no_stage:
        bg = img.resize((1280, 720), Image.LANCZOS)
    else:
        bg = wrap_stage(img)

    outdir = ROOT / "engine" / "scenes" / args.id
    outdir.mkdir(parents=True, exist_ok=True)
    out_path = Path(args.out) if args.out else outdir / "background.png"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    bg.save(out_path, optimize=True)

    meta = {
        "id": args.id,
        "name": args.name or args.id,
        "type": "image",
        "keywords": [k.strip() for k in args.keywords.split(",") if k.strip()],
        "prompt": args.prompt,
        "image": out_path.name,
        "crab": {"x": 0.5, "y": 0.80, "s": 0.30, "facing": "front"},
    }
    if args.effects:
        meta["effects"] = {"type": args.effects, "density": 18, "speed": 0.8}
    (outdir / "scene.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("[OK] 场景包：", outdir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
