"""Small synthesized UI sound effects (whoosh, pop, click, ting). Deterministic (seeded)."""
import numpy as np
from scipy.signal import butter, sosfilt

SR = 48000
LEVEL_DB = {"whoosh": -20, "pop": -18, "click": -19, "ting": -26}


def _env(n, k): return np.exp(-k * np.arange(n) / SR)


def whoosh(rng):
    n = int(0.6 * SR); t = np.arange(n) / SR
    noise = rng.standard_normal(n); out = np.zeros(n); ch = 480
    for s in range(0, n, ch):
        fc = 500 + 3500 * np.sin(np.pi * (s / n) * 0.5)
        sos = butter(2, [fc * 0.7, fc * 1.4], btype="band", fs=SR, output="sos")
        out[s:s + ch] = sosfilt(sos, noise[s:s + ch])
    out *= np.sin(np.pi * np.clip(t / 0.6, 0, 1)) ** 2
    return out / (np.abs(out).max() + 1e-9)


def pop(rng):
    n = int(0.25 * SR); t = np.arange(n) / SR
    f = 520 * np.exp(-t * 18) + 180
    x = np.sin(2 * np.pi * np.cumsum(f) / SR) * _env(n, 22) + rng.standard_normal(n) * _env(n, 400) * 0.3
    return x / np.abs(x).max()


def click(rng):
    n = int(0.09 * SR); t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * 1900 * t) * 0.6 + np.sin(2 * np.pi * 950 * t) * 0.4) * _env(n, 70)
    x[:int(0.001 * SR)] *= np.linspace(0, 1, int(0.001 * SR))
    return x / np.abs(x).max()


def ting(rng):
    n = int(0.9 * SR); t = np.arange(n) / SR
    x = (np.sin(2 * np.pi * 1318 * t) + 0.5 * np.sin(2 * np.pi * 1976 * t) + 0.25 * np.sin(2 * np.pi * 2637 * t)) * _env(n, 5.5)
    x[:int(0.004 * SR)] *= np.linspace(0, 1, int(0.004 * SR))
    return x / np.abs(x).max()


GEN = {"whoosh": whoosh, "pop": pop, "click": click, "ting": ting}


def render_track(events, n_samples):
    """events: [(abs_time_s, kind)] -> stereo float32 array"""
    rng = np.random.default_rng(7)
    out = np.zeros((n_samples, 2), np.float32)
    for t0, kind in events:
        x = (GEN[kind](rng) * 10 ** (LEVEL_DB[kind] / 20)).astype(np.float32)
        fn = min(len(x), int(0.03 * SR)); x[-fn:] *= np.linspace(1, 0, fn)
        a = int(t0 * SR)
        out[a:a + len(x), 0] += x[:max(0, n_samples - a)]; out[a:a + len(x), 1] += x[:max(0, n_samples - a)]
    return out
