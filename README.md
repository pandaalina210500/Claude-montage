# ALINA × CLAUDE — My AI Creative Team

Кинематографичный анимационный диалоговый фильм (RU) о креаторе Алине и её слегка саркастичном AI-ассистенте Claude. Репозиторий продакшна.

## Статус
**Фаза 1 — дизайн персонажей: утверждена.**
**Шаг 5 — режиссёрский замысел и раскадровка: утверждено** (9 сцен, 55 планов, 2 части).
**Шаг 7 — озвучка: записана** (Алина — Vosk female_1, Claude — Vosk male_1; Apache 2.0). Раздельные дорожки, тайминг слов и виземы для lip-sync.
**Аниматик обеих частей** (`storyboard/animatic/part1.mp4`, `part2.mp4`): эскизы под настоящие голоса, субтитры по словам, рот по виземам.
**Формат: вертикальный 9:16, 1080×1920, 24 fps** — Reels / TikTok / Shorts.
**Две части** (сцены 0–4 и 5–8, ≈ 1:52 + 1:44) **с русскими субтитрами** (SRT по записанным голосам: `storyboard/subtitles/`).

| Что | Где |
|---|---|
| Раскадровка (открыть в браузере) | `storyboard/storyboard.html` |
| Раскадровка (текст + эскизы для GitHub) | `storyboard/STORYBOARD.md` |
| Список планов — единый источник | `storyboard/shots.py` |
| Доска персонажей (Фаза 1) | `characters/phase1_board.html` |
| Библия персонажей | `characters/CHARACTER_BIBLE.md` |
| 3D-якоря (AI) | `characters/alina/01_hero_3d.jpg`, `characters/claude/01_hero_3d.jpg` |
| 3D-модель Claude (Blender, процедурная) | `characters/claude/blender/claude_rig.py`, `characters/claude/renders/` |
| Промпты генерации | `characters/prompts/` |
| Кастинг голосов (открыть в браузере) | `voice/casting.html`, пробы: `voice/casting/` |
| Реплики (лучший дубль каждой) | `voice/lines/<план>.flac` |
| Тайминг: слова, паузы, виземы, дубли | `voice/timing.json` |
| Дорожки по частям (Алина / Claude / диалог) | `voice/tracks/` |
| Аниматик | `storyboard/animatic/` |
| Исходные 2D-референсы | `references/` (оригинальный лист Алины с личными данными в репозиторий не попадает) |

## Пересобрать
```bash
pip install bpy==5.3.1 pillow
python characters/claude/blender/claude_rig.py --mode turnaround --out turn.png
python characters/claude/blender/claude_rig.py --mode expression --expr happy --out happy.png
python characters/build_board.py
python storyboard/build_storyboard.py   # эскизы кадров + storyboard.html + STORYBOARD.md

pip install vosk-tts silero torch soundfile scipy   # + ffmpeg
python voice/cast.py --silero v5_ru.pt   # пробы голосов (Silero v5 + Vosk TTS)
python voice/build_casting.py            # voice/casting.html
python voice/dialogue.py                 # все реплики: 4 дубля, выбор лучшего, тайминг слов, виземы
python voice/tracks.py                   # дорожки 48 кГц по частям
python storyboard/build_storyboard.py    # хронометраж и SRT по записи
python storyboard/animatic.py            # аниматик обеих частей
```
