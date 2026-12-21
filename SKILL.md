---
name: papercut-reel
description: Turn a long raw talking-head recording into many vertical Instagram reels in the "paper-cut explainer" style (kayvon.ai-like) — cut on speech, hook on the first spoken word, torn-paper illustrated scenes with real award-winning site recordings and real photos, flashes, camera moves, torn-tag captions, a pixel CTA, and real library sound effects, rendered with HyperFrames. Use when asked to make reels/shorts from a recording in this style, to add a new reel to an existing paper-cut batch, to re-cut a hook, or to re-render the batch.
---

# Paper-cut reels

One raw phone video in, 10–15 finished 1080×1920 reels out. Two stages:

1. **Cut** (`scripts/render.py`): picks the spoken ranges from a word-level transcript, removes pauses on speech energy, and writes `work/<id>/plain.mp4` (talking head, no overlays) plus `work/<id>/cut.json` (word times on the new timeline).
2. **Dress** (`scripts/make.sh <id>`): `kit.py` builds a HyperFrames page from the reel's beat file, `mixfx.py` mixes the sound effects, HyperFrames renders, `master.py` levels to −14 LUFS → `final/<id>_paper.mp4`.

Everything runs against a **project folder** (`PAPERCUT_ROOT`, default the cwd):

```
<project>/
  raw/<original>.mp4          never modify or delete
  proxy_1080x1920_30fps.mp4   vertical proxy of the raw (render.py reads this)
  work/audio48k.wav           48 kHz mono of the proxy
  transcript_words.json       [{"w","s","e"}...] word timings on the proxy
  tools/specs.json            one spec per reel (id, title, ranges, fixes, style)
  paper/reels/<id>.py         BEATS + CTA for each reel (see examples/reels/)
  assets/sites/<slug>.mp4|jpg real site recordings (960x600) + posters
  assets/photos/*.jpg         real photos (Pexels)
  sfx/*.mp3                   sound effects (scripts/fetch_sfx.py)
  final/                      outputs + index.html dashboard
```

## Workflow

1. **Get the footage.** Copy the newest video off the phone (adb pull / Image Capture). Say "copy done" as soon as it lands — the user hates silent waits.
2. **Proxy + transcript.** `ffmpeg` → 1080×1920 30 fps proxy and `work/audio48k.wav`; transcribe with whisper (word timestamps, `small.en` is enough; re-transcribe a short span when a take is collapsed).
   - **A/V offset:** phone files often start the audio stream late. Check `ffprobe -show_streams` start_time of audio vs video; set `AV_OFF` (default 0.351) to the difference or lips will lag the voice.
3. **Split into reels.** Read the transcript, find each self-contained take, write a spec in `tools/specs.json`: `ranges` (seconds on the proxy; use the clean take, drop stumbles), `fixes` (`[["ten questions","10/10 questions"]]` caption fixes), `style: "plain"`.
4. **Hook = first spoken word.** Start each range on the first word of the hook. Cut "wait a minute", "so", false starts, lead-in silence, and "the last question on this list is" type preambles. Verify: `ffmpeg -t 3 -af silencedetect=n=-35dB:d=0.15` on every final — speech must start within 0.2 s.
5. **Cut:** `PAPERCUT_ROOT=<project> python3 scripts/render.py tools/specs.json <id> --plain` → `work/<id>/plain.mp4` + `cut.json`.
6. **Beats:** write `paper/reels/<id>.py` (copy the closest example). Read `cut.json` words and place one scene per idea, a new scene every 2–4 s:
   ```python
   CTA = ("COMMENT", "\u201cSKILL\u201d", "comment")   # line1, line2, word that triggers it
   BEATS = [
     (0.00, 0.50, "split", "s_warp", "BANNER TEXT"),     # (start, end, mode, scene, banner)
     (0.50, 3.10, "full",  "s_thisthis", "THIS → THIS"),
     (3.10, 4.40, "full",  "+", "NEW BANNER, SAME SCENE"), # "+" extends the previous scene
     (4.40, 9.00, "full",  "s_book:1", "Q1: ..."),         # ":n" = question number chip
     (9.00, DUR,  "speaker", None, None),
   ]
   ```
   Modes: `full` (illustration fills frame, voice over it), `split` (illustration top 960 px, speaker bottom), `speaker` (face with punch-ins). Use `wt("word", after)` to land a move on a spoken word.
