import json
import sys
import numpy as np
import librosa

audio = sys.argv[1]
out = sys.argv[2]

y, sr = librosa.load(audio, sr=22050, mono=True)
dur = librosa.get_duration(y=y, sr=sr)
hop = 512
frame_t = librosa.frames_to_time(np.arange(0, 1 + len(y) // hop), sr=sr, hop_length=hop)

# --- tempo / beats ---
onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=hop, aggregate=np.median)
tempo, beat_frames = librosa.beat.beat_track(onset_envelope=onset_env, sr=sr, hop_length=hop,
                                             trim=False, units="frames")
beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=hop)
# tempo octave sanity: also estimate via autocorrelation of onset envelope
ac = librosa.autocorrelate(onset_env, max_size=len(onset_env))
ac[0] = 0
# lag in frames -> bpm
lags = np.arange(len(ac))
bpm_candidates = 60.0 * sr / hop / np.maximum(lags, 1)
mask = (bpm_candidates > 60) & (bpm_candidates < 200)
best_ac = int(lags[mask][np.argmax(ac[mask])])
ac_bpm = float(60.0 * sr / hop / best_ac)

# --- RMS / energy ---
rms = librosa.feature.rms(y=y, hop_length=hop, frame_length=2048)[0]
rms_db = librosa.amplitude_to_db(rms + 1e-12, ref=np.max)
# smooth
from scipy.ndimage import uniform_filter1d
rms_s = uniform_filter1d(rms_db, size=9)
thr = rms_db.max() - 18
quiet = rms_s < thr
# pause spans
pauses = []
i = 0
n = len(quiet)
while i < n:
    if quiet[i]:
        j = i
        while j < n and quiet[j]:
            j += 1
        if frame_t[j - 1] - frame_t[i] >= 0.6:
            pauses.append({"start": round(float(frame_t[i]), 2), "end": round(float(frame_t[j - 1]), 2),
                           "dur": round(float(frame_t[j - 1] - frame_t[i]), 2)})
        i = j
    else:
        i += 1

# --- spectral flux novelty for section boundaries ---
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
flux = np.sqrt(np.maximum(0, np.diff(S, axis=1)))
novelty = librosa.util.normalize(np.sum(flux, axis=0))
# smooth novelty
nov_s = uniform_filter1d(novelty, size=7)
# pick peaks with min distance ~8s（wait 以帧为单位）
min_gap_frames = max(1, int(8.0 * sr / hop))
peaks = librosa.util.peak_pick(nov_s, pre_max=20, post_max=20, pre_avg=40, post_avg=40,
                               delta=0.05, wait=min_gap_frames)
nov_times = librosa.frames_to_time(peaks, sr=sr, hop_length=hop)

# --- low band (kick) energy for drops ---
S_low = librosa.feature.melspectrogram(S=S ** 2, sr=sr, n_mels=40, fmin=20, fmax=200)
low_db = librosa.power_to_db(S_low + 1e-10)
low_energy = low_db.mean(axis=0)
low_s = uniform_filter1d(low_energy, size=9)
d = np.diff(low_s)
drop_idx = np.where(d > np.percentile(d, 99.5))[0]
drop_times = sorted(set(round(float(frame_t[min(i, len(frame_t) - 1)]), 2) for i in drop_idx))
# 合并 1 秒内的连续鼓点，避免转场刷屏
merged = []
for t0 in drop_times:
    if merged and t0 - merged[-1] < 1.0:
        merged[-1] = round((merged[-1] + t0) / 2, 2)
    else:
        merged.append(t0)
drop_times = merged

# --- last accent: last strong onset ---
onset_times = librosa.onset.onset_detect(onset_envelope=onset_env, sr=sr, hop_length=hop,
                                         units="time", backtrack=False)
onset_strengths = onset_env[np.clip(librosa.time_to_frames(onset_times, sr=sr, hop_length=hop), 0, len(onset_env) - 1)]
strong_thr = np.percentile(onset_strengths, 80) if len(onset_strengths) else 0
strong_on = [(round(float(t), 2), round(float(s), 2)) for t, s in zip(onset_times, onset_strengths) if s >= strong_thr]
last_strong_onset = max(strong_on, key=lambda x: x[0]) if strong_on else None

# last beat & last significant beat
last_beat = float(beat_times[-1]) if len(beat_times) else None

# --- segment boundaries proposal: novelty peaks, snapped to beats ---
def snap(t):
    if len(beat_times) == 0:
        return t
    return float(beat_times[np.argmin(np.abs(beat_times - t))])

proposed = sorted(set(round(snap(t), 2) for t in nov_times))

res = {
    "duration": round(float(dur), 2),
    "sr_analysis": sr,
    "tempo_beat_track": float(np.atleast_1d(tempo)[0]),
    "tempo_autocorr": round(ac_bpm, 2),
    "n_beats": int(len(beat_times)),
    "first_beat": round(float(beat_times[0]), 2) if len(beat_times) else None,
    "last_beat": round(last_beat, 2) if last_beat else None,
    "beat_times_sec": [round(float(t), 3) for t in beat_times],
    "rms_db_summary": {
        "max": round(float(rms_db.max()), 2),
        "mean": round(float(rms_db.mean()), 2),
    },
    "pauses": pauses,
    "novelty_peaks": [round(float(t), 2) for t in nov_times],
    "proposed_section_starts": proposed,
    "drop_candidates": drop_times,
    "last_strong_onset": last_strong_onset,
    "onset_count": int(len(onset_times)),
}
# energy curve sampled every 2s for inspection
step = 2.0
samples = []
for t in np.arange(0, dur, step):
    idx = np.argmin(np.abs(frame_t - t))
    samples.append([round(float(t), 1), round(float(rms_s[idx]), 1), round(float(low_s[idx]), 1)])
res["energy_curve_2s"] = samples

with open(out, "w", encoding="utf-8") as f:
    json.dump(res, f, ensure_ascii=False, indent=2)

print(json.dumps({k: v for k, v in res.items() if k not in ("beat_times_sec", "energy_curve_2s")},
                 ensure_ascii=False, indent=2))
print("\nFirst 16 beats:", [round(float(t), 2) for t in beat_times[:16]])
print("Beat interval (median):", round(float(np.median(np.diff(beat_times))), 3))
