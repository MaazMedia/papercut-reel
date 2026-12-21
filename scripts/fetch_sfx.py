"""Download the free Mixkit sound effects the kit uses into <project>/sfx/.
usage: python3 fetch_sfx.py <project_dir>
Mixkit free license: use in your videos; don't redistribute the files themselves (so they are not in this repo)."""
import json, os, sys, urllib.request
here = os.path.dirname(os.path.abspath(__file__))
dst = os.path.join(sys.argv[1] if len(sys.argv) > 1 else os.getcwd(), "sfx"); os.makedirs(dst, exist_ok=True)
for name, url in json.load(open(os.path.join(here, "..", "references", "sfx_manifest.json"))).items():
    p = os.path.join(dst, name + ".mp3")
    if os.path.exists(p): continue
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    open(p, "wb").write(urllib.request.urlopen(req, timeout=30).read()); print("got", name)
