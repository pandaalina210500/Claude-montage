# -*- coding: utf-8 -*-
"""Step 7: record every line of the film with the chosen voices.

    python voice/dialogue.py            # all lines      (needs vosk-tts, vosk, librosa, soundfile, scipy)
    python voice/dialogue.py 3.4 7.6    # re-record only these shots

For each dialogue shot in storyboard/shots.py:
  1. builds the spoken text (English editing terms are respelled for Russian speech,
     wrong dictionary stresses are fixed in PRON);
  2. synthesises TAKES takes (the model samples prosody, so every take differs);
  3. picks the best take: intelligibility first (free speech recognition, word error rate),
     then no stretched or broken takes (duration close to the median take, no long
     internal gaps), then the livelier intonation (pitch movement);
  4. aligns every word in time (grammar-constrained recognition + interpolation);
  5. turns the phonemes into mouth shapes (visemes of the Claude rig) for lip-sync.

Writes voice/lines/<shot>.flac and voice/timing.json (the edit, subtitles and lip-sync read it).
"""
import difflib
import json
import os
import re
import sys

import numpy as np
import soundfile as sf
from scipy.signal import resample_poly

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "storyboard"))
from shots import SCENES  # noqa: E402

SR = 22050
TAKES = 4
# (prosody noise, duration noise) per take: from steady to freer delivery
TAKE_NOISE = [(.667, .8), (.8, .8), (.9, 1.0), (1.0, .65)]

# Casting (chosen on measured pitch movement, pitch and licence; see voice/casting.html)
VOICE = {"A": ("vosk-tts-ru-0.9", 1, "female_1 (A5)"),   # Alina: liveliest intonation, young timbre
         "C": ("vosk-tts-ru-0.9", 4, "male_1 (C4)")}      # Claude: low, calm, dry
BASE_RATE = {"A": 1.0, "C": 0.96}

# Pronunciation fixes: word -> phonemes (vosk-tts Russian set; 1 = stressed vowel)
PRON = {
    "алина": "a0 lj i1 n a0",          # dictionary has Алин+а
    "понял": "p o0 nj a1 l",            # dictionary has п+онял
    "эйай": "e0 j a1 j",                # AI
    "мэтч": "m e1 t ch",                # match
    "кат": "k a1 t",                    # cut
    "спид": "s pj i1 t",                # speed (dictionary reads it as the acronym СПИД)
    "рэмпинг": "r e1 m pj i0 n k",      # ramping
    "смус": "s m u1 s",                 # smooth
    "транзишнс": "t r a0 n zj i1 sh n s",  # transitions
    "синематик": "sj i0 nj e0 m a1 tj i0 k",  # cinematic
    "катс": "k a1 c",                   # cuts
    "липсинк": "lj i1 p sj i0 n k",     # lip-sync
}
# How on-screen words are spoken (subtitles keep the original spelling)
SAY = {"ai-режиссёром": "эйай режиссёром", "match": "мэтч", "cut": "кат", "speed": "спид",
       "ramping": "рэмпинг", "smooth": "смус", "transitions": "транзишнс",
       "cinematic": "синематик", "cuts": "катс", "lip-sync": "липсинк"}

