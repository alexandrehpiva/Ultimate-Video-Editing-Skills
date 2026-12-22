"""Project loader and timeline solver for the Python frame compositor.

A project is one JSON file (see example/video.example.json). Every number in it may also be a string
expression (evaluated with the names below), so events can be tied to the narration:

  ss(i, t)      absolute time at t seconds inside scene i (use for things tied to the screen action)
  sv(i, t)      absolute time at t seconds of the narration of block i, in REFERENCE voice time
                (re-warped to the current voice when narration.ref_durations / anchors are given)
  S[i] V[i] E[i] L[i] D[i]   scene start, voice start, voice end, scene length, voice duration
  TOTAL, LEAD, GAP
Inside a scene's pieces: L (scene length), rest (flexible part), D (voice duration).
"""
import json, math, os
import soundfile as sf


def _num(x):
    return isinstance(x, (int, float))


class Project:
    def __init__(self, path):
        self.path = os.path.abspath(path)
        self.root = os.path.dirname(self.path)
        self.cfg = json.load(open(self.path, encoding="utf-8"))
        c = self.cfg
        self.W, self.H = c.get("size", [1920, 1200])
        self.FPS = c.get("fps", 30)
        self.SRC = self.p(c["source"])
        self.SRC_SIZE = c.get("source_size", [self.W, self.H])
        self.ACC = tuple(c.get("accent", [255, 0, 128]))
        self.FONT = c.get("font", "/System/Library/Fonts/SFNS.ttf")
        n = c["narration"]
        self.LEAD, self.GAP = n.get("lead", 0.2), n.get("gap", 0.2)
        self.DIS = c.get("dissolve", 0.4)
        self.scenes = c["scenes"]
        self.N = len(self.scenes)
        self.voice_files = {}
        self.D = {}
        for sc in self.scenes:
            i = sc["n"]
            f = self.p(os.path.join(n["dir"], n.get("pattern", "v{n:02d}.wav").format(n=i)))
            self.voice_files[i] = f
            info = sf.info(f)
            self.D[i] = info.frames / info.samplerate
        self.ref = None
        if n.get("ref_durations"):
            raw = json.load(open(self.p(n["ref_durations"])))
            self.ref = {int(k): (v["dur"] if isinstance(v, dict) else v) for k, v in raw.items()}
        self.anchors = {}
        if n.get("anchors") and os.path.exists(self.p(n["anchors"])):
            self.anchors = {int(k): v for k, v in json.load(open(self.p(n["anchors"]))).items()}
        self._solve()

    def p(self, rel):
        return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(self.root, os.path.expanduser(rel)))

    # ---- expressions
    def _ns(self, extra=None):
        ns = dict(S=self.S if hasattr(self, "S") else {}, V=getattr(self, "V", {}), E=getattr(self, "E", {}),
                  L=getattr(self, "L", {}), D=self.D, LEAD=self.LEAD, GAP=self.GAP, TOTAL=getattr(self, "TOTAL", 0),
                  ss=self.ss, sv=self.sv, min=min, max=max, abs=abs, math=math)
        if extra:
            ns.update(extra)
        return ns

    def ev(self, x, extra=None):
        if _num(x):
            return float(x)
        return float(eval(x, {"__builtins__": {}}, self._ns(extra)))

    def ss(self, i, o):
        return self.S[i] + o

    def warp(self, i, t):
        """reference-voice time -> current-voice time for block i"""
        if not self.ref or i not in self.ref:
            return t
        pts = [(0.0, 0.0)] + [tuple(a) for a in self.anchors.get(i, [])] + [(self.ref[i], self.D[i])]
        pts.sort()
        if t <= 0:
            return t
        for (r0, n0), (r1, n1) in zip(pts, pts[1:]):
            if r0 <= t <= r1 and r1 > r0:
                return n0 + (n1 - n0) * (t - r0) / (r1 - r0)
        return pts[-1][1] + (t - pts[-1][0])

    def sv(self, i, t):
        return self.V[i] + self.warp(i, t)

    # ---- timeline
    def _solve(self):
        c = self.cfg
        self.S, self.V, self.E, self.L, self.REST = {}, {}, {}, {}, {}
        self.PIECES = {}
        fixed = {}
        for sc in self.scenes:
            i = sc["n"]
            f = 0.0
            has_rest = False
            for pc in sc["pieces"]:
                if pc["dur"] == "rest":
                    has_rest = True
                else:
                    f += self.ev(pc["dur"], {"D": self.D[i]})
            fixed[i] = (f, has_rest)
            self.L[i] = max(self.D[i] + self.LEAD + self.GAP, f + (sc.get("min_rest", c.get("min_rest", 0.4)) if has_rest else 0.0))
        oc = c.get("open_card", {})
        t = oc.get("duration", 3.0)
        for sc in self.scenes:
            i = sc["n"]
            self.S[i] = t; self.V[i] = t + self.LEAD; self.E[i] = self.V[i] + self.D[i]
            t += self.L[i]
        last = self.scenes[-1]["n"]
        ec = c.get("end_card", {})
        self.FADE_END_START = self.E[last] + ec.get("after_voice", 0.1)
        self.FADE_END_LEN = ec.get("fade", 0.5)
        self.TOTAL = self.FADE_END_START + self.FADE_END_LEN + ec.get("hold", 3.0)
        for sc in self.scenes:
            i = sc["n"]
            f, _ = fixed[i]
            rest = self.L[i] - f
            o = 0.0; out = []
            for pc in sc["pieces"]:
                dur = rest if pc["dur"] == "rest" else self.ev(pc["dur"], {"D": self.D[i]})
                ex = {"L": self.L[i], "rest": rest, "D": self.D[i]}
                s0, s1 = (self.ev(v, ex) for v in pc["s"])
                out.append((o, o + dur, s0, s1))
                o += dur
            self.PIECES[i] = out
        # events
        ev = self.ev
        self.RINGS = [(ev(r["t"]), r["x"], r["y"]) for r in c.get("rings", [])]
        self.SFX = [(ev(s["t"]), s["kind"]) for s in c.get("sfx", [])]
        self.LTS = [(ev(l["t"]), l["text"]) for l in c.get("lower_thirds", [])]
        self.LT_IN, self.LT_HOLD, self.LT_OUT = c.get("lt_timing", [0.3, 2.45, 0.25])
        self.BARS = [(ev(b["t0"]), ev(b["t1"]), *b["box"]) for b in c.get("bars", [])]
        self.BOXES = [(ev(b["t0"]), ev(b["t1"]), *b["box"]) for b in c.get("boxes", [])]
        self.DISSOLVE_IN = {sc["n"]: sc.get("dissolve_in", False) for sc in self.scenes}
        self.KEYS = []
        cur = tuple(c.get("camera_start", [1.0, self.W / 2, self.H / 2]))
        self.KEYS.append((0.0,) + cur)
        for op in c.get("camera", []):
            v = tuple(op["view"])
            if op["op"] == "to":
                t0, t1 = ev(op["t0"]), ev(op["t1"])
                if self.KEYS[-1][0] < t0:
                    self.KEYS.append((t0,) + cur)
                self.KEYS.append((t1,) + v)
            elif op["op"] == "step":
                t = ev(op["t"])
                self.KEYS.append((t,) + cur); self.KEYS.append((t,) + v)
            cur = v
        for k in range(1, len(self.KEYS)):
            if self.KEYS[k][0] < self.KEYS[k - 1][0] - 1e-9:
                print(f"warning: camera key {k} at {self.KEYS[k][0]:.2f}s is before the previous one; clamped")
                self.KEYS[k] = (self.KEYS[k - 1][0],) + self.KEYS[k][1:]

    def table(self):
        rows = []
        for sc in self.scenes:
            i = sc["n"]
            rows.append(f"{i:2d} S={self.S[i]:7.2f} V={self.V[i]:7.2f} E={self.E[i]:7.2f} L={self.L[i]:6.2f} D={self.D[i]:6.2f}")
        rows.append(f"TOTAL {self.TOTAL:.2f}")
        return "\n".join(rows)
