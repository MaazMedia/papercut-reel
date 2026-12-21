from playwright.sync_api import sync_playwright
import re, json
import os
EXE=os.environ.get("CHROMIUM_EXE")  # optional; default = playwright chromium
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=EXE or None); pg=b.new_page(viewport={"width":1400,"height":900})
    pg.goto("https://www.awwwards.com/websites/?text=fitness",wait_until="domcontentloaded",timeout=60000); pg.wait_for_timeout(4000)
    slugs=[]
    for h in pg.evaluate("()=>[...document.querySelectorAll('a')].map(a=>a.href)"):
        m=re.search(r"awwwards\.com/sites/([a-z0-9-]+)$",h)
        if m and m.group(1) not in slugs: slugs.append(m.group(1))
    print(slugs[:15])
    res=[]
    for s in slugs[:8]:
        pg.goto(f"https://www.awwwards.com/sites/{s}",wait_until="domcontentloaded",timeout=40000); pg.wait_for_timeout(1200)
        url=pg.evaluate("""()=>{const a=[...document.querySelectorAll('a')].find(a=>/visit/i.test(a.innerText)&&!a.href.includes('awwwards'));return a?a.href:null}""")
        print(s,url); 
        if url: res.append(dict(slug=s,url=url))
    json.dump(res,open("gym_sites.json","w"),indent=1)
    b.close()
