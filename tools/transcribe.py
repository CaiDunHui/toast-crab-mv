import json
import os
import sys

# 国内网络优先走 HF 镜像；想用官方源可以设置 HF_ENDPOINT=https://huggingface.co
os.environ.setdefault("HF_ENDPOINT", "https://hf-mirror.com")
os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import librosa
from faster_whisper import WhisperModel

audio = sys.argv[1]
out_json = sys.argv[2]
out_srt = sys.argv[3]
model_size = sys.argv[4] if len(sys.argv) > 4 else "small"

# 用 librosa 解码成 16k 单声道数组，避免 PyAV 版本差异
try:
    audio_data, _ = librosa.load(audio, sr=16000, mono=True)
except Exception as e:  # noqa: BLE001
    raise SystemExit(f"[X] 读取音频失败：{e}")

root = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "models")
local_dir = os.path.join(root, f"faster-whisper-{model_size}")
model_arg = local_dir if os.path.exists(os.path.join(local_dir, "model.bin")) else model_size

# 镜像偶尔会返回无效的 preprocessor_config.json；补一个 Whisper 默认值
pp = os.path.join(local_dir, "preprocessor_config.json")
if os.path.exists(pp):
    try:
        json.load(open(pp, encoding="utf-8"))
    except Exception:  # noqa: BLE001
        json.dump({
            "feature_extractor_type": "WhisperFeatureExtractor",
            "feature_size": 80, "hop_length": 160, "n_fft": 400,
            "padding_side": "right", "padding_value": 0.0,
            "sampling_rate": 16000, "chunk_length": 30,
            "n_samples": 480000, "nb_max_frames": 3000,
            "return_attention_mask": False,
        }, open(pp, "w", encoding="utf-8"), indent=2)

model = WhisperModel(
    model_arg,
    device="cpu",
    compute_type="int8",
    download_root=root,
    cpu_threads=12,
)

segments, info = model.transcribe(
    audio_data,
    language="zh",
    beam_size=5,
    best_of=5,
    temperature=[0.0, 0.2, 0.4, 0.6, 0.8, 1.0],
    vad_filter=False,
    no_speech_threshold=0.6,
    word_timestamps=True,
    initial_prompt="以下是普通话歌曲的歌词，请按原歌词准确转写，保留语气词。",
    condition_on_previous_text=False,
)

segs = []
for s in segments:
    words = [
        {"start": round(w.start, 3), "end": round(w.end, 3), "word": w.word,
         "prob": round(w.probability, 3)}
        for w in (s.words or [])
    ]
    text = s.text.strip().replace("《", "").replace("》", "").strip()
    if not text:
        continue
    segs.append({
        "id": len(segs) + 1,
        "start": round(s.start, 3),
        "end": round(s.end, 3),
        "text": text,
        "avg_logprob": round(s.avg_logprob, 3),
        "no_speech_prob": round(s.no_speech_prob, 3),
        "compression_ratio": round(s.compression_ratio, 3),
        "words": words,
    })
    print(f"[{s.start:7.2f} -> {s.end:7.2f}] lp={s.avg_logprob:6.3f} nsp={s.no_speech_prob:5.3f} {s.text.strip()}")

with open(out_json, "w", encoding="utf-8") as f:
    json.dump({"language": info.language, "duration": info.duration, "segments": segs},
              f, ensure_ascii=False, indent=2)


def fmt(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def wrap(text, limit=18):
    lines, cur = [], ""
    for ch in text:
        cur += ch
        if len(cur) >= limit and ch in "，。！？、,.!? ":
            lines.append(cur.strip())
            cur = ""
    if cur.strip():
        lines.append(cur.strip())
    if not lines:
        return text
    out = []
    for ln in lines:
        while len(ln) > limit * 1.6:
            out.append(ln[: int(limit * 1.6)])
            ln = ln[int(limit * 1.6):]
        out.append(ln)
    return "\n".join(out[:2]) if len(out) <= 2 else "\n".join(out[:2])


with open(out_srt, "w", encoding="utf-8-sig") as f:
    for i, s in enumerate(segs, 1):
        f.write(f"{i}\n{fmt(s['start'])} --> {fmt(s['end'])}\n{s['text']}\n\n")

print(f"\nWrote {len(segs)} segments", file=sys.stderr)
