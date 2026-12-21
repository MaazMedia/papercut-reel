"""mix sfx.json events into fx.wav (48k mono) using the trimmed library"""
import json, sys, os, subprocess, numpy as np, wave
lib = os.environ.get("PAPERCUT_SFX", os.path.join(os.environ.get("PAPERCUT_ROOT", os.getcwd()), "sfx"))
out_dir, dur = sys.argv[1], float(sys.argv[2])
SR = 48000
cache = {}
def load(name):
    if name not in cache:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", f"{lib}/{name}.mp3", "-af", "silenceremove=start_periods=1:start_threshold=-45dB", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"])
        a = np.frombuffer(raw, np.float32).copy()
        pk = np.abs(a).max() or 1
        cache[name] = a / pk * 0.5
    return cache[name]
ev = json.load(open(f"{out_dir}/sfx.json"))
buf = np.zeros(int((dur + 3) * SR), np.float32)
last = {}
for t, name, gain, d in ev:
    if t < 0: t = 0
    if name in last and t - last[name] < 0.08: continue
    last[name] = t
    a = load(name)
    if d: a = a[: int(d * SR)].copy(); f = min(len(a), int(0.08 * SR)); a[-f:] *= np.linspace(1, 0, f)
    else: a = a[: int(2.5 * SR)].copy(); f = min(len(a), int(0.3 * SR)); a[-f:] *= np.linspace(1, 0, f)
    i = int(t * SR); buf[i:i + len(a)] += a[: len(buf) - i] * gain
buf = buf[: int(dur * SR)]
pk = np.abs(buf).max()
if pk > 0.95: buf *= 0.95 / pk
with wave.open(f"{out_dir}/assets/fx.wav", "wb") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((buf * 32767).astype(np.int16).tobytes())
print("fx", len(ev), "events")
