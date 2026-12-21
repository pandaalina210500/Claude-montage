import sys, soundfile as sf, numpy as np
from faster_whisper import WhisperModel
m = WhisperModel("small", device="cpu", compute_type="int8")
for f in sys.argv[1:]:
    print("==", f)
    x, sr = sf.read(f, dtype='float32')
    for lang in (None,):
        segs, info = m.transcribe(x, word_timestamps=False, vad_filter=False, beam_size=5, language=lang)
        print("lang", info.language, round(info.language_probability,2))
        for s in segs:
            print(f"[{s.start:6.2f}-{s.end:6.2f}] nsp={s.no_speech_prob:.2f} {s.text}")
