"""Make the crime channel sound-effect library (assets/sfx/*.wav) with numpy only: no downloads, no licence worries.
Used because generated ElevenLabs files cannot be downloaded into the workspace. Replace any file with a real recording of the same name to improve it.
Run: python crime/sfxgen.py"""
import numpy as np, wave, os
SR = 44100; OUT = "assets/sfx"; os.makedirs(OUT, exist_ok=True); rng = np.random.default_rng(7)
def t(d): return np.arange(int(SR * d)) / SR
def save(name, x, peak=0.9):
    x = np.asarray(x, float); x = x / (np.abs(x).max() + 1e-9) * peak
    n = int(SR * 0.01); x[:n] *= np.linspace(0, 1, n); x[-n:] *= np.linspace(1, 0, n)
    with wave.open(f"{OUT}/{name}.wav", "wb") as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype(np.int16).tobytes())
def lp(x, a):    # one-pole low-pass, a in 0..1 (smaller = darker)
    y = np.zeros_like(x); s = 0.0
    for i, v in enumerate(x): s += a * (v - s); y[i] = s
    return y
def env(x, a, d): n = len(x); e = np.minimum(np.arange(n) / max(1, a * SR), 1) * np.exp(-np.arange(n) / SR / d); return x * e
def bell(f, d, vol=1.0):
    tt = t(d); x = sum(a * np.sin(2 * np.pi * f * r * tt) * np.exp(-tt / (d / k)) for r, a, k in [(1, 1, 3), (2.76, .5, 4), (5.4, .25, 6), (8.9, .12, 8)]); return x * vol
# doorbell: two-tone ding-dong
save("bell", np.concatenate([bell(880, 0.9), bell(660, 1.4)]) * 1.0)
# heartbeat: two soft thumps, repeated 3 times
def thump(f=55, d=0.18): tt = t(d); return np.sin(2 * np.pi * (f + 40 * np.exp(-tt * 30)) * tt) * np.exp(-tt * 22)
one = np.zeros(int(SR * 0.9)); one[:int(SR * .18)] += thump(); k = int(SR * .28); one[k:k + int(SR * .18)] += 0.7 * thump(48)
save("heartbeat", np.tile(one, 4))
# clock tick-tock: 6 ticks
def tick(f): tt = t(0.05); return np.sin(2 * np.pi * f * tt) * np.exp(-tt * 140) + 0.3 * rng.standard_normal(len(tt)) * np.exp(-tt * 300)
c = np.zeros(int(SR * 6)); 
for i in range(6): s = int(i * SR); c[s:s + int(SR * .05)] += tick(1900 if i % 2 == 0 else 1500)
save("tick", c, 0.7)
# whoosh: filtered noise swell
n = rng.standard_normal(int(SR * 0.9)); tt = t(0.9); sw = np.sin(np.pi * tt / 0.9) ** 2
x = lp(n, 0.25) * sw; x = x - lp(x, 0.02); save("whoosh", x)
# bass boom: falling sine + noise
tt = t(2.2); save("boom", np.sin(2 * np.pi * (38 + 90 * np.exp(-tt * 6)) * tt) * np.exp(-tt * 2.2) + 0.25 * lp(rng.standard_normal(len(tt)), 0.05) * np.exp(-tt * 5))
# riser: rising noise + tone, 3 s
tt = t(3.0); r = lp(rng.standard_normal(len(tt)), 0.35) * (tt / 3) ** 2 + 0.35 * np.sin(2 * np.pi * (120 + 700 * (tt / 3) ** 2) * tt) * (tt / 3) ** 2; save("riser", r)
# camera shutter: two short clicks
tt = t(0.03); cl = (rng.standard_normal(len(tt)) * np.exp(-tt * 180)); z = np.zeros(int(SR * 0.4)); z[:len(cl)] += cl; z[int(SR * .09):int(SR * .09) + len(cl)] += 0.7 * cl; save("shutter", z)
# police siren: wailing sweep, 4 s
tt = t(4.0); f = 800 + 350 * np.sin(2 * np.pi * 0.5 * tt); ph = 2 * np.pi * np.cumsum(f) / SR; s = np.sin(ph) + 0.3 * np.sin(2 * ph); save("siren", lp(s, 0.4) * np.minimum(tt / 0.3, 1) * np.minimum((4 - tt) / 0.6, 1), 0.6)
# footsteps: 6 soft steps
st = np.zeros(int(SR * 4)); 
for i in range(6): s0 = int(i * 0.62 * SR + SR * 0.1); tt = t(0.14); st[s0:s0 + len(tt)] += lp(rng.standard_normal(len(tt)), 0.12) * np.exp(-tt * 28) * (1 if i % 2 == 0 else .85)
save("steps", st, 0.8)
# pop (button appears): short rising blip
tt = t(0.18); save("pop", np.sin(2 * np.pi * (500 + 1500 * tt / 0.18) * tt) * np.exp(-tt * 18), 0.8)
# train horn: two sustained detuned tones
tt = t(2.2); h = (np.sin(2 * np.pi * 311 * tt) + np.sin(2 * np.pi * 392 * tt) + 0.4 * np.sin(2 * np.pi * 622 * tt)) * np.minimum(tt / 0.08, 1) * np.minimum((2.2 - tt) / 0.5, 1); save("horn", h, 0.6)
# gavel: wooden double knock
def knock(f=240): tt = t(0.12); return (np.sin(2 * np.pi * f * tt) + 0.5 * rng.standard_normal(len(tt)) * np.exp(-tt * 60)) * np.exp(-tt * 40)
g = np.zeros(int(SR * 0.9)); g[:int(SR * .12)] += knock(); g[int(SR * .4):int(SR * .4) + int(SR * .12)] += 0.9 * knock(210); save("gavel", g)
# door knock: three knocks
k3 = np.zeros(int(SR * 1.6))
for i in range(3): s0 = int(i * 0.42 * SR); kk = knock(150); k3[s0:s0 + len(kk)] += kk
save("knock", k3)
# door creak: long sliding-pitch squeal with wobble
tt = t(2.4); f = 260 + 140 * np.sin(2 * np.pi * 0.7 * tt) + 120 * tt; ph = 2 * np.pi * np.cumsum(f) / SR
cr = (np.sign(np.sin(ph)) * 0.5 + np.sin(2 * ph) * 0.3) * (0.6 + 0.4 * np.sin(2 * np.pi * 9 * tt)); cr = lp(cr, 0.3) * np.minimum(tt / 0.2, 1) * np.minimum((2.4 - tt) / 0.5, 1); save("creak", cr, 0.55)
# phone signal beeps: 3 short beeps
b = np.zeros(int(SR * 1.2))
for i in range(3): s0 = int(i * 0.35 * SR); tt = t(0.12); b[s0:s0 + len(tt)] += np.sin(2 * np.pi * 1400 * tt) * np.minimum(tt / 0.01, 1) * np.minimum((0.12 - tt) / 0.02, 1)
save("beep", b, 0.5)
# plane flyover: swelling low rumble with filtered noise
tt = t(4.0); p = lp(rng.standard_normal(len(tt)), 0.06) * np.sin(np.pi * tt / 4.0) ** 2; save("plane", p, 0.7)
# typewriter: 10 key clacks
ty = np.zeros(int(SR * 2.4))
for i in range(10): s0 = int((i * 0.2 + rng.uniform(0, .05)) * SR); tt = t(0.03); ty[s0:s0 + len(tt)] += rng.standard_normal(len(tt)) * np.exp(-tt * 150)
save("typewriter", ty, 0.6)
print(sorted(os.listdir(OUT)))
