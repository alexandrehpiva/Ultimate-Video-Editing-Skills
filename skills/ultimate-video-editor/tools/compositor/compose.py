#!/usr/bin/env python3
"""CLI of the compositor.   compose.py <command> video.json [options]

  timeline  video.json                         print the solved timeline (scene/voice start, end, length)
  sheet     video.json out.jpg t1 t2 ...        contact sheet of frames at the given absolute times
  silent    video.json out.mp4                  render the silent video (slow: python, frame by frame)
  audio     video.json outdir [--music FILE]    build and normalize the audio mix (music optional; see video.json "music")
  mux       video.json silent.mp4 mix.wav out.mp4
  whatsapp  in.mp4 out.mp4 [--max-mb 16] [--width 1600] [--crf 26]
"""
import json, os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    cmd = sys.argv[1]
    if cmd == "whatsapp":
        src, out = sys.argv[2], sys.argv[3]
        opt = dict(zip(sys.argv[4::2], sys.argv[5::2]))
        w, crf = int(opt.get("--width", 1600)), opt.get("--crf", "26")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", src, "-vf", f"scale={w}:-2", "-c:v", "libx264", "-crf", crf, "-preset", "slow",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", out], check=True)
        mb = os.path.getsize(out) / 1e6; print(f"{out}: {mb:.1f} MB")
        if mb > float(opt.get("--max-mb", 16)): print("WARNING: over the size limit, raise --crf", file=sys.stderr); return 1
        return 0
    from proj import Project
    p = Project(sys.argv[2])
    if cmd == "timeline":
        print(p.table())
    elif cmd == "sheet":
        from render import Renderer
        Renderer(p, random_access=True).contact_sheet(sys.argv[3], [float(x) for x in sys.argv[4:]])
    elif cmd == "silent":
        from render import Renderer
        Renderer(p).render(sys.argv[3])
    elif cmd == "audio":
        import mixer
        mcfg = p.cfg.get("music")
        if "--music" in sys.argv: mcfg = dict(mcfg or {}, file=sys.argv[sys.argv.index("--music") + 1])
        outdir = sys.argv[3]
        print(json.dumps(mixer.build(p, outdir, mcfg, report=os.path.join(outdir, "mix-report.json")), indent=1))
    elif cmd == "mux":
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", sys.argv[3], "-i", sys.argv[4], "-map", "0:v", "-map", "1:a", "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-shortest", sys.argv[5]], check=True)
    else:
        print(__doc__); return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
