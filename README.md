# papercut-reel

A Claude Code skill: turn one raw talking-head recording into a batch of vertical Instagram reels in a paper-cut explainer style, rendered with [HyperFrames](https://hyperframes.heygen.com). See `SKILL.md` for the workflow.

Install: clone into `~/.claude/skills/papercut-reel`. Needs ffmpeg, Python 3 (numpy, opencv-python, Pillow), uv, Node, Playwright (for site recording) and the `hyperframes` skill.

Not included (fetch per project): sound effects (`scripts/fetch_sfx.py`, Mixkit free license), site recordings, photos, footage.
Fonts in `assets/fonts` are SIL Open Font License (Fraunces, Poppins, Anton, Inter, Montserrat, Instrument Serif, JetBrains Mono).
