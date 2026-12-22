"""Smoke test and living example: builds a tiny project in ./work (test pattern video, sine 'voices', cards,
a short synthetic bed) and runs the whole pipeline. Needs ffmpeg. Run from tools/compositor:
    .venv/bin/python example/make_example.py"""
import json, os, subprocess, sys
here = os.path.dirname(os.path.abspath(__file__)); work = os.path.join(here, "work"); os.makedirs(work + "/voice", exist_ok=True)
comp = os.path.dirname(here); sys.path.insert(0, comp)
def ff(*a): subprocess.run(["ffmpeg", "-v", "error", "-y", *a], check=True)
ff("-f", "lavfi", "-i", "testsrc2=size=1280x720:rate=30:duration=12", "-pix_fmt", "yuv420p", work + "/source.mp4")
for n, (f, d) in enumerate([(220, 3.0), (330, 2.4)], 1):
    ff("-f", "lavfi", "-i", f"sine=frequency={f}:duration={d}:sample_rate=48000", "-af", "volume=0.3,afade=t=in:d=0.05,afade=t=out:st=%.2f:d=0.05" % (d - .05), "-ac", "1", f"{work}/voice/v{n:02d}.wav")
ff("-f", "lavfi", "-i", "sine=frequency=110:duration=20:sample_rate=48000", "-af", "volume=0.2", "-ac", "2", work + "/bed.wav")
from cards import render
for name, text in (("open", "Example title"), ("end", "Example end")):
    render({"size": [1280, 720], "bg": "#000000", "elements": [{"type": "text", "text": text, "x": 100, "y": 380, "size": 72,
            "font": "/System/Library/Fonts/SFNS.ttf", "fill": "#FFFFFF"}]}).save(f"{work}/{name}.png")
spec = os.path.join(here, "video.example.json"); cli = os.path.join(comp, "compose.py"); py = sys.executable
run = lambda *a: subprocess.run([py, cli, *a], check=True)
run("timeline", spec)
run("sheet", spec, work + "/sheet.jpg", "1", "3", "5", "7", "9", "11")
run("silent", spec, work + "/silent.mp4")
run("audio", spec, work + "/mix")
run("mux", spec, work + "/silent.mp4", work + "/mix/mix_final.wav", work + "/example.mp4")
print("ok:", work + "/example.mp4")