7. **Assets:** need real material, not text cards.
   - Sites: `scripts/find_awwwards.py` (Awwwards search → site URLs), `scripts/record_sites.py` (Playwright: 5 s load, screenshot, 6 s smooth scroll → webm), then ffmpeg to 960×600 mp4 + jpg. Skip loader screens with the `ms` (media start) arg of `vid()`. For "normal vs award-winning" use `template/plain-site.html` recorded the same way as the "before".
   - Photos: `scripts/pexels_photos.py` (one query per browser session with sleeps; Pexels rate-limits). Unsplash blocks bots.
   - Sound: `python3 scripts/fetch_sfx.py <project>` (Mixkit free license, listed in `references/sfx_manifest.json`). Never use Envato/AudioJungle previews — they are unlicensed.
   - Ask before downloading anything the user hasn't already approved.
8. **Render:** `PAPERCUT_ROOT=<project> scripts/make.sh <id>` (run the batch sequentially in the background; ~3–5 min each). Then `scripts/dashboard.py` writes `final/index.html` and open it.
9. **Check before reporting:** contact sheet of every reel (ffmpeg `fps=2,tile`), look at it; silencedetect on the first 3 s; `ffmpeg -af ebur128` should read −14 ±0.5 LUFS. Say plainly that you can't hear the mix and ask the user to play one with sound.

## Scene library (`kit.py`)

Skill / web-design topic: `s_warp` (opener), `s_hook`, `s_doc`, `s_crowd`, `s_scan`, `s_orbit`, `s_thisthis` (plain site → award site on a laptop), `s_ring`, `s_galaxy`, `s_million`, `s_claudecode`, `s_scope`, `s_phone`, `s_house`, `s_earth`, `s_finder`, `s_redesign`, `s_street`, `s_screenshot`, `s_generic`.
Sales topic: `s_call`, `s_money`, `s_list`, `s_book`, `s_message`, `s_frustrated`, `s_feel`, `s_goal`, `s_contract`, `s_gift`, `s_nobubble`, `s_network`, `s_yes`, `s_share`.
Helpers: `cam` (camera move on `#<sid>-wrap`), `vid` (real video clip), `site_card`, `polaroid`, `speech`, `qchip`/`qtag`, `hl` (glow/chevrons/ring + sparkle sfx), `flash` (white flash + flare + shutter/whoosh), `pop` (scale-in + pop sfx), `rays`. A new scene is a function `s_name(sid, t0, t1, vh=H)` returning SVG (or `(under, canvas_html, over)`) and the viewBox height; register it in `SCENES`. Every motion should call `sfx()` — sound follows motion.

Look: SVG feTurbulence paper filter, felt overlay, grain; captions are torn-paper tags in Fraunces 900, banner Poppins 800 with red border and 2-frame jitter; IBM Plex Mono captions in split mode; pixel-style CTA on canvas.

## HyperFrames gotchas (all learned the hard way)

- **Copy assets, never symlink** — symlinked assets render blank (no video, images or fonts).
- A `<video>` must not sit inside a timed element: scenes that contain videos are untimed and toggled with `tl.set(opacity)`.
- `fromTo` needs `immediateRender:false` for anything that starts later, or it shows at frame 0.
- No `Math.random()` in the page — `kit.py` seeds Python's RNG and writes literal values.
- ffmpeg on this Mac has no drawtext/libass: text burned by ffmpeg is a PIL PNG overlay.
- Run `npx hyperframes check` in `paper/out/<id>` after changing the kit; look at `snapshot --at` frames.

## Sound

Families: whoosh on every scene change and camera move (`cinematic_whoosh_fast_transition`, `arrow_whoosh`, `air_woosh`, `fast_small_sweep_transition`), pops/clicks on things appearing (`long_pop`, `hard_pop_click`, `select_click`), shutter on flashes, sparkle on highlights, typing for UI, `paper_slide`/`page_turn_single` for paper, impacts on reveals and the CTA (`cinematic_whoosh_deep_impact`, `big_cinematic_impact`). `mixfx.py` trims leading silence, peak-normalises, drops repeats closer than 0.08 s, caps each at 2.5 s; effects sit ~12 dB under the voice. `master.py` is a two-pass loudnorm to −14 LUFS / −1.5 dBTP.
