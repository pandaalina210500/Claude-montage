"""QC: transcribe the final mix and diff it word-by-word against the subtitle text (= what must be heard)."""
import sys, json, wave, re, difflib, subprocess, os
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
tl = json.load(open(sys.argv[1])); mix = sys.argv[2]; model = sys.argv[3]
tmp = os.path.join(os.path.dirname(mix), '_asr16k.wav')
subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', mix, '-ar', '16000', '-ac', '1', tmp], check=True)
m = Model(model); rec = KaldiRecognizer(m, 16000); rec.SetWords(True)
wf = wave.open(tmp, 'rb'); words = []
while True:
    d = wf.readframes(8000)
    if not d: break
    if rec.AcceptWaveform(d):
        words += json.loads(rec.Result()).get('result', [])
words += json.loads(rec.FinalResult()).get('result', [])
norm = lambda s: re.sub(r'[^а-яёa-z0-9\- ]', ' ', s.lower().replace('ё', 'е')).split()
ref = []
for s in tl['subs']:
    ref += norm(s['text'].replace('{', '').replace('}', '').replace('AI-', 'эй ай ').replace('lip-sync', 'липсинк'))
hyp = [w['word'].replace('ё', 'е') for w in words]
sm = difflib.SequenceMatcher(a=ref, b=hyp, autojunk=False)
print('ref words', len(ref), 'hyp words', len(hyp), 'ratio', round(sm.ratio(), 3))
for op, a0, a1, b0, b1 in sm.get_opcodes():
    if op != 'equal':
        t = words[b0]['start'] if b0 < len(words) else (words[-1]['end'] if words else 0)
        print(f'{op:8s} @{t:7.2f}s  script: {" ".join(ref[a0:a1])!r:45s} heard: {" ".join(hyp[b0:b1])!r}')
