# ALINA × CLAUDE — My AI Creative Team

Кинематографичный анимационный диалоговый фильм (RU) о креаторе Алине и её слегка саркастичном AI-ассистенте Claude. Репозиторий продакшна.

## Статус
**Фаза 1 — дизайн персонажей: на утверждении.** Сториборд не начинаем до утверждения.

| Что | Где |
|---|---|
| Доска для утверждения (открыть в браузере) | `characters/phase1_board.html` |
| Библия персонажей | `characters/CHARACTER_BIBLE.md` |
| 3D-якоря (AI) | `characters/alina/01_hero_3d.jpg`, `characters/claude/01_hero_3d.jpg` |
| 3D-модель Claude (Blender, процедурная) | `characters/claude/blender/claude_rig.py`, `characters/claude/renders/` |
| Промпты генерации | `characters/prompts/` |
| Исходные 2D-референсы | `references/` (оригинальный лист Алины с личными данными в репозиторий не попадает) |

## Пересобрать
```bash
pip install bpy==5.3.1 pillow
python characters/claude/blender/claude_rig.py --mode turnaround --out turn.png
python characters/claude/blender/claude_rig.py --mode expression --expr happy --out happy.png
python characters/build_board.py
```
