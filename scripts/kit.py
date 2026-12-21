"""Generate index.html for reel 01 in the kayvon.ai paper-cut explainer style.
python3 build.py  (reads ../work/01_most-powerful-claude-skill/cut.json)
"""
import json, math, random, html, os, subprocess, sys

ROOT = os.environ.get("PAPERCUT_ROOT", os.getcwd())
REEL = os.environ.get("REEL", "01_most-powerful-claude-skill")
CUT = json.load(open(f"{ROOT}/work/{REEL}/cut.json"))
WORDS = CUT["words"]
DUR = round(float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f"{ROOT}/work/{REEL}/plain.mp4"]).decode()) - 0.02, 2)
W, H = 1080, 1920
CTA = ("COMMENT", "\u201cSKILL\u201d", "comment")   # line1, line2, trigger word
SFX = []   # (t, name, gain)
def sfx(t, name, gain=1.0, dur=None):
    SFX.append((round(t, 3), name, gain, dur))

# ---------------------------------------------------------------- beats
# (start, end, mode, scene_fn_name, banner)
BEATS = []  # set by reels/<id>.py

def mode_at(t):
    for b in BEATS:
        if b[0] <= t < b[1]:
            return b[2]
    return "speaker"

def wt(word, after=0.0, within=None, default=None):
    """time of first word (case-insensitive prefix) at/after `after`; falls back to `default` or after+0.4"""
    for w in WORDS:
        if w["s"] >= after - 0.01 and w["w"].lower().strip(".,").startswith(word.lower()):
            if within is None or w["s"] <= after + within:
                return w["s"]
            break
    return default if default is not None else after + 0.4

R = random.Random(7)
def r(a, b):
    return R.uniform(a, b)

JS = []          # timeline statements
HTMLX = {}       # sid -> extra html (videos) inside scene wrapper
FLASHES = []     # times of white flash + flare
CANVASES = []    # (canvas_id, kind, start, dur)

# ---------------------------------------------------------------- svg kit
def sparkle(x, y, s, fill="#fff8e7", cls="", ident=""):
    p = f"M0,-{s} Q{s*0.12},-{s*0.12} {s},0 Q{s*0.12},{s*0.12} 0,{s} Q-{s*0.12},{s*0.12} -{s},0 Q-{s*0.12},-{s*0.12} 0,-{s} Z"
    i = f' id="{ident}"' if ident else ""
    return f'<g transform="translate({x:.0f},{y:.0f})"><path{i} class="{cls}" d="{p}" fill="{fill}"/></g>'

def stars(n, w, h, seed, big=6):
    rr = random.Random(seed)
    out = []
    for _ in range(n):
        x, y = rr.uniform(0, w), rr.uniform(0, h)
        rad = rr.choice([1.2, 1.6, 2.2, 2.8])
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rad}" fill="#fff4e0" opacity="{rr.uniform(.35,.9):.2f}"/>')
    for k in range(big):
        out.append(sparkle(rr.uniform(40, w - 40), rr.uniform(40, h - 40), rr.uniform(9, 16), cls="twk"))
    return "".join(out)

def sky(w, h, top="#1e1140", mid="#2b1857", glow="#4a2a86", seed=1, nstars=70):
    gid = f"sk{seed}"
    return (f'<defs><radialGradient id="{gid}" cx="50%" cy="45%" r="70%"><stop offset="0" stop-color="{glow}"/>'
            f'<stop offset=".55" stop-color="{mid}"/><stop offset="1" stop-color="{top}"/></radialGradient></defs>'
            f'<rect width="{w}" height="{h}" fill="url(#{gid})"/>' + stars(nstars, w, h, seed))

def cloud(cx, cy, w, colors, seed, flip=False, step=26):
    """stacked paper cloud: scalloped ellipse; each inner layer smaller and higher, cut paper with shadow"""
    rr = random.Random(seed)
    n = 16
    a, b = w * 0.42, w * 0.17
    bumps = []
    for i in range(n):
        th = i / n * math.tau
        top = math.sin(th) < 0
        rad = w * (rr.uniform(0.085, 0.13) if top else rr.uniform(0.06, 0.085))
        bumps.append((math.cos(th) * a, math.sin(th) * b * (1.25 if top else 0.9), rad))
    out = [f'<g transform="translate({cx},{cy}){" scale(-1,1)" if flip else ""}">']
    for li, col in enumerate(colors):
        k = 1 - li * 0.12
        dy = -li * step
        shapes = [f'<ellipse cx="0" cy="{dy:.0f}" rx="{a*k:.0f}" ry="{b*1.2*k:.0f}" fill="{col}"/>']
        for bx, by, br in bumps:
            shapes.append(f'<circle cx="{bx*k:.0f}" cy="{by*k+dy:.0f}" r="{br*k:.0f}" fill="{col}"/>')
        out.append(f'<g filter="url(#paper)">{"".join(shapes)}</g>')
    out.append("</g>")
    return "".join(out)

PURPLE = ["#3a2266", "#58338c", "#8549ab", "#c27bb6", "#eeb2c3"]
PINK = ["#4a2a72", "#8a4fa8", "#c77fb4", "#e9a4be", "#f7cdd6"]
MINT = ["#163a44", "#1e5a5a", "#2c8577", "#5fb99c", "#a9e6cc"]

def claude_burst(size, ident=""):
    rr = random.Random(11)
    rays = []
    for i in range(12):
        a = i / 12 * math.tau + rr.uniform(-.08, .08)
        L = size * rr.uniform(0.75, 1.0)
        x2, y2 = math.cos(a) * L, math.sin(a) * L
        rays.append(f'<line x1="0" y1="0" x2="{x2:.1f}" y2="{y2:.1f}"/>')
    i = f' id="{ident}"' if ident else ""
    return (f'<g{i}><g stroke="#d97757" stroke-width="{size*0.2:.0f}" stroke-linecap="round" filter="url(#paper)">{"".join(rays)}</g></g>')

def satellite(x, y, s=1.0, rot=0, ident=""):
    i = f' id="{ident}"' if ident else ""
    panel = lambda px: (f'<g filter="url(#paper)"><rect x="{px}" y="-34" width="120" height="68" fill="#2b3a86" stroke="#c89b4a" stroke-width="6"/>'
                        f'<line x1="{px+40}" y1="-34" x2="{px+40}" y2="34" stroke="#4d61b8" stroke-width="4"/>'
                        f'<line x1="{px+80}" y1="-34" x2="{px+80}" y2="34" stroke="#4d61b8" stroke-width="4"/>'
                        f'<line x1="{px}" y1="0" x2="{px+120}" y2="0" stroke="#4d61b8" stroke-width="4"/></g>')
    return (f'<g transform="translate({x},{y}) rotate({rot}) scale({s})"><g{i}>'
            f'<rect x="-150" y="-6" width="300" height="12" fill="#8f8a84"/>'
            + panel(-200) + panel(80) +
            '<g filter="url(#paper)"><rect x="-58" y="-56" width="116" height="104" rx="10" fill="#d67354"/>'
            '<rect x="-58" y="30" width="116" height="18" rx="6" fill="#a9553b"/>'
            '<circle cx="0" cy="-6" r="34" fill="#ece4d6"/><circle cx="0" cy="-6" r="26" fill="#d67354"/>'
            '<circle cx="-9" cy="-10" r="4" fill="#1c1b17"/><circle cx="9" cy="-10" r="4" fill="#1c1b17"/>'
            '<path d="M-9,4 Q0,12 9,4" stroke="#1c1b17" stroke-width="3" fill="none"/></g>'
            '<g filter="url(#paper)"><rect x="-8" y="-84" width="16" height="30" fill="#ece4d6"/><ellipse cx="0" cy="-88" rx="22" ry="9" fill="#f5e9c8"/></g>'
            '</g></g>')

def block_char(x, y, s=1.0, shirt="#e0b43a", skin="#d99a73", hair="#1c1b17", ident="", phone=False, wave=False):
    i = f' id="{ident}"' if ident else ""
    hairs = "".join(f'<circle cx="{-55+k*22}" cy="-128" r="{r(16,22):.0f}" fill="{hair}"/>' for k in range(6))
    ph = ('<rect x="10" y="-40" width="34" height="54" rx="5" fill="#2a2a33"/><rect x="15" y="-34" width="24" height="40" rx="3" fill="#7fd0ff"/>' if phone else "")
    arm = ('<g id="%s-arm"><rect x="58" y="-150" width="24" height="90" rx="10" fill="%s"/></g>' % (ident or "c", skin)) if wave else ""
    return (f'<g transform="translate({x},{y}) scale({s})"><g{i} filter="url(#paper)">'
            f'<rect x="-50" y="0" width="100" height="70" fill="{shirt}"/><rect x="-36" y="70" width="22" height="30" fill="#2a2440"/><rect x="14" y="70" width="22" height="30" fill="#2a2440"/>'
            f'<rect x="-62" y="-120" width="124" height="124" rx="8" fill="{skin}"/>{hairs}'
            f'<rect x="-62" y="-140" width="124" height="34" rx="10" fill="{hair}"/>'
            f'<rect x="-30" y="-70" width="10" height="16" fill="#1c1b17"/><rect x="20" y="-70" width="10" height="16" fill="#1c1b17"/>'
            f'<path d="M-12,-36 Q0,-26 12,-36" stroke="#1c1b17" stroke-width="4" fill="none"/>'
            f'<circle cx="-40" cy="-40" r="8" fill="#e47a6a" opacity=".6"/><circle cx="40" cy="-40" r="8" fill="#e47a6a" opacity=".6"/>'
            f'{ph}{arm}</g></g>')

def card(x, y, name, color, s=1.0, ident="", sub="awwwards.com"):
    i = f' id="{ident}"' if ident else ""
    return (f'<g transform="translate({x},{y}) scale({s})"><g{i} filter="url(#paper)">'
            f'<rect x="-120" y="-66" width="240" height="132" fill="#ece4d6"/>'
            f'<rect x="-120" y="-66" width="50" height="132" fill="{color}"/>'
            f'<path d="M-95,-14 Q-93,-2 -81,0 Q-93,2 -95,14 Q-97,2 -109,0 Q-97,-2 -95,-14Z" fill="#fff"/>'
            f'<text x="-56" y="-6" font-family="Inter" font-weight="700" font-size="21" fill="#1c1b17">{html.escape(name)}</text>'
            f'<text x="-56" y="24" font-family="IBM Plex Mono" font-size="14" fill="#8a8278">{sub}</text>'
            f'</g></g>')

def brackets(x, y, w, h, ident, col="#e0b040"):
    L = 34
    pts = [(x - w/2, y - h/2, 1, 1), (x + w/2, y - h/2, -1, 1), (x - w/2, y + h/2, 1, -1), (x + w/2, y + h/2, -1, -1)]
    ps = "".join(f'<path d="M{px+sx*L},{py} L{px},{py} L{px},{py+sy*L}" stroke="{col}" stroke-width="6" fill="none"/>' for px, py, sx, sy in pts)
    return f'<g id="{ident}">{ps}</g>'

def beam(x1, y1, x2, y2, w1, w2, ident):
    ang = math.atan2(y2 - y1, x2 - x1)
    nx, ny = -math.sin(ang), math.cos(ang)
    pts = [(x1 + nx*w1, y1 + ny*w1), (x1 - nx*w1, y1 - ny*w1), (x2 - nx*w2, y2 - ny*w2), (x2 + nx*w2, y2 + ny*w2)]
    gid = ident + "g"
    return (f'<defs><linearGradient id="{gid}" gradientUnits="userSpaceOnUse" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">'
            f'<stop offset="0" stop-color="#ffffff" stop-opacity=".9"/><stop offset="1" stop-color="#bfe9ff" stop-opacity=".15"/></linearGradient></defs>'
            f'<polygon id="{ident}" points="{" ".join(f"{a:.0f},{b:.0f}" for a, b in pts)}" fill="url(#{gid})"/>')

def desk(w=1080, h=1920, top=1260):
    return (f'<rect y="{top}" width="{w}" height="{h-top}" fill="#5a3a2a"/>'
            f'<rect y="{top}" width="{w}" height="22" fill="#7a5238"/>'
            f'<g filter="url(#paper)"><rect x="90" y="{top+250}" width="150" height="170" rx="10" fill="#ece4d6"/><rect x="90" y="{top+300}" width="150" height="40" fill="#c9573c"/>'
            f'<path d="M240,{top+290} q70,10 50,70 q-10,40 -50,40" stroke="#ece4d6" stroke-width="22" fill="none"/></g>'
            f'<g filter="url(#paper)"><path d="M820,{top+240} L980,{top+240} L955,{top+430} L845,{top+430}Z" fill="#c9573c"/>'
            f'<path d="M900,{top+240} C840,{top+120} 820,{top+60} 860,{top+20} C900,{top+90} 910,{top+170} 900,{top+240}Z" fill="#46b06a"/>'
            f'<path d="M905,{top+240} C960,{top+130} 990,{top+90} 1010,{top+70} C1000,{top+150} 960,{top+210} 905,{top+240}Z" fill="#3a9a5c"/></g>'
            f'<g filter="url(#paper)"><rect x="360" y="{top+520}" width="300" height="22" rx="4" fill="#d7b33a" transform="rotate(-4 510 {top+530})"/>'
            f'<rect x="340" y="{top+555}" width="340" height="26" rx="4" fill="#2f7a73" transform="rotate(-2 510 {top+565})"/></g>')

def window(x, y, w, h):
    return (f'<g filter="url(#paper)"><rect x="{x}" y="{y}" width="{w}" height="{h}" fill="#ece4d6"/>'
            f'<rect x="{x+14}" y="{y+14}" width="{w-28}" height="{h-28}" fill="#1f1442"/>'
            f'<rect x="{x+w/2-7}" y="{y}" width="14" height="{h}" fill="#ece4d6"/><rect x="{x}" y="{y+h/2-7}" width="{w}" height="14" fill="#ece4d6"/></g>'
            + "".join(sparkle(x + 40 + k * (w - 80) / 3, y + 40 + (k % 2) * (h - 80), 8) for k in range(4)))

# ---------------------------------------------------------------- scenes
# each returns (svg_inner, viewbox_h) and appends tweens to JS
def cam(sid, t0, t1, z=1.07, ox="50%", oy="50%", z0=1.0, ease="sine.inOut"):
    JS.append(f'tl.fromTo("#{sid}-wrap",{{scale:{z0}}},{{scale:{z},duration:{t1-t0:.2f},ease:"{ease}",transformOrigin:"{ox} {oy}"}},{t0:.2f});')

def vid(sid, ident, src, x, y, w, h, t0, dur, radius=0, extra="", ms=0.0):
    HTMLX.setdefault(sid, []).append(
        f'<video id="{ident}" class="clip" src="{src}" muted playsinline data-start="{t0:.2f}" data-duration="{dur:.2f}" data-media-start="{ms}" data-track-index="7" '
        f'style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{h}px;object-fit:cover;border-radius:{radius}px;{extra}"></video>')

def site_card(x, y, slug, label, color, s=1.0, ident=""):
    i = f' id="{ident}"' if ident else ""
    cid = f"clp{abs(hash((slug, x, y, ident))) % 10**8}"
    return (f'<g transform="translate({x},{y}) scale({s})"><g{i}><g filter="url(#paper)">'
            f'<rect x="-150" y="-104" width="300" height="208" fill="#ece4d6"/>'
            f'<rect x="-150" y="-104" width="300" height="30" fill="{color}"/>'
            f'<circle cx="-132" cy="-89" r="5" fill="#fff" opacity=".85"/><circle cx="-116" cy="-89" r="5" fill="#fff" opacity=".6"/>'
            f'<text x="-100" y="-83" font-family="Inter" font-weight="700" font-size="15" fill="#fff">{html.escape(label)}</text></g>'
            f'<clipPath id="{cid}"><rect x="-140" y="-68" width="280" height="164"/></clipPath>'
            f'<image href="assets/sites/{slug}.jpg" x="-140" y="-68" width="280" height="164" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
            f'</g></g>')

def hl(sid, k, x, y, r, t):
    """bloom orb + diamond chevrons + dashed ring, fired at t (ref highlight)"""
    hid = f"{sid}-hl{k}"
    sfx(t, "fairy_magic_sparkle", 0.35)
    ch = "".join(f'<path d="M{x+dx*r*1.05-dy*18:.0f},{y+dy*r*1.05-dx*18:.0f} L{x+dx*r*1.2:.0f},{y+dy*r*1.2:.0f} L{x+dx*r*1.05+dy*18:.0f},{y+dy*r*1.05+dx*18:.0f}" stroke="#f2d27a" stroke-width="5" fill="none"/>'
                 for dx, dy in [(1, 0), (-1, 0), (0, 1), (0, -1)])
    svg = (f'<g id="{hid}" opacity="0"><circle cx="{x}" cy="{y}" r="{r*1.6:.0f}" fill="url(#glow)"/>'
           f'<g id="{hid}r"><circle cx="{x}" cy="{y}" r="{r:.0f}" fill="none" stroke="#fff" stroke-width="3" stroke-dasharray="14 10" opacity=".8"/></g>'
           f'<g id="{hid}c">{ch}</g></g>')
    JS.append(f'tl.fromTo("#{hid}",{{opacity:0}},{{keyframes:[{{opacity:1,duration:.08}},{{opacity:1,duration:.5}},{{opacity:0,duration:.35}}],immediateRender:false}},{t:.2f});')
    JS.append(f'tl.fromTo("#{hid}r",{{scale:.5,rotation:0,svgOrigin:"{x} {y}"}},{{scale:1.15,rotation:90,duration:.9,ease:"power2.out",immediateRender:false}},{t:.2f});')
    JS.append(f'tl.fromTo("#{hid}c",{{scale:1.6,svgOrigin:"{x} {y}"}},{{scale:1,duration:.3,ease:"back.out(2)",immediateRender:false}},{t:.2f});')
    return svg

def flash(t):
    FLASHES.append(t)
    sfx(t - 0.02, "camera_shutter_hard_click", 0.55); sfx(t - 0.25, "cinematic_whoosh_fast_transition", 0.7)

def rays(n, L, op=.18, ident=""):
    i = f' id="{ident}"' if ident else ""
    return f'<g{i}>' + "".join(f'<polygon points="0,0 {math.cos(a)*L:.0f},{math.sin(a)*L:.0f} {math.cos(a+.07)*L:.0f},{math.sin(a+.07)*L:.0f}" fill="#fff7ea" opacity="{op}"/>' for a in [k * math.tau / n for k in range(n)]) + '</g>'

SITES = [("dwell-a-new-way-home", "dwell.au", "#3d6fe0"), ("booleansequence", "booleanSequence", "#7b4fd6"), ("fine-acts", "fineacts.co", "#2f9a58"),
         ("fit-design-1", "fitdesignldn.com", "#e0a43a"), ("autopilot", "autopilot", "#d63a3a"), ("the-content-architecture", "content-architecture", "#2f9a9a"),
         ("ethiack", "ethiack.com", "#1f8a5a"), ("baseline-studio", "baseline.agency", "#8a6ad6"), ("monument", "monument.tv", "#d6553b")]
GYM = [("fit-and-you", "fit-and-you", "#d6553b"), ("ethos-sport-fitness-template", "ethos-fitness", "#7b4fd6"), ("skulpt-fitness", "skulptfitness.nl", "#2f9a58"), ("essor-fitness", "essor-fitness", "#3d6fe0")]


