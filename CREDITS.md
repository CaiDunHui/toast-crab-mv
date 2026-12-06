# Credits / 第三方依赖与素材

本仓库不包含任何歌曲、MV 成片或真实歌词。

## 原创内容

| 内容 | 作者 | 协议 |
|---|---|---|
| ToastCrab MV 代码、文档 | 蔡盾辉 | MIT |
| 角色「橘色吐司蟹」 | 蔡盾辉 | MIT |
| `engine/data/demo.js` 示例数据 | 蔡盾辉 | MIT |
| `docs/images/*` 演示截图 | 蔡盾辉 | MIT |
| `engine/characters/ai-*`、`engine/scenes/*` AI 示例素材 | 蔡盾辉（本地 ComfyUI 生成） | MIT |

## 运行时依赖

| 依赖 | 用途 | 协议 | 链接 |
|---|---|---|---|
| Canvas 2D API | 画面绘制 | 浏览器标准 | — |
| Chrome / Edge | 预览与逐帧抓取 | proprietary（仅调用，不分发） | — |
| websocket-client | CDP 通信 | Apache-2.0 | https://github.com/websocket-client/websocket-client |
| librosa（可选） | 音频分析 | ISC | https://github.com/librosa/librosa |
| numpy / scipy（scipy 可选） | 数值计算 | BSD-3-Clause | https://numpy.org / https://scipy.org |
| soundfile（可选） | 音频读写 | BSD-3-Clause | https://github.com/bastibe/python-soundfile |
| faster-whisper（可选） | 本地歌词识别 | MIT | https://github.com/SYSTRAN/faster-whisper |
| CTranslate2（可选） | 推理后端 | MIT | https://github.com/OpenNMT/CTranslate2 |
| OpenAI Whisper 模型（可选） | 语音识别权重 | MIT（以官方 model card 为准） | https://github.com/openai/whisper |
| ComfyUI（可选，不捆绑） | 本地素材生成 | GPL-3.0 | https://github.com/comfyanonymous/ComfyUI |
| Anima Turbo（可选，不捆绑） | 示例 AI 素材生成模型 | 以模型主页为准 | https://huggingface.co/circlestone-labs/Anima |
| ffmpeg | 编码 / 响度分析 | LGPL-2.1+ / GPL（取决于构建） | https://ffmpeg.org |
| Pillow | 抽帧拼图 | HPND | https://python-pillow.org |

> ffmpeg 不由本仓库分发；请用户自行安装。若将来打包二进制，需另行遵守 LGPL/GPL。
> Whisper / ComfyUI / Anima 模型都不提交到 Git；Whisper 首次识别时下载到本地 `models/`，ComfyUI 模型由用户自己的 ComfyUI 管理。
> AI 示例素材是本地生成结果，不代表模型方的授权；商用请自行确认模型协议。

## 字体

界面与字幕使用系统字体（Microsoft YaHei / PingFang SC / KaiTi）的字体名，
**不附带、不分发字体文件**。

## 音乐与歌词

- 示例数据为原创占位文本。
- 用户使用的音乐、歌词版权归各自作者所有；本项目不提供、不附带。
