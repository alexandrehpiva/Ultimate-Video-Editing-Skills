"""Audio build: place narration blocks, SFX, music bed with ducking, then loudness-normalize.

Order: voice track (each block already normalized by voiceprep.py) + sfx + music bed (gain to a target LUFS,
ducked under the voice) -> mix_pre.wav -> ffmpeg loudnorm (two passes) -> mix_final.wav.
"""
import json, re, subprocess
import numpy as np, soundfile as sf
from scipy.ndimage import uniform_filter1d
import sfx, musicbed

SR = 48000


def lufs(path_or_arr):
    import tempfile, os
    p = path_or_arr
    if not isinstance(p, str):
        p2 = tempfile.mktemp(suffix=".wav"); sf.write(p2, p, SR, subtype="FLOAT"); p = p2
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", p, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    I = float(re.findall(r"\n\s*I:\s+(-?[\d.]+) LUFS", r)[-1]); TP = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", r)[-1])
    return I, TP


def duck_envelope(voice, duck_db, attack=0.12, release=0.6):
    """gain curve (linear): 1 with no voice, 10^(duck_db/20) while there is voice."""
    e = np.sqrt(uniform_filter1d(voice ** 2, int(0.05 * SR)))
    act = (e > 10 ** (-45 / 20)).astype(np.float32)
    act = uniform_filter1d(act, int(0.25 * SR))      # bridge short gaps between words
    act = (act > 0.2).astype(np.float32)
    out = np.zeros_like(act); cur = 0.0
    ka, kr = 1 - np.exp(-1 / (attack * SR)), 1 - np.exp(-1 / (release * SR))
    # IIR in blocks of 480 samples keeps it fast enough in pure numpy
    step = 480
    for i in range(0, len(act), step):
        tgt = act[i:i + step].max()
        k = ka if tgt > cur else kr
        seg = cur + (tgt - cur) * (1 - (1 - k) ** np.arange(1, min(step, len(act) - i) + 1))
        out[i:i + len(seg)] = seg; cur = seg[-1]
    return 10 ** (duck_db * out / 20)


def build(project, outdir, music_cfg, report=None):
    p = project; import os
    os.makedirs(outdir, exist_ok=True)
    N = int(p.TOTAL * SR) + SR
    voice = np.zeros(N, np.float32)
    for sc in p.scenes:
        i = sc["n"]; x, sr = sf.read(p.voice_files[i], dtype="float32"); assert sr == SR, f"{p.voice_files[i]} is {sr} Hz, need {SR}"
        a = int(round(p.V[i] * SR)); voice[a:a + len(x)] += x
    sf.write(f"{outdir}/voice.wav", np.stack([voice, voice], 1), SR, subtype="FLOAT")
    sx = sfx.render_track(p.SFX, N)
    sf.write(f"{outdir}/sfx.wav", sx, SR, subtype="FLOAT")
    info = {}
    mix = np.stack([voice, voice], 1) + sx
    if music_cfg:
        bed, binfo = musicbed.make_bed(p.p(music_cfg["file"]), p.TOTAL, music_cfg.get("start", 0.0), music_cfg.get("loop", True),
                                       music_cfg.get("fade_in", 2.0), music_cfg.get("fade_out", 3.0))
        I, _ = lufs(bed[:int(p.TOTAL * SR)]); target = music_cfg.get("lufs", -28.0)
        bed = bed * 10 ** ((target - I) / 20)
        env = duck_envelope(voice[:len(bed)], music_cfg.get("duck_db", -6.0))
        bed = bed * env[:len(bed), None]
        sf.write(f"{outdir}/music_bed.wav", bed, SR, subtype="FLOAT")
        mix[:len(bed)] += bed
        info["music"] = dict(binfo, bed_lufs_before_gain=I, target_lufs=target)
    sf.write(f"{outdir}/mix_pre.wav", mix, SR, subtype="FLOAT")
    tgt = p.cfg.get("loudness", {}); I_t, TP_t = tgt.get("final", -16.0), tgt.get("tp", -1.5)
    pre = f"loudnorm=I={I_t}:TP={TP_t}:LRA=11:print_format=json"
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f"{outdir}/mix_pre.wav", "-af", pre, "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(r[r.rindex("{"):r.rindex("}") + 1])
    af = (f"loudnorm=I={I_t}:TP={TP_t}:LRA=11:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
          f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"{outdir}/mix_pre.wav", "-af", af, "-ar", "48000", f"{outdir}/mix_final.wav"], check=True)
    info["final"] = dict(zip(("lufs", "true_peak"), lufs(f"{outdir}/mix_final.wav")))
    info["measured_before_norm"] = m
    if report: json.dump(info, open(report, "w"), indent=1)
    return info