def twinkles(sid, t0, t1):
    JS.append(f'gsap.utils.toArray("#{sid} .twk").forEach((e,i)=>{{tl.fromTo(e,{{scale:.4,opacity:.5,transformOrigin:"50% 50%"}},{{scale:1.15,opacity:1,duration:.5,repeat:{max(1,int((t1-t0)/0.5))},yoyo:true,ease:"sine.inOut"}},{t0:.2f}+(i%4)*.12);}});')

def pop(sel, t, dur=0.28, frm=0.2, ease="back.out(2.2)", snd=True):
    if snd:
        sfx(t, random.Random(int(t*100)).choice(["long_pop", "hard_pop_click", "long_pop"]), 0.32)
    JS.append(f'tl.fromTo("{sel}",{{scale:{frm},opacity:0,transformOrigin:"50% 50%"}},{{scale:1,opacity:1,duration:{dur},ease:"{ease}"}},{t:.2f});')

def s_hook(sid, t0, t1):
    svg = sky(W, 960, seed=1) + '<circle cx="860" cy="250" r="36" fill="#3f8f8a" filter="url(#paper)"/>'
    svg += f'<g id="{sid}-cam">' + cloud(640, 640, 820, PURPLE, 3) + cloud(120, 930, 640, MINT, 4)
    svg += '<circle cx="560" cy="600" r="330" fill="url(#glow)"/>'
    svg += '<g transform="translate(560,600)"><g id="hk-star">' + \
           '<g filter="url(#paper)"><path d="M0,-150 L34,-34 L150,0 L34,34 L0,150 L-34,34 L-150,0 L-34,-34Z" fill="#f2c14e"/>' \
           '<path d="M0,-150 L34,-34 L0,0Z M150,0 L34,34 L0,0Z M0,150 L-34,34 L0,0Z M-150,0 L-34,-34 L0,0Z" fill="#d99a2b"/>' \
           '<path d="M-90,-90 L-10,-26 L0,0 L-26,-10Z M90,-90 L26,-10 L0,0 L10,-26Z M90,90 L10,26 L0,0 L26,10Z M-90,90 L-26,10 L0,0 L-10,26Z" fill="#f6d27a"/></g></g>' \
           '<g id="hk-burst" opacity="0">' + claude_burst(170) + '</g></g>'
    svg += sparkle(400, 500, 18, cls="twk") + sparkle(720, 470, 14, cls="twk") + sparkle(690, 760, 16, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.08, "55%", "60%")
    pop("#hk-star", t0, 0.3, 0.6)
    JS.append(f'tl.fromTo("#hk-star",{{rotation:-30,svgOrigin:"0 0"}},{{rotation:20,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    tc = wt("Claude")
    JS.append(f'tl.to("#hk-star",{{scale:0,opacity:0,duration:.18,ease:"back.in(2)"}},{tc-0.1:.2f});')
    JS.append(f'tl.fromTo("#hk-burst",{{scale:.2,opacity:0,rotation:-60,svgOrigin:"0 0"}},{{scale:1,opacity:1,rotation:0,duration:.35,ease:"back.out(2)"}},{tc:.2f});')
    JS.append(f'tl.to("#hk-burst",{{rotation:40,svgOrigin:"0 0",duration:{t1-tc:.2f},ease:"none"}},{tc+0.35:.2f});')
    twinkles(sid, t0, t1)
    return svg, 960

def s_doc(sid, t0, t1):
    svg = sky(W, 960, seed=2) + f'<g id="{sid}-cam">'
    rays = "".join(f'<polygon points="0,0 {math.cos(a)*900:.0f},{math.sin(a)*900:.0f} {math.cos(a+.12)*900:.0f},{math.sin(a+.12)*900:.0f}" fill="#fff3e6" opacity=".16"/>' for a in [k * math.tau / 14 for k in range(14)])
    svg += f'<g transform="translate(540,470)"><g id="dc-rays">{rays}</g></g>'
    svg += cloud(820, 560, 700, PURPLE, 5) + cloud(150, 600, 560, PURPLE[:4], 6, flip=True)
    svg += '<circle cx="540" cy="470" r="360" fill="url(#glow)"/>' 
    svg += ('<g transform="translate(540,470)"><g id="dc-doc"><g filter="url(#paper)">'
            '<rect x="-150" y="-200" width="300" height="400" fill="#d6553b"/>'
            '<rect x="-132" y="-182" width="264" height="364" fill="#efe6d6"/><path d="M92,-182 L132,-142 L92,-142Z" fill="#cfc4b2"/></g>'
            '<g transform="translate(0,-30) scale(.55)">' + claude_burst(170) + '</g>'
            '<text x="0" y="140" text-anchor="middle" font-family="IBM Plex Mono" font-size="28" fill="#7a7266">SKILL.md</text></g></g>')
    svg += cloud(130, 950, 620, MINT, 7) + cloud(960, 990, 520, MINT, 8)
    svg += sparkle(330, 330, 16, cls="twk") + sparkle(760, 300, 20, cls="twk") + sparkle(800, 620, 14, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.06)
    JS.append(f'tl.fromTo("#dc-doc",{{y:420,rotation:-8,svgOrigin:"0 0"}},{{y:0,rotation:3,duration:.55,ease:"back.out(1.4)"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#dc-rays",{{rotation:0,svgOrigin:"0 0"}},{{rotation:30,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    twinkles(sid, t0, t1)
    return svg, 960

def s_crowd(sid, t0, t1):
    svg = ('<defs><linearGradient id="dusk" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#4b2f86"/><stop offset=".7" stop-color="#b47fc6"/><stop offset="1" stop-color="#e2b6d6"/></linearGradient>'
           '<radialGradient id="sun"><stop offset="0" stop-color="#fff"/><stop offset=".25" stop-color="#fff6e8" stop-opacity=".9"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>'
           f'<rect width="{W}" height="960" fill="url(#dusk)"/><g id="{sid}-cam">')
    svg += cloud(380, 120, 900, PINK[1:], 9, step=18)
    rays = "".join(f'<line x1="0" y1="0" x2="{math.cos(a)*260:.0f}" y2="{math.sin(a)*260:.0f}" stroke="#fff" stroke-width="5" opacity=".55"/>' for a in [k * math.tau / 16 for k in range(16)])
    svg += f'<g transform="translate(760,380)"><g id="cr-sun">{rays}</g><circle r="190" fill="url(#sun)"/></g>'
    rr = random.Random(3)
    sky_line = "".join(f'<rect x="{x}" y="{560-hh}" width="{rr.randint(50,90)}" height="{hh+200}" fill="#5b3f8c" opacity=".75"/>' for x in range(0, 1080, 70) for hh in [rr.randint(60, 200)])
    svg += sky_line
    svg += '<g filter="url(#paper)"><rect x="60" y="150" width="12" height="620" fill="#2b2140"/><rect x="60" y="150" width="110" height="12" fill="#2b2140"/><rect x="140" y="160" width="50" height="22" fill="#f4e6b0"/>'
    svg += '<rect x="1000" y="120" width="12" height="650" fill="#2b2140"/><rect x="930" y="120" width="80" height="12" fill="#2b2140"/></g>'
    svg += '<rect y="760" width="1080" height="200" fill="#5a3f82"/><rect y="760" width="1080" height="14" fill="#e9dff0"/>'
    shirts = ["#e0b43a", "#3d7ee0", "#3aa65a", "#7b4fd6", "#d63a3a"]
    hairs = ["#2a1a12", "#6b4523", "#e08a2c", "#1c1b17", "#3a2414"]
    skins = ["#d99a73", "#efc39b", "#f2c8a2", "#8a5a3c", "#c98a63"]
    for k in range(5):
        svg += f'<g id="cr-p{k}">' + block_char(110 + k * 215, 760, 0.95, shirts[k], skins[k], hairs[k], phone=True) + "</g>"
    svg += "</g>"
    cam(sid, t0, t1, 1.05, "50%", "70%")
    JS.append(f'tl.fromTo("#cr-sun",{{rotation:0,svgOrigin:"0 0"}},{{rotation:25,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    for k in range(5):
        JS.append(f'tl.fromTo("#cr-p{k}",{{x:-80,opacity:0}},{{x:0,opacity:1,duration:.35,ease:"power2.out"}},{t0+k*0.07:.2f});')
        JS.append(f'tl.to("#cr-p{k}",{{y:-8,duration:.22,repeat:{int((t1-t0)/0.22)},yoyo:true,ease:"sine.inOut"}},{t0+0.4+k*0.05:.2f});')
    return svg, 960

def s_scan(sid, t0, t1):
    svg = sky(W, H, seed=4, nstars=110) + f'<g id="{sid}-cam">'
    svg += cloud(480, 380, 1000, PINK, 12) + cloud(820, 1720, 1000, MINT, 13)
    svg += '<circle cx="980" cy="420" r="70" fill="#6b3f99" filter="url(#paper)"/>'
    svg += beam(470, 1220, 700, 930, 18, 70, "sc-beam")
    svg += card(330, 760, "gym-landing", "#3d6fe0", 1.0, "sc-c1") + card(820, 640, "dark-saas-hero", "#2f9a58", 1.0, "sc-c2")
    svg += '<g transform="translate(700,900)"><g id="sc-c3" filter="url(#paper)"><rect x="-60" y="-60" width="120" height="120" fill="#ece4d6"/><g transform="scale(.3)">' + claude_burst(120) + '</g></g></g>'
    svg += brackets(330, 760, 300, 190, "sc-b1") + brackets(820, 640, 300, 190, "sc-b2") + brackets(700, 900, 190, 190, "sc-b3")
    svg += '<circle cx="700" cy="900" r="170" fill="url(#glow)" opacity=".8"/>'
    svg += f'<g id="sc-sat">' + satellite(440, 1240, 1.15, -28) + "</g>"
    svg += sparkle(200, 1000, 14, cls="twk") + sparkle(900, 1150, 18, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.07, "50%", "45%")
    JS.append(f'tl.fromTo("#sc-sat",{{x:-120,y:120}},{{x:0,y:0,duration:.6,ease:"power3.out"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#sc-beam",{{opacity:0}},{{opacity:1,duration:.25}},{t0+0.4:.2f});')
    for k, tt in enumerate([wt("finds", t0), wt("every", t0), wt("website", t0)]):
        pop(f"#sc-c{k+1}", tt - 0.05)
        pop(f"#sc-b{k+1}", tt + 0.05, 0.25, 1.4, "power3.out")
    twinkles(sid, t0, t1)
    return svg, H

def s_orbit(sid, t0, t1):
    svg = sky(W, H, seed=5, nstars=110) + f'<g id="{sid}-cam">'
    svg += cloud(250, 1650, 900, MINT, 14) + cloud(900, 1820, 800, PINK, 15) + cloud(900, 260, 600, PURPLE[1:], 16)
    svg += '<ellipse cx="540" cy="930" rx="380" ry="150" fill="none" stroke="#ece4d6" stroke-width="5" stroke-dasharray="22 18" opacity=".7"/>'
    names = [("code-portfolio", "#7b4fd6"), ("fintech-app", "#e0a43a"), ("agency-reel", "#d63a3a"), ("gym-landing", "#3d6fe0"), ("studio-folio", "#2f9a9a"), ("saas-dark", "#2f9a58")]
    pos = [(300, 760), (560, 700), (830, 780), (230, 990), (850, 1010), (560, 1110)]
    svg += '<g id="or-ring">' + "".join(f'<g id="or-c{k}">' + card(x, y, n, c, 0.95) + "</g>" for k, ((n, c), (x, y)) in enumerate(zip(names, pos))) + "</g>"
    svg += satellite(540, 920, 1.0, 0, "or-sat")
    svg += sparkle(150, 640, 16, cls="twk") + sparkle(960, 1200, 18, cls="twk") + sparkle(700, 520, 12, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.08)
    for k in range(6):
        pop(f"#or-c{k}", t0 + 0.08 * k, 0.3, 0.3)
        JS.append(f'tl.to("#or-c{k}",{{y:"+={(-1)**k*14}",duration:{(t1-t0)/2:.2f},repeat:1,yoyo:true,ease:"sine.inOut"}},{t0+0.3:.2f});')
    JS.append(f'tl.fromTo("#or-sat",{{rotation:-6,svgOrigin:"0 0"}},{{rotation:6,duration:{t1-t0:.2f},ease:"sine.inOut"}},{t0:.2f});')
    twinkles(sid, t0, t1)
    return svg, H

def s_thisthis(sid, t0, t1):
    svg = (f'<rect width="{W}" height="{H}" fill="#2a2148"/>' + stars(30, W, 700, 21, 2) + f'<g id="{sid}-cam">'
           + window(700, 260, 280, 260) + desk(top=1290))
    # laptop
    svg += ('<g filter="url(#paper)"><rect x="150" y="600" width="780" height="520" rx="22" fill="#cfc9c0"/>'
            '<path d="M90,1150 L990,1150 L960,1200 L120,1200Z" fill="#b9b2a7"/><rect x="150" y="1118" width="780" height="34" fill="#a8a196"/></g>')
    # before screen
    svg += ('<g id="tt-before"><rect x="178" y="628" width="724" height="464" fill="#ffffff"/>'
            '<rect x="178" y="628" width="724" height="46" fill="#d8d8d8"/><text x="200" y="660" font-family="Times New Roman" font-size="22" fill="#333">Home | About | Services | Contact</text>'
            '<text x="540" y="740" text-anchor="middle" font-family="Times New Roman" font-size="40" fill="#1a1aa0">Welcome to My Website!!</text>'
            '<rect x="220" y="780" width="300" height="200" fill="#bdbdbd"/><rect x="560" y="790" width="300" height="20" fill="#d5d5d5"/>'
            '<rect x="560" y="830" width="260" height="20" fill="#d5d5d5"/><rect x="560" y="870" width="280" height="20" fill="#d5d5d5"/>'
            '<rect x="560" y="930" width="140" height="44" fill="#3c8de0"/><text x="630" y="960" text-anchor="middle" font-family="Arial" font-size="18" fill="#fff">CLICK HERE</text>'
            '<text x="540" y="1060" text-anchor="middle" font-family="Comic Sans MS" font-size="20" fill="#c22">© 2019 all rights reserved</text></g>')
    # after screen
    svg += ('<g id="tt-after" opacity="0"><rect x="178" y="628" width="724" height="464" fill="#0e0d12"/>'
            '<defs><radialGradient id="ttg" cx="70%" cy="40%" r="60%"><stop offset="0" stop-color="#ff6a3d" stop-opacity=".85"/><stop offset="1" stop-color="#0e0d12" stop-opacity="0"/></radialGradient></defs>'
            '<rect x="178" y="628" width="724" height="464" fill="url(#ttg)"/>'
            '<text x="210" y="672" font-family="Inter" font-weight="700" font-size="18" fill="#f4efe8">FORMA</text>'
            '<text x="640" y="672" font-family="Inter" font-size="15" fill="#bdb6ad">Work   Studio   Journal</text>'
            '<text x="210" y="820" font-family="Poppins" font-weight="800" font-size="88" fill="#f4efe8">Build</text>'
            '<text x="210" y="910" font-family="Poppins" font-weight="800" font-size="88" fill="#ff6a3d">bolder.</text>'
            '<rect x="210" y="960" width="170" height="52" rx="26" fill="#f4efe8"/><text x="295" y="993" text-anchor="middle" font-family="Inter" font-weight="700" font-size="18" fill="#0e0d12">Start now</text>'
            '<circle cx="740" cy="880" r="120" fill="#ff6a3d" opacity=".9"/><circle cx="790" cy="840" r="70" fill="#ffd2b8" opacity=".9"/></g>')
    svg += '<rect id="tt-flash" x="178" y="628" width="724" height="464" fill="#fff" opacity="0"/>'
    svg += sparkle(880, 600, 26, ident="tt-sp1") + sparkle(190, 1080, 20, ident="tt-sp2") + sparkle(920, 1000, 16, ident="tt-sp3") + "</g>"
    cam(sid, t0, t1, 1.1, "50%", "45%")
    t_after = wt("this", wt("to", t0 + 0.2))
    JS.append(f'tl.fromTo("#tt-flash",{{opacity:.9}},{{opacity:0,duration:.3,immediateRender:false}},{t_after:.2f});')
    JS.append(f'tl.set("#tt-after",{{opacity:1}},{t_after:.2f});')
    for k in range(1, 4):
        pop(f"#tt-sp{k}", t_after + 0.05 * k, 0.3, 0)
    return svg, H

def s_ring(sid, t0, t1):
    svg = sky(W, H, top="#160c33", mid="#22134a", glow="#2f1b63", seed=6, nstars=120) + f'<g id="{sid}-cam">'
    svg += cloud(1000, 1500, 600, PURPLE[1:], 17) + cloud(1050, 420, 400, PURPLE[2:], 18)
    rr = random.Random(5)
    pts = [(540 + rr.uniform(-210, 210), 920 + rr.uniform(-210, 210)) for _ in range(16)]
    lines = "".join(f'<line x1="{a[0]:.0f}" y1="{a[1]:.0f}" x2="{b[0]:.0f}" y2="{b[1]:.0f}" stroke="#d9d2ff" stroke-width="2" opacity=".6"/>' for a, b in zip(pts, pts[3:] + pts[:3]))
    dots = "".join(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="5" fill="#fff"/>' for x, y in pts)
    ticks = "".join(f'<line x1="{540+math.cos(a)*322:.0f}" y1="{920+math.sin(a)*322:.0f}" x2="{540+math.cos(a)*346:.0f}" y2="{920+math.sin(a)*346:.0f}" stroke="#b9ae9c" stroke-width="4"/>' for a in [k * math.tau / 72 for k in range(72)])
    panels = ""
    for k, a in enumerate([-135, -45, 45, 135]):
        ra = math.radians(a)
        px, py = 540 + math.cos(ra) * 470, 920 + math.sin(ra) * 470
        panels += (f'<line x1="{540+math.cos(ra)*350:.0f}" y1="{920+math.sin(ra)*350:.0f}" x2="{px:.0f}" y2="{py:.0f}" stroke="#8f8a84" stroke-width="12"/>'
                   f'<g transform="translate({px:.0f},{py:.0f}) rotate({a+45})" filter="url(#paper)"><rect x="-60" y="-40" width="120" height="80" fill="#2b3a86" stroke="#c89b4a" stroke-width="6"/><line x1="0" y1="-40" x2="0" y2="40" stroke="#4d61b8" stroke-width="4"/></g>')
    svg += f'<g id="rg-station">{panels}<circle cx="540" cy="920" r="340" fill="#ece4d6" filter="url(#paper)"/><circle cx="540" cy="920" r="296" fill="#1d1540"/>{ticks}'
    svg += f'<g id="rg-const">{lines}{dots}</g>'
    svg += '<circle cx="540" cy="920" r="170" fill="url(#glow)" opacity=".8"/><circle cx="540" cy="920" r="74" fill="#ece4d6"/><circle cx="540" cy="920" r="62" fill="#e0a43a"/><circle cx="540" cy="920" r="50" fill="#d6553b"/><circle cx="540" cy="920" r="40" fill="#120d1e"/></g>'
    svg += '<g id="rg-sat">' + satellite(540, 1080, 0.55, 0) + "</g>"
    svg += sparkle(170, 560, 18, cls="twk") + sparkle(930, 1320, 14, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.1, "50%", "48%")
    JS.append(f'tl.fromTo("#rg-sat",{{y:700,scale:1.8,transformOrigin:"50% 50%"}},{{y:0,scale:1,duration:{min(1.0,t1-t0-0.2):.2f},ease:"power3.out"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#rg-const",{{rotation:0,svgOrigin:"540 920"}},{{rotation:24,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    pop("#rg-station", t0, 0.35, 0.85, "power3.out")
    twinkles(sid, t0, t1)
    return svg, H

def galaxy_canvas(cid, x, y, size, t0, dur, scale=1.0, clip=None):
    CANVASES.append((cid, t0, dur, scale))
    style = f"left:{x}px;top:{y}px;width:{size}px;height:{size}px;" + (f"clip-path:circle({clip}px at 50% 50%);" if clip else "")
    return f'<canvas id="{cid}" class="gal" width="{size}" height="{size}" style="position:absolute;{style}"></canvas>'

def s_galaxy(sid, t0, t1):
    svg = sky(W, H, top="#120a2c", mid="#1d1144", glow="#2c1a5e", seed=8, nstars=100)
    over = galaxy_canvas("gx1", 0, 420, 1080, t0, t1 - t0)
    svg2 = f'<g id="{sid}-cam"><ellipse cx="540" cy="960" rx="470" ry="470" fill="none" stroke="#ece4d6" stroke-width="7" stroke-dasharray="40 26" opacity=".75"/>'
    names = [("awwwards-sotd", "#7b4fd6"), ("design-agency", "#2f9a58"), ("fintech-hero", "#d63a3a"), ("portfolio-grid", "#2f9a9a"), ("gym-landing", "#3d6fe0"), ("studio-folio", "#e0a43a")]
    pos = [(560, 650), (250, 760), (840, 800), (230, 1100), (420, 1290), (800, 1250)]
    for k, ((n, c), (x, yy)) in enumerate(zip(names, pos)):
        svg2 += f'<g id="gx-c{k}">' + card(x, yy, n, c, 1.0) + "</g>"
    svg2 += '<circle cx="540" cy="960" r="300" fill="url(#glow)" opacity=".7"/><g transform="translate(540,960)"><circle r="110" fill="#fff3d6" opacity=".95" filter="url(#paper)"/><circle r="118" fill="none" stroke="#e8c050" stroke-width="10"/><g id="gx-burst" transform="scale(.62)">' + claude_burst(150) + "</g></g></g>"
    cam(sid, t0, t1, 1.06)
    times = [wt("best", t0), wt("best", t0) + 0.15, wt("award", t0), wt("award", t0) + 0.15, wt("websites", t0), wt("websites", t0) + 0.15]
    for k, tt in enumerate(times):
        pop(f"#gx-c{k}", tt, 0.3, 0.2)
    JS.append(f'tl.fromTo("#gx-burst",{{rotation:0,svgOrigin:"0 0"}},{{rotation:90,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    return (svg, over, svg2), H

def s_million(sid, t0, t1):
    svg = sky(W, H, top="#0f0826", mid="#1b0f40", glow="#30195f", seed=9, nstars=140)
    over = galaxy_canvas("gx2", -270, 290, 1620, t0, t1 - t0, 1.0)
    def spiral(x, y, rot, sc):
        arms = ""
        for arm in (0, 1):
            pts = " ".join(f"{math.cos(arm*math.pi+3.4*math.sqrt(r))*r*60:.1f},{math.sin(arm*math.pi+3.4*math.sqrt(r))*r*60*0.8:.1f}" for r in [k/24 for k in range(1, 25)])
            arms += f'<polyline points="{pts}" fill="none" stroke="#c9a0ff" stroke-width="12" stroke-linecap="round" opacity=".55"/><polyline points="{pts}" fill="none" stroke="#fff0ff" stroke-width="4" stroke-linecap="round"/>'
        return f'<g transform="translate({x},{y}) scale({sc}) rotate({rot})"><g class="mini">{arms}<circle r="10" fill="#fff"/></g></g>'
    minis = "".join(spiral(x, y, rot, sc) for x, y, rot, sc in [(140, 520, 10, 1.0), (930, 640, 70, 1.2), (120, 1500, 140, 0.9), (940, 1560, 200, 1.1), (560, 380, 300, 0.7)])
    svg2 = f'<g id="{sid}-cam">{minis}<g transform="translate(540,1100)"><circle r="150" fill="none" stroke="#e8c050" stroke-width="10" stroke-dasharray="120 60"/><g id="ml-burst" transform="scale(.7)">' + claude_burst(150) + "</g></g></g>"
    cam(sid, t0, t1, 1.15, "50%", "57%")
    JS.append(f'gsap.utils.toArray("#{sid} .mini").forEach((e,i)=>tl.fromTo(e,{{rotation:0,svgOrigin:"0 0"}},{{rotation:120,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f}));')
    JS.append(f'tl.fromTo("#ml-burst",{{rotation:0,svgOrigin:"0 0"}},{{rotation:90,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    return (svg, over, svg2), H

def s_scope(sid, t0, t1):
    svg = (f'<rect width="{W}" height="{H}" fill="#b0583d"/><rect y="980" width="{W}" height="{H-980}" fill="#99492f"/>'
           '<g filter="url(#paper)"><path d="M90,860 L90,520 Q540,300 990,520 L990,860Z" fill="#c76a4c"/>'
           '<path d="M130,830 L130,545 Q540,350 950,545 L950,830Z" fill="#160d33"/></g>')
    rr = random.Random(9)
    streaks = "".join(f'<line x1="{x:.0f}" y1="{y:.0f}" x2="{x+40:.0f}" y2="{y+18:.0f}" stroke="#d9d2ff" stroke-width="3" opacity=".7"/>' for x, y in [(rr.uniform(160, 900), rr.uniform(500, 800)) for _ in range(22)])
    svg += f'<g id="sp-streaks">{streaks}</g>'
    dotsL = "".join(f'<circle cx="{110+ (k%3)*48}" cy="{950+(k//3)*62}" r="12" fill="{c}"/>' for k, c in enumerate(["#8a9a86", "#8a9a86", "#5fd0c0", "#e0a43a", "#e0a43a", "#8a9a86", "#e0a43a", "#5fd0c0", "#8a9a86"]))
    dotsR = dotsL.replace('cx="1', 'cx="8').replace('cx="2', 'cx="9')
    svg += dotsL + dotsR
    over = galaxy_canvas("gx3", 240, 760, 600, t0, t1 - t0, 0.95, 275)
    svg2 = (f'<g id="{sid}-cam"><circle cx="540" cy="1060" r="300" fill="none" stroke="#ece4d6" stroke-width="28" filter="url(#paper)"/>'
            '<line x1="540" y1="790" x2="540" y2="1330" stroke="#fff" stroke-width="2" opacity=".5"/><line x1="270" y1="1060" x2="810" y2="1060" stroke="#fff" stroke-width="2" opacity=".5"/>'
            '<circle cx="540" cy="1060" r="140" fill="none" stroke="#fff" stroke-width="2" opacity=".35"/>'
            '<g id="sp-sweep"><path d="M540,1060 L540,790 A270,270 0 0,1 730,870Z" fill="#fff" opacity=".18"/><line x1="540" y1="1060" x2="540" y2="790" stroke="#fff" stroke-width="4"/></g>'
            '<g transform="translate(830,1640)"><g id="sp-bot" filter="url(#paper)"><rect x="-110" y="-110" width="220" height="200" fill="#c76a4c"/><rect x="-60" y="-60" width="30" height="44" fill="#1c1b17"/><rect x="30" y="-60" width="30" height="44" fill="#1c1b17"/>'
            '<rect x="-90" y="90" width="40" height="70" fill="#c76a4c"/><rect x="50" y="90" width="40" height="70" fill="#c76a4c"/></g></g>'
            '<g transform="translate(870,1290) rotate(45)"><rect x="-34" y="-34" width="68" height="68" fill="#d6553b" filter="url(#paper)"/></g></g>')
    cam(sid, t0, t1, 1.06, "50%", "55%")
    JS.append(f'tl.fromTo("#sp-sweep",{{rotation:0,svgOrigin:"540 1060"}},{{rotation:720,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#sp-streaks",{{x:-60,y:-30}},{{x:60,y:30,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    JS.append(f'tl.to("#sp-bot",{{y:-14,duration:.3,repeat:{int((t1-t0)/0.3)},yoyo:true,ease:"sine.inOut"}},{t0:.2f});')
    return (svg, over, svg2), H

def s_phone(sid, t0, t1):
    svg = sky(W, H, seed=10, nstars=90) + f'<g id="{sid}-cam">' + cloud(200, 1700, 800, MINT, 19) + cloud(900, 1800, 700, PINK, 20)
    svg += ('<g filter="url(#paper)"><rect x="260" y="420" width="560" height="1080" rx="70" fill="#1c1b22"/><rect x="290" y="450" width="500" height="1020" rx="50" fill="#f4efe6"/></g>'
            '<rect x="330" y="560" width="420" height="80" rx="40" fill="#fff" stroke="#d6cfc4" stroke-width="4"/>'
            '<circle cx="380" cy="600" r="16" fill="none" stroke="#8a8278" stroke-width="5"/><line x1="392" y1="612" x2="404" y2="624" stroke="#8a8278" stroke-width="5"/>')
    txt = "gym app"
    ts = wt("gym", t0)
    sfx(ts - 0.25, "typing_on_a_laptop_keyboard", 0.3, 0.4)
    for k in range(len(txt)):
        svg += f'<text id="ph-t{k}" x="{424+k*25}" y="614" font-family="IBM Plex Mono" font-weight="700" font-size="38" fill="#1c1b17" opacity="0">{html.escape(txt[k])}</text>'
        JS.append(f'tl.set("#ph-t{k}",{{opacity:1}},{ts-0.25+k*0.05:.2f});')
    for k in range(4):
        svg += f'<g id="ph-r{k}"><rect x="330" y="{700+k*180}" width="420" height="150" rx="16" fill="#e6ded1"/><rect x="350" y="{720+k*180}" width="150" height="110" rx="10" fill="{["#3d6fe0","#d63a3a","#2f9a58","#e0a43a"][k]}"/><rect x="520" y="{735+k*180}" width="200" height="18" rx="9" fill="#c9bfb0"/><rect x="520" y="{770+k*180}" width="150" height="18" rx="9" fill="#d8cfc1"/></g>'
        pop(f"#ph-r{k}", ts + 0.25 + k * 0.08, 0.25, 0.6)
    svg += "</g>"
    cam(sid, t0, t1, 1.08, "50%", "40%")
    return svg, H

def s_house(sid, t0, t1):
    svg = sky(W, H, top="#1b1040", mid="#2b1a5a", glow="#3a2470", seed=11, nstars=80) + f'<g id="{sid}-cam">'
    svg += '<path d="M120,820 L540,520 L960,820Z" fill="#2a1f52"/>'
    svg += ('<g filter="url(#paper)"><rect x="140" y="820" width="800" height="12" fill="#ece4d6"/>'
            '<rect x="160" y="832" width="380" height="560" fill="#c9d4ee"/><rect x="540" y="832" width="380" height="560" fill="#e8d5e6"/>'
            '<rect x="160" y="1100" width="760" height="14" fill="#6b4a33"/>'
            '<rect x="200" y="1030" width="240" height="70" rx="10" fill="#ece4d6"/><rect x="200" y="1050" width="70" height="40" rx="10" fill="#f2d79a"/>'
            '<rect x="200" y="1180" width="90" height="210" fill="#ece4d6"/><rect x="320" y="1250" width="190" height="140" fill="#d9c29a"/>'
            '<rect x="580" y="900" width="120" height="110" fill="#d7b33a"/><rect x="730" y="890" width="130" height="120" fill="#c9a234"/>'
            '<rect x="560" y="1010" width="340" height="12" fill="#8a6a4a"/></g>')
    svg += '<rect x="0" y="1392" width="1080" height="528" fill="#3a2a5a"/><rect x="0" y="1560" width="1080" height="10" fill="#6a5a8a"/>'
    svg += beam(760, 520, 760, 1330, 20, 120, "hs-beam")
    svg += f'<g id="hs-char">' + block_char(800, 1290, 0.8, "#2a2440") + "</g>"
    svg += '<g filter="url(#paper)"><rect x="590" y="1230" width="12" height="160" fill="#2a2a33"/><rect x="570" y="1180" width="52" height="70" rx="8" fill="#2a2a33"/></g>'
    for k in range(3):
        svg += f'<g id="hs-c{k}">' + card(760 + (k - 1) * 60, 1000, ["gym-landing", "fitness-dark", "coach-app"][k], ["#3d6fe0", "#d63a3a", "#2f9a58"][k], 0.55) + "</g>"
    svg += '<rect id="hs-sel" x="610" y="1110" width="300" height="290" fill="none" stroke="#e8c050" stroke-width="6" stroke-dasharray="20 12" opacity="0"/>'
    svg += satellite(760, 500, 0.6, 0) + "</g>"
    cam(sid, t0, t1, 1.12, "68%", "62%")
    JS.append(f'tl.fromTo("#hs-beam",{{opacity:0}},{{opacity:1,duration:.3}},{t0+0.1:.2f});')
    tr = wt("references", t0)
    for k in range(3):
        sfx(tr - 0.3 + k * 0.15 + 0.4, "paper_slide", 0.3)
        JS.append(f'tl.fromTo("#hs-c{k}",{{y:-420,opacity:0}},{{y:{120+k*40},opacity:1,duration:.5,ease:"power2.in"}},{tr-0.3+k*0.15:.2f});')
    te = wt("exact", t0)
    JS.append(f'tl.fromTo("#hs-sel",{{opacity:0,scale:1.2,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:.25,ease:"power3.out"}},{te:.2f});')
    return svg, H

def s_finder(sid, t0, t1):
    svg = (f'<rect width="{W}" height="{H}" fill="#2a2148"/>' + stars(30, W, 700, 23, 2) + f'<g id="{sid}-cam">'
           + window(700, 220, 280, 260) + desk(top=1290))
    svg += ('<g filter="url(#paper)"><rect x="150" y="600" width="780" height="520" rx="22" fill="#cfc9c0"/>'
            '<path d="M90,1150 L990,1150 L960,1200 L120,1200Z" fill="#b9b2a7"/><rect x="150" y="1118" width="780" height="34" fill="#a8a196"/></g>'
            '<rect x="178" y="628" width="724" height="464" fill="#f3ead8"/>'
            '<circle cx="210" cy="656" r="9" fill="#e05a4a"/><circle cx="236" cy="656" r="9" fill="#e0b03a"/><circle cx="262" cy="656" r="9" fill="#4ab04a"/>'
            '<text x="300" y="664" font-family="Inter" font-weight="700" font-size="24" fill="#2a2a2a">references</text>'
            '<line x1="178" y1="684" x2="902" y2="684" stroke="#ddd2bf" stroke-width="2"/>')
    rows = [(".claude", 0), ("references", 1), ("gym-landing-dark", 2), ("fitness-coach-app", 2), ("bold-gym-hero", 2), ("strength-club", 2)]
    for k, (n, ind) in enumerate(rows):
        y = 730 + k * 56
        svg += (f'<g id="fd-r{k}"><path d="M{214+ind*34},{y-16} l16,0 l5,6 l22,0 l0,22 l-43,0Z" fill="#5fa8e0"/>'
                f'<text x="{268+ind*34}" y="{y+4}" font-family="Inter" font-size="24" fill="#2a2a2a">{n}</text></g>')
    for k in range(10):
        svg += f'<rect id="fd-cf{k}" x="{r(250,850):.0f}" y="560" width="14" height="10" fill="{R.choice(["#e05a4a","#e0b03a","#4ab04a","#5fa8e0"])}" opacity="0"/>'
    svg += "</g>"
    cam(sid, t0, t1, 1.12, "50%", "45%")
    td = wt("downloads", t0)
    for k in range(6):
        if k < 2:
            JS.append(f'tl.set("#fd-r{k}",{{opacity:1}},{t0:.2f});')
        else:
            JS.append(f'tl.fromTo("#fd-r{k}",{{opacity:0,x:-30}},{{opacity:1,x:0,duration:.2,ease:"power2.out"}},{td+(k-2)*0.28:.2f});')
    for k in range(10):
        JS.append(f'tl.fromTo("#fd-cf{k}",{{opacity:1,y:0,rotation:0}},{{y:{r(120,420):.0f},rotation:{r(-200,200):.0f},opacity:0,duration:.9,ease:"power1.in",immediateRender:false}},{td+k*0.06:.2f});')
    return svg, H

def s_redesign(sid, t0, t1):
    svg = sky(W, 960, seed=12) + f'<g id="{sid}-cam">' + cloud(150, 930, 700, MINT, 21) + cloud(950, 960, 600, PINK, 22)
    svg += ('<g filter="url(#paper)"><rect x="200" y="200" width="680" height="560" rx="16" fill="#cfc9c0"/></g>'
            '<rect x="214" y="214" width="652" height="40" fill="#e6e0d6"/><circle cx="240" cy="234" r="8" fill="#e05a4a"/><circle cx="264" cy="234" r="8" fill="#e0b03a"/><circle cx="288" cy="234" r="8" fill="#4ab04a"/>'
            '<text x="540" y="242" text-anchor="middle" font-family="Inter" font-size="20" fill="#555">your-site.com</text>'
            '<g id="rd-old"><rect x="214" y="254" width="652" height="492" fill="#fff"/><text x="540" y="340" text-anchor="middle" font-family="Times New Roman" font-size="36" fill="#333">My Business</text>'
            '<rect x="260" y="380" width="250" height="180" fill="#c8c8c8"/><rect x="540" y="390" width="280" height="18" fill="#ddd"/><rect x="540" y="430" width="240" height="18" fill="#ddd"/><rect x="540" y="470" width="260" height="18" fill="#ddd"/>'
            '<rect x="260" y="600" width="560" height="100" fill="#eee"/></g>'
            '<g id="rd-new" opacity="0"><rect x="214" y="254" width="652" height="492" fill="#f1ebe0"/>'
            '<text x="250" y="400" font-family="Poppins" font-weight="800" font-size="72" fill="#1c1b17">Made</text><text x="250" y="480" font-family="Poppins" font-weight="800" font-size="72" fill="#d6553b">to last.</text>'
            '<rect x="250" y="520" width="160" height="48" rx="24" fill="#1c1b17"/><text x="330" y="551" text-anchor="middle" font-family="Inter" font-weight="700" font-size="18" fill="#fff">Book a call</text>'
            '<rect x="600" y="300" width="230" height="300" rx="14" fill="#2f7a73"/><circle cx="715" cy="420" r="70" fill="#e8c050"/></g>'
            '<rect id="rd-wipe" x="214" y="254" width="652" height="492" fill="#fff8e7" opacity="0"/>')
    svg += sparkle(860, 220, 24, ident="rd-s1") + sparkle(230, 740, 20, ident="rd-s2") + sparkle(880, 600, 16, ident="rd-s3") + "</g>"
    cam(sid, t0, t1, 1.06)
    ta = wt("already", t0)
    JS.append(f'tl.fromTo("#rd-wipe",{{opacity:.95}},{{opacity:0,duration:.35,immediateRender:false}},{ta:.2f});')
    JS.append(f'tl.set("#rd-new",{{opacity:1}},{ta:.2f});')
    for k in range(1, 4):
        pop(f"#rd-s{k}", ta + 0.05 * k, 0.3, 0)
    return svg, 960

def s_street(sid, t0, t1):
    svg = ('<defs><radialGradient id="moon"><stop offset="0" stop-color="#fff" stop-opacity=".9"/><stop offset=".3" stop-color="#d8c8ff" stop-opacity=".35"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>'
           + sky(W, 960, top="#2a1a6a", mid="#3a2484", glow="#4a2e96", seed=13, nstars=50) + f'<g id="{sid}-cam">')
    svg += '<circle cx="830" cy="170" r="150" fill="url(#moon)"/>' + sparkle(800, 120, 22) + sparkle(830, 200, 30)
    svg += '<line id="st-shoot" x1="0" y1="190" x2="520" y2="70" stroke="#fff" stroke-width="4" opacity=".8"/>'
    svg += ('<g filter="url(#paper)"><path d="M0,560 L150,450 L300,560Z" fill="#3a2a70"/><rect x="0" y="560" width="300" height="300" fill="#43337c"/>'
            '<path d="M660,520 L840,400 L1020,520Z" fill="#3a2a70"/><rect x="700" y="520" width="380" height="340" fill="#43337c"/>'
            '<rect x="330" y="470" width="160" height="390" fill="#382a6c"/></g>'
            '<rect x="20" y="620" width="70" height="90" fill="#e8f08a"/><rect x="740" y="590" width="110" height="80" fill="#e8f08a"/><rect x="890" y="590" width="110" height="80" fill="#e8f08a"/>'
            '<rect x="360" y="520" width="30" height="30" fill="#e8c050"/><rect x="420" y="600" width="30" height="30" fill="#e8c050"/>')
    svg += '<rect y="860" width="1080" height="100" fill="#2c2250"/>'
    fence = "".join(f'<path d="M{x},800 l14,-20 l14,20 l0,70 l-28,0Z" fill="#f4efe6"/>' for x in range(160, 1000, 44))
    svg += f'<g filter="url(#paper)"><rect x="150" y="820" width="860" height="12" fill="#f4efe6"/><rect x="150" y="850" width="860" height="12" fill="#f4efe6"/>{fence}</g>'
    svg += block_char(560, 770, 1.15, "#e0b43a", ident="st-ch", wave=True)
    svg += "</g>"
    cam(sid, t0, t1, 1.05, "52%", "70%")
    JS.append(f'tl.fromTo("#st-shoot",{{opacity:0,x:-300}},{{opacity:.85,x:200,duration:.9,ease:"power2.out"}},{t0+0.3:.2f});')
    JS.append(f'tl.fromTo("#st-ch-arm",{{rotation:-18,svgOrigin:"70 -60"}},{{rotation:18,duration:.25,repeat:{int((t1-t0)/0.25)},yoyo:true,ease:"sine.inOut"}},{t0:.2f});')
    return svg, 960

# ================= v2 scenes (real sites + motion) =================
def s_warp(sid, t0, t1):
    svg = f'<rect width="{W}" height="960" fill="#140a30"/>'
    rr = random.Random(5)
    lines = ""
    for k in range(70):
        a = rr.uniform(0, math.tau); r0 = rr.uniform(30, 160); L = rr.uniform(120, 420)
        col = rr.choice(["#fff", "#d9c8ff", "#9fe0ff", "#ffd2a8"])
        lines += f'<line x1="{540+math.cos(a)*r0:.0f}" y1="{480+math.sin(a)*r0:.0f}" x2="{540+math.cos(a)*(r0+L):.0f}" y2="{480+math.sin(a)*(r0+L):.0f}" stroke="{col}" stroke-width="{rr.uniform(1.5,4):.1f}" opacity=".85"/>'
    rings = "".join(f'<circle cx="540" cy="480" r="{rad}" fill="none" stroke="#8fd4ff" stroke-width="3" stroke-dasharray="40 30" opacity=".35"/>' for rad in (180, 300, 430))
    svg += f'<g id="wp-lines">{lines}</g>{rings}<circle cx="540" cy="480" r="120" fill="url(#glow)"/>'
    svg += '<g id="wp-p1"><circle cx="700" cy="470" r="70" fill="#3f9a9a" filter="url(#paper)"/><ellipse cx="700" cy="470" rx="120" ry="26" fill="none" stroke="#e8c98a" stroke-width="8"/></g>'
    svg += '<g id="wp-p2"><circle cx="420" cy="520" r="44" fill="#9a8ad6" filter="url(#paper)"/></g>'
    JS.append(f'tl.fromTo("#wp-lines",{{scale:.4,svgOrigin:"540 480"}},{{scale:2.4,duration:{t1-t0:.2f},ease:"power2.in"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#wp-p1",{{scale:.4,x:0,svgOrigin:"540 480"}},{{scale:3.2,duration:{t1-t0:.2f},ease:"power2.in"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#wp-p2",{{scale:.5,svgOrigin:"540 480"}},{{scale:2.6,duration:{t1-t0:.2f},ease:"power2.in"}},{t0:.2f});')
    flash(t1 - 0.04)
    sfx(t0, "fast_rocket_whoosh", 0.55, 1.2)
    return svg, 960

_old_hook = s_hook
def s_hook(sid, t0, t1):
    svg, vh = _old_hook(sid, t0, t1)
    flash(wt("Claude") - 0.06)
    JS.append(f'tl.fromTo("#{sid}-wrap",{{y:60}},{{y:0,duration:.5,ease:"power3.out"}},{t0:.2f});')
    return svg, vh

_old_doc = s_doc
def s_doc(sid, t0, t1):
    svg, vh = _old_doc(sid, t0, t1)
    svg += hl(sid, 0, 540, 470, 230, t0 + 0.45)
    svg += sparkle(700, 330, 26, ident="dc-s1") + sparkle(380, 600, 20, ident="dc-s2")
    pop("#dc-s1", t0 + 0.5, .3, 0); pop("#dc-s2", t0 + 0.6, .3, 0)
    return svg, vh

_old_crowd = s_crowd
def s_crowd(sid, t0, t1):
    svg, vh = _old_crowd(sid, t0, t1)
    # camera pans down through clouds into the city
    svg += f'<g id="cr-clouds">' + cloud(300, 300, 1100, PINK, 31) + cloud(820, 620, 1100, PURPLE, 32) + cloud(400, 900, 1200, PINK, 33) + '</g>'
    JS.append(f'tl.fromTo("#cr-clouds",{{y:0}},{{y:-1300,duration:.55,ease:"power2.in"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#{sid}-wrap",{{y:260}},{{y:0,duration:.6,ease:"power3.out"}},{t0:.2f});')
    return svg, vh

def s_scan(sid, t0, t1):
    svg = sky(W, H, seed=4, nstars=110) + f'<g id="{sid}-cam">'
    svg += cloud(480, 330, 1000, PINK, 12) + cloud(820, 1720, 1000, MINT, 13)
    svg += '<circle cx="990" cy="430" r="70" fill="#6b3f99" filter="url(#paper)"/>'
    tts = [wt("finds", t0), wt("every", t0), wt("website", t0)]
    pos = [(300, 760), (780, 640), (650, 1010)]
    picks = [SITES[0], SITES[1], SITES[3]]
    svg += f'<g id="sc-beamg">' + beam(0, 0, 0, -330, 16, 70, "sc-beam") + '</g>'
    for k, ((slug, lab, col), (x, y)) in enumerate(zip(picks, pos)):
        svg += f'<g id="sc-c{k}">' + site_card(x, y, slug, lab, col, 0.95) + "</g>"
        svg += hl(sid, k, x, y, 170, tts[k])
    svg += f'<g id="sc-sat">' + satellite(430, 1330, 1.15, -28) + "</g>"
    svg += sparkle(200, 1000, 14, cls="twk") + sparkle(900, 1180, 18, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.08, "50%", "45%")
    JS.append(f'tl.fromTo("#sc-sat",{{x:-500,y:400,rotation:-20,svgOrigin:"430 1330"}},{{x:0,y:0,rotation:0,duration:.7,ease:"power3.out"}},{t0:.2f});')
    # beam swings from card to card
    JS.append(f'tl.set("#sc-beamg",{{x:430,y:1290,rotation:0,svgOrigin:"0 0",opacity:0}},{t0:.2f});')
    for k, (x, y) in enumerate(pos):
        ang = math.degrees(math.atan2(x - 430, -(y - 1290)))
        JS.append(f'tl.to("#sc-beamg",{{rotation:{ang:.1f},opacity:1,duration:.18,ease:"power2.out"}},{tts[k]-0.18:.2f});')
        JS.append(f'tl.to("#sc-sat",{{rotation:{ang*0.3:.1f},svgOrigin:"430 1330",duration:.18}},{tts[k]-0.18:.2f});')
        JS.append(f'tl.fromTo("#sc-c{k}",{{scale:.2,opacity:0,rotation:-12,transformOrigin:"50% 50%"}},{{scale:1,opacity:1,rotation:{(-1)**k*3},duration:.35,ease:"back.out(1.8)"}},{tts[k]-0.02:.2f});')
    twinkles(sid, t0, t1)
    return svg, H

def s_orbit(sid, t0, t1):
    svg = sky(W, H, seed=5, nstars=120) + f'<g id="{sid}-cam">'
    svg += cloud(250, 1700, 900, MINT, 14) + cloud(900, 1840, 800, PINK, 15) + cloud(900, 260, 600, PURPLE[1:], 16)
    svg += '<g id="or-orb"><ellipse cx="540" cy="930" rx="420" ry="170" fill="none" stroke="#ece4d6" stroke-width="5" stroke-dasharray="22 18" opacity=".7"/></g>'
    pos = [(290, 720), (560, 640), (840, 740), (220, 1010), (860, 1030), (560, 1150)]
    frm = [(-700, -300), (0, -900), (700, -300), (-800, 200), (800, 200), (0, 900)]
    for k, ((slug, lab, col), (x, y)) in enumerate(zip(SITES[2:8], pos)):
        svg += f'<g id="or-c{k}">' + site_card(x, y, slug, lab, col, 0.78) + "</g>"
    svg += satellite(540, 920, 1.0, 0, "or-sat") + '<circle cx="540" cy="920" r="180" fill="url(#glow)" opacity=".6"/>'
    svg += sparkle(150, 600, 16, cls="twk") + sparkle(960, 1240, 18, cls="twk") + sparkle(700, 520, 12, cls="twk") + "</g>"
    cam(sid, t0, t1, 1.0, "50%", "48%", z0=1.25, ease="power2.out")
    for k in range(6):
        sfx(t0 + 0.1 + 0.16 * k, "arrow_whoosh", 0.2)
    for k in range(6):
        fx, fy = frm[k]
        JS.append(f'tl.fromTo("#or-c{k}",{{x:{fx},y:{fy},rotation:{(-1)**k*25},opacity:1}},{{x:0,y:0,rotation:{(-1)**k*3},duration:.55,ease:"back.out(1.3)"}},{t0+0.1+0.16*k:.2f});')
        JS.append(f'tl.to("#or-c{k}",{{y:"+={(-1)**k*12}",duration:.8,repeat:1,yoyo:true,ease:"sine.inOut"}},{t0+0.7+0.16*k:.2f});')
    JS.append(f'tl.fromTo("#or-orb",{{rotation:0,svgOrigin:"540 930"}},{{rotation:20,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#or-sat",{{rotation:-8,svgOrigin:"0 0"}},{{rotation:8,duration:{t1-t0:.2f},ease:"sine.inOut"}},{t0:.2f});')
    twinkles(sid, t0, t1)
    return svg, H

def laptop(sx=150, sy=600, sw=780, sh=520):
    return (f'<g filter="url(#paper)"><rect x="{sx}" y="{sy}" width="{sw}" height="{sh}" rx="22" fill="#cfc9c0"/>'
            f'<path d="M{sx-60},{sy+sh+30} L{sx+sw+60},{sy+sh+30} L{sx+sw+30},{sy+sh+80} L{sx-30},{sy+sh+80}Z" fill="#b9b2a7"/><rect x="{sx}" y="{sy+sh-2}" width="{sw}" height="34" fill="#a8a196"/></g>'
            f'<rect x="{sx+28}" y="{sy+28}" width="{sw-56}" height="{sh-56}" fill="#0b0a10"/>')

def s_thisthis(sid, t0, t1):
    svg = (f'<rect width="{W}" height="{H}" fill="#2a2148"/>' + stars(30, W, 700, 21, 2) + f'<g id="{sid}-cam">'
           + window(700, 260, 280, 260) + desk(top=1290) + laptop())
    t_after = wt("this", wt("to", t0 + 0.2))
    t_before = wt("this", t0)
    vid(sid, "tt-v1", "assets/sites/plain-gym.mp4", 178, 628, 724, 464, t0, t_after - t0)
    vid(sid, "tt-v2", "assets/sites/fit-and-you.mp4", 178, 628, 724, 464, t_after, t1 - t_after, ms=2.3)
    svg += hl(sid, 0, 540, 860, 330, t_after)
    svg += sparkle(900, 600, 30, ident="tt-sp1") + sparkle(170, 1090, 22, ident="tt-sp2") + sparkle(940, 1030, 18, ident="tt-sp3") + "</g>"
    for k in range(1, 4):
        pop(f"#tt-sp{k}", t_after + 0.05 * k, 0.3, 0)
    # "THIS" stamps
    HTMLX.setdefault(sid, []).append('<div id="tt-l1" class="stamp" style="left:160px;top:540px">before</div><div id="tt-l2" class="stamp" style="left:700px;top:540px;background:#2f9a58">after · Awwwards</div>')
    JS.append(f'tl.fromTo("#tt-l1",{{scale:0,rotation:-20,opacity:0}},{{scale:1,rotation:-6,opacity:1,duration:.25,ease:"back.out(2)"}},{t_before:.2f});')
    JS.append(f'tl.to("#tt-l1",{{opacity:0,duration:.1}},{t_after-0.05:.2f});')
    JS.append(f'tl.fromTo("#tt-l2",{{scale:0,rotation:20,opacity:0}},{{scale:1,rotation:5,opacity:1,duration:.25,ease:"back.out(2)"}},{t_after+0.1:.2f});')
    cam(sid, t0, t1, 1.14, "50%", "45%")
    flash(t_after - 0.04)
    sfx(t_after, "cinematic_whoosh_deep_impact", 0.45, 1.5)
    return svg, H

_old_ring = s_ring
def s_ring(sid, t0, t1):
    svg, vh = _old_ring(sid, t0, t1)
    JS[:] = [j for j in JS if f'"#{sid}-wrap",{{scale:1}}' not in j]
    cam(sid, t0, t1, 1.0, "50%", "48%", z0=2.0, ease="power2.out")
    svg += hl(sid, 0, 540, 920, 120, wt("plugged", t0))
    return svg, vh

def s_galaxy(sid, t0, t1):
    svg = sky(W, H, top="#0e0826", mid="#1a0f40", glow="#2a1a5c", seed=8, nstars=120)
    over = galaxy_canvas("gx1", -60, 360, 1200, t0, t1 - t0)
    svg2 = f'<g id="{sid}-cam"><g id="gx-ring"><circle cx="540" cy="960" r="480" fill="none" stroke="#ece4d6" stroke-width="7" stroke-dasharray="40 26" opacity=".7"/></g>'
    pos = [(540, 600), (230, 760), (850, 790), (210, 1140), (540, 1330), (870, 1170)]
    frm = [(0, -900), (-800, -200), (800, -200), (-800, 300), (0, 900), (800, 300)]
    for k, ((slug, lab, col), (x, yy)) in enumerate(zip(SITES[:6], pos)):
        svg2 += f'<g id="gx-c{k}">' + site_card(x, yy, slug, lab, col, 0.72) + "</g>"
    svg2 += f'<g transform="translate(540,960)">{rays(24, 900, .14, "gx-rays")}</g>'
    svg2 += '<circle cx="540" cy="960" r="300" fill="url(#glow)" opacity=".8"/><g transform="translate(540,960)"><circle r="110" fill="#fff3d6" opacity=".95" filter="url(#paper)"/><circle r="118" fill="none" stroke="#e8c050" stroke-width="10"/><g id="gx-burst" transform="scale(.62)">' + claude_burst(150) + "</g></g></g>"
    cam(sid, t0, t1, 1.06)
    tb = wt("best", t0)
    for k in range(6):
        fx, fy = frm[k]
        tt = t0 + 0.15 + k * 0.22
        JS.append(f'tl.fromTo("#gx-c{k}",{{x:{fx},y:{fy},opacity:1,rotation:{(-1)**k*30}}},{{x:0,y:0,rotation:{(-1)**k*4},duration:.5,ease:"back.out(1.2)"}},{tt:.2f});')
    JS.append(f'tl.fromTo("#gx-rays",{{opacity:0,scale:.3,svgOrigin:"0 0"}},{{keyframes:[{{opacity:1,scale:1,duration:.25}},{{opacity:0,duration:.6}}],immediateRender:false}},{tb:.2f});')
    JS.append(f'tl.fromTo("#gx-ring",{{scale:.6,opacity:0,svgOrigin:"540 960"}},{{scale:1,opacity:1,duration:.5,ease:"power3.out",immediateRender:false}},{tb:.2f});')
    JS.append(f'tl.fromTo("#gx-burst",{{rotation:0,svgOrigin:"0 0"}},{{rotation:90,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    flash(tb - 0.04)
    sfx(tb, "cinematic_whoosh_deep_impact", 0.55, 2.0)
    for k in range(6):
        sfx(t0 + 0.15 + k * 0.22, "arrow_whoosh", 0.22)
    return (svg, over, svg2), H

_old_million = s_million
def s_million(sid, t0, t1):
    (svg, over, svg2), vh = _old_million(sid, t0, t1)
    svg2 += f'<g transform="translate(540,1100)">{rays(28, 1000, .16, "ml-rays")}</g>'
    svg2 += '<g id="ml-ring"><circle cx="540" cy="1100" r="380" fill="none" stroke="#fff" stroke-width="5" stroke-dasharray="30 24" opacity=".6"/></g>'
    tm = wt("million", t0)
    sfx(tm - 0.1, "big_cinematic_impact", 0.45, 2.2)
    JS.append(f'tl.fromTo("#ml-rays",{{opacity:0,scale:.4,rotation:0,svgOrigin:"0 0"}},{{keyframes:[{{opacity:1,scale:1,duration:.2}},{{opacity:.4,rotation:15,duration:.8}}],immediateRender:false}},{tm-0.1:.2f});')
    JS.append(f'tl.fromTo("#ml-ring",{{scale:.4,opacity:1,svgOrigin:"540 1100"}},{{scale:1.6,opacity:0,duration:.9,ease:"power2.out",immediateRender:false}},{tm:.2f});')
    return (svg, over, svg2), vh

def s_claudecode(sid, t0, t1):
    svg = (f'<rect width="{W}" height="{H}" fill="#2f2a52"/>' + stars(20, W, 600, 41, 2) + f'<g id="{sid}-cam">' + window(380, 230, 330, 300)
           + '<g filter="url(#paper)"><rect x="80" y="720" width="18" height="120" fill="#d63a3a"/><rect x="102" y="700" width="18" height="140" fill="#3d6fe0"/><rect x="124" y="730" width="18" height="110" fill="#e0b43a"/><rect x="146" y="715" width="18" height="125" fill="#2f9a58"/></g>'
           + desk(top=1290))
    svg += block_char(760, 1190, 1.1, "#2a2440", ident="cc-ch")
    svg += ('<g filter="url(#paper)"><rect x="110" y="760" width="640" height="440" rx="18" fill="#d9d4cc"/><rect x="60" y="1200" width="740" height="30" rx="6" fill="#bfb9b0"/></g>'
            '<rect x="134" y="784" width="592" height="392" fill="#151317"/>'
            '<circle cx="160" cy="806" r="7" fill="#e05a4a"/><circle cx="182" cy="806" r="7" fill="#e0b03a"/><circle cx="204" cy="806" r="7" fill="#4ab04a"/>'
            '<g transform="translate(160,850)"><rect width="54" height="40" fill="#d97757"/><rect x="10" y="10" width="8" height="10" fill="#151317"/><rect x="36" y="10" width="8" height="10" fill="#151317"/></g>'
            '<text x="232" y="868" font-family="IBM Plex Mono" font-weight="700" font-size="22" fill="#f3ead8">Claude Code</text>'
            '<text x="232" y="892" font-family="IBM Plex Mono" font-size="16" fill="#8a8278">~/my-gym-app</text>')
    cmd = "find references for my gym app"
    ts = t0 + 0.25
    sfx(ts, "typing_on_a_laptop_keyboard", 0.3, len(cmd) * 0.035 + 0.1)
    sfx(ts + len(cmd) * 0.035 + 0.5, "paper_slide", 0.4)
    for k, ch in enumerate(cmd):
        svg += f'<text id="cc-t{k}" x="{180+k*15.6:.0f}" y="960" font-family="IBM Plex Mono" font-size="26" fill="#f3ead8" opacity="0">{html.escape(ch)}</text>'
        JS.append(f'tl.set("#cc-t{k}",{{opacity:1}},{ts+k*0.035:.2f});')
    svg += '<text x="152" y="960" font-family="IBM Plex Mono" font-size="26" fill="#d97757">❯</text>'
    te = ts + len(cmd) * 0.035 + 0.1
    svg += '<text id="cc-run" x="152" y="1010" font-family="IBM Plex Mono" font-size="20" fill="#e0b03a" opacity="0">✻ searching 1,000,000+ award-winning sites…</text>'
    JS.append(f'tl.set("#cc-run",{{opacity:1}},{te:.2f});')
    # papers rising from laptop toward the window
    for k in range(10):
        svg += f'<rect id="cc-p{k}" x="{420+R.uniform(-60,60):.0f}" y="760" width="26" height="32" fill="#f3ead8" opacity="0" filter="url(#paper)"/>'
        JS.append(f'tl.fromTo("#cc-p{k}",{{opacity:1,y:0,x:0,rotation:0}},{{y:{-380-R.uniform(0,80):.0f},x:{R.uniform(-40,80):.0f},rotation:{R.uniform(-90,90):.0f},opacity:0,duration:.9,ease:"power1.out",immediateRender:false}},{te+0.1+k*0.07:.2f});')
    svg += hl(sid, 0, 545, 380, 120, te + 0.7)
    svg += "</g>"
    cam(sid, t0, t1, 1.1, "40%", "55%")
    return svg, H

def s_phone(sid, t0, t1):
    svg = sky(W, H, seed=10, nstars=90) + f'<g id="{sid}-cam">' + cloud(200, 1700, 800, MINT, 19) + cloud(900, 1800, 700, PINK, 20)
    svg += ('<g filter="url(#paper)"><rect x="260" y="420" width="560" height="1080" rx="70" fill="#1c1b22"/><rect x="290" y="450" width="500" height="1020" rx="50" fill="#f4efe6"/></g>'
            '<rect x="330" y="560" width="420" height="80" rx="40" fill="#fff" stroke="#d6cfc4" stroke-width="4"/>'
            '<circle cx="380" cy="600" r="16" fill="none" stroke="#8a8278" stroke-width="5"/><line x1="392" y1="612" x2="404" y2="624" stroke="#8a8278" stroke-width="5"/>')
    txt = "gym app"
    ts = wt("gym", t0)
    sfx(ts - 0.25, "typing_on_a_laptop_keyboard", 0.3, 0.4)
    for k in range(len(txt)):
        svg += f'<text id="ph-t{k}" x="{424+k*25}" y="614" font-family="IBM Plex Mono" font-weight="700" font-size="38" fill="#1c1b17" opacity="0">{html.escape(txt[k])}</text>'
        JS.append(f'tl.set("#ph-t{k}",{{opacity:1}},{ts-0.25+k*0.05:.2f});')
    for k, (slug, lab, col) in enumerate(GYM[:4]):
        sfx(ts + 0.25 + k * 0.09, "select_click", 0.3)
        y = 790 + k * 200
        cid = f"phc{k}"
        svg += (f'<g id="ph-r{k}"><rect x="320" y="{y-110}" width="440" height="180" rx="16" fill="#e6ded1"/>'
                f'<clipPath id="{cid}"><rect x="334" y="{y-96}" width="230" height="152" rx="10"/></clipPath>'
                f'<image href="assets/sites/{slug}.jpg" x="334" y="{y-96}" width="230" height="152" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
                f'<text x="580" y="{y-40}" font-family="Inter" font-weight="700" font-size="20" fill="#1c1b17">{lab}</text>'
                f'<text x="580" y="{y-10}" font-family="IBM Plex Mono" font-size="15" fill="#8a8278">★ awwwards</text></g>')
        JS.append(f'tl.fromTo("#ph-r{k}",{{y:60,opacity:0}},{{y:0,opacity:1,duration:.25,ease:"back.out(1.6)"}},{ts+0.25+k*0.09:.2f});')
    svg += "</g>"
    cam(sid, t0, t1, 1.1, "50%", "40%", z0=0.92)
    return svg, H

def s_house(sid, t0, t1):
    svg = sky(W, H, top="#1b1040", mid="#2b1a5a", glow="#3a2470", seed=11, nstars=80) + f'<g id="{sid}-cam">'
    svg += '<path d="M120,820 L540,520 L960,820Z" fill="#2a1f52"/>'
    svg += ('<g filter="url(#paper)"><rect x="140" y="820" width="800" height="12" fill="#ece4d6"/>'
            '<rect x="160" y="832" width="380" height="560" fill="#c9d4ee"/><rect x="540" y="832" width="380" height="560" fill="#e8d5e6"/>'
            '<rect x="160" y="1100" width="760" height="14" fill="#6b4a33"/>'
            '<rect x="200" y="1030" width="240" height="70" rx="10" fill="#ece4d6"/><rect x="200" y="1050" width="70" height="40" rx="10" fill="#f2d79a"/>'
            '<rect x="200" y="1180" width="90" height="210" fill="#ece4d6"/><rect x="320" y="1250" width="190" height="140" fill="#d9c29a"/>'
            '<rect x="580" y="900" width="120" height="110" fill="#d7b33a"/><rect x="730" y="890" width="130" height="120" fill="#c9a234"/>'
            '<rect x="560" y="1010" width="340" height="12" fill="#8a6a4a"/></g>')
    svg += '<g filter="url(#paper)"><rect x="20" y="1000" width="110" height="392" fill="#3a2a70"/><rect x="40" y="1060" width="50" height="60" fill="#e8f08a"/><rect x="950" y="980" width="130" height="412" fill="#3a2a70"/><rect x="980" y="1040" width="60" height="70" fill="#e8f08a"/></g>'
    svg += '<rect x="0" y="1392" width="1080" height="528" fill="#3a2a5a"/><rect x="0" y="1560" width="1080" height="10" fill="#6a5a8a"/>'
    svg += f'<g id="hs-beamg">' + beam(760, 520, 760, 1330, 20, 130, "hs-beam") + '</g>'
    svg += f'<g id="hs-char">' + block_char(800, 1290, 0.8, "#2a2440") + "</g>"
    svg += '<g filter="url(#paper)"><rect x="590" y="1230" width="12" height="160" fill="#2a2a33"/><rect x="570" y="1180" width="52" height="70" rx="8" fill="#2a2a33"/></g>'
    for k, (slug, lab, col) in enumerate(GYM[:3]):
        svg += f'<g id="hs-c{k}">' + site_card(700 + (k - 1) * 70, 1000, slug, lab, col, 0.42) + "</g>"
    svg += '<rect id="hs-sel" x="640" y="1110" width="290" height="290" fill="none" stroke="#e8c050" stroke-width="6" stroke-dasharray="20 12" opacity="0"/>'
    svg += satellite(760, 500, 0.6, 0) + "</g>"
    te = wt("exact", t0)
    svg += hl(sid, 0, 790, 1250, 160, te)
    cam(sid, t0, te, 1.0, "50%", "50%")
    JS.append(f'tl.to("#{sid}-wrap",{{scale:1.55,duration:.45,ease:"power3.inOut",transformOrigin:"72% 64%"}},{te-0.1:.2f});')
    JS.append(f'tl.fromTo("#hs-beamg",{{opacity:0,rotation:-35,svgOrigin:"760 520"}},{{opacity:1,rotation:0,duration:.6,ease:"power2.out"}},{t0+0.05:.2f});')
    tr = wt("references", t0)
    for k in range(3):
        sfx(tr - 0.3 + k * 0.15 + 0.4, "paper_slide", 0.3)
        JS.append(f'tl.fromTo("#hs-c{k}",{{y:-480,opacity:0,rotation:{(-1)**k*20}}},{{y:{130+k*40},opacity:1,rotation:{(-1)**k*6},duration:.55,ease:"power2.in"}},{tr-0.3+k*0.15:.2f});')
    JS.append(f'tl.fromTo("#hs-sel",{{opacity:0,scale:1.2,transformOrigin:"50% 50%"}},{{opacity:1,scale:1,duration:.25,ease:"power3.out"}},{te:.2f});')
    return svg, H

def s_earth(sid, t0, t1):
    svg = ('<defs><radialGradient id="earthg" cx="45%" cy="35%" r="70%"><stop offset="0" stop-color="#1d3d7a"/><stop offset=".7" stop-color="#0d1f45"/><stop offset="1" stop-color="#050b1f"/></radialGradient>'
           '<radialGradient id="atm" cx="50%" cy="50%" r="50%"><stop offset=".86" stop-color="#4aa8ff" stop-opacity="0"/><stop offset=".93" stop-color="#7cc4ff" stop-opacity=".9"/><stop offset="1" stop-color="#4aa8ff" stop-opacity="0"/></radialGradient></defs>'
           + sky(W, H, top="#070418", mid="#0d0828", glow="#1a1040", seed=14, nstars=140) + f'<g id="{sid}-cam">')
    svg += '<circle cx="540" cy="2100" r="1180" fill="url(#atm)"/><circle cx="540" cy="2100" r="1080" fill="url(#earthg)"/>'
    rr = random.Random(77)
    lights = "".join(f'<circle cx="{rr.gauss(560,230):.0f}" cy="{rr.uniform(1080,1700):.0f}" r="{rr.uniform(1.5,4.5):.1f}" fill="#ffd98a" opacity="{rr.uniform(.4,1):.2f}"/>' for _ in range(260))
    svg += f'<clipPath id="earthclip"><circle cx="540" cy="2100" r="1076"/></clipPath><g clip-path="url(#earthclip)">{lights}</g>'
    svg += f'<g id="ea-beamg">' + beam(540, 560, 540, 1060, 22, 90, "ea-beam") + '</g>'
    for k, (slug, lab, col) in enumerate(GYM[:3]):
        svg += f'<g id="ea-c{k}">' + site_card(470 + k * 70, 700, slug, lab, col, 0.45) + "</g>"
        JS.append(f'tl.fromTo("#ea-c{k}",{{y:0,opacity:1,scale:1,transformOrigin:"50% 50%"}},{{y:{360-k*10},scale:.3,opacity:.0,duration:.75,ease:"power2.in"}},{t0+0.15+k*0.12:.2f});')
    svg += satellite(540, 540, 0.65, 0)
    svg += hl(sid, 0, 540, 1050, 160, t0 + 0.8)
    svg += "</g>"
    cam(sid, t0, t1, 1.06)
    flash(t1 - 0.06)
    return svg, H

def s_finder(sid, t0, t1):
    svg = (f'<rect width="{W}" height="{H}" fill="#2a2148"/>' + stars(30, W, 700, 23, 2) + f'<g id="{sid}-cam">'
           + window(700, 220, 280, 260) + desk(top=1290))
    svg += ('<g filter="url(#paper)"><rect x="150" y="600" width="780" height="520" rx="22" fill="#cfc9c0"/>'
            '<path d="M90,1150 L990,1150 L960,1200 L120,1200Z" fill="#b9b2a7"/><rect x="150" y="1118" width="780" height="34" fill="#a8a196"/></g>'
            '<rect x="178" y="628" width="724" height="464" fill="#f3ead8"/>'
            '<circle cx="210" cy="656" r="9" fill="#e05a4a"/><circle cx="236" cy="656" r="9" fill="#e0b03a"/><circle cx="262" cy="656" r="9" fill="#4ab04a"/>'
            '<text x="300" y="664" font-family="Inter" font-weight="700" font-size="24" fill="#2a2a2a">references / gym-app</text>'
            '<line x1="178" y1="684" x2="902" y2="684" stroke="#ddd2bf" stroke-width="2"/>')
    td = t0 + 0.15
    allg = GYM[:3] + [SITES[3], SITES[0], SITES[2]]
    for k in range(6):
        sfx(t0 + 0.15 + k * 0.16 + 0.3, "page_turn_single", 0.3)
    for k, (slug, lab, col) in enumerate(allg):
        x = 210 + (k % 3) * 232; y = 710 + (k // 3) * 190
        cid = f"fdc{k}"
        svg += (f'<g id="fd-r{k}"><clipPath id="{cid}"><rect x="{x}" y="{y}" width="200" height="125" rx="8"/></clipPath>'
                f'<image href="assets/sites/{slug}.jpg" x="{x}" y="{y}" width="200" height="125" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
                f'<text x="{x+100}" y="{y+150}" text-anchor="middle" font-family="Inter" font-size="17" fill="#2a2a2a">{lab}</text></g>')
        JS.append(f'tl.fromTo("#fd-r{k}",{{y:-500,opacity:0,rotation:{R.uniform(-25,25):.0f},transformOrigin:"50% 50%"}},{{y:0,opacity:1,rotation:0,duration:.4,ease:"back.out(1.4)"}},{td+k*0.16:.2f});')
    svg += "</g>"
    cam(sid, t0, t1 - 0.3, 1.1, "50%", "45%")
    # swing out to the speaker
    JS.append(f'tl.to("#{sid}-wrap",{{rotation:9,x:1150,y:120,duration:.3,ease:"power2.in"}},{t1-0.3:.2f});')
    return svg, H

_old_redesign = s_redesign
def s_redesign(sid, t0, t1):
    svg, vh = _old_redesign(sid, t0, t1)
    ta = wt("already", t0)
    vid(sid, "rd-v1", "assets/sites/plain-gym.mp4", 214, 254, 652, 492, t0, ta - t0)
    vid(sid, "rd-v2", "assets/sites/ethos-sport-fitness-template.mp4", 214, 254, 652, 492, ta, t1 - ta)
    svg += hl(sid, 0, 540, 500, 300, ta)
    flash(ta - 0.04)
    return svg, vh


def s_screenshot(sid, t0, t1):
    svg = sky(W, 960, seed=51) + f'<g id="{sid}-cam">' + cloud(130, 930, 620, MINT, 52) + cloud(980, 950, 560, PINK, 53)
    svg += ('<g filter="url(#paper)"><rect x="110" y="150" width="660" height="440" rx="18" fill="#cfc9c0"/><rect x="380" y="590" width="120" height="70" fill="#b9b2a7"/><rect x="300" y="650" width="280" height="22" rx="8" fill="#a8a196"/></g>'
            '<clipPath id="ssclip"><rect x="132" y="172" width="616" height="396"/></clipPath>'
            '<image href="assets/sites/dwell-a-new-way-home.jpg" x="132" y="172" width="616" height="396" preserveAspectRatio="xMidYMid slice" clip-path="url(#ssclip)"/>')
    svg += '<rect id="ss-marq" x="200" y="230" width="420" height="260" fill="#ffffff" fill-opacity=".12" stroke="#fff" stroke-width="4" stroke-dasharray="14 10"/>'
    svg += '<g id="ss-cross"><line x1="620" y1="470" x2="620" y2="510" stroke="#fff" stroke-width="4"/><line x1="600" y1="490" x2="640" y2="490" stroke="#fff" stroke-width="4"/></g>'
    shots = ["dwell-a-new-way-home", "booleansequence", "fine-acts"]
    tt = [t0 + 0.55, t0 + 1.15, t0 + 1.75]
    for k, sl in enumerate(shots):
        svg += (f'<g transform="translate({840+k*18},{420+k*70}) rotate({(-1)**k*7})"><g id="ss-s{k}" filter="url(#paper)"><rect x="-110" y="-75" width="220" height="150" fill="#fff"/>'
                f'<image href="assets/sites/{sl}.jpg" x="-100" y="-65" width="200" height="130" preserveAspectRatio="xMidYMid slice"/></g></g>')
        JS.append(f'tl.fromTo("#ss-s{k}",{{x:-520,y:-200,scale:1.8,rotation:-20,opacity:0}},{{x:0,y:0,scale:1,rotation:0,opacity:1,duration:.4,ease:"power3.out"}},{tt[k]:.2f});')
        sfx(tt[k] - 0.03, "camera_shutter_click", 0.5); sfx(tt[k] + 0.05, "paper_slide", 0.25)
        JS.append(f'tl.fromTo("#ss-flash{k}",{{opacity:.85}},{{opacity:0,duration:.25,immediateRender:false}},{tt[k]-0.03:.2f});')
        svg += f'<rect id="ss-flash{k}" x="132" y="172" width="616" height="396" fill="#fff" opacity="0"/>'
    JS.append(f'tl.fromTo("#ss-marq",{{scaleX:0,scaleY:0,svgOrigin:"200 230"}},{{scaleX:1,scaleY:1,duration:.4,ease:"power2.out"}},{t0+0.1:.2f});')
    JS.append(f'tl.fromTo("#ss-cross",{{x:-420,y:-260}},{{x:0,y:0,duration:.4,ease:"power2.out"}},{t0+0.1:.2f});')
    tx = max(t0 + 2.0, min(t1 - 0.5, wt("Claude", t0, default=t1 - 0.6)))
    svg += ('<g transform="translate(540,420)"><g id="ss-x"><circle r="190" fill="#c9573c" opacity=".92" filter="url(#paper)"/>'
            '<path d="M-80,-80 L80,80 M80,-80 L-80,80" stroke="#f3e6d3" stroke-width="40" stroke-linecap="round"/></g></g>')
    JS.append(f'tl.fromTo("#ss-x",{{scale:2.4,opacity:0,rotation:-25,svgOrigin:"0 0"}},{{scale:1,opacity:1,rotation:0,duration:.25,ease:"back.out(2)"}},{tx:.2f});')
    sfx(tx, "cinematic_whoosh_deep_impact", 0.5, 1.2)
    svg += "</g>"
    cam(sid, t0, t1, 1.07)
    return svg, 960

def s_generic(sid, t0, t1):
    svg = sky(W, 960, seed=61, nstars=40) + f'<g id="{sid}-cam">'
    k = 0
    for row in range(2):
        for col in range(3):
            x, y = 70 + col * 320, 150 + row * 330
            gid = f"gn-g{k}"
            svg += (f'<g id="gn-c{k}"><g filter="url(#paper)"><rect x="{x}" y="{y}" width="290" height="290" rx="14" fill="#f4f1fa"/></g>'
                    f'<defs><linearGradient id="{gid}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7b5cff"/><stop offset="1" stop-color="#c25cff"/></linearGradient></defs>'
                    f'<rect x="{x+14}" y="{y+40}" width="262" height="140" rx="10" fill="url(#{gid})"/>'
                    f'<circle cx="{x+26}" cy="{y+20}" r="6" fill="#c9c2d9"/><rect x="{x+200}" y="{y+14}" width="70" height="14" rx="7" fill="#c9c2d9"/>'
                    f'<text x="{x+145}" y="{y+100}" text-anchor="middle" font-family="Inter" font-weight="700" font-size="22" fill="#fff">Build the future</text>'
                    f'<text x="{x+145}" y="{y+128}" text-anchor="middle" font-family="Inter" font-weight="700" font-size="22" fill="#fff">with AI ✨</text>'
                    f'<rect x="{x+95}" y="{y+145}" width="100" height="26" rx="13" fill="#fff" opacity=".9"/>'
                    f'<rect x="{x+20}" y="{y+200}" width="76" height="70" rx="8" fill="#e6e0f3"/><rect x="{x+107}" y="{y+200}" width="76" height="70" rx="8" fill="#e6e0f3"/><rect x="{x+194}" y="{y+200}" width="76" height="70" rx="8" fill="#e6e0f3"/></g>')
            pop(f"#gn-c{k}", t0 + 0.1 + k * 0.13, 0.25, 0.3)
            k += 1
    svg += '<g transform="translate(540,470)"><g id="gn-q"><circle r="120" fill="#c9573c" filter="url(#paper)"/><text y="52" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="170" fill="#f3e6d3">?</text></g></g>'
    tq = min(t1 - 0.6, t0 + 1.6)
    JS.append(f'tl.fromTo("#gn-q",{{scale:0,rotation:-30,svgOrigin:"0 0"}},{{scale:1,rotation:0,duration:.3,ease:"back.out(2.4)"}},{tq:.2f});')
    sfx(tq, "cinematic_whoosh_deep_impact", 0.4, 1.0)
    for k in range(6):
        JS.append(f'tl.to("#gn-c{k}",{{opacity:.45,duration:.3}},{tq:.2f});')
    svg += "</g>"
    cam(sid, t0, t1, 1.08)
    return svg, 960

# ================= sales scenes =================
def polaroid(x, y, photo, w=300, h=220, rot=0, ident=""):
    i = f' id="{ident}"' if ident else ""
    cid = f"pc{abs(hash((photo, x, y, ident))) % 10**8}"
    return (f'<g transform="translate({x},{y}) rotate({rot})"><g{i}><g filter="url(#paper)"><rect x="{-w/2-16}" y="{-h/2-16}" width="{w+32}" height="{h+60}" fill="#f6f1e7"/></g>'
            f'<clipPath id="{cid}"><rect x="{-w/2}" y="{-h/2}" width="{w}" height="{h}"/></clipPath>'
            f'<image href="assets/photos/{photo}.jpg" x="{-w/2}" y="{-h/2}" width="{w}" height="{h}" preserveAspectRatio="xMidYMid slice" clip-path="url(#{cid})"/>'
            f'<rect x="-50" y="{-h/2-34}" width="100" height="34" fill="#c3b284" opacity=".85" transform="rotate(-4)"/></g></g>')

def speech(x, y, text, ident, fill="#f6f1e7", ink="#1c1b17", w=None, fs=44, tail="left"):
    w = w or int(len(text) * fs * 0.52 + 70)
    tx = -w / 2 + 60 if tail == "left" else w / 2 - 60
    return (f'<g transform="translate({x},{y})"><g id="{ident}" filter="url(#paper)"><rect x="{-w/2}" y="-60" width="{w}" height="120" rx="30" fill="{fill}"/>'
            f'<path d="M{tx-20},55 L{tx-40},110 L{tx+20},55Z" fill="{fill}"/>'
            f'<text x="0" y="16" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="{fs}" fill="{ink}">{html.escape(text)}</text></g></g>')

def qchip(x, y, n, ident):
    return (f'<g transform="translate({x},{y})"><g id="{ident}" filter="url(#paper)"><rect x="-70" y="-60" width="140" height="120" fill="#c9573c"/>'
            f'<text x="0" y="28" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="84" fill="#f3e6d3">Q{n}</text></g></g>')

def qtag(sid, svg, n, t0):
    if n:
        svg += qchip(150, 560, n, f"{sid}-q")
        JS.append(f'tl.fromTo("#{sid}-q",{{scale:0,rotation:-30,transformOrigin:"50% 50%"}},{{scale:1,rotation:-6,duration:.3,ease:"back.out(2.4)"}},{t0+0.05:.2f});')
        sfx(t0 + 0.05, "hard_pop_click", 0.4)
    return svg

def room_bg(wall="#2f2a52", top=1290, win=True):
    return (f'<rect width="{W}" height="{H}" fill="{wall}"/>' + stars(20, W, 600, 71, 2) + (window(700, 240, 280, 260) if win else "") + desk(top=top))

def s_call(sid, t0, t1, n=0):
    svg = room_bg() + f'<g id="{sid}-cam">' + laptop()
    svg += ('<rect x="178" y="628" width="724" height="464" fill="#1d1c24"/>'
            '<clipPath id="callc"><rect x="196" y="646" width="688" height="380" rx="12"/></clipPath>'
            '<image href="assets/photos/title_1.jpg" x="196" y="646" width="688" height="380" preserveAspectRatio="xMidYMid slice" clip-path="url(#callc)"/>'
            '<g id="cl-self"><rect x="690" y="870" width="180" height="140" rx="10" fill="#3a3466" stroke="#fff" stroke-width="3"/></g>'
            '<rect x="196" y="1034" width="688" height="44" fill="#1d1c24"/><circle cx="540" cy="1056" r="18" fill="#e04a3a"/><circle cx="490" cy="1056" r="16" fill="#555"/><circle cx="590" cy="1056" r="16" fill="#555"/>'
            '<g id="cl-live"><rect x="214" y="662" width="120" height="34" rx="17" fill="#e04a3a"/><text x="274" y="686" text-anchor="middle" font-family="Inter" font-weight="700" font-size="18" fill="#fff">● LIVE</text></g>'
            '<rect x="214" y="980" width="220" height="32" rx="8" fill="#000" opacity=".5"/><text x="226" y="1003" font-family="Inter" font-weight="700" font-size="18" fill="#fff">Biggest client · $50k deal</text>')
    svg += f'<g transform="translate(780,990) scale(.42)">' + block_char(0, 0, 1.0, "#e0b43a") + '</g>'
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    JS.append(f'tl.fromTo("#cl-live",{{opacity:.3}},{{opacity:1,duration:.4,repeat:{int((t1-t0)/0.4)},yoyo:true}},{t0:.2f});')
    sfx(t0 + 0.1, "message_pop_alert", 0.45)
    svg += hl(sid, 0, 540, 836, 300, t0 + 0.35)
    cam(sid, t0, t1, 1.12, "50%", "45%", z0=0.95)
    return svg, H

def s_money(sid, t0, t1, n=0):
    svg = sky(W, H, seed=72, nstars=90) + f'<g id="{sid}-cam">' + cloud(220, 1720, 900, MINT, 73) + cloud(900, 1820, 800, PINK, 74)
    svg += '<line x1="160" y1="1400" x2="940" y2="1400" stroke="#ece4d6" stroke-width="8"/>'
    hs = [180, 300, 460, 680]
    for k, hh in enumerate(hs):
        x = 220 + k * 180
        svg += f'<g id="mn-b{k}"><rect x="{x}" y="{1400-hh}" width="120" height="{hh}" fill="{["#2f9a58","#3aa65a","#e0b43a","#f2c14e"][k]}" filter="url(#paper)"/></g>'
        JS.append(f'tl.fromTo("#mn-b{k}",{{scaleY:0,svgOrigin:"{x} 1400"}},{{scaleY:1,duration:.4,ease:"back.out(1.6)"}},{t0+0.15+k*0.15:.2f});')
        sfx(t0 + 0.15 + k * 0.15, "select_click", 0.3)
    svg += '<path id="mn-arrow" d="M220,1180 L420,1060 L600,940 L880,640" stroke="#f3e6d3" stroke-width="16" fill="none" stroke-linecap="round" stroke-dasharray="900" stroke-dashoffset="900"/>'
    svg += '<path d="M880,640 l-70,10 l40,55Z" fill="#f3e6d3" id="mn-head" opacity="0"/>'
    JS.append(f'tl.to("#mn-arrow",{{strokeDashoffset:0,duration:.6,ease:"power2.out"}},{t0+0.7:.2f});tl.set("#mn-head",{{opacity:1}},{t0+1.25:.2f});')
    svg += ('<g transform="translate(860,520)"><g id="mn-gem" filter="url(#paper)"><path d="M-80,-30 L-40,-80 L40,-80 L80,-30 L0,70Z" fill="#7fd0ff"/><path d="M-80,-30 L80,-30 L0,70Z" fill="#4aa8e0"/><path d="M-40,-80 L0,-30 L40,-80Z" fill="#bfe8ff"/></g></g>')
    pop("#mn-gem", t0 + 1.25, 0.35, 0)
    svg += hl(sid, 0, 860, 520, 130, t0 + 1.3)
    for k in range(6):
        svg += f'<g transform="translate({300+k*90},{1180-k*40})"><g id="mn-co{k}"><circle r="34" fill="#f2c14e" filter="url(#paper)"/><text y="14" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="40" fill="#a86d10">$</text></g></g>'
        JS.append(f'tl.fromTo("#mn-co{k}",{{y:80,opacity:0}},{{y:-60,opacity:1,duration:.5,ease:"power2.out"}},{t0+0.5+k*0.1:.2f});')
    sfx(t0 + 1.3, "correct_answer_tone", 0.35)
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.08)
    return svg, H

def s_list(sid, t0, t1, n=0, items=("Book or podcast?", "Most frustrating thing?", "End goal of this deal?", "Who would benefit?"), vh=H):
    svg = sky(W, vh, seed=75, nstars=60) + f'<g id="{sid}-cam">'
    svg += '<g>' if vh == H else '<g transform="translate(135,-330) scale(.75)">'
    svg += ('<g filter="url(#paper)"><rect x="170" y="560" width="740" height="900" rx="20" fill="#8a5a3c"/><rect x="200" y="600" width="680" height="830" fill="#f6f1e7"/>'
            '<rect x="420" y="520" width="240" height="90" rx="16" fill="#b9b2a7"/></g>'
            '<text x="540" y="700" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="56" fill="#1c1b17">Sales call Q\'s</text>')
    for k, it in enumerate(items):
        y = 820 + k * 150
        tk = t0 + 0.3 + k * 0.28
        svg += (f'<g id="ls-i{k}"><rect x="240" y="{y-50}" width="70" height="70" rx="10" fill="none" stroke="#1c1b17" stroke-width="6"/>'
                f'<text x="340" y="{y+2}" font-family="Inter" font-weight="700" font-size="38" fill="#1c1b17">{k+1}. {html.escape(it)}</text>'
                f'<path id="ls-ck{k}" d="M250,{y-18} L272,{y+8} L318,{y-48}" stroke="#2f9a58" stroke-width="12" fill="none" stroke-linecap="round" stroke-dasharray="120" stroke-dashoffset="120"/></g>')
        JS.append(f'tl.fromTo("#ls-i{k}",{{opacity:0,x:-40}},{{opacity:1,x:0,duration:.2}},{tk:.2f});tl.to("#ls-ck{k}",{{strokeDashoffset:0,duration:.18}},{tk+0.15:.2f});')
        sfx(tk + 0.15, "select_click", 0.35)
    svg += ('<g transform="translate(800,1360) rotate(-12)"><g id="ls-stamp"><rect x="-150" y="-70" width="300" height="140" rx="14" fill="none" stroke="#c9573c" stroke-width="12"/>'
            '<text y="32" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="96" fill="#c9573c">10/10</text></g></g>')
    ts = t0 + 0.3 + len(items) * 0.28 + 0.15
    JS.append(f'tl.fromTo("#ls-stamp",{{scale:2.5,opacity:0,svgOrigin:"0 0"}},{{scale:1,opacity:1,duration:.22,ease:"back.out(1.6)"}},{ts:.2f});')
    sfx(ts, "cinematic_whoosh_deep_impact", 0.45, 1.0)
    svg += "</g></g>"
    cam(sid, t0, t1, 1.06)
    return svg, vh

def s_book(sid, t0, t1, n=1):
    svg = (f'<rect width="{W}" height="{H}" fill="#3a2a5a"/>' + f'<g id="{sid}-cam">')
    cols = ["#c9573c", "#3d6fe0", "#e0b43a", "#2f9a58", "#7b4fd6", "#d99a73", "#2f9a9a", "#e05a4a"]
    rr = random.Random(9)
    for sh in range(3):
        y = 620 + sh * 330
        svg += f'<rect x="80" y="{y+250}" width="920" height="24" fill="#7a5238" filter="url(#paper)"/>'
        x = 110
        while x < 960:
            bw = rr.randint(48, 80); bh = rr.randint(170, 240)
            svg += f'<rect x="{x}" y="{y+250-bh}" width="{bw}" height="{bh}" fill="{rr.choice(cols)}" filter="url(#paper)"/>'
            x += bw + 6
    svg += ('<g transform="translate(540,1000)"><g id="bk-book" filter="url(#paper)"><rect x="-120" y="-170" width="240" height="340" rx="10" fill="#f2c14e"/><rect x="-120" y="-170" width="34" height="340" fill="#c99a2b"/>'
            '<text x="16" y="-40" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="40" fill="#5a3a10">THE</text><text x="16" y="10" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="40" fill="#5a3a10">MONEY</text><text x="16" y="60" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="40" fill="#5a3a10">BOOK</text></g></g>')
    JS.append(f'tl.fromTo("#bk-book",{{y:300,scale:.6,rotation:-15,opacity:0,svgOrigin:"0 0"}},{{y:0,scale:1,rotation:4,opacity:1,duration:.5,ease:"back.out(1.5)"}},{t0+0.25:.2f});')
    sfx(t0 + 0.25, "page_turn_single", 0.5)
    svg += hl(sid, 0, 540, 1000, 260, t0 + 0.55)
    svg += ('<g transform="translate(860,1330)"><g id="bk-mic" filter="url(#paper)"><rect x="-40" y="-120" width="80" height="150" rx="40" fill="#2a2a33"/><rect x="-6" y="30" width="12" height="80" fill="#2a2a33"/><rect x="-60" y="105" width="120" height="16" rx="6" fill="#2a2a33"/></g></g>')
    pop("#bk-mic", t0 + 0.9, 0.3, 0)
    svg += polaroid(250, 1380, "q1_2", 300, 210, -6, "bk-pol")
    JS.append(f'tl.fromTo("#bk-pol",{{x:-500,rotation:-30,svgOrigin:"0 0"}},{{x:0,rotation:0,duration:.45,ease:"back.out(1.3)"}},{t0+1.1:.2f});')
    sfx(t0 + 1.1, "paper_slide", 0.4)
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.1, "50%", "55%")
    return svg, H

def s_message(sid, t0, t1, n=0):
    svg = sky(W, H, seed=76, nstars=90) + f'<g id="{sid}-cam">' + cloud(220, 1760, 900, PINK, 77) + cloud(900, 1800, 800, MINT, 78)
    svg += ('<g filter="url(#paper)"><rect x="240" y="400" width="600" height="1150" rx="70" fill="#1c1b22"/><rect x="270" y="430" width="540" height="1090" rx="50" fill="#f4efe6"/></g>'
            '<rect x="270" y="430" width="540" height="110" rx="50" fill="#e6ded1"/><circle cx="350" cy="490" r="34" fill="#c9573c"/><text x="400" y="502" font-family="Inter" font-weight="700" font-size="30" fill="#1c1b17">Client</text>')
    b1 = speech(560, 720, "Loved that podcast 🎧", "ms-b1", fill="#3d8af0", ink="#fff", fs=34, tail="right")
    b2 = speech(500, 900, "Coffee next week?", "ms-b2", fill="#3d8af0", ink="#fff", fs=34, tail="right")
    b3 = speech(480, 1080, "Yes! Let's do it 🙌", "ms-b3", fill="#e6ded1", fs=34)
    svg += b1 + b2 + b3
    for k, tt in enumerate([t0 + 0.2, t0 + 0.7, t0 + 1.3]):
        JS.append(f'tl.fromTo("#ms-b{k+1}",{{scale:0,opacity:0,transformOrigin:"50% 100%"}},{{scale:1,opacity:1,duration:.25,ease:"back.out(2)"}},{tt:.2f});')
        sfx(tt, "message_pop_alert" if k < 2 else "long_pop", 0.4)
    svg += ('<g transform="translate(860,1330) rotate(8)"><g id="ms-cal" filter="url(#paper)"><rect x="-110" y="-110" width="220" height="220" rx="16" fill="#f6f1e7"/><rect x="-110" y="-110" width="220" height="60" rx="16" fill="#c9573c"/>'
            '<text y="-68" text-anchor="middle" font-family="Inter" font-weight="700" font-size="26" fill="#fff">NEXT WEEK</text><text y="60" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="100" fill="#1c1b17">✓</text></g></g>')
    pop("#ms-cal", t0 + 1.6, 0.3, 0)
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.08, "50%", "45%", z0=0.95)
    return svg, H

def s_frustrated(sid, t0, t1, n=2):
    svg = room_bg(wall="#2a2446") + f'<g id="{sid}-cam">'
    svg += block_char(560, 1190, 1.3, "#3d6fe0", ident="fr-ch")
    svg += f'<g id="fr-storm">' + cloud(560, 840, 480, ["#3a3a4a", "#55556a", "#6e6e86"], 79, step=18) + '</g>'
    drops = "".join(f'<line class="fr-drop" x1="{x}" y1="930" x2="{x-10}" y2="965" stroke="#7fd0ff" stroke-width="6" stroke-linecap="round"/>' for x in range(420, 720, 40))
    svg += f'<g id="fr-rain">{drops}</g>'
    svg += '<path id="fr-bolt" d="M640,900 L600,980 L640,980 L610,1040" stroke="#f2c14e" stroke-width="14" fill="none" opacity="0"/>'
    svg += ('<g transform="translate(230,520)"><circle r="110" fill="#f6f1e7" filter="url(#paper)"/><circle r="96" fill="none" stroke="#1c1b17" stroke-width="6"/>'
            '<g id="fr-hand"><line x1="0" y1="0" x2="0" y2="-80" stroke="#c9573c" stroke-width="10" stroke-linecap="round"/></g><line x1="0" y1="0" x2="50" y2="0" stroke="#1c1b17" stroke-width="10" stroke-linecap="round"/></g>')
    JS.append(f'tl.fromTo("#fr-hand",{{rotation:0,svgOrigin:"0 0"}},{{rotation:1440,duration:{t1-t0:.2f},ease:"none"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#fr-rain",{{y:-20}},{{y:60,duration:.3,repeat:{int((t1-t0)/0.3)},ease:"none"}},{t0:.2f});')
    JS.append(f'tl.fromTo("#fr-bolt",{{opacity:0}},{{keyframes:[{{opacity:1,duration:.04}},{{opacity:0,duration:.12}},{{opacity:1,duration:.04}},{{opacity:0,duration:.2}}],immediateRender:false}},{t0+0.8:.2f});')
    JS.append(f'tl.to("#fr-ch",{{x:6,duration:.05,repeat:{int((t1-t0)/0.05)},yoyo:true}},{t0:.2f});')
    sfx(t0 + 0.8, "big_cinematic_impact", 0.3, 1.2)
    svg += polaroid(860, 600, "q2_1", 260, 190, 7, "fr-pol")
    JS.append(f'tl.fromTo("#fr-pol",{{x:500,rotation:30,svgOrigin:"0 0"}},{{x:0,rotation:0,duration:.45,ease:"back.out(1.3)"}},{t0+0.35:.2f});')
    sfx(t0 + 0.35, "paper_slide", 0.4)
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.1, "50%", "45%")
    return svg, H

def s_feel(sid, t0, t1, n=0):
    svg = sky(W, H, top="#2a1238", mid="#3a1a50", glow="#6a2a70", seed=80, nstars=90) + f'<g id="{sid}-cam">' + cloud(200, 1740, 900, PINK, 81) + cloud(900, 1800, 800, PURPLE, 82)
    svg += '<circle cx="540" cy="860" r="380" fill="url(#glow)"/>'
    svg += ('<g transform="translate(540,860)"><g id="fl-heart" filter="url(#paper)"><path d="M0,140 C-260,-40 -180,-260 0,-140 C180,-260 260,-40 0,140Z" fill="#e05a6a"/>'
            '<path d="M0,110 C-200,-30 -150,-200 0,-110Z" fill="#f07a8a"/></g></g>')
    JS.append(f'tl.fromTo("#fl-heart",{{scale:0,svgOrigin:"0 0"}},{{scale:1.6,duration:.4,ease:"back.out(2)"}},{t0+0.1:.2f});')
    JS.append(f'tl.to("#fl-heart",{{scale:1.75,duration:.25,repeat:{int((t1-t0-0.5)/0.25)},yoyo:true,ease:"sine.inOut",svgOrigin:"0 0"}},{t0+0.5:.2f});')
    sfx(t0 + 0.1, "fairy_magic_sparkle", 0.45)
    svg += block_char(260, 1390, 1.0, "#e0b43a") + block_char(820, 1390, 1.0, "#7b4fd6", skin="#efc39b", hair="#6b4523")
    for k, (x, y) in enumerate([(300, 560), (800, 600), (220, 900), (860, 980), (540, 420)]):
        svg += sparkle(x, y, 22, ident=f"fl-s{k}")
        pop(f"#fl-s{k}", t0 + 0.4 + k * 0.1, 0.3, 0, snd=False)
    svg += "</g>"
    cam(sid, t0, t1, 1.06)
    return svg, H

def s_goal(sid, t0, t1, n=3):
    svg = sky(W, H, top="#1d1240", mid="#2c1a58", glow="#4a2c80", seed=83, nstars=90) + f'<g id="{sid}-cam">'
    svg += ('<g filter="url(#paper)"><path d="M-40,1500 L420,640 L620,980 L760,820 L1120,1500Z" fill="#5a4a8a"/><path d="M420,640 L500,790 L460,770 L420,840 L380,770 L340,790Z" fill="#f6f1e7"/>'
            '<path d="M-40,1500 L300,1100 L520,1500Z" fill="#43337c"/><path d="M600,1500 L900,1150 L1120,1500Z" fill="#43337c"/></g>')
    svg += '<path id="gl-path" d="M180,1480 C300,1300 260,1200 380,1050 C460,950 400,800 420,660" stroke="#f2c14e" stroke-width="10" fill="none" stroke-dasharray="24 18" stroke-linecap="round"/>'
    svg += ('<g transform="translate(420,640)"><g id="gl-flag"><line x1="0" y1="0" x2="0" y2="-200" stroke="#ece4d6" stroke-width="10"/><path d="M0,-200 L150,-160 L0,-120Z" fill="#c9573c" filter="url(#paper)"/></g></g>')
    JS.append(f'tl.fromTo("#gl-path",{{strokeDashoffset:900}},{{strokeDashoffset:0,duration:.9,ease:"power2.out"}},{t0+0.1:.2f});')
    JS.append(f'tl.fromTo("#gl-flag",{{scaleY:0,svgOrigin:"0 0"}},{{scaleY:1,duration:.35,ease:"back.out(2)"}},{t0+0.9:.2f});')
    sfx(t0 + 0.9, "correct_answer_tone", 0.35)
    svg += hl(sid, 0, 470, 520, 150, t0 + 1.0)
    svg += f'<g id="gl-ch">' + block_char(180, 1480, 0.7, "#e0b43a") + '</g>'
    JS.append(f'tl.to("#gl-ch",{{x:200,y:-420,duration:{max(0.5,t1-t0-0.3):.2f},ease:"power1.inOut"}},{t0+0.2:.2f});')
    svg += polaroid(820, 560, "q3_1", 260, 190, 6, "gl-pol")
    JS.append(f'tl.fromTo("#gl-pol",{{x:500,rotation:30,svgOrigin:"0 0"}},{{x:0,rotation:0,duration:.45,ease:"back.out(1.3)"}},{t0+0.4:.2f});')
    sfx(t0 + 0.4, "paper_slide", 0.4)
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.08, "45%", "45%")
    return svg, H

def s_contract(sid, t0, t1, n=0):
    svg = room_bg(wall="#2c2650", win=False) + f'<g id="{sid}-cam">'
    svg += ('<g transform="translate(540,900) rotate(-3)"><g filter="url(#paper)"><rect x="-300" y="-400" width="600" height="800" fill="#f6f1e7"/></g>'
            '<text x="0" y="-300" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="54" fill="#1c1b17">AGREEMENT</text>'
            + "".join(f'<rect x="-240" y="{-220+k*44}" width="{480 - (k%3)*60}" height="14" rx="7" fill="#d8cfc1"/>' for k in range(5)) +
            '<g id="ct-l1" opacity="0"><text x="-240" y="110" font-family="Inter" font-weight="700" font-size="36" fill="#2f9a58">✓ Clear expectations</text></g>'
            '<g id="ct-l2" opacity="0"><text x="-240" y="180" font-family="Inter" font-weight="700" font-size="36" fill="#2f9a58">✓ No conflicts later</text></g>'
            '<path id="ct-sig" d="M-200,320 C-160,260 -120,360 -80,300 C-40,240 0,350 40,300 C80,260 120,330 200,290" stroke="#1c1b17" stroke-width="6" fill="none" stroke-dasharray="700" stroke-dashoffset="700"/>'
            '<line x1="-220" y1="340" x2="220" y2="340" stroke="#8a8278" stroke-width="3"/></g>')
    JS.append(f'tl.to("#ct-l1",{{opacity:1,duration:.15}},{t0+0.3:.2f});tl.to("#ct-l2",{{opacity:1,duration:.15}},{t0+0.7:.2f});')
    sfx(t0 + 0.3, "select_click", 0.4); sfx(t0 + 0.7, "select_click", 0.4)
    JS.append(f'tl.to("#ct-sig",{{strokeDashoffset:0,duration:.7,ease:"power1.inOut"}},{t0+1.0:.2f});')
    sfx(t0 + 1.0, "paper_slide", 0.35, 0.7)
    svg += '<g transform="translate(860,1450) rotate(-10)"><g id="ct-stamp"><circle r="110" fill="none" stroke="#2f9a58" stroke-width="12"/><text y="22" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="64" fill="#2f9a58">DEAL</text></g></g>'
    JS.append(f'tl.fromTo("#ct-stamp",{{scale:2.4,opacity:0,svgOrigin:"0 0"}},{{scale:1,opacity:1,duration:.2,ease:"back.out(1.6)"}},{t0+1.7:.2f});')
    sfx(t0 + 1.7, "cinematic_whoosh_deep_impact", 0.4, 1.0)
    svg += polaroid(230, 1480, "q3_3", 260, 180, -8, "ct-pol")
    JS.append(f'tl.fromTo("#ct-pol",{{x:-500,svgOrigin:"0 0"}},{{x:0,duration:.4,ease:"back.out(1.3)"}},{t0+0.2:.2f});')
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.07)
    return svg, H

def s_gift(sid, t0, t1, n=4):
    svg = sky(W, H, seed=84, nstars=100) + f'<g id="{sid}-cam">' + cloud(220, 1740, 900, MINT, 85) + cloud(900, 1800, 800, PINK, 86)
    svg += '<circle cx="540" cy="900" r="360" fill="url(#glow)" opacity=".8"/>'
    svg += ('<g filter="url(#paper)"><rect x="330" y="880" width="420" height="380" fill="#7b4fd6"/><rect x="510" y="880" width="60" height="380" fill="#f2c14e"/></g>'
            '<g id="gf-lid" filter="url(#paper)"><rect x="300" y="800" width="480" height="100" fill="#8f63e8"/><rect x="510" y="800" width="60" height="100" fill="#f2c14e"/>'
            '<path d="M540,800 C460,700 400,760 540,800 C680,760 620,700 540,800Z" fill="#f2c14e"/></g>')
    JS.append(f'tl.to("#gf-lid",{{y:-260,rotation:-18,svgOrigin:"540 850",duration:.45,ease:"back.out(1.6)"}},{t0+0.6:.2f});')
    sfx(t0 + 0.6, "magic_sparkle_whoosh", 0.45, 1.5)
    svg += ('<g transform="translate(540,760)"><g id="gf-tag" opacity="0"><rect x="-210" y="-60" width="420" height="120" rx="14" fill="#c9573c" filter="url(#paper)"/>'
            '<text y="18" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="54" fill="#f3e6d3">NEW SERVICE</text></g></g>')
    JS.append(f'tl.fromTo("#gf-tag",{{y:160,scale:.3,opacity:0,svgOrigin:"0 0"}},{{y:-120,scale:1,opacity:1,duration:.45,ease:"back.out(1.8)"}},{t0+0.75:.2f});')
    for k in range(6):
        a = k / 6 * math.tau
        svg += sparkle(540 + math.cos(a) * 280, 700 + math.sin(a) * 200, 20, ident=f"gf-s{k}")
        pop(f"#gf-s{k}", t0 + 0.8 + k * 0.05, 0.3, 0, snd=False)
    svg += "</g>"
    svg = qtag(sid, svg, n, t0)
    cam(sid, t0, t1, 1.07)
    return svg, H

def s_nobubble(sid, t0, t1, n=0, vh=H):
    svg = sky(W, vh, top="#2a1038", mid="#3a1448", glow="#5a2060", seed=87, nstars=60) + f'<g id="{sid}-cam">'
    svg += '<g>' if vh == H else '<g transform="translate(108,-470) scale(.8)">'
    svg += block_char(300, 1400, 1.2, "#e0b43a", ident="nb-you") + block_char(800, 1400, 1.2, "#2a2440", skin="#efc39b", hair="#3a2414", ident="nb-cl")
    svg += speech(420, 880, "Are you interested?", "nb-b", fs=50)
    JS.append(f'tl.fromTo("#nb-b",{{scale:0,opacity:0,transformOrigin:"20% 100%"}},{{scale:1,opacity:1,duration:.25,ease:"back.out(2)"}},{t0+0.15:.2f});')
    sfx(t0 + 0.15, "long_pop", 0.45)
    svg += '<g transform="translate(800,1110)"><g id="nb-sweat"><path d="M0,-30 C20,0 20,20 0,26 C-20,20 -20,0 0,-30Z" fill="#7fd0ff"/></g></g>'
    JS.append(f'tl.fromTo("#nb-sweat",{{y:0,opacity:1}},{{y:60,opacity:0,duration:.6,repeat:2}},{t0+0.6:.2f});')
    svg += ('<g transform="translate(540,880)"><g id="nb-x"><circle r="150" fill="#c9573c" opacity=".93" filter="url(#paper)"/>'
            '<path d="M-60,-60 L60,60 M60,-60 L-60,60" stroke="#f3e6d3" stroke-width="34" stroke-linecap="round"/></g></g>')
    tx = t0 + min(1.2, (t1 - t0) * 0.55)
    JS.append(f'tl.fromTo("#nb-x",{{scale:2.4,opacity:0,rotation:-25,svgOrigin:"0 0"}},{{scale:1,opacity:1,rotation:0,duration:.22,ease:"back.out(2)"}},{tx:.2f});')
    sfx(tx, "cinematic_whoosh_deep_impact", 0.5, 1.0)
    svg += "</g></g>"
    cam(sid, t0, t1, 1.07, "50%", "55%")
    return svg, vh

def s_network(sid, t0, t1, n=0):
    svg = sky(W, H, seed=88, nstars=110) + f'<g id="{sid}-cam">'
    svg += speech(540, 520, "Know anyone who'd benefit?", "nw-b", fs=42)
    JS.append(f'tl.fromTo("#nw-b",{{scale:0,opacity:0,transformOrigin:"50% 100%"}},{{scale:1,opacity:1,duration:.25,ease:"back.out(2)"}},{t0+0.1:.2f});')
    sfx(t0 + 0.1, "long_pop", 0.45)
    cx, cy = 540, 1080
    pts = [(200, 860), (880, 860), (160, 1350), (920, 1350), (540, 1560)]
    lines = "".join(f'<line id="nw-l{k}" x1="{cx}" y1="{cy}" x2="{x}" y2="{y}" stroke="#f2c14e" stroke-width="8" stroke-dasharray="600" stroke-dashoffset="600"/>' for k, (x, y) in enumerate(pts))
    svg += lines
    shirts = ["#3d6fe0", "#2f9a58", "#d63a3a", "#7b4fd6", "#e0b43a"]
    for k, (x, y) in enumerate(pts):
        svg += f'<g id="nw-p{k}">' + block_char(x, y + 60, 0.6, shirts[k]) + '</g>'
        tk = t0 + 0.5 + k * 0.15
        JS.append(f'tl.to("#nw-l{k}",{{strokeDashoffset:0,duration:.25}},{tk:.2f});')
        pop(f"#nw-p{k}", tk + 0.2, 0.3, 0.2)
        svg += f'<circle id="nw-g{k}" cx="{x}" cy="{y}" r="110" fill="url(#glow)" opacity="0"/>'
        JS.append(f'tl.fromTo("#nw-g{k}",{{opacity:0}},{{opacity:.8,duration:.2,immediateRender:false}},{tk+0.2:.2f});')
    svg += block_char(cx, cy + 80, 0.9, "#e0b43a")
    svg += '<g transform="translate(860,450)"><g id="nw-ok"><circle r="80" fill="#2f9a58" filter="url(#paper)"/><path d="M-35,0 L-8,28 L40,-30" stroke="#f3e6d3" stroke-width="18" fill="none" stroke-linecap="round"/></g></g>'
    pop("#nw-ok", t0 + 0.35, 0.3, 0, snd=False)
    sfx(t0 + 0.35, "correct_answer_tone", 0.4)
    svg += polaroid(860, 1650, "q4_1", 240, 170, 6, "nw-pol")
    JS.append(f'tl.fromTo("#nw-pol",{{y:500,svgOrigin:"0 0"}},{{y:0,duration:.4,ease:"back.out(1.3)"}},{t0+1.2:.2f});')
    svg += "</g>"
    cam(sid, t0, t1, 1.08)
    return svg, H

def s_yes(sid, t0, t1, n=0):
    svg = sky(W, H, top="#1d1240", mid="#2c1a58", glow="#3a2470", seed=89, nstars=90) + f'<g id="{sid}-cam">'
    svg += '<rect y="1500" width="1080" height="420" fill="#3a2a5a"/>'
    shirts = ["#3d6fe0", "#2f9a58", "#d63a3a", "#7b4fd6", "#e0b43a", "#2f9a9a"]
    for k in range(6):
        x = 120 + k * 168
        svg += f'<g id="ys-p{k}">' + block_char(x, 1440, 0.75, shirts[k], wave=True, ident=f"ys-c{k}") + '</g>'
        svg += speech(x + 20, 1080 - (k % 2) * 120, "YES!", f"ys-b{k}", fill="#2f9a58", ink="#f3e6d3", fs=44, w=170)
        JS.append(f'tl.fromTo("#ys-b{k}",{{scale:0,opacity:0,transformOrigin:"30% 100%"}},{{scale:1,opacity:1,duration:.22,ease:"back.out(2.4)"}},{t0+0.2+k*0.12:.2f});')
        sfx(t0 + 0.2 + k * 0.12, ["long_pop", "hard_pop_click", "long_pop"][k % 3], 0.35)
        JS.append(f'tl.to("#ys-p{k}",{{y:-30,duration:.2,repeat:{int((t1-t0)/0.2)},yoyo:true,ease:"sine.inOut"}},{t0+0.3+k*0.05:.2f});')
    svg += "</g>"
    cam(sid, t0, t1, 1.06)
    return svg, H

def s_share(sid, t0, t1, n=0, vh=960):
    svg = sky(W, vh, seed=90, nstars=50) + f'<g id="{sid}-cam">'
    svg += ('<g filter="url(#paper)"><rect x="330" y="80" width="420" height="800" rx="56" fill="#1c1b22"/><rect x="352" y="102" width="376" height="756" rx="40" fill="#f4efe6"/></g>'
            '<rect x="370" y="130" width="340" height="420" rx="16" fill="#2a2148"/><text x="540" y="350" text-anchor="middle" font-family="Fraunces" font-weight="900" font-size="54" fill="#f3e6d3">10/10 Q\'s</text>')
    icons = [("♡", 420), ("💬", 500), ("➤", 580), ("🔖", 660)]
    for k, (ic, x) in enumerate(icons):
        svg += f'<text id="sh-i{k}" x="{x}" y="640" text-anchor="middle" font-size="52" fill="#1c1b17">{ic}</text>'
    svg += '<g id="sh-plane"><path d="M580,620 L640,600 L600,660Z" fill="#3d8af0"/></g>'
    JS.append(f'tl.fromTo("#sh-i2",{{scale:1,transformOrigin:"50% 50%"}},{{scale:1.6,duration:.2,yoyo:true,repeat:1}},{t0+0.3:.2f});')
    JS.append(f'tl.fromTo("#sh-plane",{{x:0,y:0,opacity:1}},{{x:420,y:-420,opacity:0,duration:.7,ease:"power2.in"}},{t0+0.5:.2f});')
    sfx(t0 + 0.3, "select_click", 0.45); sfx(t0 + 0.5, "fast_rocket_whoosh", 0.3, 0.8)
    JS.append(f'tl.fromTo("#sh-i3",{{scale:1,transformOrigin:"50% 50%"}},{{scale:1.6,duration:.2,yoyo:true,repeat:1}},{t0+1.0:.2f});')
    sfx(t0 + 1.0, "long_pop", 0.4)
    svg += "</g>"
    cam(sid, t0, t1, 1.06)
    return svg, vh

SCENES = {f.__name__: f for f in [s_warp, s_hook, s_doc, s_crowd, s_scan, s_orbit, s_thisthis, s_ring, s_galaxy, s_million, s_claudecode, s_scope, s_phone, s_house, s_earth, s_finder, s_redesign, s_street, s_screenshot, s_generic, s_call, s_money, s_list, s_book, s_message, s_frustrated, s_feel, s_goal, s_contract, s_gift, s_nobubble, s_network, s_yes, s_share]}

# ---------------------------------------------------------------- captions
def pages():
    out, cur = [], []
    for i, w in enumerate(WORDS):
        if cur:
            gap = w["s"] - cur[-1]["e"]
            if len(cur) >= 3 or gap > 0.3 or cur[-1]["w"][-1] in ".,?!" or mode_at(w["s"]) != mode_at(cur[0]["s"]):
                out.append(cur); cur = []
        cur.append(w)
    if cur:
        out.append(cur)
    res = []
    for i, p in enumerate(out):
        s = p[0]["s"]
        e = out[i + 1][0]["s"] if i + 1 < len(out) else DUR
        res.append((s, min(e, p[-1]["e"] + 1.2) if i + 1 == len(out) else e, p))
    return res

def torn_clip(seed):
    rr = random.Random(seed)
    top = [(x, rr.uniform(0, 5)) for x in range(0, 101, 8)]
    bot = [(x, 100 - rr.uniform(0, 5)) for x in range(100, -1, -8)]
    pts = top + [(100 - rr.uniform(0, 2), 50)] + bot + [(rr.uniform(0, 2), 50)]
    return "polygon(" + ",".join(f"{x:.1f}% {y:.1f}%" for x, y in pts) + ")"

def captions_html():
    items = []
    tcom = wt(CTA[2], DUR - 6, default=DUR - 2.5)
    for pi, (s, e, p) in enumerate(pages()):
        m = mode_at(s)
        if s >= tcom - 0.05:
            continue
        e = min(e, tcom - 0.02)
        pid = f"cp{pi}"
        italic = any(w["w"].lower().startswith("missing") for w in p)
        if m == "full":
            chips = []
            for wi, w in enumerate(p):
                rr = random.Random(pi * 31 + wi)
                rot = rr.uniform(-4, 4); dy = rr.uniform(-6, 6)
                word = html.escape(w["w"].strip(",.").lower())
                chips.append(f'<span class="chipw" style="transform:translateY({dy:.0f}px) rotate({rot:.1f}deg)"><span id="{pid}w{wi}" class="chip" style="clip-path:{torn_clip(pi*7+wi)}">{word}</span></span>')
                JS.append(f'tl.fromTo("#{pid}w{wi}",{{scale:.6,y:-8,opacity:0}},{{keyframes:[{{scale:1.06,y:0,opacity:1,duration:.09}},{{scale:1,duration:.06}}]}},{max(s,w["s"]-0.02):.2f});')
            items.append(f'<div id="{pid}" class="clip cap capfull" data-start="{s:.2f}" data-duration="{e-s:.2f}" data-track-index="5">{"".join(chips)}</div>')
        else:
            cls = "capserif" if italic else ("capsplit" if m == "split" else "capspk")
            ws = []
            for wi, w in enumerate(p):
                word = html.escape(w["w"].strip(",").upper())
                ws.append(f'<span id="{pid}w{wi}" class="mw">{word}</span>')
                JS.append(f'tl.fromTo("#{pid}w{wi}",{{opacity:0}},{{opacity:1,duration:.04}},{max(s,w["s"]-0.02):.2f});')
            items.append(f'<div id="{pid}" class="clip cap {cls}" data-start="{s:.2f}" data-duration="{e-s:.2f}" data-track-index="5">{" ".join(ws)}</div>')
    return "\n".join(items)

# ---------------------------------------------------------------- assemble
def build():
    scene_html, banners, splitvids = [], [], []
    bi = 0
    ends = {}
    for k, b in enumerate(BEATS):
        if b[3] and b[3] != "+":
            j = k
            while j + 1 < len(BEATS) and BEATS[j + 1][3] == "+":
                j += 1
            ends[k] = BEATS[j][1]
    for bk, (s, e, m, fn, ban) in enumerate(BEATS):
        if fn and fn != "+":
            e_sc = ends[bk]
            name, *args = fn.split(":")
            sid = name.replace("s_", "sc-")
            import inspect
            kw = {}
            if args: kw["n"] = int(args[0])
            if m == "split" and "vh" in inspect.signature(SCENES[name]).parameters: kw["vh"] = 960
            res, vh = SCENES[name](sid, s, e_sc, **kw)
            top = 0
            hgt = 960 if m == "split" else H
            if isinstance(res, tuple):
                under, canv, over = res
                body = (f'<svg class="art" viewBox="0 0 {W} {vh}" width="{W}" height="{hgt}">{under}</svg>{canv}'
                        f'<svg class="art" viewBox="0 0 {W} {vh}" width="{W}" height="{hgt}" style="position:absolute;left:0;top:0">{over}</svg>')
            else:
                body = f'<svg class="art" viewBox="0 0 {W} {vh}" width="{W}" height="{hgt}">{res}</svg>'
            body += "".join(HTMLX.get(sid, []))
            body = f'<div id="{sid}-wrap" class="wrap">{body}</div>'
            body += f'<svg class="felt" width="{W}" height="{hgt}"><rect width="{W}" height="{hgt}" filter="url(#felt)"/></svg>'
            if sid in HTMLX:
                scene_html.append(f'<div id="{sid}" class="scene" style="top:{top}px;height:{hgt}px;opacity:0">{body}</div>')
                JS.append(f'tl.set("#{sid}",{{opacity:1}},{s:.2f});tl.set("#{sid}",{{opacity:0}},{e_sc:.2f});')
            else:
                scene_html.append(f'<div id="{sid}" class="clip scene" data-start="{s:.2f}" data-duration="{e_sc-s:.2f}" data-track-index="2" style="top:{top}px;height:{hgt}px">{body}</div>')
        if m == "split":
            splitvids.append(f'<video id="sv{bi}" class="clip splitvid" src="assets/speaker.mp4" muted playsinline data-start="{s:.2f}" data-duration="{e-s:.2f}" data-media-start="{s:.2f}" data-track-index="3"></video>')
        if ban:
            bid = f"bn{bi}"
            fs = min(54, int(900 / (0.66 * len(ban))))
            banners.append(f'<div id="{bid}" class="clip banner" data-start="{s:.2f}" data-duration="{e-s:.2f}" data-track-index="4"><div class="bnin" style="font-size:{fs}px">{html.escape(ban)}</div></div>')
        bi += 1
    caps = captions_html()
    # banner boil + grain steps
    JS.append(f'for(let i=0;i<{int(DUR*15)};i++){{const t=i/15;const rx=(Math.sin(i*12.9898)*43758.5453)%1,ry=(Math.sin(i*78.233)*12345.678)%1;tl.set(".bnin",{{x:rx*2.4,y:ry*2.4,rotation:-1+rx*0.4}},t);tl.set("#grainA",{{opacity:i%3==0?1:0}},t);tl.set("#grainB",{{opacity:i%3==1?1:0}},t);tl.set("#grainC",{{opacity:i%3==2?1:0}},t);}}')
    # full-speaker punch-ins
    for (bs, be, m, fn, ban) in BEATS:
        if m == "speaker":
            JS.append(f'tl.fromTo("#vfull",{{scale:1.06}},{{scale:1.18,duration:{be-bs:.2f},ease:"sine.inOut",transformOrigin:"50% 35%",immediateRender:false}},{bs:.2f});')
    # scene-change whooshes
    prev = None
    for k, (bs, be, m, fn, ban) in enumerate(BEATS):
        if k and fn != "+" and all(abs(bs - f) > 0.15 for f in FLASHES):
            sfx(bs - 0.12, ["fast_small_sweep_transition", "arrow_whoosh", "air_woosh", "cinematic_whoosh_fast_transition"][k % 4], 0.5 if m != "speaker" else 0.4)
    tcom = wt(CTA[2], DUR - 6, default=DUR - 2.5)
    JS.append(f'tl.fromTo("#cta",{{opacity:0,scale:.85}},{{opacity:1,scale:1,duration:.2,ease:"back.out(2)"}},{tcom:.2f});')
    sfx(tcom - 0.05, "cinematic_whoosh_deep_impact", 0.55)
    for ft in FLASHES:
        JS.append(f'tl.fromTo("#flash",{{opacity:0}},{{keyframes:[{{opacity:.95,duration:.05}},{{opacity:0,duration:.28}}],immediateRender:false}},{ft:.2f});')
        JS.append(f'tl.fromTo("#flare",{{opacity:0,scaleX:.2}},{{keyframes:[{{opacity:1,scaleX:1,duration:.08}},{{opacity:0,duration:.3}}],immediateRender:false}},{ft:.2f});')
    canv_js = json.dumps(CANVASES)
    grain = lambda gid, seed: (f'<svg id="{gid}" class="grain" width="{W}" height="{H}"><filter id="gf{seed}"><feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" seed="{seed}"/>'
                               f'<feColorMatrix type="saturate" values="0"/></filter><rect width="{W}" height="{H}" filter="url(#gf{seed})"/></svg>')
    page = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width={W}, height={H}" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
@font-face {{ font-family: "Fraunces"; font-weight: 900; src: url("assets/fonts/Fraunces-900.woff2") format("woff2"); }}
@font-face {{ font-family: "Fraunces"; font-weight: 700; font-style: italic; src: url("assets/fonts/Fraunces-700i.woff2") format("woff2"); }}
@font-face {{ font-family: "Poppins"; font-weight: 800; src: url("assets/fonts/Poppins-800.woff2") format("woff2"); }}
* {{ margin:0; padding:0; box-sizing:border-box; }}
html, body {{ width:{W}px; height:{H}px; overflow:hidden; background:#000; }}
#root {{ position:relative; width:{W}px; height:{H}px; overflow:hidden; }}
#bg {{ position:absolute; inset:0; background:#120c22; }}
#vfull {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; z-index:1; }}
.scene {{ position:absolute; left:0; width:{W}px; overflow:hidden; z-index:5; }}
.wrap {{ position:absolute; left:0; top:0; width:100%; height:100%; }}
.stamp {{ position:absolute; font-family:"Fraunces"; font-weight:900; font-size:44px; color:#f3e6d3; background:#c9573c; padding:6px 18px 12px; box-shadow:0 6px 10px rgba(0,0,0,.4); z-index:3; }}
#flash {{ position:absolute; inset:0; background:#fff8ee; z-index:19; opacity:0; pointer-events:none; }}
#flare {{ position:absolute; left:-200px; top:950px; width:1480px; height:10px; z-index:19; opacity:0; background:linear-gradient(90deg,rgba(255,255,255,0),#fff 45%,#fff 55%,rgba(255,255,255,0)); box-shadow:0 0 40px 12px rgba(200,170,255,.8); }}
.scene svg.art {{ display:block; }}
.felt {{ position:absolute; left:0; top:0; mix-blend-mode:soft-light; opacity:.55; pointer-events:none; }}
.splitvid {{ position:absolute; left:0; top:960px; width:{W}px; height:960px; object-fit:cover; object-position:50% 22%; z-index:6; }}
.banner {{ position:absolute; left:0; width:{W}px; top:268px; z-index:20; display:flex; justify-content:center; }}
.bnin {{ font-family:"Poppins"; font-weight:800; color:#f6f1ea; background:#1b1517; border:5px solid #b8322c; border-radius:8px;
        padding:14px 30px 12px; text-transform:uppercase; letter-spacing:-0.01em; white-space:nowrap; box-shadow:0 8px 14px rgba(0,0,0,.45); }}
.cap {{ position:absolute; left:0; width:{W}px; z-index:21; display:flex; justify-content:center; flex-wrap:wrap; }}
.capfull {{ top:1340px; gap:10px; padding:0 80px; }}
.chipw {{ display:inline-block; filter:drop-shadow(0 6px 5px rgba(0,0,0,.4)); }}
.chip {{ display:inline-block; font-family:"Fraunces"; font-weight:900; font-size:66px; line-height:1; color:#f3e6d3; background:#c9573c; padding:10px 16px 16px; }}
.capsplit {{ top:936px; font-family:"IBM Plex Mono"; font-weight:500; font-size:34px; color:#fff; letter-spacing:.04em; text-shadow:0 2px 6px rgba(0,0,0,.8); gap:0 14px; }}
.capspk {{ top:1180px; font-family:"IBM Plex Mono"; font-weight:500; font-size:40px; color:#fff; letter-spacing:.04em; text-shadow:0 2px 8px rgba(0,0,0,.85); gap:0 16px; }}
.capserif {{ top:900px; font-family:"Fraunces"; font-style:italic; font-weight:700; font-size:84px; color:#fff; text-shadow:0 3px 10px rgba(0,0,0,.7); gap:0 22px; }}
.mw {{ display:inline-block; }}
#cta {{ position:absolute; left:0; top:900px; width:{W}px; z-index:22; display:flex; justify-content:center; }}
.grain {{ position:absolute; left:0; top:0; z-index:30; mix-blend-mode:overlay; opacity:.0; pointer-events:none; }}
#grainwrap {{ position:absolute; inset:0; z-index:30; opacity:.32; mix-blend-mode:overlay; pointer-events:none; }}
#grainwrap svg {{ position:absolute; left:0; top:0; mix-blend-mode:normal; }}
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{DUR}" data-width="{W}" data-height="{H}">
<div id="bg"></div>
<video id="vfull" class="clip" src="assets/speaker.mp4" muted playsinline data-start="0" data-duration="{DUR}" data-track-index="1"></video>
<audio id="voice" class="clip" src="assets/voice.m4a" data-start="0" data-duration="{DUR}" data-volume="1" data-track-index="9"></audio>
<audio id="fx" class="clip" src="assets/fx.wav" data-start="0" data-duration="{DUR}" data-volume="1" data-track-index="10"></audio>
{chr(10).join(scene_html)}
{chr(10).join(splitvids)}
{chr(10).join(banners)}
{caps}
<div id="cta" class="clip" data-start="{tcom-0.02:.2f}" data-duration="{DUR-tcom+0.02:.2f}" data-track-index="6"><canvas id="ctacv" width="1000" height="420"></canvas></div>
<div id="flash"></div><div id="flare"></div>
<div id="grainwrap">{grain("grainA",1)}{grain("grainB",2)}{grain("grainC",3)}</div>
<svg width="0" height="0" style="position:absolute"><defs>
<filter id="paper" x="-15%" y="-15%" width="130%" height="140%">
<feTurbulence type="fractalNoise" baseFrequency="0.95" numOctaves="3" seed="4" result="n"/>
<feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -1.4 1.0" result="na"/>
<feComposite in="na" in2="SourceAlpha" operator="in" result="sp"/>
<feComponentTransfer in="sp" result="sp2"><feFuncA type="linear" slope="0.55"/></feComponentTransfer>
<feTurbulence type="fractalNoise" baseFrequency="1.3" numOctaves="2" seed="9" result="n2"/>
<feColorMatrix in="n2" type="matrix" values="0 0 0 0 1  0 0 0 0 1  0 0 0 0 1  0 0 0 -1.6 1.0" result="la"/>
<feComposite in="la" in2="SourceAlpha" operator="in" result="lt"/>
<feComponentTransfer in="lt" result="lt2"><feFuncA type="linear" slope="0.35"/></feComponentTransfer>
<feMerge result="tex"><feMergeNode in="SourceGraphic"/><feMergeNode in="sp2"/><feMergeNode in="lt2"/></feMerge>
<feDropShadow in="tex" dx="2" dy="7" stdDeviation="5" flood-color="#0a0614" flood-opacity="0.42"/>
</filter>
<filter id="felt" x="0" y="0" width="100%" height="100%"><feTurbulence type="fractalNoise" baseFrequency="0.75" numOctaves="3" seed="21"/><feColorMatrix type="saturate" values="0"/></filter>
<radialGradient id="glow"><stop offset="0" stop-color="#fff6e6" stop-opacity=".95"/><stop offset=".35" stop-color="#ffd9f0" stop-opacity=".45"/><stop offset="1" stop-color="#ffffff" stop-opacity="0"/></radialGradient>
</defs></svg>
</div>
<script>
(function(){{
  const tl = gsap.timeline({{ paused: true }});
  // pixel CTA
  (function(){{
    const c=document.getElementById("ctacv"), x=c.getContext("2d");
    const o=document.createElement("canvas"); o.width=200; o.height=84; const ox=o.getContext("2d");
    ox.fillStyle="#fff"; ox.textAlign="center"; ox.font="bold 30px 'IBM Plex Mono', monospace";
    ox.fillText("{CTA[0]}",100,30); ox.font="bold "+({len(CTA[1])}>9?28:40)+"px 'IBM Plex Mono', monospace"; ox.fillText("{CTA[1]}",100,74);
    x.imageSmoothingEnabled=false; x.shadowColor="rgba(0,0,0,.6)"; x.shadowBlur=14; x.drawImage(o,0,0,200,84,0,0,1000,420);
  }})();
  // galaxy canvases driven from timeline time
  const GAL={canv_js};
  function rnd(s){{return function(){{s=(s*16807)%2147483647;return (s-1)/2147483646;}}}}
  const gals=GAL.map(([id,t0,dur,sc],gi)=>{{
    const cv=document.getElementById(id), ctx=cv.getContext("2d"), N=2600, R=rnd(97+gi*13), pts=[];
    for(let i=0;i<N;i++){{const arm=i%2, d=Math.pow(R(),0.75), a=arm*Math.PI+d*5.2+ (R()-.5)*0.55*(1-d*0.5); pts.push([d,a,R()]);}}
    return {{cv,ctx,pts,t0,dur,sc}};
  }});
  function drawGal(g,t){{
    const {{cv,ctx,pts,sc}}=g, w=cv.width, h=cv.height, cx=w/2, cy=h/2, Rm=w*0.47*sc;
    ctx.clearRect(0,0,w,h);
    let gr=ctx.createRadialGradient(cx,cy,0,cx,cy,Rm); gr.addColorStop(0,"rgba(255,236,210,1)"); gr.addColorStop(.12,"rgba(255,190,240,.75)"); gr.addColorStop(.45,"rgba(120,60,210,.28)"); gr.addColorStop(1,"rgba(40,20,90,0)");
    ctx.fillStyle=gr; ctx.beginPath(); ctx.arc(cx,cy,Rm,0,Math.PI*2); ctx.fill();
    const rot=t*0.45;
    ctx.globalCompositeOperation="lighter"; ctx.lineCap="round";
    const passes=[[Rm*0.16,"rgba(110,50,200,.20)"],[Rm*0.09,"rgba(190,90,255,.30)"],[Rm*0.045,"rgba(255,150,230,.55)"],[Rm*0.016,"rgba(255,245,255,.95)"]];
    for(let arm=0;arm<2;arm++){{
      for(const [lw,col] of passes){{
        ctx.strokeStyle=col; ctx.lineWidth=lw; ctx.beginPath();
        for(let i=0;i<=120;i++){{const r=0.08+0.92*i/120; const a=arm*Math.PI+rot+4.6*Math.sqrt(r); const x=cx+Math.cos(a)*r*Rm, y=cy+Math.sin(a)*r*Rm*0.9; i?ctx.lineTo(x,y):ctx.moveTo(x,y);}}
        ctx.stroke();
      }}
    }}
    for(const [d,a,k] of pts){{const arm=(a>Math.PI?1:0); const r=0.08+0.92*d; const ang=arm*Math.PI+rot+4.6*Math.sqrt(r)+(k-.5)*0.35; const jitter=(k-.5)*Rm*0.06;
      const x=cx+Math.cos(ang)*(r*Rm+jitter), y=cy+Math.sin(ang)*(r*Rm+jitter)*0.9; const s=1+k*2.2;
      ctx.fillStyle=k>.8?"rgba(255,255,255,.9)":(k>.5?"rgba(255,180,240,.7)":"rgba(170,130,255,.6)"); ctx.fillRect(x,y,s,s);}}
    let core=ctx.createRadialGradient(cx,cy,0,cx,cy,Rm*0.18); core.addColorStop(0,"rgba(255,255,240,1)"); core.addColorStop(1,"rgba(255,220,200,0)");
    ctx.fillStyle=core; ctx.beginPath(); ctx.arc(cx,cy,Rm*0.18,0,Math.PI*2); ctx.fill();
    ctx.globalCompositeOperation="source-over";
  }}
  gals.forEach(g=>{{const drv={{_t:-1}}; Object.defineProperty(drv,"t",{{get(){{return this._t}},set(v){{this._t=v;drawGal(g,v)}}}});
    tl.fromTo(drv,{{t:0}},{{t:g.dur,duration:g.dur,ease:"none",lazy:false}},g.t0); drawGal(g,0);}});
  {chr(10).join("  " + j for j in JS)}
  window.__timelines = window.__timelines || {{}};
  window.__timelines["main"] = tl;
  tl.seek(0);
}})();
</script>
</body>
</html>'''
    out = f"{ROOT}/paper/out/{REEL}"
    os.makedirs(out, exist_ok=True)
    open(f"{out}/index.html", "w").write(page)
    json.dump(sorted(SFX), open(f"{out}/sfx.json", "w"))
    print("ok", len(page), "bytes,", len(JS), "tweens")

if __name__ == "__main__":
    exec(open(os.environ.get("REEL_FILE", f"{ROOT}/paper/reels/{REEL}.py")).read())
    build()
