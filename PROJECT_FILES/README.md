# PROJECT_FILES — ALINA × CLAUDE — «Мой персональный AI-режиссёр»

Фильм собран не в CapCut/Premiere, а скриптовым конвейером (Python + ffmpeg), поэтому
«проект монтажа» — это монтажный лист, скрипты и стемы. По ним фильм можно пересобрать
полностью или поменять любой параметр (кадрирование, тайминг, уровни, субтитры).

## Что здесь лежит

| Путь | Что это |
|---|---|
| `timeline.json` | Машиночитаемый монтажный лист (EDL): все планы, сегменты исходников, скорости, зумы/наезды, переходы, события диалога, SFX, разметка музыки, субтитры |
| `EDL_readable.txt` | Тот же монтажный лист в читаемом виде (таймкоды фильма ↔ исходники) |
| `subtitles/subtitles_ru.ass` | Стилизованные субтитры (Inter SemiBold 64, белый, мягкая тёмная тень, оранжевые акценты) — вшиты в MASTER |
| `subtitles/subtitles_ru.srt` | Те же субтитры в SRT (для YouTube/TikTok/CapCut) |
| `audio_stems/01_dialogue_processed.flac` | Диалог: родные голоса из клипов + вставки, выровнен по фразам, обработан (HPF, шумодав, де-эссер, компрессор) |
| `audio_stems/02_music_score_full.flac` | Оригинальная музыка целиком (без дакинга) |
| `audio_stems/03_music_ducked_in_mix.flac` | Музыка так, как она стоит в миксе (дакинг под речь, комедийный провал, стоп) |
| `audio_stems/04_sfx.flac` | Звуковые эффекты |
| `audio_stems/05_final_mix_-14LUFS.flac` | Финальный микс (−14 LUFS, true peak ≤ −1.5 dBTP) |
| `sfx_library/` | Все синтезированные звуковые эффекты (whoosh, pop, click, keyboard, notify, scratch, riser, impact, shimmer, ticktock) |
| `scripts/` | Конвейер целиком (см. ниже) |
| `qc/` | Контрольные листы кадров финального фильма и отчёт распознавания речи |

## Конвейер (scripts/)

Ожидаемая рабочая папка: `src/clip01.mp4 … src/clip09.mp4` (загруженные исходники,
соответствие — в `EDL_readable.txt`), `audio/clipNN_48k.wav` (их звук, 48 кГц),
`patches/`, `tts/`, `models/` (Vosk RU, Silero).

1. `stt2.py` — распознавание родных реплик (Vosk RU 0.42) с таймкодами слов → сверка со сценарием.
2. `voicecheck.py`, `simvoices.py` — проверка, что каждую реплику говорит нужный персонаж (эмбеддинги Resemblyzer), подбор ближайших TTS-голосов.
3. `silero.py`, `fal.py` — генерация вставок (Silero локально; fal.ai — клиент очереди, баланс fal на момент работы исчерпан). ElevenLabs-вставки сделаны через ElevenLabs MCP.
4. `patches.py`, `patch_a.py`, `patch_sh.py` — подготовка вставок: эквализация под тембр персонажа (LTAS-матчинг), подгонка высоты тона (rubberband с сохранением формант), громкости.
5. `edl.py` → `timeline.json` — монтаж; `edl_readable.py` → `EDL_readable.txt`.
6. `render.py timeline.json out.mp4` — рендер картинки 1080×1920/24p: цветокоррекция, кадрирование, наезды, motion blur, переходы, карточки-вставки, титры.
7. `compose.py` (+ `synth.py`) — оригинальная музыка; `make_sfx.py` — звуковые эффекты.
8. `mix.py timeline.json music.wav out/` — сведение (выравнивание реплик, обработка диалога, дакинг, SFX, loudnorm −14 LUFS).
9. `subs.py` — субтитры ASS/SRT; `vo_export.py` — нарезка VOICEOVER_FILES.
10. `export.sh` — финальные MP4 (H.264 High, 2-pass ~5.2 Мбит/с, AAC 320 кбит/с).
11. `qc_asr.py` — контроль: распознавание финального микса и пословное сравнение с репликами.
