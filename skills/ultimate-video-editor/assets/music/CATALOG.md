# Music bed bank

Tracks for institutional, demo and product videos. **Never synthesize a bed from scratch for a video**
(a synthesized pad + arpeggio came out as funeral organ music and was rejected by the owner): pick from here.

The audio files are **not in git** (license forbids redistributing the audio on its own). Missing files:
`./fetch.sh` downloads them from the URL column. Previews (first 40 s, for sending to the owner to choose) live in
`previews/` (also ignored).

License: **Mixkit Stock Music Free License** (https://mixkit.co/license/#musicFree). Commercial use in videos is
allowed without mandatory attribution; redistributing or selling the audio file on its own is forbidden.

| # | Title | Author | ID | Duration | Style (site labels) | Download URL |
|---|---|---|---|---|---|---|
| 1 | I Believe in Us | Michael Ramir C. | 1030 | 2:48 | piano pop, uplifting | https://assets.mixkit.co/music/1030/1030.mp3 |
| 2 | Your Breath | Eugenio Mininni | 634 | 3:56 | corporate electronica, tech | https://assets.mixkit.co/music/634/634.mp3 |
| 3 | Tears of Joy | Michael Ramir C. | 839 | 2:20 | folk pop, acoustic guitar | https://assets.mixkit.co/music/839/839.mp3 |
| 4 | Mountains | Andrew Ev | 187 | 4:37 | electronica, hopeful | https://assets.mixkit.co/music/187/187.mp3 |
| 5 | Dreaming Big | Ahjay Stelino | 31 | 1:50 | piano and strings, triumphant | https://assets.mixkit.co/music/31/31.mp3 |
| 6 | Pop Track 03 | Lily J | 729 | 1:37 | electronic corporate, playful | https://assets.mixkit.co/music/729/729.mp3 |

Sizes in bytes (to check a download): 1030=5374954, 634=7557001, 839=4485656, 187=8875825, 31=3534262, 729=3875525.
Durations above are the site's; measured with ffprobe on 22/12/2026: 167.9 s, 236.1 s, 140.2 s, 277.3 s, 110.4 s, 96.9 s.

## Owner's favorites

- **#2 Your Breath (634)** and **#6 Pop Track 03 (729)** are the owner's favorites (22/12/2026). For the next versions of a
  video, **make one version with each and send both so the owner can compare.** #6 is short (1:37): loop it with the
  compositor's `musicbed.py` (beat-aware splice + crossfade).
- Previews of all six were sent to the owner on 22/12/2026; he picked 2 and 6. Tracks 1, 3, 4, 5 were not chosen
  (not rejected for any stated reason).

## Use

- Bed level about -28 LUFS integrated under narration, ducked another 6 dB while the voice speaks; fade in 2 s, fade out 3 s.
- The agent cannot hear: deliver and ask the owner to listen. A splice or a level can be measured, not judged.
- Adding a track: add a row here (with ID, URL, license and the owner's reaction) and keep the audio out of git.