# Performance per shot: speech rate (1 = model default) and the room before/after the
# line inside its shot, in seconds (comedic beats live here). Defaults: pre .15, post .3.
PERF = {
    "1.2": dict(pre=.2, post=.15), "1.4": dict(post=.25), "1.5": dict(rate=.95, post=.1),
    "1.6": dict(pre=.1, post=.35),
    "2.2": dict(post=.2), "2.3": dict(pre=.05, post=.12), "2.4": dict(pre=.1, post=.35),
    "3.1": dict(rate=.95, post=.35), "3.2": dict(pre=.55, rate=1.1, post=.3),
    "3.4": dict(rate=.92, post=.5), "3.5": dict(post=.5),
    "3.6": dict(rate=.95, post=.2), "3.7": dict(pre=.1, rate=.9, post=.6),
    "4.1": dict(post=.2), "4.2": dict(post=.15),
    "4.3": dict(pre=.05, post=.15), "4.4": dict(pre=.05, post=.15), "4.5": dict(pre=.05, post=.15),
    "4.6": dict(pre=.05, post=.3), "4.7": dict(pre=.3, rate=.9, post=.6),
    "5.1": dict(pre=.1, post=.2), "5.2": dict(pre=.2, rate=.95, post=.3), "5.3": dict(rate=.9, post=.3),
    "5.5": dict(rate=.9, post=.6),
    "6.1": dict(post=.2), "6.2": dict(post=.2), "6.3": dict(post=.1), "6.4": dict(pre=.1, post=.3),
    "7.1": dict(post=.2), "7.2": dict(rate=1.1, post=.3), "7.3": dict(post=.25),
    "7.4": dict(rate=1.08, post=.2), "7.5": dict(pre=.15, post=.3), "7.6": dict(pre=.4, rate=.8, post=1.2),
    "8.1": dict(post=.2), "8.2": dict(rate=.93, post=.3), "8.3": dict(post=.3), "8.4": dict(post=.4),
    "8.5": dict(pre=.2, post=.6), "8.6": dict(pre=.3, rate=.92, post=.5),
}

VISEME = {}
for ph in "m mj b bj p pj".split():
    VISEME[ph] = "V_MBP"
for ph in "f fj v vj".split():
    VISEME[ph] = "V_FV"
for ph in "sh zh ch sch".split():
    VISEME[ph] = "V_SH"
for ph in "a0 a1 o0".split():
    VISEME[ph] = "V_A"
VISEME.update({"o1": "V_O", "u0": "V_U", "u1": "V_U", "i0": "V_I", "i1": "V_I", "y0": "V_I", "y1": "V_I",
               "e0": "V_E", "e1": "V_E"})
LETTERS = re.compile(r"[^0-9a-zа-яё+-]")


def lines():
    for sc in SCENES:
        for s in sc["shots"]:
            if s.get("line"):
                yield s["id"], s["line"][0], s["line"][1]


def tokens(text):
    """Display tokens (as split for subtitles) -> list of spoken words for each."""
    out = []
    for tok in text.split():
        core = re.sub(r"^[«…\"(]+|[»…\",.:;!?)]+$", "", tok).lower()
        if not re.search(r"[a-zа-яё]", core):
            out.append((tok, []))
            continue
        out.append((tok, SAY.get(core, core).split()))
    return out


def spoken_text(text):
    s = text.replace("«", '"').replace("»", '"').replace("…", "...")
    s = re.sub(r"^\.\.\.\s*", "", s)
    for k, v in SAY.items():
        s = re.sub(r"(?<![\w-])" + re.escape(k) + r"(?![\w-])", v, s, flags=re.I)
    return s


class Studio:
    def __init__(self):
        from vosk import KaldiRecognizer, Model as AsrModel, SetLogLevel
        from vosk_tts import Model, Synth
        SetLogLevel(-1)
        self.tts = Synth(Model(model_name="vosk-model-tts-ru-0.9-multi"))
        self.tts.model.dic.update(PRON)
        self.asr = AsrModel(model_name="vosk-model-small-ru-0.22")
        self.Rec = KaldiRecognizer

    def synth(self, text, who, rate, noise=(.8, .8)):
        a = self.tts.synth_audio(text, speaker_id=VOICE[who][1], speech_rate=rate,
                                 noise_level=noise[0], duration_noise_level=noise[1])
        a = np.asarray(a, dtype=np.float32)
        return a / 32768.0 if np.abs(a).max() > 2 else a

    def recognise(self, audio, grammar=None):
        pcm = (np.clip(resample_poly(audio, 320, 441), -1, 1) * 32767).astype(np.int16).tobytes()
        rec = self.Rec(self.asr, 16000, json.dumps(grammar, ensure_ascii=False)) if grammar else self.Rec(self.asr, 16000)
        rec.SetWords(True)
        rec.AcceptWaveform(pcm)
        return json.loads(rec.FinalResult()).get("result", [])

    def phonemes(self, word):
        from vosk_tts.g2p import convert
        w = word.lower()
        return (self.tts.model.dic.get(w) or convert(w)).split()


