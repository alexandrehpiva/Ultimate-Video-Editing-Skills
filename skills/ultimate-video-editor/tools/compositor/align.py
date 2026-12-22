"""Build voice anchors: map times of a REFERENCE narration to the same words in a NEW narration.

Events in video.json are authored once against the reference voice (sv(i, t)). When the voice changes
(another take, another voice), run this to get word-level anchors so highlights and camera moves still
land on the same words. Needs `mlx_whisper` on PATH (Apple Silicon) or `--words-dir` with word-timestamp
JSON files made some other way.

  python align.py --ref-dir voz/v1/preparadas --new-dir voz/v2/preparadas --count 12 --out voz/v2/anchors.json
"""
import argparse, difflib, json, os, re, subprocess, tempfile, unicodedata


def norm(w):
    w = unicodedata.normalize("NFD", w.lower()); w = "".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]", "", w)


def words_of(wav, model, cache):
    if os.path.exists(cache): return json.load(open(cache))
    d = tempfile.mkdtemp()
    subprocess.run(["mlx_whisper", wav, "--model", model, "--language", "pt", "--word-timestamps", "True",
                    "--output-format", "json", "--output-dir", d, "--verbose", "False"], check=True, capture_output=True)
    j = json.load(open(os.path.join(d, os.path.splitext(os.path.basename(wav))[0] + ".json")))
    ws = [{"w": w["word"].strip(), "t0": w["start"], "t1": w["end"]} for s in j["segments"] for w in s.get("words", [])]
    json.dump(ws, open(cache, "w"), ensure_ascii=False, indent=1); return ws


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref-dir", required=True); ap.add_argument("--new-dir", required=True)
    ap.add_argument("--count", type=int, required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--pattern", default="v{n:02d}.wav")
    ap.add_argument("--model", default="mlx-community/whisper-large-v3-turbo")
    a = ap.parse_args(); res = {}
    for i in range(1, a.count + 1):
        fr, fn = (os.path.join(d, a.pattern.format(n=i)) for d in (a.ref_dir, a.new_dir))
        wr = words_of(fr, a.model, os.path.join(a.ref_dir, f"words{i:02d}.json"))
        wn = words_of(fn, a.model, os.path.join(a.new_dir, f"words{i:02d}.json"))
        sm = difflib.SequenceMatcher(None, [norm(x["w"]) for x in wr], [norm(x["w"]) for x in wn], autojunk=False)
        pairs = []
        for blk in sm.get_matching_blocks():
            for k in range(blk.size):
                pairs.append([round(wr[blk.a + k]["t0"], 3), round(wn[blk.b + k]["t0"], 3)])
        res[i] = pairs
        print(f"block {i}: {len(pairs)} anchors of {len(wr)} ref words / {len(wn)} new words", flush=True)
    json.dump(res, open(a.out, "w"), indent=1)


if __name__ == "__main__":
    main()
