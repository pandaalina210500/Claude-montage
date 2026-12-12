# ALINA × CLAUDE — My AI Creative Team

Кинематографичный анимационный диалоговый фильм (RU) о креаторе Алине и её слегка саркастичном AI-ассистенте Claude. Репозиторий продакшна.

## Статус
**Фаза 1 — дизайн персонажей: утверждена.**
**Шаг 5 — режиссёрский замысел и раскадровка: утверждено** (9 сцен, 55 планов, 2 части).
**Шаг 7 — озвучка: кастинг голосов, ждёт выбора** (`voice/casting.html`: 6 вариантов для Алины, 4 для Claude).
**Формат: вертикальный 9:16, 1080×1920, 24 fps** — Reels / TikTok / Shorts.
**Две части** (сцены 0–4 и 5–8, ≈ 1:52 + 1:44) **с русскими субтитрами** (черновые SRT: `storyboard/subtitles/`).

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
```
