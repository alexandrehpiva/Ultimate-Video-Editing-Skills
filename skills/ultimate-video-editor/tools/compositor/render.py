"""Frame-by-frame compositor: camera zoom/pan, click rings, highlight bars/boxes, lower thirds,
scene dissolves, open/end cards. Produces a SILENT mp4 (audio is built by mixer.py and muxed by compose.py).

Why not ffmpeg filters: zoom/pan with eased keyframes, click rings and rounded overlays are awkward
and fragile as filtergraphs; here every frame is a numpy array and every effect is a few lines.
"""
import functools, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def smooth(p):
    p = max(0.0, min(1.0, p)); return p * p * (3 - 2 * p)
def ease_out(p):
    p = max(0.0, min(1.0, p)); return 1 - (1 - p) ** 3
def ease_in(p):
    p = max(0.0, min(1.0, p)); return p ** 3


def blend(a, b, al):
    if al <= 0: return a
    if al >= 1: return b
    return (a.astype(np.float32) * (1 - al) + b.astype(np.float32) * al).astype(np.uint8)


class Piece:
    """One run of source video inside a scene, retimed to `n` output frames (a hold repeats one frame)."""
    def __init__(self, R, o0, o1, s0, s1):
        self.R = R; self.o0, self.o1, self.s0, self.s1 = o0, o1, s0, s1
        self.n = max(1, int(round((o1 - o0) * R.p.FPS)))
        self.hold = abs(s1 - s0) < 1e-6
        self.proc = None; self.next = 0; self.last = None

    def _open(self):
        p = self.R.p
        sd = self.s1 - self.s0; speed = sd / (self.n / p.FPS)
        vf = f"setpts=(PTS-STARTPTS)/{speed:.6f},fps={p.FPS}"
        self.proc = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{self.s0:.3f}", "-t", f"{sd + 0.5:.3f}", "-i", p.SRC,
                                      "-vf", vf, "-frames:v", str(self.n), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                                     stdout=subprocess.PIPE)

    def _read(self):
        w, h = self.R.p.SRC_SIZE; nb = w * h * 3
        b = self.proc.stdout.read(nb)
        if len(b) < nb: return self.last
        return np.frombuffer(b, np.uint8).reshape(h, w, 3)[:self.R.p.H].copy()

    def frame(self, k):
        k = max(0, min(self.n - 1, k))
        if self.hold: return self.R.grab_c(int(round(self.s0 * 1000)))
        if self.R.random_access:
            st = self.s0 + (self.s1 - self.s0) * k / max(1, self.n - 1)
            return self.R.grab_c(int(round(st * 1000)))
        if self.proc is None: self._open()
        while self.next <= k:
            self.last = self._read(); self.next += 1
        return self.last


