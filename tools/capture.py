# -*- coding: utf-8 -*-
"""
capture.py — 用 Chrome DevTools Protocol 逐帧抓取 Canvas 画面。

为什么不用录屏：录屏会掉帧、受机器负载影响；逐帧抓取是确定性的，
同一份数据每次导出的帧完全一致，适合反复微调。

用法：
    python tools/capture.py --page engine/index.html --out frames --fps 30
    python tools/capture.py --page engine/index.html --out frames --duration 30
    python tools/capture.py --page engine/index.html --out frames --start 60 --duration 10

依赖：Chrome / Edge 浏览器 + websocket-client（pip install websocket-client）
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path


# 让 Windows 终端正常显示中文（setup.bat 已 chcp 65001，这里兜底）
try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetConsoleOutputCP(65001)
except Exception:  # noqa: BLE001
    pass


def find_chrome(explicit: str | None) -> str:
    if explicit:
        p = Path(explicit)
        if p.exists():
            return str(p)
        raise SystemExit(f"[X] 找不到浏览器：{explicit}")

    env = os.environ.get("CHROME")
    if env and Path(env).exists():
        return env

    names = ["chrome", "google-chrome", "chromium", "chromium-browser", "msedge"]
    for n in names:
        p = shutil.which(n)
        if p:
            return p

    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/usr/bin/google-chrome",
        "/usr/bin/chromium",
    ]
    for c in candidates:
        if Path(c).exists():
            return c

    raise SystemExit(
        "[X] 没找到 Chrome / Edge。\n"
        "    请安装 Chrome，或用 --chrome 指定路径：\n"
        '    python tools/capture.py --chrome "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe" ...'
    )


def http_json(url: str, timeout: float = 2.0):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def wait_target(port: int, page_name: str, tries: int = 80):
    last_err = None
    for _ in range(tries):
        try:
            data = http_json(f"http://127.0.0.1:{port}/json/list")
            pages = [t for t in data if t.get("type") == "page"]
            for t in pages:
                if page_name and page_name in t.get("url", ""):
                    return t
            if pages:
                return pages[0]
        except Exception as e:  # noqa: BLE001
            last_err = e
        time.sleep(0.5)
    raise SystemExit(f"[X] 等不到浏览器页面（port={port}）：{last_err}")


class CDP:
    def __init__(self, ws_url: str):
        import websocket  # 延迟导入，报错时给出更友好的提示

        self.ws = websocket.create_connection(ws_url, timeout=60, suppress_origin=True)
        self._id = 0

    def cmd(self, method: str, params: dict | None = None):
        self._id += 1
        self.ws.send(json.dumps({"id": self._id, "method": method, "params": params or {}}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get("id") == self._id:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    def eval(self, expr: str):
        r = self.cmd("Runtime.evaluate", {"expression": expr, "returnByValue": True})
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"])
        return r.get("result", {}).get("value")

    def close(self):
        try:
            self.ws.close()
        except Exception:  # noqa: BLE001
            pass


def main() -> int:
    ap = argparse.ArgumentParser(description="逐帧抓取 ToastCrab MV 预览页")
    ap.add_argument("--page", default="engine/index.html", help="预览页路径（默认 engine/index.html）")
    ap.add_argument("--out", default="frames", help="输出帧目录（默认 frames）")
    ap.add_argument("--fps", type=int, default=30, help="帧率（默认 30）")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--start", type=float, default=0.0, help="起始秒（默认 0）")
    ap.add_argument("--duration", type=float, default=0.0, help="渲染时长秒；0 = 读取数据里的总时长")
    ap.add_argument("--quality", type=int, default=92, help="JPEG 质量 1-100（默认 92）")
    ap.add_argument("--chrome", default=None, help="Chrome / Edge 可执行文件路径")
    ap.add_argument("--port", type=int, default=9224)
    ap.add_argument("--keep", action="store_true", help="保留输出目录里已有的帧")
    ap.add_argument("--profile", default=None, help="自定义浏览器 profile 目录")
    args = ap.parse_args()

    page = Path(args.page).resolve()
    if not page.exists():
        raise SystemExit(f"[X] 找不到页面：{page}")
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)

    if not args.keep:
        for f in out.glob("f*.jpg"):
            f.unlink()

    chrome = find_chrome(args.chrome)
    profile = Path(args.profile).resolve() if args.profile else Path(
        os.path.join(os.environ.get("TEMP", "/tmp"), f"toastcrab_cdp_{os.getpid()}")
    )
    profile.mkdir(parents=True, exist_ok=True)

    page_url = page.as_uri() + "?capture=1"
    proc = subprocess.Popen(
        [
            chrome,
            "--headless=new",
            f"--remote-debugging-port={args.port}",
            f"--user-data-dir={profile}",
            "--no-first-run",
            "--no-default-browser-check",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--window-size={args.width},{args.height}",
            "--force-device-scale-factor=1",
            page_url,
        ],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cdp = None
    try:
        target = wait_target(args.port, page.name)
        cdp = CDP(target["webSocketDebuggerUrl"])
        cdp.cmd("Page.enable")
        cdp.cmd("Runtime.enable")
        cdp.cmd(
            "Emulation.setDeviceMetricsOverride",
            {"width": args.width, "height": args.height, "deviceScaleFactor": 1, "mobile": False},
        )

        for _ in range(120):
            if cdp.eval("window.READY === true"):
                break
            time.sleep(0.5)
        else:
            raise SystemExit("[X] 页面没有就绪：检查控制台报错，或确认 index.html 已加载 render.js")

        total = args.duration or float(cdp.eval("FRAMES[FRAMES.length-1].end") or 0)
        if total <= 0:
            raise SystemExit("[X] 读取不到总时长，请用 --duration 指定")
        start = max(0.0, args.start)
        end = min(total, start + args.duration) if args.duration else total
        n = max(1, int(round((end - start) * args.fps)))

        print(f"[i] 页面：{page.name}")
        print(f"[i] 区间：{start:.2f}s – {end:.2f}s · {args.fps}fps · {n} 帧")
        print(f"[i] 输出：{out}")

        t0 = time.time()
        for i in range(n):
            t = start + i / args.fps
            cdp.eval(f"renderAt({t:.6f}); true")
            shot = cdp.cmd(
                "Page.captureScreenshot",
                {
                    "format": "jpeg",
                    "quality": args.quality,
                    "clip": {"x": 0, "y": 0, "width": args.width, "height": args.height, "scale": 1},
                    "fromSurface": True,
                },
            )
            (out / f"f{i:05d}.jpg").write_bytes(base64.b64decode(shot["data"]))
            if i % 60 == 0 or i == n - 1:
                el = time.time() - t0
                eta = el / (i + 1) * (n - i - 1)
                print(f"    {i + 1}/{n}  t={t:.2f}s  {el / 60:.1f}min  ETA {eta / 60:.1f}min", flush=True)

        print(f"[OK] 完成 {n} 帧，用时 {(time.time() - t0) / 60:.1f} 分钟")
        return 0
    finally:
        if cdp:
            cdp.close()
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:  # noqa: BLE001
            proc.kill()


if __name__ == "__main__":
    sys.exit(main())
