# assets · 你自己的素材

这个目录默认是空的，`.gitignore` 会忽略里面的音频和视频，**不会被提交到 GitHub**。

## 放什么

```
assets/
├── audio/
│   └── song.mp3        # 你的歌
├── images/             # 可选：封面、照片素材
└── lyrics.srt          # 可选：歌词（也可以放 samples/ 里）
```

## 版权提醒

- 只用你拥有版权、已获授权、或明确可商用的音乐。
- 不要把音乐、MV 成片、完整歌词提交到公开仓库。
- 本项目不附带任何歌曲；示例数据 `engine/data/demo.js` 是原创占位内容。

## 支持的格式

- 音频：mp3 / wav / flac / m4a / aac
- 歌词：srt（UTF-8 编码）

## 没有 SRT 怎么办

运行：

```bash
python tools/transcribe.py assets/audio/song.mp3 out/lyrics.json out/lyrics.srt medium
```

首次会下载 Whisper 模型到仓库根目录的 `models/`（约 1 GB，不进 Git）。
