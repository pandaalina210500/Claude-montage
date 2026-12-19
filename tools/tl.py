"""Timeline constants + VO/subtitle timing shared by the renderer and the audio mixer."""
import json, re, os
ROOT = "/tmp/claude-0/s/390026207850/scratchpad"
FPS = 24
# scene cuts (aligned to the music bars: 99.4 BPM, 3/4 -> bar = 1.81 s)
T_B, T_C, T_D, T_CARD, T_FIN = 3.83, 7.43, 11.03, 12.35, 29.15
T_CTA = 33.6
END = {"v1": 35.0, "v2": 38.625}

# VO: speech bounds per sentence (from STT of the chosen take) and placement offsets on the video timeline
VO_FILE = ROOT + "/audio/vo_azhar1.mp3"
SENT_SPEECH = [(0.12, 1.62), (2.04, 6.34), (6.92, 14.16), (14.72, 18.32), (18.94, 24.68), (25.24, 27.24)]
VO_OFF = [0.63, 0.71, 0.93, 1.18, 1.36, 4.21]

# card element appear times (video seconds)
APPEAR = {
    "hdr1": 12.95, "hdr2": 13.12, "div1": 13.30,
    "greet": 13.45, "inv1": 13.62, "inv2": 13.74,
    "date": 13.95,
    "venue1": 14.30, "venue2": 14.45,
    "div2": 16.30, "host0": 16.40, "host1": 16.62, "host2": 17.25,
    "div3": 19.95, "dress0": 20.05, "dress1": 20.30, "dress2": 20.45,
    "close1": 23.55, "close2": 23.75,
}
SHIMMER = {"hdr1": [13.55, 26.95], "hdr2": [27.05], "date": [26.35], "host1": [16.95, 18.4, 27.65], "close1": [24.2], "close2": [24.35]}


# ---------------------------------------------------------------- per-version profiles
# v2 = public Instagram cut: the date / time / venue / address sentence is removed (closed partners' event),
# the music loses exactly one 4-bar phrase (downbeats 14.603 -> 21.797 s), and the card shows no date or venue.
MUSIC_CUT = (14.603 - 0.015, 21.797 - 0.015)
D_CUT = MUSIC_CUT[1] - MUSIC_CUT[0]
PROFILES = {
    "v1": dict(
        T_D=T_D, T_CARD=T_CARD, T_FIN=T_FIN, T_CTA=T_CTA, END=END["v1"], CTA=False,
        VO_OFF=list(VO_OFF), LAYOUT="card_layout.json", DROP_SENT=set(),
        APPEAR=dict(APPEAR), SHIMMER=dict(SHIMMER),
        PUSH=(16.2, 17.3, 19.55, 20.35), DRIFT=(25.4, 29.0), HOST_BURST=16.85, MUSIC_CUT=None, ENTRY_YOFF=330,
    ),
    "v2": dict(
        T_D=10.43, T_CARD=11.35, T_FIN=T_FIN - D_CUT, T_CTA=T_CTA - D_CUT,
        END=round((END["v2"] - D_CUT) * FPS) / FPS, CTA=True,
        VO_OFF=[0.63, 0.71, None, 11.0 - 14.72, 15.1 - 18.94, VO_OFF[5] - D_CUT],
        LAYOUT="card_layout_public.json", DROP_SENT={2},
        APPEAR={"hdr1": 11.65, "hdr2": 11.78, "div1": 11.90, "greet": 11.98, "inv1": 12.08, "inv2": 12.16,
                "div2": 12.22, "host0": 12.30, "host1": 12.42, "host2": 12.95,
                "div3": 15.00, "dress0": 15.10, "dress1": 15.35, "dress2": 15.50,
                "close1": 18.35, "close2": 18.55},
        SHIMMER={"hdr1": [12.05], "host1": [12.70, 13.9], "close1": [19.0], "close2": [19.15], "hdr2": [19.9]},
        PUSH=(12.25, 13.25, 14.5, 15.2), DRIFT=(18.6, T_FIN - D_CUT), HOST_BURST=12.65, MUSIC_CUT=MUSIC_CUT, ENTRY_YOFF=130,
    ),
}
PROFILE = PROFILES["v1"]


def configure(ver):
    """Switch the module-level timeline to a version profile."""
    global PROFILE, T_D, T_CARD, T_FIN, T_CTA, VO_OFF, APPEAR, SHIMMER
    PROFILE = PROFILES[ver]
    T_D, T_CARD, T_FIN, T_CTA = PROFILE["T_D"], PROFILE["T_CARD"], PROFILE["T_FIN"], PROFILE["T_CTA"]
    VO_OFF, APPEAR, SHIMMER = PROFILE["VO_OFF"], PROFILE["APPEAR"], PROFILE["SHIMMER"]
    return PROFILE


def _norm(w):
    return re.sub(r"[^\w]", "", w.lower())


def sentence_of(t):
    for i, (a, b) in enumerate(SENT_SPEECH):
        nxt = SENT_SPEECH[i + 1][0] if i + 1 < len(SENT_SPEECH) else 1e9
        if t < (b + nxt) / 2:
            return i
    return len(SENT_SPEECH) - 1


def vo_words():
    """Script words with (start, end) on the VIDEO timeline."""
    al = json.load(open(ROOT + "/audio/vo_azhar1.align.json"))["alignment"]
    chars, st, en = al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]
    words, cur, s, e = [], "", None, None
    for c, t0, t1 in zip(chars, st, en):
        if c.isspace():
            if cur:
                words.append([cur, s, e]); cur = ""
            continue
        if not cur:
            s = t0
        cur += c; e = t1
    if cur:
        words.append([cur, s, e])
    words = [w for w in words if not w[0].startswith("[")]
    # clamp sentence-final word ends to STT speech end
    out = []
    for i, (w, s, e) in enumerate(words):
        si = sentence_of(s)
        if re.search(r"[!.?]$", w):
            e = min(e, SENT_SPEECH[si][1] + 0.05)
        if i + 1 < len(words):
            e = min(e, words[i + 1][1])
        if VO_OFF[si] is None:
            continue
        out.append(dict(w=w, s=s + VO_OFF[si], e=e + VO_OFF[si], sent=si))
    return out


def subtitle_cues(cue_lines):
    words = vo_words()
    cues, wi = [], 0
    for lines in cue_lines:
        toks = " ".join(lines).split()
        seg = []
        for tok in toks:
            while wi < len(words) and _norm(words[wi]["w"]) != _norm(tok):
                wi += 1
            seg.append(words[wi]); wi += 1
        cues.append([seg[0]["s"] - 0.06, seg[-1]["e"] + 0.30])
    for i in range(len(cues) - 1):
        cues[i][1] = min(cues[i][1], cues[i + 1][0] - 0.04)
    return cues


def final_words():
    return [w for w in vo_words() if w["sent"] == 5]


if __name__ == "__main__":
    for w in vo_words():
        print(f"{w['s']:6.2f} {w['e']:6.2f} s{w['sent']} {w['w']}")
