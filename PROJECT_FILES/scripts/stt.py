import sys, json, wave
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
m = Model(sys.argv[1])
for p in sys.argv[2:]:
    wf = wave.open(p); rec = KaldiRecognizer(m, wf.getframerate()); rec.SetWords(True)
    words=[]
    while True:
        d = wf.readframes(4000)
        if not d: break
        if rec.AcceptWaveform(d): words += json.loads(rec.Result()).get('result',[])
    words += json.loads(rec.FinalResult()).get('result',[])
    print(p.split('/')[-1], '|', ' '.join(f"{w['word']}@{w['start']:.1f}" for w in words) or '(no speech)')
