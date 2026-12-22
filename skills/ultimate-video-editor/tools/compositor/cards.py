"""Render a title/end card PNG from a small JSON spec (Pillow). Usage: python cards.py spec.json out.png

spec = {"size":[1920,1200], "bg":"#000000" | {"from":"#101018","to":"#3a0e30"},
        "elements":[ {"type":"rect","box":[x0,y0,x1,y1],"fill":"#0046FF","radius":0},
                     {"type":"image","path":"logo.png","x":160,"y":120,"w":520},
                     {"type":"text","text":"Title","x":160,"y":500,"size":104,"font":"/path.ttf","variation":"Bold",
                      "fill":"#FFFFFF","anchor":"ls"},
                     {"type":"line","x":160,"y":500,"runs":[{"text":"A ","font":"a.ttf","size":100},{"text":"b","font":"b.ttf","size":100,"fill":"#0046FF"}]} ]}
image elements accept "opacity" (0..1).
Paths are relative to the spec file. No dashes in copy is a project rule, not enforced here."""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def hexc(c, a=255):
    c = c.lstrip("#"); return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4)) + (a,)


def render(spec, base_dir="."):
    W, H = spec.get("size", [1920, 1200]); bg = spec.get("bg", "#000000")
    if isinstance(bg, dict):
        c0, c1 = np.array(hexc(bg["from"])[:3], np.float32), np.array(hexc(bg["to"])[:3], np.float32)
        ys = np.linspace(0, 1, H)[:, None]; xs = np.linspace(0, 1, W)[None, :]
        g = (0.55 * ys + 0.45 * xs)[..., None]
        im = Image.fromarray((c0 + (c1 - c0) * g).astype(np.uint8)).convert("RGBA")
    else:
        im = Image.new("RGBA", (W, H), hexc(bg))
    d = ImageDraw.Draw(im)
    for e in spec["elements"]:
        t = e["type"]
        if t == "rect":
            d.rounded_rectangle(e["box"], radius=e.get("radius", 0), fill=hexc(e["fill"]))
        elif t == "image":
            p = os.path.join(base_dir, e["path"]); lg = Image.open(p).convert("RGBA")
            w = e["w"]; lg = lg.resize((w, int(lg.height * w / lg.width)), Image.LANCZOS)
            if e.get("opacity", 1.0) < 1.0:
                a = lg.getchannel("A").point(lambda v: int(v * e["opacity"])); lg.putalpha(a)
            im.alpha_composite(lg, (e["x"], e["y"]))
        elif t == "line":    # several styles on one baseline: runs=[{text,font,size,variation,fill}], x,y = start of the line
            x = e["x"]; total = 0; fonts = []
            for r in e["runs"]:
                f = ImageFont.truetype(os.path.expanduser(r["font"]), r["size"])
                if r.get("variation"): f.set_variation_by_name(r["variation"])
                fonts.append(f); total += d.textlength(r["text"], font=f)
            if e.get("center"): x = e["x"] - total / 2
            for r, f in zip(e["runs"], fonts):
                d.text((x, e["y"]), r["text"], font=f, fill=hexc(r.get("fill", "#FFFFFF")), anchor="ls"); x += d.textlength(r["text"], font=f)
        elif t == "text":
            f = ImageFont.truetype(os.path.expanduser(e["font"]), e["size"])
            if e.get("variation"):
                try: f.set_variation_by_name(e["variation"])
                except Exception as ex: print("variation not applied:", ex, file=sys.stderr)
            d.text((e["x"], e["y"]), e["text"], font=f, fill=hexc(e.get("fill", "#FFFFFF")), anchor=e.get("anchor", "ls"))
    return im.convert("RGB")


if __name__ == "__main__":
    spec_path, out = sys.argv[1], sys.argv[2]
    render(json.load(open(spec_path, encoding="utf-8")), os.path.dirname(os.path.abspath(spec_path))).save(out)
    print("written", out)
