"""Turn a music file into a bed of exactly the needed length: decode, optional seamless loop, fades.

Looping: the track is not repeated from its start. ONE splice (b -> a, repeated stretch at least 40% of the track) is searched where the audio
BEFORE and AFTER both points look alike (log-band spectra, 1.5 s windows) and the distance b-a is a
multiple of the beat period; the two are joined with an equal-power crossfade. The result is a signal
(continuity score), not proof: the owner must listen.
"""
import json, subprocess
import numpy as np
from scipy.signal import stft

SR = 48000


def decode(path):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def _features(x, hop_s=0.05):
    m = x.mean(1)
    f, t, Z = stft(m, fs=SR, nperseg=4096, noverlap=4096 - int(hop_s * SR))
    mag = np.abs(Z)
    edges = np.geomspace(60, 9000, 25); idx = np.searchsorted(f, edges)
    bands = np.stack([mag[idx[k]:max(idx[k + 1], idx[k] + 1)].mean(0) for k in range(24)], 0)
    F = np.log(bands + 1e-6).T
    on = np.maximum(np.diff(np.log(bands + 1e-6).sum(0), prepend=0), 0)
    return F, on, hop_s


def beat_period(on, hop_s):
    on = on - on.mean(); ac = np.correlate(on, on, "full")[len(on) - 1:]
    lo, hi = int(0.3 / hop_s), int(1.0 / hop_s)
    return (lo + int(np.argmax(ac[lo:hi]))) * hop_s


def find_splice(x, win_s=1.5, xf=1.2, min_loop_frac=0.4):
    F, on, hop = _features(x); n = len(F); K = int(win_s / hop)
    T = beat_period(on, hop)
    bars = T * 4
    a_lo, a_hi = K + int(1.0 / hop), int(n * 0.5)
    b_hi = n - K - int(xf / hop) - 2
    best = (1e18, None)
    for a in range(a_lo, a_hi):
        pa, na = F[a - K:a], F[a:a + K]
        b_lo = a + int(min_loop_frac * n)     # the repeated stretch must be long: no short stutter loop
        for b in range(b_lo, b_hi):
            d = np.abs(F[b - K:b] - pa).mean() + np.abs(F[b:b + K] - na).mean()
            ph = ((b - a) * hop) % bars; ph = min(ph, bars - ph)      # distance to a whole number of bars
            d += 2.0 * ph / bars
            if d < best[0]: best = (d, (a, b))
    d, (a, b) = best
    typical = float(np.mean([np.abs(F[i - K:i] - F[i:i + K]).mean() for i in range(K, n - K, K)]))
    return dict(a=a * hop, b=b * hop, score=float(d), typical_adjacent=typical, beat_period=T, bar=bars)


def loop_to(x, a, b, xf, need):
    """x[:b], then repeat the stretch a..b (equal-power crossfade at every seam) until `need` samples."""
    ia, ib, n = int(a * SR), int(b * SR), int(xf * SR)
    t = np.linspace(0, np.pi / 2, n)[:, None]
    seam = x[ib:ib + n] * np.cos(t) + x[ia:ia + n] * np.sin(t)
    out = [x[:ib]]; total = ib; seams = 0
    while total < need:
        out += [seam, x[ia + n:ib]]; total += n + (ib - ia - n); seams += 1
    return np.concatenate(out, 0), seams


def make_bed(path, total, start=0.0, loop=True, fade_in=2.0, fade_out=3.0, xf=1.2, report=None):
    x = decode(path)[int(start * SR):]
    need = int((total + 1.0) * SR); info = {"file": path, "source_seconds": len(x) / SR, "loops": 0}
    if len(x) < need and loop:
        s = find_splice(x, xf=xf); info["splice"] = s
        x, info["loops"] = loop_to(x, s["a"], s["b"], xf, need)
    n = int(total * SR)
    if len(x) < n: x = np.concatenate([x, np.zeros((n - len(x), 2), np.float32)])
    x = x[:n].copy()
    fi, fo = int(fade_in * SR), int(fade_out * SR)
    x[:fi] *= np.linspace(0, 1, fi)[:, None]; x[n - fo:] *= np.linspace(1, 0, fo)[:, None]
    if report: json.dump(info, open(report, "w"), indent=1)
    return x, info
