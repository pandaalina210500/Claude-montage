# -*- coding: utf-8 -*-
"""Voice casting: the same test lines from the film, voiced by every candidate
Russian voice of two local (CPU) engines, loudness-matched, saved as mp3.

    python voice/cast.py --silero /path/to/v5_ru.pt      # needs torch, scipy, vosk-tts, soundfile
Engines
  silero v5_ru  — 5 voices; licence CC BY-NC 4.0 (non-commercial without a Silero licence)
  vosk-tts 0.9  — 5 voices (vosk-model-tts-ru-0.9-multi, downloaded on first run); Apache 2.0
"""
import argparse
import os
import subprocess
import tempfile

import numpy as np
import soundfile as sf

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "casting")

LINES = {
    "A": [  # Alina: excited -> sly, unsure, the eternal "one more tweak"
        ("a1", "Клод, я хочу, чтобы видео выглядело дорого, кинематографично, эмоционально, динамично… Но чтобы ты сделал всё быстро."),
        ("a2", "Пока не знаю. Просто чувствую."),
        ("a3", "Подожди. А если ещё немножко улучшить?"),
    ],
    "C": [  # Claude: dry, calm, witty
        ("c1", "Понял. Осталось только найти кнопку «Сделать шедевр за пять минут»."),
        ("c2", "Прекрасно. Работаем с самым сложным техническим заданием — женской интуицией."),
        ("c3", "Я начинаю понимать, почему ты выбрала именно искусственный интеллект."),
    ],
}

CANDIDATES = {
    "A": [("silero", "xenia"), ("silero", "baya"), ("silero", "kseniya"),
          ("vosk", "female_0"), ("vosk", "female_1"), ("vosk", "female_2")],
    "C": [("silero", "aidar"), ("silero", "eugene"), ("vosk", "male_0"), ("vosk", "male_1")],
}
VOSK_ID = {"female_0": 0, "female_1": 1, "female_2": 2, "male_0": 3, "male_1": 4}


class Silero:
    sr = 48000

    def __init__(self, path):
        import torch
        self.m = torch.package.PackageImporter(path).load_pickle("tts_models", "model")
        self.m.to("cpu")

    def say(self, text, voice):
        return self.m.apply_tts(text=text, speaker=voice, sample_rate=self.sr).numpy()


class Vosk:
    def __init__(self):
        from vosk_tts import Model, Synth
        self.s = Synth(Model(model_name="vosk-model-tts-ru-0.9-multi"))
        self.sr = 22050

    def say(self, text, voice):
        text = text.replace("…", "...").replace("«", "").replace("»", "").replace(" — ", ", ")
        a = self.s.synth_audio(text, speaker_id=VOSK_ID[voice])
        a = np.asarray(a, dtype=np.float32)
        return a / 32768.0 if np.abs(a).max() > 2 else a


def to_mp3(audio, sr, out):
    with tempfile.NamedTemporaryFile(suffix=".wav") as tmp:
        sf.write(tmp.name, audio, sr)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp.name,
                        "-af", "adelay=150,apad=pad_dur=0.25,loudnorm=I=-16:TP=-1.5:LRA=11",
                        "-ar", "48000", "-ac", "1", "-b:a", "128k", out], check=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--silero", required=True, help="path to silero v5_ru.pt")
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    engines = {"silero": Silero(a.silero), "vosk": Vosk()}
    for who, cands in CANDIDATES.items():
        for eng, voice in cands:
            for lid, text in LINES[who]:
                e = engines[eng]
                out = os.path.join(OUT, f"{who}_{eng}_{voice}_{lid}.mp3")
                to_mp3(e.say(text, voice), e.sr, out)
                print(out)


if __name__ == "__main__":
    main()
