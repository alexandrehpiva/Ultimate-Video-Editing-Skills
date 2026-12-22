"""Trim silence at both ends of each raw TTS block, normalize each to the target LUFS, 30 ms fades.
Writes vNN.wav + info.json (durations) into the output folder. Needs ffmpeg."""
import json, os, re, subprocess, sys


def prep(src_dir, dst_dir, count, lufs=-16.0, pattern_in="b{n:02d}.wav", pattern_out="v{n:02d}.wav"):
    os.makedirs(dst_dir, exist_ok=True); out = {}
    for i in range(1, count + 1):
        src = os.path.join(src_dir, pattern_in.format(n=i)); tmp = os.path.join(dst_dir, f"t{i:02d}.wav"); dst = os.path.join(dst_dir, pattern_out.format(n=i))
        af = ("silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.06,areverse,"
              "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.08,areverse,highpass=f=70")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", af, "-ar", "48000", "-ac", "1", tmp], check=True)
        r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", tmp, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
        I = float(re.findall(r"\n\s*I:\s+(-?[\d.]+) LUFS", r)[-1])
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", tmp], capture_output=True, text=True).stdout)
        gain = lufs - I
        af2 = f"volume={gain}dB,alimiter=limit=0.89:level=disabled,afade=t=in:st=0:d=0.03,afade=t=out:st={dur - 0.03:.3f}:d=0.03"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-af", af2, "-ar", "48000", "-ac", "1", dst], check=True)
        os.unlink(tmp)
        out[i] = {"dur": dur, "I_before": I, "gain": gain}; print(i, out[i], flush=True)
    json.dump(out, open(os.path.join(dst_dir, "info.json"), "w"), indent=1)
    return out


if __name__ == "__main__":
    prep(sys.argv[1], sys.argv[2], int(sys.argv[3]))
