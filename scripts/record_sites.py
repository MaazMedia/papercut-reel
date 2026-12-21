from playwright.sync_api import sync_playwright
import json, os, shutil
import os
EXE=os.environ.get("CHROMIUM_EXE")  # optional; default = playwright chromium
sites=json.load(open("sites_gym_sel.json")); os.makedirs("rec",exist_ok=True); os.makedirs("shots",exist_ok=True)
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=EXE or None,args=["--autoplay-policy=no-user-gesture-required","--enable-gpu-rasterization","--ignore-gpu-blocklist"])
    for s in sites:
        try:
            ctx=b.new_context(viewport={"width":1280,"height":800},record_video_dir="rec/tmp",record_video_size={"width":1280,"height":800})
            pg=ctx.new_page()
            pg.goto(s["url"],wait_until="load",timeout=45000)
            pg.wait_for_timeout(5000)
            pg.screenshot(path=f"shots/{s['slug']}.png")
            pg.mouse.move(640,400)
            for i in range(60):
                pg.mouse.wheel(0,40); pg.wait_for_timeout(100)
            pg.wait_for_timeout(800)
            v=pg.video; ctx.close()
            shutil.move(v.path(),f"rec/{s['slug']}.webm"); print("ok",s["slug"])
        except Exception as e:
            print("ERR",s["slug"],str(e)[:100])
            try: ctx.close()
            except: pass
    b.close()
