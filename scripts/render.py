"""Render one reel from a spec: cut on speech energy, zoom, grade, captions, hook band, loudness.
usage: python render.py specs.json <reel_id> [--preview]
"""
import json, sys, os, subprocess, wave, math, re
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.environ.get("PAPERCUT_ROOT", os.getcwd())
PROXY = os.environ.get("PAPERCUT_PROXY", f"{ROOT}/proxy_1080x1920_30fps.mp4")
AUDIO = f"{ROOT}/work/audio48k.wav"
WORDS = f"{ROOT}/transcript_words.json"
FONTS = os.environ.get("PAPERCUT_FONTS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "fonts"))
W, H, FPS = 1080, 1920, 30
AV_OFF = float(os.environ.get("AV_OFF", "0.351"))  # proxy audio stream starts 0.351s after video; wav sample 0 == video t=0.351
SR = 48000

# ---------- speech detection ----------
_aud = None
def audio():
    global _aud
    if _aud is None:
        wf = wave.open(AUDIO)
        _aud = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768
    return _aud

def speech_pieces(s, e, max_gap, pad_a=0.06, pad_b=0.10):
    a = audio()
    hop = int(SR * 0.01)
    seg = a[int(s * SR):int(e * SR)]
    n = len(seg) // hop
    if n == 0:
        return []
    rms = np.sqrt((seg[:n * hop].reshape(n, hop) ** 2).mean(1) + 1e-10)
    db = 20 * np.log10(rms)
    floor = np.percentile(20 * np.log10(np.sqrt((a[::1][: len(a) // hop * hop].reshape(-1, hop) ** 2).mean(1) + 1e-10)), 10) if not hasattr(speech_pieces, "floor") else speech_pieces.floor
    speech_pieces.floor = floor
    on = db > floor + 14
    blobs = []
    i = 0
    while i < n:
        if on[i]:
            j = i
            while j < n and on[j]:
                j += 1
            blobs.append([i * 0.01, j * 0.01])
            i = j
        else:
            i += 1
    merged = []
    for b in blobs:
        if merged and b[0] - merged[-1][1] < max_gap:
            merged[-1][1] = b[1]
        else:
            merged.append(b)
    merged = [b for b in merged if b[1] - b[0] >= 0.15]
    out = []
    for b0, b1 in merged:
        x0 = max(0, b0 - pad_a) + s
        x1 = min(e - s, b1 + pad_b) + s
        if out and x0 <= out[-1][1]:
            out[-1][1] = x1
        else:
            out.append([x0, x1])
    # quantize to frames
    q = []
    for x0, x1 in out:
        f0, f1 = round(x0 * FPS), round(x1 * FPS)
        if f1 - f0 >= 4:
            q.append((f0, f1))
    return q

# ---------- words ----------
def load_words():
    segs = json.load(open(WORDS))
    ws = []
    for sg in segs:
        for w in sg["words"]:
            ws.append({"w": w["w"].strip(), "s": w["s"], "e": w["e"]})
    return ws

FIXES = [("gmap", "gym app"), ("gmail", "gym app"), ("best of all-in", "best award-winning"), ("ema", "AI"),
         ("series called skill", "this Claude skill"), ("ten by ten", "10/10"), ("10 by 10", "10/10"),
         ("funding sales", "sounding salesy"), ("funding", "sounding salesy"), ("generic art", "generic out"),
         ("cloud", "Claude"), ("clawed", "Claude")]

def map_words(ws, pieces, fixes, ranges):
    """map source words into output timeline; keep words whose midpoint is inside a kept piece"""
    out = []
    off = 0.0
    offs = []
    for f0, f1 in pieces:
        offs.append(off); off += (f1 - f0) / FPS
    lo, hi = pieces[0][0] / FPS, pieces[-1][1] / FPS
    for w in ws:
        if w["e"] < lo - 0.05 or w["s"] > hi + 0.05:
            continue
        best, bo = None, 0.0
        for k, (f0, f1) in enumerate(pieces):
            s0, s1 = f0 / FPS, f1 / FPS
            ov = min(s1, w["e"]) - max(s0, w["s"])
            if ov > bo:
                best, bo = k, ov
        wm = w["s"] + min(0.15, (w["e"] - w["s"]) / 2)
        if not any(a - 0.05 <= wm <= b + 0.05 for a, b in ranges):
            continue
        if best is None:
            # word sits in a removed gap (Whisper drift): snap to the nearest kept piece edge
            dists = []
            for k, (f0, f1) in enumerate(pieces):
                s0, s1 = f0 / FPS, f1 / FPS
                dists.append((min(abs(w["s"] - s1), abs(w["e"] - s0)), k))
            dd, best = min(dists)
            if dd > 1.5:
                continue
            s0, s1 = pieces[best][0] / FPS, pieces[best][1] / FPS
            if abs(w["e"] - s0) < abs(w["s"] - s1):
                w = dict(w, s=s0, e=s0 + 0.2)
            else:
                w = dict(w, s=s1 - 0.2, e=s1)
        # only keep if the word is inside the user ranges (not trimmed by a range edge)
        s0, s1 = pieces[best][0] / FPS, pieces[best][1] / FPS
        ns = max(s0, w["s"]) - s0 + offs[best]
        ne = min(s1, w["e"]) - s0 + offs[best]
        # stretched words: cap duration so the caption follows speech
        ne = min(ne, ns + 0.6)
        out.append({"w": w["w"], "s": ns, "e": ne})
    out.sort(key=lambda x: x["s"])
    # merge "-x" tokens and "%"
    m = []
    for w in out:
        t = w["w"]
        if t.lower().startswith("-award"):
            w["w"] = t[1:]; m.append(w); continue
        if m and (t.startswith("-") or t in ("%", "%.", "%,")):
            m[-1]["w"] += t; m[-1]["e"] = w["e"]; continue
        m.append(w)
    out = m
    norm = lambda x: re.sub(r"[^a-z0-9%/'-]", "", x.lower())
    for pat, rep in fixes:
        toks = pat.lower().split()
        i = 0
        while i <= len(out) - len(toks):
            if [norm(out[i + k]["w"]) for k in range(len(toks))] == [norm(t) for t in toks]:
                tail = re.sub(r"^.*?([.,!?;:]*)$", r"\1", out[i + len(toks) - 1]["w"])
                s0_, e0_ = out[i]["s"], out[i + len(toks) - 1]["e"]
                parts = (rep + tail).split()
                step = (e0_ - s0_) / len(parts)
                neww = [{"w": pw, "s": s0_ + k * step, "e": s0_ + (k + 1) * step} for k, pw in enumerate(parts)]
                out[i:i + len(toks)] = neww
                i += len(neww) - 1
            i += 1
    return out

def group_words(ws, maxw, maxch=16):
    groups, cur = [], []
    for i, w in enumerate(ws):
        gap = (w["s"] - ws[i - 1]["e"]) if i else 0
        txt = " ".join(x["w"] for x in cur + [w])
        if cur and (len(cur) >= maxw or gap > 0.35 or len(txt) > maxch or re.search(r"[.,!?;:]$", cur[-1]["w"])):
            groups.append(cur)
            cur = []
        cur.append(w)
    if cur:
        groups.append(cur)
    for i, g in enumerate(groups):
        nxt = groups[i + 1][0]["s"] if i + 1 < len(groups) else g[-1]["e"] + 0.4
        g_end = min(nxt - 0.02, g[-1]["e"] + 0.6)
        for w in g:
            w["gend"] = g_end
    return groups

# ---------- styles ----------
STYLES = {
    "hormozi": dict(font="montserrat-latin-900-normal.ttf", size=88, upper=True, maxw=3, maxch=18,
                    fg=(255, 255, 255), hi=(253, 224, 71), stroke=9, y=1130, pop=True,
                    grade=dict(contrast=1.05, sat=1.05, warm=0.0, lift=0.045), vignette=0.2, grain=0,
                    zoom="alt", gap=0.18, band=("yellow",)),
    "kallaway": dict(font="montserrat-latin-900-normal.ttf", size=78, upper=True, maxw=3, maxch=16,
                     fg=(247, 240, 232), hi=(255, 74, 46), stroke=0, shadow=True, y=1150, pop=True,
                     grade=dict(contrast=1.08, sat=0.95, warm=0.05, lift=0.045), vignette=0.42, grain=0.035,
                     zoom="push", gap=0.22, band=("accent",)),
    "tenten": dict(font="inter-latin-500-normal.ttf", size=50, upper=False, maxw=3, maxch=18,
                   fg=(255, 255, 255), hi=(255, 255, 255), stroke=0, shadow=True, y=1400, pop=False,
                   grade=dict(contrast=1.03, sat=1.0, warm=0.02, lift=0.03), vignette=0, grain=0,
                   zoom="none", gap=0.2, band=("none",), header=True),
    "plain": dict(font="inter-latin-500-normal.ttf", size=50, upper=False, maxw=3, maxch=18,
                  fg=(255, 255, 255), hi=(255, 255, 255), stroke=0, shadow=False, y=1400, pop=False,
                  grade=dict(contrast=1.04, sat=0.95, warm=0.03, lift=0.03), vignette=0, grain=0,
                  zoom="none", gap=0.22, band=("none",), plain=True),
    "cinematic": dict(font="inter-latin-600-normal.ttf", size=64, upper=False, maxw=5, maxch=24,
                      fg=(255, 255, 255), hi=(255, 214, 150), stroke=0, shadow=True, y=1160, pop=False,
                      grade=dict(contrast=1.08, sat=0.82, warm=0.07, lift=0.05), vignette=0.45, grain=0.05,
                      zoom="slow", gap=0.32, band=("serif",)),
}

def grade_lut(g):
    x = np.arange(256) / 255.0
    def curve(v, ch):
        v = (v - 0.5) * g["contrast"] + 0.5 + g["lift"]
        if ch == 0: v = v + g["warm"] * 0.5 * (1 - abs(v - 0.5) * 2) + g["warm"] * 0.15
        if ch == 2: v = v - g["warm"] * 0.5 * (1 - abs(v - 0.5) * 2)
        return np.clip(v, 0, 1)
    return [np.clip(curve(x, c) * 255, 0, 255).astype(np.uint8) for c in range(3)]

def vignette_mask(strength):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W * 0.62)) ** 2 + ((yy - H * 0.42) / (H * 0.62)) ** 2)
    m = 1 - strength * np.clip(d - 0.35, 0, 1) ** 1.6
    return np.clip(m, 0, 1)[..., None].astype(np.float32)

_fonts = {}
def font(name, size):
    k = (name, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(f"{FONTS}/{name}", size)
    return _fonts[k]

def ease_back(t):
    c1 = 1.70158; c3 = c1 + 1
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2

def draw_captions(img, t, groups, st):
    g = None
    for gr in groups:
        if gr[0]["s"] - 0.02 <= t < gr[0]["gend"]:
            g = gr
    if not g:
        return
    d = ImageDraw.Draw(img)
    f = font(st["font"], st["size"])
    words = [(w["w"].upper() if st["upper"] else w["w"]) for w in g]
    space = f.getlength(" ")
    widths = [f.getlength(x) for x in words]
    # wrap into lines max width 880
    lines, cur, cw = [], [], 0
    for i, wd in enumerate(widths):
        if cur and cw + space + wd > 860:
            lines.append(cur); cur, cw = [], 0
        cw = cw + (space if cur else 0) + wd
        cur.append(i)
    lines.append(cur)
    lh = int(st["size"] * 1.12)
    y0 = st["y"] - (len(lines) * lh) // 2
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for li, line in enumerate(lines):
        lw = sum(widths[i] for i in line) + space * (len(line) - 1)
        x = (W - lw) / 2 - 40  # nudge left of IG right rail
        x = max(70, x)
        y = y0 + li * lh
        for i in line:
            w = g[i]
            if t < w["s"] - 0.02 and st["pop"]:
                x += widths[i] + space
                continue
            active = w["s"] - 0.02 <= t < (g[i + 1]["s"] if i + 1 < len(g) else w["gend"])
            col = st["hi"] if active else st["fg"]
            sc = 1.0
            if st["pop"]:
                p = min(1, max(0, (t - w["s"] + 0.02) / 0.14))
                sc = 0.6 + 0.4 * ease_back(p) if p < 1 else 1.0
            fit = min(1.0, 860 / max(1, widths[i]))
            fs = max(10, int(st["size"] * sc * fit))
            ff = font(st["font"], fs)
            cx = x + widths[i] / 2; cy = y + st["size"] / 2
            if st.get("shadow"):
                sd.text((cx + 3, cy + 5), words[i], font=ff, fill=(0, 0, 0, 200), anchor="mm")
            ld.text((cx, cy), words[i], font=ff, fill=col + (255,), anchor="mm",
                    stroke_width=int(st["stroke"] * sc), stroke_fill=(0, 0, 0, 255))
            x += widths[i] + space
    if st.get("shadow"):
        shadow = shadow.filter(ImageFilter.GaussianBlur(7))
        img.alpha_composite(shadow)
    img.alpha_composite(layer)

def draw_band(img, t, text, st, total):
    """hook band at top, frames 0..~3s; slams in."""
    end = 3.2
    if not text or t > end + 0.25:
        return
    alpha = 1.0 if t < end else max(0, 1 - (t - end) / 0.25)
    kind = st["band"][0]
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    lines = text.split("|")
    y = 300
    for i, ln in enumerate(lines):
        p = min(1, max(0, (t - i * 0.12) / 0.22)) if i else 1.0  # first line on at frame 0
        if p <= 0:
            continue
        if kind == "serif":
            f = font("instrument-serif-latin-400-italic.ttf", 104)
            tw = f.getlength(ln)
            d.text(((W - tw) / 2 - 30, y), ln, font=f, fill=(255, 255, 255, int(255 * alpha * p)))
            y += 112
            continue
        f = font("montserrat-latin-900-normal.ttf", 82)
        ln = ln.upper()
        tw = f.getlength(ln)
        bg = (253, 224, 71) if kind == "yellow" and i == 0 else ((255, 74, 46) if kind == "accent" and i == 0 else (20, 15, 12))
        fg = (10, 10, 10) if kind == "yellow" and i == 0 else (255, 255, 255)
        off = int((1 - ease_back(p)) * -120) if i else 0
        x = 70 + off
        d.rounded_rectangle([x - 22, y - 12, x + tw + 22, y + 92], radius=14, fill=bg + (int(240 * alpha),))
        d.text((x, y - 4), ln, font=f, fill=fg + (int(255 * alpha),))
        y += 116
    img.alpha_composite(layer)

def find_panels(spec, ws):
    """panel triggers: {"from": "word phrase", "to": "word phrase", "img": name}; searched in order."""
    out = []; pos = 0
    norm = lambda x: re.sub(r"[^a-z0-9%/]", "", x.lower())
    def find(ph, start):
        toks = [norm(t) for t in ph.split()]
        for i in range(start, len(ws) - len(toks) + 1):
            if all(norm(ws[i + k]["w"]).startswith(toks[k]) for k in range(len(toks))):
                return i
        return None
    for p in spec.get("panels", []):
        i = find(p["from"], pos)
        if i is None:
            print("WARN panel start not found", p); continue
        j = find(p["to"], i) if p.get("to") else None
        if j is None:
            print("WARN panel end not found", p); j = min(len(ws) - 1, i + 8)
        jj = j + len(p["to"].split()) - 1 if p.get("to") else j
        jj = min(jj, len(ws) - 1)
        out.append((ws[i]["s"] - 0.05, ws[jj]["e"] + 0.25, p["img"]))
        pos = jj + 1
    return out

_pimg = {}
def panel_img(name):
    if name not in _pimg:
        _pimg[name] = np.asarray(Image.open(f"{ROOT}/work/panels/{name}.png").convert("RGB"))
    return _pimg[name]

PH = 880
def compose_split(fr, t, pan):
    s, e, name = pan
    img = panel_img(name)
    out = np.empty_like(fr)
    # speaker: centred on face in the lower area
    sh = H - PH
    y0 = int(H * 0.40 - sh * 0.42)
    y0 = max(0, min(H - sh, y0))
    out[PH:] = fr[y0:y0 + sh]
    p = min(1, max(0, (t - s) / 0.22))
    q = min(1, max(0, (e - t) / 0.18))
    k = ease_back(p) if p < 1 else 1
    off = int((1 - min(k, 1.0)) * -PH) if p < 1 else 0
    if q < 1:
        off = int(-(1 - q) * PH)
    drift = int((t - s) * 6) % 1  # placeholder for subtle life
    pane = img
    if off < 0:
        out[:PH] = (fr[:PH] * 0.35).astype(np.uint8)
        vis = PH + off
        if vis > 0:
            out[:vis] = pane[PH - vis:]
    else:
        out[:PH] = pane
    return out

_topgrad = None
def draw_header(img, t, spec, pans):
    """10/10 list style: serif title at top + small image card + 'Q.n' label that switches per question."""
    global _topgrad
    if _topgrad is None:
        a = np.zeros((H, W), np.uint8)
        for y in range(820):
            a[y] = int(150 * (1 - y / 820) ** 1.4)
        _topgrad = Image.fromarray(np.dstack([np.zeros((H, W, 3), np.uint8), a]), "RGBA")
    img.alpha_composite(_topgrad)
    d = ImageDraw.Draw(img)
    title = spec.get("header_title", "")
    first = pans[0][0] if pans else 1e9
    cx = W / 2 - 30
    if t < first:
        for (nm, box) in [("a", (0, 0, 540, 700)), ("b", (540, 0, 1080, 700)), ("c", (0, 1380, 540, 1920)), ("d", (540, 1380, 1080, 1920))]:
            img.alpha_composite(collage_img(nm, box[2] - box[0], box[3] - box[1]), (box[0], box[1]))
        img.alpha_composite(_topgrad)
        f = font("instrument-serif-latin-400-normal.ttf", 92)
        lines = spec.get("header_intro", title).split("|")
        y = 300
        for ln in lines:
            d.text((cx, y), ln, font=f, fill=(255, 255, 255, 255), anchor="ma")
            y += 96
        return
    f = font("instrument-serif-latin-400-normal.ttf", 58)
    d.text((cx, 262), title, font=f, fill=(255, 255, 255, 255), anchor="ma")
    idx = max(i for i, p in enumerate(pans) if p[0] <= t)
    s0 = pans[idx][0]
    card = card_img(spec["panels"][idx]["img"])
    cw, ch = card.size
    x0, y0 = int(cx - cw / 2), 345
    p = min(1, max(0, (t - s0) / 0.2))
    if p < 1:
        c2 = card.copy(); c2.putalpha(int(255 * p)); img.alpha_composite(c2, (x0, y0))
    else:
        img.alpha_composite(card, (x0, y0))
    d.text((x0, y0 + ch + 10), f"Q.{idx + 1}", font=font("instrument-serif-latin-400-normal.ttf", 46), fill=(255, 255, 255, 255))

_coll = {}
def collage_img(name, cw, ch):
    k = (name, cw, ch)
    if k not in _coll:
        im = Image.open(f"{ROOT}/work/collage/{name}.jpg").convert("RGB")
        r = max(cw / im.width, ch / im.height)
        im = im.resize((int(im.width * r + 1), int(im.height * r + 1)), Image.LANCZOS)
        l, tp = (im.width - cw) // 2, (im.height - ch) // 2
        _coll[k] = im.crop((l, tp, l + cw, tp + ch)).convert("RGBA")
    return _coll[k]

_cards = {}
def card_img(name, cw=600, ch=338):
    if name not in _cards:
        pth = f"{ROOT}/work/cards/{name}.jpg"
        if not os.path.exists(pth):
            pth = f"{ROOT}/work/panels/{name}.png"
        im = Image.open(pth).convert("RGB")
        r = max(cw / im.width, ch / im.height)
        im = im.resize((int(im.width * r + 1), int(im.height * r + 1)), Image.LANCZOS)
        l, tp = (im.width - cw) // 2, (im.height - ch) // 2
        _cards[name] = im.crop((l, tp, l + cw, tp + ch)).convert("RGBA")
    return _cards[name]

def draw_cta(img, t, total, text):
    if not text or t < total - 3.0:
        return
    p = min(1, (t - (total - 3.0)) / 0.25)
    f = font("montserrat-latin-900-normal.ttf", 62)
    tw = f.getlength(text)
    layer = Image.new("RGBA", img.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y = 330 + int((1 - ease_back(p)) * 40)
    x = max(70, (W - tw) / 2 - 40)
    d.rounded_rectangle([x - 26, y - 16, x + tw + 26, y + 80], radius=18, fill=(255, 255, 255, int(235 * p)))
    d.text((x, y - 6), text, font=f, fill=(10, 10, 10, int(255 * p)))
    img.alpha_composite(layer)

# ---------- render ----------
def render(spec, preview=False):
    st = STYLES[spec["style"]]
    pieces = []
    for s, e in spec["ranges"]:
        pieces += speech_pieces(s, e, spec.get("gap", st["gap"]))
    total_f = sum(f1 - f0 for f0, f1 in pieces)
    total = total_f / FPS
    ws = map_words(load_words(), pieces, FIXES + [tuple(x) for x in spec.get("fixes", [])], spec["ranges"])
    groups = group_words(ws, st["maxw"], st["maxch"])
    pans = find_panels(spec, ws)
    os.makedirs(f"{ROOT}/work/{spec['id']}", exist_ok=True)
    wd = f"{ROOT}/work/{spec['id']}"
    json.dump({"pieces": pieces, "words": ws}, open(f"{wd}/cut.json", "w"))
    # audio
    a = audio()
    parts = []
    fade = int(SR * 0.006)
    for f0, f1 in pieces:
        seg = a[int(f0 / FPS * SR):int(f1 / FPS * SR)].copy()
        seg[:fade] *= np.linspace(0, 1, fade)
        seg[-fade:] *= np.linspace(1, 0, fade)
        parts.append(seg)
    cut = np.concatenate(parts)
    raw_wav = f"{wd}/cut.wav"
    with wave.open(raw_wav, "wb") as wf:
        wf.setnchannels(1); wf.setsampwidth(2); wf.setframerate(SR)
        wf.writeframes((np.clip(cut, -1, 1) * 32767).astype(np.int16).tobytes())
    out = f"{ROOT}/final/{spec['id']}.mp4" if not st.get("plain") else f"{wd}/plain.mp4"
    enc = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
                            "-i", "-", "-i", raw_wav,
                            "-af", "highpass=f=70,acompressor=threshold=-20dB:ratio=3:attack=5:release=80,loudnorm=I=-14:TP=-1.5:LRA=9,aresample=48000",
                            "-c:v", "h264_videotoolbox", "-b:v", "14M", "-profile:v", "high", "-pix_fmt", "yuv420p",
                            "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", "-shortest", out],
                           stdin=subprocess.PIPE)
    luts = grade_lut(st["grade"])
    vig = vignette_mask(st["vignette"]) if st["vignette"] else None
    rng = np.random.default_rng(1)
    grain_tiles = [(rng.normal(0, 255 * st["grain"], (H // 2, W // 2)).astype(np.float32)) for _ in range(6)] if st["grain"] else None
    fi = 0
    for pi, (f0, f1) in enumerate(pieces):
        n = f1 - f0
        dec = subprocess.Popen(["ffmpeg", "-v", "error", "-ss", f"{f0 / FPS + AV_OFF:.4f}", "-i", PROXY, "-frames:v", str(n),
                                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        last = None
        for k in range(n):
            buf = dec.stdout.read(W * H * 3)
            if len(buf) < W * H * 3:
                fr = last
            else:
                fr = np.frombuffer(buf, np.uint8).reshape(H, W, 3)
            last = fr
            t = fi / FPS
            # zoom
            if st["zoom"] == "alt":
                z = 1.0 if pi % 2 == 0 else 1.14
            elif st["zoom"] == "none":
                z = 1.0
            elif st["zoom"] == "push":
                z = 1.10 + 0.05 * (k / max(1, n)) + (0.04 if pi % 3 == 1 else 0)
            else:
                z = 1.02 + 0.07 * (t / max(1, total))
            if z != 1.0:
                cw, ch = W / z, H / z
                cx, cy = W / 2, H * 0.40
                x0 = int(np.clip(cx - cw / 2, 0, W - cw)); y0 = int(np.clip(cy - ch * 0.40, 0, H - ch))
                fr = cv2.resize(fr[y0:y0 + int(ch), x0:x0 + int(cw)], (W, H), interpolation=cv2.INTER_LINEAR)
            pan = next((pp for pp in pans if pp[0] <= t < pp[1]), None)
            fr = np.stack([cv2.LUT(fr[..., c], luts[c]) for c in range(3)], -1)
            if st["sat"] if False else st["grade"]["sat"] != 1.0:
                gray = fr.mean(2, keepdims=True)
                fr = gray + (fr - gray) * st["grade"]["sat"]
            fr = fr.astype(np.float32)
            if vig is not None:
                fr *= vig
            if grain_tiles:
                gt = cv2.resize(grain_tiles[fi % 6], (W, H), interpolation=cv2.INTER_NEAREST)
                fr += gt[..., None]
            fr = np.clip(fr, 0, 255).astype(np.uint8)
            if st.get("header"):
                SH = 250  # move speaker down so the title card sits above the head
                top = cv2.GaussianBlur(cv2.resize(fr[:60], (W, SH)), (0, 0), 12)
                fr = np.vstack([(top * 0.6).astype(np.uint8), fr[:H - SH]])
            if st.get("plain"):
                enc.stdin.write(fr.tobytes()); fi += 1
                continue
            if pan and not st.get("header"):
                fr = compose_split(fr, t, pan)
            img = Image.fromarray(fr).convert("RGBA")
            if st.get("header"):
                draw_header(img, t, spec, pans)
                pan = None
            else:
                draw_band(img, t, "" if pan else spec.get("hook_text", ""), st, total)
            in_band = t < 3.4 and spec.get("hook_text")
            draw_captions(img, t, groups, dict(st, y=PH + 40) if pan else st)
            draw_cta(img, t, total, spec.get("cta_text", ""))
            enc.stdin.write(np.asarray(img.convert("RGB")).tobytes())
            fi += 1
            if preview and fi >= FPS * 6:
                break
        dec.stdout.close(); dec.wait()
        if preview and fi >= FPS * 6:
            break
    enc.stdin.close(); enc.wait()
    if st.get("plain"):
        print(f"DONE plain {out}"); return total
    # poster
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "0.5", "-i", out, "-frames:v", "1", "-q:v", "3", f"{ROOT}/final/{spec['id']}.jpg"])
    print(f"DONE {spec['id']} {total:.1f}s -> {out}")
    return total

if __name__ == "__main__":
    specs = json.load(open(sys.argv[1]))
    ids = sys.argv[2].split(",")
    for sp in specs:
        if sp["id"] in ids or ids == ["all"]:
            if "--plain" in sys.argv:
                sp = dict(sp, style="plain", gap=STYLES[sp["style"]]["gap"])
            render(sp, preview="--preview" in sys.argv)
