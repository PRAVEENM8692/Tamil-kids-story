"""Cleaning of Gemini voice clips.

Gemini ends every clip with a loud noise burst (about 0.15-0.2 s, as loud as -7 dBFS) that comes after the speech and a short stretch of silence.
In the video it is heard as a squeak at the end of every voice, just where the next voice begins. strip_tail() finds and silences it.
Rule: counting from the end of the clip, a burst of at most 0.35 s with a mean level above 10000 that is preceded by at least 0.08 s of near-silence."""
import numpy as np

def strip_tail(x, sr):
    """x: int16 numpy array (mono). Silences the end burst in place; returns how many ms were silenced (0 if none found)."""
    h = sr // 100                                       # 10 ms frames
    n = len(x) // h
    if n < 40: return 0
    r = np.sqrt((x[:n * h].reshape(n, h).astype(float) ** 2).mean(1))
    loud = np.where(r > 150)[0]
    if not len(loud): return 0
    last = int(loud[-1]); j = last; quiet = 0
    while j > 0:                                        # walk back until 80 ms of near-silence is found
        j -= 1; quiet = quiet + 1 if r[j] < 120 else 0
        if quiet >= 8: break
    else:
        return 0                                        # no such silence: this is ordinary speech
    start = j + quiet                                   # first frame after the silence
    while start < last and r[start] < 150: start += 1
    seg = r[start:last + 1]
    if (last - start + 1) <= 35 and seg[seg > 150].mean() > 10000:
        cut = max(0, start - 1) * h
        x[cut:] = 0
        return int((len(x) - cut) * 1000 / sr)
    return 0


def strip_tail_loud(x, sr):
    """Second pass for end bursts that come in two pieces (e.g. 40 ms + 30 ms gap + 100 ms), which strip_tail misses: after the last stretch of
    at least 50 ms near-silence (< 300), a tail of at most 450 ms whose loud frames average above 13000 (speech here stays under about 11000)
    is the Gemini squeak and is silenced. Returns ms silenced."""
    h = sr // 100; n = len(x) // h
    if n < 60: return 0
    r = np.sqrt((x[:n * h].reshape(n, h).astype(float) ** 2).mean(1))
    loud = np.where(r > 150)[0]
    if not len(loud): return 0
    last = int(loud[-1]); j = last; quiet = 0
    while j > 0 and last - j < 60:
        j -= 1; quiet = quiet + 1 if r[j] < 300 else 0
        if quiet >= 5: break
    else:
        return 0
    start = j + quiet
    while start < last and r[start] < 150: start += 1
    seg = r[start:last + 1]; lf = seg[seg > 150]
    if len(lf) and lf.mean() > 13000 and (last - start + 1) <= 45:
        cut = max(0, start - 1) * h; x[cut:] = 0
        return int((len(x) - cut) * 1000 / sr)
    return 0


def strip_tail_hiss(x, sr):
    """Third pass: the end squeak that follows the last word with almost no quiet stretch before it (strip_tail and strip_tail_loud need 50-80 ms).
    It is a flat, very loud block (14000-23000, little level change from frame to frame) of at most 0.3 s that runs to the end of the sound,
    possibly in two pieces with a gap under 40 ms, and starts right after a frame below 1000. Speech is never that flat and that loud at its very end."""
    h = sr // 100; n = len(x) // h
    r = np.sqrt((x[:n * h].reshape(n, h).astype(float) ** 2).mean(1))
    nz = np.where(r > 150)[0]
    if not len(nz): return 0
    last = int(nz[-1]); hi = np.where(r > 12000)[0]
    if not len(hi) or last - hi[-1] > 4: return 0
    last = int(hi[-1]); j = last
    while j > 0 and last - j < 32 and (r[j] > 12000 or (r[j] < 1000 and r[max(0, j - 4):j + 1].max() > 12000)): j -= 1
    start = j + 1
    while start <= last and r[start] < 12000: start += 1
    seg = r[start:last + 1]; lf = seg[seg > 12000]
    if len(lf) >= 8 and last - start + 1 <= 32 and r[start - 1] < 2500 and lf.mean() > 14000 and lf.std() < 3000:
        cut = max(0, start - 1) * h; x[cut:] = 0
        return int((len(x) - cut) * 1000 / sr)
    return 0

def strip_all(x, sr):
    """Clips made of several pieces (a 0.35 s digital-silence gap between pieces) have a burst at the end of every piece, not only at the end of the file.
    Silences the burst before every long digital silence and at the end. Returns the number of bursts silenced."""
    h = sr // 100; n = len(x) // h
    r = np.sqrt((x[:n * h].reshape(n, h).astype(float) ** 2).mean(1))
    ends, i = [], 0
    while i < n:                                        # runs of at least 250 ms with next to nothing in them
        if r[i] < 8:
            j = i
            while j < n and r[j] < 8: j += 1
            if j - i >= 25 and i > 0: ends.append(i)
            i = j
        else: i += 1
    cnt = 0
    for e in ends: cnt += 1 if strip_tail(x[:e * h], sr) else 0
    a = 1 if strip_tail(x, sr) else 0
    b = 1 if strip_tail_loud(x, sr) else 0
    c = 1 if strip_tail_hiss(x, sr) else 0
    return cnt + a + b + c


def strip_tail_ratio(x, sr):
    """For a short one-sentence clip (the Shorts closing line): the Gemini squeak after the last word can be quieter than 12000 and in several pieces.
    Groups the sound in 10 ms frames (gaps under 60 ms stay in one group); a LAST group of at most 0.35 s that is at least 3x louder than the group before it
    (and that is preceded by a gap) is the squeak: silenced. Returns ms silenced."""
    h = sr // 100; n = len(x) // h
    if n < 40: return 0
    r = np.sqrt((x[:n * h].reshape(n, h).astype(float) ** 2).mean(1))
    on = np.where(r > 150)[0]
    if len(on) < 2: return 0
    groups, s, p = [], on[0], on[0]
    for i in on[1:]:
        if i - p > 6: groups.append((s, p)); s = i
        p = i
    groups.append((s, p))
    if len(groups) < 2: return 0
    (a, b), (c, d) = groups[-2], groups[-1]
    if (d - c + 1) <= 35 and r[c:d + 1].mean() > 3 * r[a:b + 1].mean():
        cut = max(0, c - 1) * h; x[cut:] = 0
        return int((len(x) - cut) * 1000 / sr)
    return 0
