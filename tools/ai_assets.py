# -*- coding: utf-8 -*-
"""
ai_assets.py — 用 prompt 生成场景素材（可选功能，需要联网）。

用法：
    # 只生成图片
    python tools/ai_assets.py --prompt "paper collage seaside sunset, no characters, 16:9" --out my-bg.png

    # 直接生成一个场景包（背景图 + scene.json）
    python tools/ai_assets.py \
      --prompt "paper collage starry bedroom, fairy lights, no characters, 16:9" \
      --id starry-room --name "星夜房间" --keywords "夜,星,房间" --effects stars

支持：
  --provider comfyui       （本地 ComfyUI，默认 127.0.0.1:8188，Anima Turbo）
  --provider pollinations  （默认，无需 key，有免费频率限制）
  --provider openai        （需要 OPENAI_API_KEY，调用 gpt-image-1）

本地 ComfyUI 示例（在你自己的 ComfyUI 目录启动 start_comfyui.bat 后，默认 http://127.0.0.1:8188）：
  python tools/ai_assets.py --provider comfyui \
    --prompt "flat vector paper cutout starry bedroom, no humans, 16:9" \
    --id starry-room --name "星夜房间" --keywords "夜,星" --effects stars

注意：AI 生图是可选增强，项目本身仍然可以完全离线运行。
"""
from __future__ import annotations

import argparse
import base64
import io
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def pollinations(prompt: str, width: int, height: int, seed: int) -> bytes:
    q = urllib.parse.quote(prompt)
    # 多要 40px 高度，裁掉底部的服务水印
    url = (f"https://image.pollinations.ai/prompt/{q}"
           f"?width={width}&height={height + 40}&nologo=true&seed={seed}")
    last = ""
    for attempt in range(5):
        try:
            with urllib.request.urlopen(url, timeout=180) as r:
                data = r.read()
            if len(data) > 10000:
                return data
            last = data[:300].decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            last = e.read(400).decode("utf-8", "replace")
            retry = 46
            try:
                retry = int(json.loads(last).get("error", {}).get("retryAfter", 46))
            except Exception:  # noqa: BLE001
                m = re.search(r"Retry after (\d+)s", last)
                if m:
                    retry = int(m.group(1))
            print(f"[!] 第 {attempt + 1} 次失败：{last[:160]}；等待 {retry}s", flush=True)
            time.sleep(max(5, retry))
        except Exception as e:  # noqa: BLE001
            last = str(e)
            print(f"[!] 第 {attempt + 1} 次失败：{last[:160]}", flush=True)
            time.sleep(20)
    raise SystemExit("[X] Pollinations 生成失败：" + last[:300])


