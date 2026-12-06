# tools · Python 工具链

按顺序执行，或用 `build.py` 一键编排。

## 0. 可视化编辑器

```bash
python tools/server.py              # 启动本地服务并打开浏览器
python tools/server.py --port 9000  # 换端口
```

服务只监听 `127.0.0.1`，负责上传、自动分镜、保存编辑和后台导出。

## 1. 音频分析

```bash
python tools/analyze.py assets/audio/song.mp3 out/analysis.json
python tools/structure.py assets/audio/song.mp3 out/analysis.json out/structure.json
```

输出：BPM、节拍点、停顿、段落边界、频段能量。

## 2. 歌词自动识别

本地 Whisper 是可选功能：只有勾选「本地 Whisper 识别」或点工程里的「识别歌词」才会调用。
也可以手动跑：

```bash
python tools/transcribe.py assets/audio/song.mp3 out/lyrics.json out/lyrics.srt small
```

- 参数 4 是模型大小：`tiny` / `base` / `small` / `medium` / `large-v3`。
- 首次运行下载模型到仓库根目录的 `models/`，默认走 `hf-mirror.com`。
- 已有 SRT 就跳过这一步；识别失败也可以生成无歌词分镜。

## 2.5 自动分镜

```bash
python tools/storyboard.py --config config/config.json
python tools/storyboard.py --config config/config.json --analysis out/analysis.json
```

- 读取 SRT / LRC 和音频分析，生成 `engine/data/mvdata.js`。
- 编辑器会额外传 `--json-out`，生成结构化数据。
- 手写分镜可用 `--storyboard samples/storyboard.example.json`。

## 3. 逐帧抓取

```bash
python tools/capture.py --page engine/index.html --out frames --fps 30
python tools/capture.py --page engine/index.html --out frames --duration 30   # 只渲 30 秒
python tools/capture.py --page engine/index.html --out frames --start 60 --duration 10
```

- 需要 Chrome / Edge。
- 输出 `frames/f00000.jpg`、`f00001.jpg`……
- 4 分钟 30fps ≈ 8000 帧，视机器 1–2 小时。

## 4. 编码

```bash
python tools/encode.py --frames frames --audio assets/audio/song.mp3 --out out/mv.mp4
python tools/encode.py --frames frames --out out/mv.mp4 --crf 20 --fps 30
```

- 默认 `--loudness match-source`，自动对齐原曲 LUFS（±0.5 LU）。
- 没有音频时导出无声视频。

## 5. 角色包

```bash
python tools/make_demo_character.py   # 生成示例精灵图 engine/characters/demo-blob/sheet.png
```

角色包 v2 支持任意动作/表情名：

- ZIP 文件夹：`actions/<动作名>/*.png`、`expressions/<表情名>/*.png`；
- ZIP + `character.json`：逐 clip 指定 `files` / `file` + `frames` / `sheet` + `row/frames`；
- 可选 `meta.json` / `roles` 把自定义名字映射到自动分镜语义。

完整格式见 `docs/07-角色包.md`。

## 6. 场景包 / AI 素材

```bash
python tools/make_demo_scene.py          # 海边晚霞
python tools/make_demo_diorama.py        # 立体书舞台
python tools/make_demo_scenes_extra.py   # 星夜 / 摩天轮 / 爱心场景

# 用 prompt 生成场景包
# 本地 ComfyUI（推荐，需要先启动 G:\ComfyUI\start_comfyui.bat）
python tools/ai_assets.py --provider comfyui \
  --prompt "flat vector paper cutout starry room, no humans, 16:9" \
  --id starry-room --name "星夜房间" --keywords "夜,星" --effects stars

# 或 Pollinations（无需 key，有频率限制）
python tools/ai_assets.py --prompt "paper collage starry room, no characters, 16:9" \
  --id starry-room --name "星夜房间" --keywords "夜,星" --effects stars

# 把 AI 内景图套进立体书舞台
python tools/wrap_stage_scene.py --image inner.png --id my-scene \
  --name "我的场景" --keywords "关键词" --effects hearts --prompt "..."

# 用 ComfyUI 生成角色动作/表情角色包
python tools/ai_character.py --id ai-girl --name "AI 女孩" \
  --kind girl --keywords "她,女孩" --seed 777

# 参考图 → 画风参数
python tools/style_from_image.py --image ref.jpg --out style.json
```

格式见 `docs/08-场景包.md`、`docs/07-角色包.md`、`docs/09-画风包.md`。

## 7. 歌词语义

`lyrics_semantics.py` 会被 `storyboard.py` 自动调用，逐句给出场景 / 表情 / 动作 / 道具。
规则、否定处理和自定义写法见 `docs/11-歌词语义.md`。

## 常见参数

| 参数 | 作用 |
|---|---|
| `--fps` | 帧率，capture 与 encode 必须一致 |
| `--duration` | 只处理一段，调试时很有用 |
| `--crf` | 画质，18–23 常用 |
| `--chrome` | 指定浏览器路径 |
| `--ffmpeg` | 指定 ffmpeg 路径 |
