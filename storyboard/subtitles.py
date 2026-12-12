# -*- coding: utf-8 -*-
"""Russian burned-in subtitles: phrase chunking, line wrapping, draft SRT.

Rules (vertical 9:16): one phrase per caption, at most 2 lines of ~28 characters,
split on punctuation first, then on words. Draft timing comes from the storyboard;
it is re-timed from word timestamps once the voices are recorded.
"""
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


def cues(shots):
    """shots: dicts with '_ep_tc' (start within episode), '_dur', optional 'line'."""
    out = []
    for s in shots:
        if not s.get("line"):
            continue
        who, text = s["line"]
        cs = chunks(text)
        total = sum(len(c) for c in cs)
        t = s["_ep_tc"] + .1
        span = max(.8, s["_dur"] - .5)
        for c in cs:
            d = span * len(c) / total
            out.append((t, t + d - .04, who, wrap(c)))
            t += d
    return out


def srt(shots):
    lines = []
    for i, (a, b, who, text) in enumerate(cues(shots), 1):
        lines += [str(i), f"{_ts(a)} --> {_ts(b)}", *text, ""]
    return "\n".join(lines)
