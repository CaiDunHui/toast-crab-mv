import json
import sys
import numpy as np
import librosa

audio = sys.argv[1]
analysis = json.load(open(sys.argv[2], encoding="utf-8"))
out = sys.argv[3]

y, sr = librosa.load(audio, sr=22050, mono=True)
hop = 512
S = np.abs(librosa.stft(y, n_fft=2048, hop_length=hop))
freqs = librosa.fft_frequencies(sr=sr, n_fft=2048)
times = librosa.frames_to_time(np.arange(S.shape[1]), sr=sr, hop_length=hop)

bands = {
    "sub": (20, 80),
    "low": (80, 250),
    "mid": (250, 2000),
    "high": (2000, 8000),
}
band_energy = {}
for name, (lo, hi) in bands.items():
    m = (freqs >= lo) & (freqs < hi)
    band_energy[name] = S[m].mean(axis=0)

rms = librosa.feature.rms(S=S, frame_length=2048, hop_length=hop)[0]
centroid = librosa.feature.spectral_centroid(S=S, sr=sr)[0]
chroma = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=hop)
mfcc = librosa.feature.mfcc(y=y, sr=sr, hop_length=hop, n_mfcc=13)

beats = np.array(analysis["beat_times_sec"], dtype=float)
# downbeat phase: choose phase with max sub-band energy at beat positions
phase_scores = []
for phase in range(4):
    idx = [np.argmin(np.abs(times - t)) for t in beats[phase::4]]
    phase_scores.append(float(np.mean([band_energy["sub"][i] for i in idx])))
down_phase = int(np.argmax(phase_scores))
beat_bar = beats[down_phase::4] if len(beats) > down_phase else beats

# build bars between consecutive downbeat candidates
bar_starts = list(beat_bar)
if bar_starts[0] > 0.2:
    bar_starts = [0.0] + bar_starts
bars = []
for i, t0 in enumerate(bar_starts):
    t1 = bar_starts[i + 1] if i + 1 < len(bar_starts) else analysis["duration"]
    if t1 - t0 < 1.0:
        continue
    m = (times >= t0) & (times < t1)
    if not m.any():
        continue
    bars.append({
        "i": len(bars), "start": round(float(t0), 2), "end": round(float(t1), 2),
        "rms": round(float(rms[m].mean()), 4),
        "sub": round(float(band_energy["sub"][m].mean()), 4),
        "low": round(float(band_energy["low"][m].mean()), 4),
        "mid": round(float(band_energy["mid"][m].mean()), 4),
        "high": round(float(band_energy["high"][m].mean()), 4),
        "centroid": round(float(centroid[m].mean()), 1),
        "chroma": [round(float(x), 3) for x in chroma[:, m].mean(axis=1)],
        "mfcc": [round(float(x), 2) for x in mfcc[:, m].mean(axis=1)],
    })

# coarse self-similarity on [rms, sub, low, mid, high, centroid] + mfcc
F = np.array([[b["rms"], b["sub"], b["low"], b["mid"], b["high"], b["centroid"] / 5000.0] + b["mfcc"]
              for b in bars])
Fz = (F - F.mean(axis=0)) / (F.std(axis=0) + 1e-9)
sim = Fz @ Fz.T / Fz.shape[1]

# agglomerative clustering of bars (texture groups)
from sklearn.cluster import AgglomerativeClustering
k = min(8, len(bars))
labels = AgglomerativeClustering(n_clusters=k, metric="precomputed", linkage="average") \
    .fit_predict(1.0 - sim)

# infer repetition groups via sequential labels, print run-length encoding
runs = []
for lab, b in zip(labels, bars):
    if runs and runs[-1][0] == lab:
        runs[-1][2] = b["end"]
        runs[-1][3] += 1
    else:
        runs.append([int(lab), b["start"], b["end"], 1])

json.dump({"downbeat_phase": down_phase, "phase_scores": [round(x, 5) for x in phase_scores],
           "bar_seconds": round(float(np.median(np.diff(bar_starts))), 3),
           "bars": bars, "cluster_runs": runs},
          open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

print("downbeat_phase", down_phase, "phase_scores", [round(x, 4) for x in phase_scores])
print("bar_seconds", round(float(np.median(np.diff(bar_starts))), 3), "n_bars", len(bars))
print("\nbar-level features:")
for b in bars:
    print(f"{b['i']:3d} {b['start']:7.2f}-{b['end']:7.2f} rms={b['rms']:.3f} sub={b['sub']:.3f} "
          f"low={b['low']:.3f} mid={b['mid']:.3f} high={b['high']:.3f} cen={b['centroid']:.0f}")
print("\ncluster runs (label, start, end, nbars):")
for r in runs:
    print(f"  {r[0]}  {r[1]:7.2f} - {r[2]:7.2f}  ({r[3]} bars)")
