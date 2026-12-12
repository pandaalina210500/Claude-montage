# -*- coding: utf-8 -*-
"""Russian burned-in subtitles: phrase chunking, line wrapping, draft SRT.

Rules (vertical 9:16): one phrase per caption, at most 2 lines of ~28 characters,
split on punctuation first, then on words. Recorded lines are timed from
their word timestamps (voice/timing.json); unrecorded ones fall back to a draft
split of the shot by phrase length.
"""
from shots import voiced
MAX_LINE = 28
MAX_CHUNK = 2 * MAX_LINE


PUNCT = ",.:;!?…»"


def chunks(text):
    """Split a line into caption phrases (<= MAX_CHUNK chars): as few as possible,
    breaking after punctuation where it can and avoiding tiny leftovers."""
    words = text.split()
    n = len(words)
    best = [0.0] + [float("inf")] * n
    back = [0] * (n + 1)
    for j in range(1, n + 1):
        for i in range(j - 1, -1, -1):
            seg = " ".join(words[i:j])
            if len(seg) > MAX_CHUNK:
                break
            if max(len(r) for r in wrap(seg)) > MAX_LINE + 3:
                continue
            cost = 10 + (0 if (j == n or seg[-1] in PUNCT or words[j] == "—") else 25) + (20 if len(seg) < 14 else 0)
            if best[i] + cost < best[j]:
                best[j], back[j] = best[i] + cost, i
    out, j = [], n
    while j > 0:
        out.append(" ".join(words[back[j]:j]))
        j = back[j]
    return out[::-1]


def wrap(chunk, limit=MAX_LINE):
    """Two balanced lines when the phrase is longer than one line."""
    if len(chunk) <= limit:
        return [chunk]
    words = chunk.split()
    best = None
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        score = max(len(a), len(b)) + (0 if a[-1] in ",.:;!?…—" else 2)
        if best is None or score < best[0]:
            best = (score, [a, b])
    return best[1]


def _ts(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


LEAD, HOLD, MIN_GAP = .08, .35, .04   # caption shows a beat before the words and lingers after


def cue_words(shots):
    """Caption cues with their words: dicts a, b (s), who, rows, words [(word, t0, t1)].
    shots: dicts with '_ep_tc' (start within episode), '_dur', optional 'line'."""
    out = []
    for s in shots:
        if not s.get("line"):
            continue
        who, text = s["line"]
        cs = chunks(text)
        rec = voiced(s)
        if rec:
            base = s["_ep_tc"] + rec["pre"]
            words = [(w, base + t0, base + t1) for w, t0, t1 in rec["words"]]
            k = 0
            for c in cs:
                n = len(c.split())
                ws = words[k:k + n]
                k += n
                out.append(dict(a=max(s["_ep_tc"], ws[0][1] - LEAD), b=min(s["_ep_tc"] + s["_dur"], ws[-1][2] + HOLD),
                                who=who, rows=wrap(c), words=ws))
        else:
            total = sum(len(c) for c in cs)
            t = s["_ep_tc"] + .1
            span = max(.8, s["_dur"] - .5)
            for c in cs:
                d = span * len(c) / total
                ws = c.split()
                out.append(dict(a=t, b=t + d - .04, who=who, rows=wrap(c),
                                words=[(w, t + d * i / len(ws), t + d * (i + 1) / len(ws)) for i, w in enumerate(ws)]))
                t += d
    for c, nxt in zip(out, out[1:]):   # no overlaps; bridge short gaps so captions do not flicker
        if nxt["a"] - c["b"] < .3:
            c["b"] = nxt["a"] - MIN_GAP
    return out


def cues(shots):
    return [(c["a"], c["b"], c["who"], c["rows"]) for c in cue_words(shots)]


def srt(shots):
    lines = []
    for i, (a, b, who, text) in enumerate(cues(shots), 1):
        lines += [str(i), f"{_ts(a)} --> {_ts(b)}", *text, ""]
    return "\n".join(lines)
