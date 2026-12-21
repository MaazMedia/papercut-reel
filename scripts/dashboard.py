"""Build final/index.html: a local review dashboard for all reels."""
import json, os, subprocess, html
ROOT = os.environ.get("PAPERCUT_ROOT", os.getcwd())
specs = json.load(open(f"{ROOT}/tools/specs.json"))
caps = json.load(open(f"{ROOT}/tools/captions.json"))
STYLE = {"kallaway": ("Kallaway explainer", "Moody grade, title band, half-screen graphics, word-pop captions"),
         "hormozi": ("Hormozi word-pop", "Fast jump cuts, alternating punch-ins, yellow active word"),
         "cinematic": ("Cinematic story", "Slow push-in, film grain, soft serif hook, calm captions"),
         "tenten": ("10/10 list", "Serif title, real photo per question, small clean captions"),
         "paper": ("Paper-cut explainer", "kayvon.ai style: illustrated scenes, real sites/photos, torn-tag captions, SFX")}
cards = []
for sp in specs:
    vid = sp['id']
    if os.path.exists(f"{ROOT}/final/{vid}_paper.mp4"):
        vid = vid + "_paper"; sp = dict(sp, style="paper")
        if not os.path.exists(f"{ROOT}/final/{vid}.jpg"):
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", "3", "-i", f"{ROOT}/final/{vid}.mp4", "-frames:v", "1", "-q:v", "3", f"{ROOT}/final/{vid}.jpg"])
    f = f"{ROOT}/final/{vid}.mp4"
    if not os.path.exists(f):
        continue
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f],
                               capture_output=True, text=True).stdout or 0)
    cap = caps.get(sp["id"], "")
    open(f"{ROOT}/final/{sp['id']}.txt", "w").write(
        f"{sp['title']}\nStyle: {STYLE[sp['style']][0]}\nOn-screen hook: {sp['hook_text'].replace('-|', '').replace('|', ' ')}\n\nInstagram caption:\n{cap}\n")
    n = sp["id"].split("_")[0]
    cards.append(f"""
<article class="card" data-style="{sp['style']}">
  <div class="vid"><video src="{vid}.mp4" poster="{vid}.jpg" controls playsinline preload="metadata"></video></div>
  <div class="meta">
    <div class="row"><span class="num">{n}</span><span class="tag {sp['style']}">{STYLE[sp['style']][0]}</span><span class="dur">{dur:.0f}s</span></div>
    <h2>{html.escape(sp['title'])}</h2>
    <p class="hook">Hook: “{html.escape(sp['hook_text'].replace('-|', '').replace('|', ' '))}”</p>
    <details><summary>Instagram caption</summary><pre>{html.escape(cap)}</pre></details>
    <div class="btns"><button onclick="copyCap(this)">Copy caption</button><a href="{vid}.mp4" download>Download</a></div>
  </div>
</article>""")
page = f"""<!doctype html><html><head><meta charset="utf-8"><title>Reels · 21 Dec</title>
<meta name="viewport" content="width=device-width,initial-scale=1">
<style>
:root{{--bg:#0f0c0a;--panel:#1a1512;--line:#2c241e;--fg:#f4ede5;--mut:#a3968a;--acc:#ff4a2e}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.45 -apple-system,BlinkMacSystemFont,Inter,sans-serif}}
header{{padding:28px 36px 8px;display:flex;align-items:flex-end;justify-content:space-between;gap:20px;flex-wrap:wrap}}
h1{{margin:0;font-size:28px;letter-spacing:-.02em}} h1 span{{color:var(--acc)}}
.sub{{color:var(--mut);margin-top:4px}}
.filters button{{background:var(--panel);color:var(--fg);border:1px solid var(--line);padding:8px 14px;border-radius:999px;margin-left:6px;cursor:pointer}}
.filters button.on{{background:var(--fg);color:#111}}
main{{display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:22px;padding:20px 36px 60px}}
.card{{background:var(--panel);border:1px solid var(--line);border-radius:18px;overflow:hidden;display:flex;flex-direction:column}}
.vid{{aspect-ratio:9/16;background:#000}} video{{width:100%;height:100%;display:block;object-fit:cover}}
.meta{{padding:14px 16px 16px}} .row{{display:flex;align-items:center;gap:8px}}
.num{{font-weight:800;color:var(--acc)}} .dur{{margin-left:auto;color:var(--mut)}}
.tag{{font-size:12px;padding:3px 9px;border-radius:999px;border:1px solid var(--line)}}
.tag.kallaway{{color:#ff8a70}} .tag.hormozi{{color:#fde047}} .tag.cinematic{{color:#ffd696}}
h2{{font-size:17px;margin:10px 0 4px;letter-spacing:-.01em}} .hook{{color:var(--mut);margin:0 0 8px}}
details{{border-top:1px solid var(--line);padding-top:8px}} summary{{cursor:pointer;color:var(--mut)}}
pre{{white-space:pre-wrap;font:13px/1.5 inherit;font-family:inherit;margin:8px 0 0}}
.btns{{display:flex;gap:8px;margin-top:12px}} .btns button,.btns a{{flex:1;text-align:center;background:#2a221c;color:var(--fg);border:1px solid var(--line);border-radius:10px;padding:9px;cursor:pointer;text-decoration:none;font-size:14px}}
.btns button:hover,.btns a:hover{{border-color:var(--acc)}}
</style></head><body>
<header><div><h1>Reels <span>·</span> 21 Dec</h1><div class="sub">{len(cards)} reels cut from this morning's recording · 1080×1920 · −14 LUFS · ready for Instagram</div></div>
<div class="filters"><button class="on" onclick="filt('all',this)">All</button><button onclick="filt('kallaway',this)">Kallaway</button><button onclick="filt('hormozi',this)">Hormozi</button><button onclick="filt('cinematic',this)">Cinematic</button></div></header>
<main>{''.join(cards)}</main>
<script>
function filt(s,b){{document.querySelectorAll('.filters button').forEach(x=>x.classList.remove('on'));b.classList.add('on');
document.querySelectorAll('.card').forEach(c=>c.style.display=(s==='all'||c.dataset.style===s)?'':'none')}}
function copyCap(b){{const t=b.closest('.meta').querySelector('pre').innerText;navigator.clipboard.writeText(t).then(()=>{{b.textContent='Copied ✓';setTimeout(()=>b.textContent='Copy caption',1500)}})}}
document.querySelectorAll('video').forEach(v=>v.addEventListener('play',()=>document.querySelectorAll('video').forEach(o=>{{if(o!==v)o.pause()}})));
</script></body></html>"""
open(f"{ROOT}/final/index.html", "w").write(page)
print("dashboard", len(cards), "reels")