def asr_norm(w):
    return LETTERS.sub("", w.lower().replace("ё", "е")).replace("+", "")


def trim(a, top_db=40, margin=.03):
    import librosa
    _, (i0, i1) = librosa.effects.trim(a, top_db=top_db, frame_length=512, hop_length=128)
    m = int(margin * SR)
    return a[max(0, i0 - m):min(len(a), i1 + m)]


def wer(ref, hyp):
    d = list(range(len(hyp) + 1))
    for i in range(1, len(ref) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(hyp) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (ref[i - 1] != hyp[j - 1]))
    return d[-1] / max(1, len(ref))


def pitch_movement(a, who):
    import librosa
    lo, hi = (120, 420) if who == "A" else (60, 260)
    f0, vf, _ = librosa.pyin(a, fmin=lo, fmax=hi, sr=SR, frame_length=1024, hop_length=256)
    f0 = f0[vf & ~np.isnan(f0)]
    return float(np.std(12 * np.log2(f0 / np.median(f0)))) if len(f0) > 5 else 0.0


def longest_gap(a):
    """Longest internal pause (s) between voiced stretches."""
    hop = 256
    rms = np.sqrt(np.convolve(a ** 2, np.ones(hop) / hop, "same"))[::hop]
    on = rms > 10 ** (-38 / 20) * max(1e-6, rms.max())
    gaps, run = [], 0
    for v in on[np.argmax(on):len(on) - np.argmax(on[::-1])]:
        run = 0 if v else run + 1
        gaps.append(run)
    return max(gaps or [0]) * hop / SR


def align(studio, audio, toks):
    """Word times (s, relative to the start of the trimmed audio) for every display token."""
    units = [(ti, asr_norm(p), p) for ti, (_, words) in enumerate(toks) for w in words for p in w.split("-") if asr_norm(p)]
    exp = [u[1] for u in units]
    got = studio.recognise(audio, grammar=[" ".join(u[2] for u in units), "[unk]"])  # the recogniser's vocabulary keeps ё
    hyp = [asr_norm(r["word"]) for r in got]
    t = [None] * len(units)
    blocks = difflib.SequenceMatcher(None, exp, hyp, autojunk=False).get_matching_blocks()
    matched = sum(blk.size for blk in blocks)
    for blk in blocks:
        for k in range(blk.size):
            r = got[blk.b + k]
            t[blk.a + k] = [r["start"], r["end"]]
    dur = len(audio) / SR
    # interpolate the unmatched stretches by letter count
    i = 0
    while i < len(units):
        if t[i] is not None:
            i += 1
            continue
        j = i
        while j < len(units) and t[j] is None:
            j += 1
        a0 = t[i - 1][1] if i > 0 else .03
        a1 = t[j][0] if j < len(units) else dur - .03
        a1 = max(a1, a0 + .08 * (j - i))
        lens = [max(2, len(units[k][1])) for k in range(i, j)]
        x = a0
        for k, L in zip(range(i, j), lens):
            d = (a1 - a0) * L / sum(lens)
            t[k] = [round(x, 3), round(x + d, 3)]
            x += d
        i = j
    words = []
    for ti, (tok, sw) in enumerate(toks):
        ks = [k for k, u in enumerate(units) if u[0] == ti]
        if ks:
            words.append([tok, round(t[ks[0]][0], 3), round(t[ks[-1]][1], 3)])
        else:  # punctuation-only token (a dash) sits between its neighbours
            words.append([tok, None, None])
    for k, w in enumerate(words):
        if w[1] is None:
            prev = next((x for x in reversed(words[:k]) if x[1] is not None), None)
            w[1] = w[2] = prev[2] if prev else 0.0
    return words, matched / max(1, len(units))


