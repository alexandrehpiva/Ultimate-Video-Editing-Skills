# Python frame compositor

Renders a **narrated software demo** frame by frame in Python (Pillow + numpy): eased camera zoom/pan, click rings,
highlight bars and boxes, lower thirds, scene dissolves, open/end cards, synthesized UI sound effects, a music bed with
ducking, and the final loudness pass. It replaced a pile of ffmpeg filtergraphs that could not do eased zoom on
keyframes plus overlays cleanly. ffmpeg is still used for decoding the source, encoding, and loudness.

**One project = one `video.json`** (see `example/video.example.json` and `example/make_example.py`, a runnable smoke test).
The project folder layout is in `../SKILL.md` (section "Narrated software demo").

## Install (own venv, do not borrow the TTS one)

```bash
cd tools/compositor
uv venv --python 3.12 .venv
uv pip install --python .venv/bin/python -r requirements.txt   # Pillow, numpy, scipy, soundfile
.venv/bin/python example/make_example.py                        # smoke test, writes example/work/ (git-ignored)
```
Needs `ffmpeg`/`ffprobe` on PATH. `align.py` also needs `mlx_whisper` (Apple Silicon) for word timestamps; optional.

## Commands

```bash
python compose.py timeline video.json                     # solved timeline: S (scene start), V (voice start), E, L, D
python compose.py sheet video.json sheet.jpg 5 12 30 ...  # contact sheet at absolute seconds (look at it!)
python compose.py silent video.json silent.mp4            # slow part: the video, no audio
python compose.py audio video.json outdir --music X.mp3   # voice + sfx + music bed (loop/duck) + loudnorm -> mix_final.wav
python compose.py mux video.json silent.mp4 outdir/mix_final.wav out.mp4
python compose.py whatsapp out.mp4 out-whatsapp.mp4 --width 1600 --crf 26   # warns above 16 MB
python voiceprep.py raw_dir prepared_dir 12               # trim, -16 LUFS per block, 30 ms fades, info.json
python align.py --ref-dir A --new-dir B --count 12 --out B/anchors.json     # re-sync events to a new voice
python cards.py spec.json out.png                         # title/end card from a JSON spec
```
Render the silent video once and mux it with each music option (only audio differs).

## video.json

- `source`, `source_size` (raw frame size; the top `size` rows are kept), `size`, `fps`, `accent`, `font`, `dissolve`.
- `narration`: `dir`/`pattern` of the prepared blocks (`vNN.wav`, 48 kHz), `lead` (voice starts this long after its scene
  starts), `gap`, optional `ref_durations` + `anchors` (see below).
- `scenes[]`: one per narration block. `pieces[]` are runs of source video: `{"dur": seconds|"rest", "s": [src_from, src_to]}`.
  `s0 == s1` is a **hold** (frozen frame, the stretchable part). `"rest"` takes whatever is left of the scene.
  The scene length is the voice length + lead + gap, never shorter than the fixed pieces: **stretch or shrink the held parts,
  never cut action.** Expressions are allowed: `"43.3+rest"`.
- Events take numbers or expressions: `ss(i, t)` scene-relative (tied to the screen), `sv(i, t)` voice-relative (tied to words),
  `S[i] V[i] E[i] L[i] D[i] TOTAL`. Keys: `rings`, `bars`, `boxes`, `lower_thirds`, `sfx` (`whoosh pop click ting`), `camera`
  (`to` = eased move, `step` = hard cut of view), `open_card`, `end_card`, `music`, `loudness`.
  The file is the owner's own code: expressions are `eval`ed, do not run files from strangers.
- **Changing the voice.** Author `sv()` times against the first voice (`ref_durations` = its `info.json`). For a new voice run
  `align.py` (Whisper word timestamps of both, matched by words) -> `anchors.json`; times are re-warped piecewise-linearly.
  Without anchors they scale by the duration ratio (a rough fallback).

## Audio defaults

Voice blocks -16 LUFS each; music bed -28 LUFS integrated, ducked 6 dB under speech (attack 0.12 s, release 0.6 s); two-pass
`loudnorm` to I=-16, TP=-1.5. `musicbed.py` loops short tracks with a beat-aware splice and an equal-power crossfade and
reports a continuity score in `mix-report.json` (a signal, not proof: the owner listens).

## Improving it

This tool is meant to grow with the skill. When a project needs a new effect (a new overlay type, a wipe, a title style),
add it here, generalized and driven by `video.json`, and note it in `CHANGELOG.md`; do not fork it inside a project.
