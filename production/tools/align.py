import json, sys, subprocess, wave
sys.path.insert(0, 'pylib')
from vosk import Model, KaldiRecognizer, SetLogLevel
SetLogLevel(-1)
m = Model('models/vosk-model-small-kz-0.42')
out = {}
for i in range(1, 17):
    k = f'{i:02d}'
    pcm = subprocess.run(['ffmpeg','-v','error','-i',f'dl/vo/{k}.mp3','-ac','1','-ar','16000','-f','s16le','-'],capture_output=True).stdout
    rec = KaldiRecognizer(m, 16000); rec.SetWords(True)
    words = []
    for s in range(0, len(pcm), 8000):
        if rec.AcceptWaveform(pcm[s:s+8000]):
            words += json.loads(rec.Result()).get('result', [])
    words += json.loads(rec.FinalResult()).get('result', [])
    out[k] = words
    print(k, ' '.join(f"{w['word']}[{w['start']:.2f}-{w['end']:.2f}]" for w in words))
json.dump(out, open('vo/vosk_words.json','w'), ensure_ascii=False, indent=1)