class Renderer:
    def __init__(self, project, random_access=False):
        self.p = project; self.random_access = random_access
        self.grab_c = functools.lru_cache(maxsize=64)(self._grab)
        self.scenes = {i: [Piece(self, *pc) for pc in project.PIECES[i]] for i in project.PIECES}
        self._lt = {}
        oc = project.cfg.get("open_card", {}); ec = project.cfg.get("end_card", {})
        self.open_card = np.array(Image.open(project.p(oc["image"])).convert("RGB").resize((project.W, project.H)))
        self.end_card = np.array(Image.open(project.p(ec["image"])).convert("RGB").resize((project.W, project.H)))
        self.open_fade = oc.get("fade_in", 0.5)

    def _grab(self, ms):
        p = self.p
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{ms / 1000:.3f}", "-i", p.SRC, "-frames:v", "1",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
        w, h = p.SRC_SIZE
        return np.frombuffer(r.stdout, np.uint8).reshape(h, w, 3)[:p.H].copy()

    def font(self, size, var="Semibold"):
        f = ImageFont.truetype(self.p.FONT, size)
        try: f.set_variation_by_name(var)
        except Exception: pass
        return f

    # ---- scenes
    def scene_frame(self, i, t):
        rel = t - self.p.S[i]; ps = self.scenes[i]
        if rel <= ps[0].o0: return ps[0].frame(0)
        for pc in ps:
            if pc.o0 <= rel < pc.o1: return pc.frame(int((rel - pc.o0) * self.p.FPS + 1e-6))
        return ps[-1].frame(ps[-1].n - 1)

    def scene_base(self, t):
        p = self.p; cur = p.scenes[0]["n"]
        for sc in p.scenes:
            i = sc["n"]
            if t >= p.S[i] - (p.DIS / 2 if p.DISSOLVE_IN[i] else 0.0): cur = i
        for sc in p.scenes[1:]:
            i = sc["n"]
            if p.DISSOLVE_IN[i]:
                a0, a1 = p.S[i] - p.DIS / 2, p.S[i] + p.DIS / 2
                if a0 <= t < a1:
                    return blend(self.scene_frame(i - 1, t), self.scene_frame(i, t), smooth((t - a0) / p.DIS))
        return self.scene_frame(cur, t)

    # ---- camera
    def camera(self, t):
        K = self.p.KEYS; idx = 0
        for j, k in enumerate(K):
            if k[0] <= t: idx = j
        if idx == len(K) - 1: return K[idx][1:]
        a, b = K[idx], K[idx + 1]
        if b[0] - a[0] < 1e-9: return b[1:]
        q = smooth((t - a[0]) / (b[0] - a[0]))
        return tuple(a[m] + (b[m] - a[m]) * q for m in (1, 2, 3))

    def apply_cam(self, arr, cam):
        W, H = self.p.W, self.p.H; z, cx, cy = cam
        if z <= 1.0005: return Image.fromarray(arr), (0, 0, W, H)
        w, h = W / z, H / z
        x0 = min(max(cx - w / 2, 0), W - w); y0 = min(max(cy - h / 2, 0), H - h)
        return Image.fromarray(arr).resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + w, y0 + h)), (x0, y0, w, h)

    # ---- overlays
    def to_out(self, x, y, bx):
        x0, y0, w, h = bx
        return (x - x0) * self.p.W / w, (y - y0) * self.p.H / h

    def draw_ring(self, layer, cx, cy, q):
        ACC = self.p.ACC
        r = 16 + 62 * ease_out(q); al = (1 - q) ** 1.2
        pad = int(r + 14); S = 4; sz = (2 * pad) * S
        patch = Image.new("RGBA", (sz, sz), (0, 0, 0, 0)); d = ImageDraw.Draw(patch)
        c = pad * S; R = r * S
        d.ellipse([c - R, c - R, c + R, c + R], outline=(255, 255, 255, int(235 * al)), width=int(9 * S * 0.6))
        R2 = R - 2 * S
        d.ellipse([c - R2, c - R2, c + R2, c + R2], outline=ACC + (int(255 * al),), width=int(6 * S * 0.6))
        if q < 0.35:
            u = 1 - q / 0.35; rr = 9 * S * u + 2
            d.ellipse([c - rr, c - rr, c + rr, c + rr], fill=ACC + (int(210 * u),))
        layer.alpha_composite(patch.resize((2 * pad, 2 * pad), Image.LANCZOS), (int(cx - pad), int(cy - pad)))

    def lt_image(self, text):
        if text in self._lt: return self._lt[text]
        f = self.font(36)
        tw = int(ImageDraw.Draw(Image.new("RGBA", (10, 10))).textlength(text, font=f))
        w, h = tw + 88, 68; S = 2
        im = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=16 * S, fill=(18, 16, 26, 222))
        d.rounded_rectangle([0, 0, 10 * S, h * S - 1], radius=5 * S, fill=self.p.ACC + (255,))
        d.text((40 * S, h * S // 2), text, font=self.font(36 * S), fill=(255, 255, 255, 255), anchor="lm")
        self._lt[text] = im.resize((w, h), Image.LANCZOS); return self._lt[text]

    def draw_lt(self, layer, t):
        p = self.p; tot = p.LT_IN + p.LT_HOLD + p.LT_OUT
        for t0, text in p.LTS:
            dt = t - t0
            if 0 <= dt <= tot:
                im = self.lt_image(text); w, h = im.size
                if dt < p.LT_IN: off = -(w + 80) * (1 - ease_out(dt / p.LT_IN))
                elif dt > p.LT_IN + p.LT_HOLD: off = -(w + 80) * ease_in((dt - p.LT_IN - p.LT_HOLD) / p.LT_OUT)
                else: off = 0
                layer.alpha_composite(im, (int(64 + off), p.H - 36 - h))

    def draw_marks(self, layer, t, bx):
        p = self.p; d = ImageDraw.Draw(layer, "RGBA")
        for (t0, t1, x0, y0, x1, y1) in p.BARS:
            if t0 - 0.05 <= t <= t1 + 0.15:
                a = min(smooth((t - t0 + 0.05) / 0.2), smooth((t1 + 0.15 - t) / 0.2))
                ax0, ay0 = self.to_out(x0, y0, bx); ax1, ay1 = self.to_out(x1, y1, bx)
                d.rounded_rectangle([ax0, ay0, ax1, ay1], radius=6, fill=(255, 40, 150, int(70 * a)), outline=(255, 90, 170, int(220 * a)), width=3)
        for (t0, t1, x0, y0, x1, y1) in p.BOXES:
            if t0 <= t <= t1:
                a = min(smooth((t - t0) / 0.3), smooth((t1 - t) / 0.3))
                ax0, ay0 = self.to_out(x0, y0, bx); ax1, ay1 = self.to_out(x1, y1, bx)
                d.rounded_rectangle([ax0, ay0, ax1, ay1], radius=10, fill=(255, 0, 128, int(26 * a)), outline=(255, 0, 128, int(235 * a)), width=5)
        for (t0, x, y) in p.RINGS:
            dt = t - t0
            if 0 <= dt <= 0.3:
                ox, oy = self.to_out(x, y, bx); self.draw_ring(layer, ox, oy, dt / 0.3)

    # ---- final frame
    def frame_at(self, t):
        p = self.p
        if t < p.S[p.scenes[0]["n"]] - p.DIS / 2:
            return (self.open_card.astype(np.float32) * smooth(t / max(self.open_fade, 1e-3))).astype(np.uint8)
        base = self.scene_base(t)
        im, bx = self.apply_cam(base, self.camera(t))
        layer = Image.new("RGBA", (p.W, p.H), (0, 0, 0, 0))
        self.draw_marks(layer, t, bx); self.draw_lt(layer, t)
        im = im.convert("RGBA"); im.alpha_composite(layer); out = np.array(im.convert("RGB"))
        first = p.scenes[0]["n"]
        if t < p.S[first] + p.DIS / 2:
            return blend(self.open_card, out, smooth((t - (p.S[first] - p.DIS / 2)) / p.DIS))
        if t >= p.FADE_END_START:
            return blend(out, self.end_card, smooth((t - p.FADE_END_START) / p.FADE_END_LEN))
        return out

    def render(self, out_path, crf=15):
        p = self.p; n = int(round(p.TOTAL * p.FPS))
        enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{p.W}x{p.H}", "-r", str(p.FPS),
                                "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p", out_path],
                               stdin=subprocess.PIPE)
        for k in range(n):
            enc.stdin.write(self.frame_at(k / p.FPS).tobytes())
            if k % 300 == 0: print(f"frame {k} / {n}", flush=True)
        enc.stdin.close(); enc.wait()

    def contact_sheet(self, out_path, times, cols=4, tile=(640, 400)):
        self.random_access = True
        tiles = [Image.fromarray(self.frame_at(t)).resize(tile) for t in times]
        rows = (len(tiles) + cols - 1) // cols
        sheet = Image.new("RGB", (tile[0] * cols, tile[1] * rows))
        for k, im in enumerate(tiles): sheet.paste(im, ((k % cols) * tile[0], (k // cols) * tile[1]))
        sheet.save(out_path, quality=88)