def visemes(studio, words, toks, dur):
    """Mouth shapes over time: phonemes spread over each word, vowels held longer."""
    ev = []
    for (tok, t0, t1), (_, sw) in zip(words, toks):
        if not sw or t1 - t0 <= 0:
            continue
        phs = [p for w in sw for p in studio.phonemes(w)]
        wts = [2.0 if p.endswith("1") else 1.5 if p[-1] == "0" else 1.0 for p in phs]
        x = t0
        for p, wt in zip(phs, wts):
            ev.append([round(x, 3), VISEME.get(p, "V_LTDN")])
            x += (t1 - t0) * wt / sum(wts)
        ev.append([round(t1, 3), "rest"])
    # drop rests between words that touch, merge repeats, enforce >= 2 frames per shape
    ev.sort(key=lambda e: e[0])
    out = []
    for k, (t, v) in enumerate(ev):
        nxt = ev[k + 1][0] if k + 1 < len(ev) else dur
        if v == "rest" and nxt - t < .12:
            continue
        if out and out[-1][1] == v:
            continue
        if out and t - out[-1][0] < 2 / 24 and out[-1][1] not in ("V_MBP",):
            out[-1] = [out[-1][0], v] if v in ("V_MBP", "V_A", "V_O", "V_U") else out[-1]
            continue
        out.append([t, v])
    if not out or out[-1][1] != "rest":
        out.append([round(dur, 3), "rest"])
    return [e for k, e in enumerate(out) if k == 0 or e[1] != out[k - 1][1]]


def record(studio, sid, who, text):
    p = PERF.get(sid, {})
    rate = BASE_RATE[who] * p.get("rate", 1.0)
    say = spoken_text(text)
    toks = tokens(text)
    ref = [asr_norm(x) for _, sw in toks for w in sw for x in w.split("-") if asr_norm(x)]
    takes = []
    for k in range(TAKES):
        a = trim(studio.synth(say, who, rate, TAKE_NOISE[k]))
        hyp = [asr_norm(r["word"]) for r in studio.recognise(a)]
        takes.append(dict(k=k, audio=a, dur=len(a) / SR, wer=wer(ref, hyp), hyp=" ".join(hyp),
                          gap=longest_gap(a), pitch=pitch_movement(a, who)))
    med = float(np.median([t["dur"] for t in takes]))
    allowed_gap = .9 if ("…" in text or ":" in text) else .6
    for t in takes:
        t["score"] = (t["wer"] * 10 + max(0, abs(t["dur"] - med) / med - .08) * 6
                      + max(0, t["gap"] - allowed_gap) * 4 - t["pitch"] * .15)
    best = min(takes, key=lambda t: t["score"])
    a = best["audio"]
    words, cover = align(studio, a, toks)
    sf.write(os.path.join(HERE, "lines", f"{sid}.flac"), a, SR, subtype="PCM_16")
    return dict(
        who=who, text=text, spoken=say, voice=VOICE[who][2], rate=round(rate, 3),
        file=f"voice/lines/{sid}.flac", audio=round(best["dur"], 3),
        pre=p.get("pre", .15), post=p.get("post", .3),
        take=best["k"] + 1, takes=[dict(take=t["k"] + 1, dur=round(t["dur"], 2), wer=round(t["wer"], 2),
                                        gap=round(t["gap"], 2), pitch=round(t["pitch"], 2), score=round(t["score"], 2))
                                   for t in takes],
        heard=best["hyp"], aligned=round(cover, 2),
        words=words, visemes=visemes(studio, words, toks, best["dur"]))


def main():
    only = set(sys.argv[1:])
    os.makedirs(os.path.join(HERE, "lines"), exist_ok=True)
    path = os.path.join(HERE, "timing.json")
    timing = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    studio = Studio()
    for sid, who, text in lines():
        if only and sid not in only:
            continue
        r = record(studio, sid, who, text)
        timing[sid] = r
        print(f"{sid} {who} take {r['take']}/{TAKES} {r['audio']:.2f}s wer {r['takes'][r['take'] - 1]['wer']:.2f} "
              f"aligned {r['aligned']:.0%} | {r['heard']}", flush=True)
    order = [sid for sid, _, _ in lines()]
    timing = {k: timing[k] for k in order if k in timing}
    json.dump(timing, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