def openai_image(prompt: str, width: int, height: int) -> bytes:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise SystemExit("[X] 没有 OPENAI_API_KEY；可以改用 --provider pollinations")
    body = json.dumps({
        "model": "gpt-image-1",
        "prompt": prompt,
        "size": "1536x1024",
        "n": 1,
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.openai.com/v1/images/generations",
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.loads(r.read().decode("utf-8"))
        return base64.b64decode(data["data"][0]["b64_json"])
    except urllib.error.HTTPError as e:
        raise SystemExit("[X] OpenAI 生图失败：" + e.read(600).decode("utf-8", "replace"))


def comfyui_image(prompt: str, width: int, height: int, args) -> bytes:
    server = args.comfy_server.rstrip("/")
    width = max(512, (width // 16) * 16)
    height = max(512, (height // 16) * 16)

    wf = {
        "1": {"class_type": "UNETLoader", "inputs": {
            "unet_name": args.comfy_unet, "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {
            "clip_name": args.comfy_clip, "type": args.comfy_clip_type}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": args.comfy_vae}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {
            "text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {
            "text": args.negative, "clip": ["2", 0]}},
        "6": {"class_type": "EmptyLatentImage", "inputs": {
            "width": width, "height": height, "batch_size": 1}},
        "7": {"class_type": "KSampler", "inputs": {
            "seed": args.seed, "steps": args.steps, "cfg": args.cfg,
            "sampler_name": args.sampler, "scheduler": args.scheduler,
            "denoise": 1.0,
            "model": ["1", 0], "positive": ["4", 0],
            "negative": ["5", 0], "latent_image": ["6", 0]}},
        "8": {"class_type": "VAEDecode", "inputs": {
            "samples": ["7", 0], "vae": ["3", 0]}},
        "9": {"class_type": "SaveImage", "inputs": {
            "filename_prefix": "toastcrab_ai", "images": ["8", 0]}},
    }
    body = json.dumps({"prompt": wf, "client_id": uuid.uuid4().hex}).encode("utf-8")
    req = urllib.request.Request(server + "/prompt", data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        res = json.load(urllib.request.urlopen(req, timeout=60))
    except urllib.error.URLError as e:
        raise SystemExit(
            f"[X] 连不上 ComfyUI：{server}\n"
            f"    先在你自己的 ComfyUI 目录运行 start_comfyui.bat，"
            f"或用 --comfy-server 指定地址\n    {e}")
    except urllib.error.HTTPError as e:
        raise SystemExit("[X] ComfyUI 提交失败：" + e.read(2000).decode("utf-8", "replace"))
    pid = res.get("prompt_id")
    if not pid:
        raise SystemExit("[X] ComfyUI 没有返回 prompt_id：" + str(res))

    print(f"[i] ComfyUI 任务 {pid}，等待生成…", flush=True)
    start = time.time()
    while time.time() - start < 900:
        time.sleep(2)
        try:
            hist = json.load(urllib.request.urlopen(
                server + "/history/" + pid, timeout=20))
        except Exception:  # noqa: BLE001
            continue
        if pid not in hist:
            continue
        item = hist[pid]
        status = item.get("status") or {}
        if status.get("status_str") == "error":
            raise SystemExit("[X] ComfyUI 生成失败：" +
                             json.dumps(status, ensure_ascii=False)[:1500])
        outs = item.get("outputs") or {}
        images = []
        for node in outs.values():
            images.extend(node.get("images") or [])
        if not images:
            continue
        im = images[0]
        url = server + "/view?" + urllib.parse.urlencode({
            "filename": im.get("filename", ""),
            "subfolder": im.get("subfolder", ""),
            "type": im.get("type", "output"),
        })
        return urllib.request.urlopen(url, timeout=120).read()
    raise SystemExit("[X] ComfyUI 超时（15 分钟）")


def normalize(data: bytes, width: int, height: int, crop_watermark: bool) -> bytes:
    from PIL import Image
    img = Image.open(io.BytesIO(data)).convert("RGB")
    if crop_watermark:
        # 去掉底部水印条，再等比铺满目标尺寸
        wm = min(40, max(0, img.height - 8))
        img = img.crop((0, 0, img.width, img.height - wm))
    scale = max(width / img.width, height / img.height)
    img = img.resize((max(width, int(img.width * scale)),
                      max(height, int(img.height * scale))), Image.LANCZOS)
    left = (img.width - width) // 2
    top = (img.height - height) // 2
    img = img.crop((left, top, left + width, top + height))
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def main() -> int:
    ap = argparse.ArgumentParser(description="用 prompt 生成场景素材")
    ap.add_argument("--prompt", required=True, help="生图提示词")
    ap.add_argument("--out", default=None, help="输出图片路径；给 --id 时可省略")
    ap.add_argument("--id", default=None, help="场景 id；给了会直接生成场景包")
    ap.add_argument("--name", default=None, help="场景显示名")
    ap.add_argument("--keywords", default="", help="逗号分隔的关键词，例如 海,晚霞")
    ap.add_argument("--effects", default="", help="hearts / stars / petals / fireworks / sparkles")
    ap.add_argument("--provider", choices=["pollinations", "openai", "comfyui"],
                    default="pollinations")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--no-crop", action="store_true", help="不去掉底部水印")

    ap.add_argument("--comfy-server", default="http://127.0.0.1:8188")
    ap.add_argument("--comfy-unet", default="anima-turbo-v1.1.safetensors")
    ap.add_argument("--comfy-clip", default="qwen_3_06b_base.safetensors")
    ap.add_argument("--comfy-clip-type", default="stable_diffusion")
    ap.add_argument("--comfy-vae", default="qwen_image_vae.safetensors")
    ap.add_argument("--steps", type=int, default=8)
    ap.add_argument("--cfg", type=float, default=1.0)
    ap.add_argument("--sampler", default="euler")
    ap.add_argument("--scheduler", default="simple")
    ap.add_argument("--negative", default=(
        "low quality, blurry, watermark, text, people, characters, "
        "photorealistic, 3d render, oversaturated"))
    args = ap.parse_args()

    width = max(320, min(3840, args.width))
    height = max(240, min(2160, args.height))

    print(f"[i] {args.provider} 生成中：{args.prompt[:80]}…", flush=True)
    if args.provider == "openai":
        raw = openai_image(args.prompt, width, height)
        crop = False
    elif args.provider == "comfyui":
        raw = comfyui_image(args.prompt, width, height, args)
        crop = False
    else:
        raw = pollinations(args.prompt, width, height, args.seed)
        crop = not args.no_crop
    png = normalize(raw, width, height, crop)

    if args.id:
        outdir = ROOT / "engine" / "scenes" / args.id
        outdir.mkdir(parents=True, exist_ok=True)
        out_img = Path(args.out) if args.out else outdir / "background.png"
        out_img.parent.mkdir(parents=True, exist_ok=True)
        out_img.write_bytes(png)
        meta = {
            "id": args.id,
            "name": args.name or args.id,
            "type": "image",
            "keywords": [k.strip() for k in args.keywords.split(",") if k.strip()],
            "prompt": args.prompt,
            "image": out_img.name,
            "crab": {"x": 0.5, "y": 0.82, "s": 0.30, "facing": "front"},
        }
        if args.effects:
            meta["effects"] = {"type": args.effects, "density": 14, "speed": 1.0}
        (outdir / "scene.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print("[OK] 场景包：", outdir)
        print("     在编辑器里导入这个目录，或把 scenes/%s 加进 config.scenes.packs" % args.id)
    else:
        out = Path(args.out or "ai-background.png")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(png)
        print("[OK] 图片：", out)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    sys.exit(main())
