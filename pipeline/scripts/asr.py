import sys, json
from faster_whisper import WhisperModel
mp, audio, lang, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
prompt = sys.argv[5] if len(sys.argv) > 5 else None
import wave, numpy as np
_w = wave.open(audio); audio = np.frombuffer(_w.readframes(_w.getnframes()), np.int16).astype(np.float32) / 32768
m = WhisperModel(mp, device="cpu", compute_type="int8", cpu_threads=4)
if lang == "detect":
    seg, info = m.transcribe(audio, beam_size=1)
    list(seg)
    print("detected:", info.language, round(info.language_probability, 3))
    print(sorted(info.all_language_probs, key=lambda x: -x[1])[:5])
    sys.exit()
segs, info = m.transcribe(audio, language=lang, beam_size=5, best_of=5, word_timestamps=True,
                          condition_on_previous_text=True, initial_prompt=prompt, vad_filter=False, temperature=0.0)
res = []
for s in segs:
    res.append({"start": s.start, "end": s.end, "text": s.text, "avg_logprob": s.avg_logprob,
                "words": [{"w": w.word, "s": w.start, "e": w.end, "p": w.probability} for w in s.words]})
    print(f"[{s.start:6.2f}-{s.end:6.2f}] ({s.avg_logprob:.2f}) {s.text}")
json.dump(res, open(out, "w"), ensure_ascii=False, indent=1)
