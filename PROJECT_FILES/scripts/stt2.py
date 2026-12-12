import sys, json, wave
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
m = Model(sys.argv[1]); out = {}
for p in sys.argv[2:]:
    wf = wave.open(p); rec = KaldiRecognizer(m, wf.getframerate()); rec.SetWords(True)
    words=[]
    while True:
        d = wf.readframes(4000)
        if not d: break
        if rec.AcceptWaveform(d): words += json.loads(rec.Result()).get('result',[])
    words += json.loads(rec.FinalResult()).get('result',[])
    k = p.split('/')[-1][:-4]; out[k] = words
    print(k, '|', ' '.join(f"{w['word']}[{w['start']:.2f}-{w['end']:.2f}]" for w in words))
json.dump(out, open(__import__('os').environ.get('WORDS_OUT','words.json'),'w'), ensure_ascii=False, indent=0)
