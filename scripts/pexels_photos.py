from playwright.sync_api import sync_playwright
import json, urllib.request, os, re
import os
EXE=os.environ.get("CHROMIUM_EXE")  # optional; default = playwright chromium
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
os.makedirs("photos",exist_ok=True)
Q={"q2":"stressed businessman","q3":"business handshake deal","q4":"business networking event","title":"business meeting suits boardroom"}
out={}
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=EXE or None); pg=b.new_page(user_agent=UA,viewport={"width":1400,"height":1000})
    for k,q in Q.items():
        pg.goto("https://www.pexels.com/search/"+q.replace(" ","%20")+"/?orientation=landscape",wait_until="domcontentloaded",timeout=60000); pg.wait_for_timeout(9000)
        ids=[]
        for h in pg.evaluate("()=>[...document.querySelectorAll('a')].map(a=>a.href)"):
            m=re.search(r"pexels\.com/photo/[a-z0-9-]*-(\d+)/?$",h)
            if m and m.group(1) not in ids: ids.append(m.group(1))
        out[k]=ids[:6]; print(k,ids[:6])
    b.close()
json.dump(out,open("photos/pexels_ids2.json","w"),indent=1)
req=lambda u: urllib.request.Request(u,headers={"User-Agent":UA})
for k,ids in out.items():
    for i,pid in enumerate(ids[:5]):
        u=f"https://images.pexels.com/photos/{pid}/pexels-photo-{pid}.jpeg?auto=compress&cs=tinysrgb&w=1400"
        try: open(f"photos/{k}_{i}.jpg","wb").write(urllib.request.urlopen(req(u),timeout=30).read())
        except Exception as e: print("ERR",u,e)
