# ToastCrab MV · 纸片 MV 工坊

> 一首歌 + 一份歌词，在本地生成一支可以调参数的 2D 纸艺 MV。
> 不需要显卡、不需要剪辑软件，浏览器里就能预览，双击脚本就能出片。

[![status](https://img.shields.io/badge/status-v0.5%20%E9%9F%B3%E9%A2%91%E4%BC%98%E5%85%88-brightgreen)]()
[![platform](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-blue)]()
[![license](https://img.shields.io/badge/license-MIT-green)]()

---

## 效果预览

![编辑器](docs/images/editor.png)

| 海边双人 | 摩天轮烟花 |
|---|---|
| ![海边双人](docs/images/demo-seaside.jpg) | ![摩天轮](docs/images/demo-ferris.jpg) |

> 示例画面使用原创 demo 数据和无版权测试曲，不包含真实歌曲或歌词。

## 这是什么

ToastCrab MV 把「做 MV」拆成三步，每一步都可以用参数控制：

1. **听懂歌** —— 自动转写歌词、检测 BPM / 节拍 / 段落，生成时间轴。
2. **排分镜** —— 按歌词逐句切镜头，自动匹配场景、角色动作、运镜和转场。
3. **渲成片** —— 用 Canvas 统一绘制场景 + 角色 + 道具，逐帧抓取，ffmpeg 编码成 MP4。

所有画面都是**代码画出来的**（纸艺拼贴风），不是 AI 生图，所以：

- 不需要显卡，普通笔记本就能跑；
- 同一套参数每次渲染结果一致，方便反复微调；
- 仓库很小，风格、角色、场景都能改。

## 适合谁

- 想给自己的歌做一支 MV，但不会 PR / AE 的人；
- 学生社团、毕业视频、活动背景的制作者；
- 想批量做歌词视频 / 动态海报的内容创作者；
- 想改风格、加角色、加场景的开发者。

## 现在能做什么（v0.5）

- [x] 配置驱动：分辨率 / 帧率 / 配色 / 角色色 / 运镜 / 转场 / 字幕
- [x] 音乐驱动分镜：节拍、段落、鼓点影响空镜切分、转场和运镜
- [x] 自动分镜：一句歌词一个镜头；按歌词语义选场景、表情、动作、道具（含否定和短词误伤处理）
- [x] 音频优先：只上传一首歌也能出片；不勾选 Whisper 时直接按音乐段落生成无歌词 MV，需要歌词时再本地识别
- [x] 场景包：图片背景 + keywords + prompt，歌词里的「海边 / 晚霞 / 烟花」可自动换场景
- [x] 粒子特效：爱心 / 星星 / 花瓣 / 烟花 / 闪光，按场景配置
- [x] 多角色：一个工程里放多个角色包，逐镜头换人；「她 / 他」等关键词可自动映射
- [x] 角色包：动作/表情名完全自定义，支持 ZIP 文件夹、`character.json`、精灵图
- [x] 提示词：角色包 / 场景包带 prompt；`tools/ai_assets.py` 支持本地 ComfyUI / Pollinations / OpenAI 生图
- [x] AI 角色：`tools/ai_character.py` 用 ComfyUI 批量生成动作/表情角色包
- [x] 双人同框：`crab2` 第二角色、逐镜头「同框角色」、歌词「她和他」自动双人
- [x] 画风包：参考图离线提取配色 / 纹理 / 暗角，编辑器一键应用
- [x] 顶部大歌词 / 无纸片字幕，贴近参考 MV 的效果
- [x] 可视化编辑器：上传音频 + SRT/LRC、逐句改分镜、映射编辑、实时预览、导出 MP4
- [x] 一键出片：`python tools/build.py` 走完 分析 → 分镜 → 抓帧 → 编码
- [x] 浏览器预览 + 时间轴拖动
- [x] 音频分析 / Whisper 自动识别（只上传音频时）
- [ ] 风格迁移：把参考图笔触迁移到 AI 场景
- [ ] 安装包（Tauri）与 GitHub Release

详见 [项目规划](docs/00-项目规划.md)、[可视化编辑器方案](docs/05-可视化编辑器方案.md)、[设计思路与扩展](docs/10-思路与扩展.md)、[歌词语义](docs/11-歌词语义.md)、[使用说明与建议](docs/12-使用说明与建议.md)。

> 设计原则：**纯本地运行，不依赖云服务器**；Whisper 歌词识别、ComfyUI 素材生成都是可选增强，不装也能完整出片。

## 使用手册

- **图文版（推荐，下载后双击打开）**：[docs/manual.html](docs/manual.html)
- **GitHub 直接阅读**：[docs/12-使用说明与建议.md](docs/12-使用说明与建议.md)

## 快速开始

> 完整的安装步骤见 [快速开始](docs/01-快速开始.md)。

### 方式 A：可视化编辑器（推荐）

```bash
pip install -r requirements.txt       # 核心，轻量
# 可选：音乐节拍分析（推荐）
pip install -r requirements-audio.txt
# 可选：本地 Whisper 歌词识别
pip install -r requirements-whisper.txt

python tools/server.py
# 或双击 scripts\start_editor.bat
```

浏览器打开 `http://127.0.0.1:8787`，**只上传音频也可以**：没有歌词时默认直接按音乐段落生成无歌词画面；需要歌词时勾选「本地 Whisper 识别」或在工程里点「识别歌词」。
左侧还可以导入场景包、角色包，并在「自动映射」里把「海边 / 晚霞 / 她」对应到场景和角色。
角色动作/表情想叫什么就叫什么（见 [角色包](docs/07-角色包.md)、[场景包](docs/08-场景包.md)）。内置吐司蟹只是作者自己的示例。

> 本地 Whisper 是可选依赖：`pip install -r requirements-whisper.txt`，模型首次识别时下载到 `models/`。不装也能正常生成无歌词 MV。

### 模型建议（按需装）

| 想要 | 装什么 | 体积 | 建议 |
|---|---|---|---|
| 最小可用 | 只装 `requirements.txt` | 约 20 MB | 不下载任何模型 |
| 镜头跟节拍 | `requirements-audio.txt` | 约 100 MB | 推荐 |
| 快速试歌词 | Whisper tiny | 约 75 MB | 粗，适合测流程 |
| 较好歌词 | Whisper small | 约 500 MB | 仍需人工改词 |
| 自定义角色/场景 | 本地 ComfyUI + 模型 | GB 级 | 可选，不捆绑 |

完整对比见 [使用说明与建议](docs/12-使用说明与建议.md)。

### 方式 B：命令行

```bash
# 1. 安装依赖（Windows 双击 scripts/setup.bat 也可以）
pip install -r requirements.txt

# 2. 把你的歌放进 assets/audio/，歌词放进 assets/lyrics.srt

# 3. 复制配置并修改
copy config\config.example.json config\config.json

# 4. 浏览器预览
scripts\preview.bat
```

出片：

```bash
python tools/build.py --config config/config.json
# 或双击 scripts\make_mv.bat
```

4 分半、1080p/30fps 约 **15 分钟**；低配笔记本 25–45 分钟。
耗时明细见 [可视化编辑器方案](docs/05-可视化编辑器方案.md#7-渲染耗时本机实测)。

## 目录结构

```
toast-crab-mv/
├── engine/            # 渲染引擎 + 编辑器（浏览器里跑）
│   ├── index.html     # 预览 / 抓帧页
│   ├── editor.html    # 可视化编辑器
│   ├── editor.css
│   ├── editor.js
│   ├── character.js   # 程序化角色（吐司蟹示例）
│   ├── character-packs.js  # 角色包加载 / 任意 clip / 逐帧绘制
│   ├── characters/    # 示例角色包（AI 女孩 / 男孩 / 纸片女孩 / 男孩 / 团子 / 吐司蟹）
│   ├── scene-packs.js # 场景包加载 / 图片背景
│   ├── effects.js     # 粒子特效（爱心 / 星星 / 花瓣 / 烟花）
│   ├── scenes/        # 示例场景包（海边 / 立体书 / 星夜 / 摩天轮 / 爱心 / 公园 / 城市）
│   ├── scenes.js      # 14 个内置场景 + 自定义场景调度
│   ├── render.js      # 主循环：相机 / 转场 / 字幕
│   └── data/demo.js   # 示例数据（无版权）
├── tools/             # Python 工具链
│   ├── server.py      # 本地编辑器服务（纯标准库）
│   ├── analyze.py     # BPM / 节拍 / 段落 / 能量
│   ├── transcribe.py  # Whisper 歌词自动识别
│   ├── lyrics_semantics.py # 逐句场景 / 表情 / 动作 / 道具
│   ├── storyboard.py  # 自动分镜 → mvdata.js（支持 SRT / LRC）
│   ├── capture.py     # Chrome CDP 逐帧抓取
│   ├── encode.py      # ffmpeg 编码 + 响度对齐
│   ├── build.py       # 一键编排
│   ├── make_demo_character.py  # 生成示例角色精灵图
│   ├── make_demo_people.py     # 生成 Q 版女孩 / 男孩示例
│   ├── make_demo_scene.py      # 生成海边晚霞背景
│   ├── make_demo_diorama.py    # 生成立体书舞台背景
│   ├── make_demo_scenes_extra.py # 星夜 / 摩天轮 / 爱心场景
│   ├── ai_assets.py            # 可选：用 prompt 生成场景素材（ComfyUI / Pollinations / OpenAI）
│   ├── ai_character.py         # 可选：用 ComfyUI 生成动作/表情角色包
│   ├── wrap_stage_scene.py     # 把内景图套进立体书舞台
│   └── style_from_image.py     # 参考图 → 配色 / 纹理 / 暗角
├── config/            # 参数
│   ├── config.example.json
│   └── presets/       # 风格预设
├── projects/          # 编辑器工程（音频/歌词/成片，不进 Git）
├── assets/            # 你自己的音频 / 图片（不进 Git）
├── samples/           # 示例工程
├── scripts/           # 双击脚本
└── docs/              # 中文文档
    ├── 00-项目规划.md
    ├── 01-快速开始.md
    ├── 02-参数说明.md
    ├── 03-常见问题.md
    ├── 04-引擎改造清单.md
    ├── 05-可视化编辑器方案.md
    ├── 06-GitHub-发布与协议.md
    ├── 07-角色包.md
    ├── 08-场景包.md
    ├── 09-画风包.md
    ├── 10-思路与扩展.md
    ├── 11-歌词语义.md
    ├── 12-使用说明与建议.md
    └── manual.html       # 图文用户手册（下载后双击）
```

### 运行时生成的目录（不会进 Git）

| 目录 | 谁创建 | 说明 |
|---|---|---|
| `projects/` | 编辑器上传时 | 用户工程：音频、歌词、分镜、成片 |
| `models/` | 本地 Whisper 首次识别时 | 模型权重，可选 |
| `out/` | `build.py` / 导出 | 分析 JSON、成片 |
| `frames/` | `capture.py` | 逐帧抓取的 JPG |
| `assets/video/` | 用户自己放素材时 | 只保留 `.gitkeep`，实际视频不进 Git |

这些目录在全新 clone 后可能不存在，运行对应功能时会自动创建。

## 参数能控制什么

| 类别 | 能调的东西 |
|---|---|
| 输出 | 分辨率、帧率、码率、响度对齐 |
| 风格 | 纸艺 / 像素 / 蜡笔，配色、纸纹强度、暗角；参考图一键提取画风 |
| 角色 | 多角色包、默认 / 逐镜头角色、关键词映射、任意动作/表情名 |
| 分镜 | 场景包（图片 + keywords + prompt）、默认场景、关键词映射、逐句覆盖 |
| 运镜 | 推拉幅度、视差、轻微晃动 |
| 转场 | 翻页、遮挡、纸片擦除、爆纸，时长 |
| 字幕 | 顶部 / 底部、是否纸片底、字体、字号、颜色、淡入淡出 |

字段说明见 [参数说明](docs/02-参数说明.md)。

## 版权与免责声明

- 本项目**不附带任何歌曲、MV 成片或歌词全文**。`assets/` 下的音频需要你自己提供。
- 请只使用你拥有版权、或已获授权、或可商用的音乐。
- 代码以 MIT 协议开源；角色形象、示例素材的授权见 [LICENSE](LICENSE)。
- 本项目仅用于个人学习与创作，音乐版权归原作者所有。

## License

MIT © 2026 蔡盾辉 —— 覆盖代码、文档、角色形象与示例数据。
音乐、歌词等第三方素材版权归各自作者所有，不适用本协议。
