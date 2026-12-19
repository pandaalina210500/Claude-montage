# -*- coding: utf-8 -*-
"""Production documents generated from plan.py (MASTER_SCRIPT, ANIMATION_PROMPTS,
STORYBOARD, SOURCE_FILES_MANIFEST). Output: work/docs/."""
import json
import os
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import plan  # noqa: E402
import gfx  # noqa: E402

ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "docs")
VO = plan.load_vo_lines(os.path.join(ROOT, "script", "vo_lines_kk.txt"))
CLIPS = {c["id"]: c for c in plan.CLIPS}
TONES_KK = {}


def master_script():
    L = [f"{plan.AUTHOR} — «{plan.PROJECT_TITLE}»", "МАСТЕР-СЦЕНАРИЙ (озвучка на казахском + режиссёрский план)",
         f"Формат: 9:16, 1080×1920, 30 fps · Instagram Reels / TikTok · {plan.HANDLE}", ""]
    L.append("Озвучка — закадровая (Алина не говорит в кадре, поэтому липсинк не нужен; губы в AI-клипах закрыты/улыбка).")
    L.append("Эмоциональные ремарки передаются только интонацией и не произносятся.")
    L.append("Правки текста относительно исходного ТЗ (орфография/естественность казахского):")
    L.append("  • S02: «қолжетімді етіп келеді» → «қолжетімді етіп отыр» (естественнее для настоящего времени);")
    L.append("  • S09, S10: «эффекттер» → «эффектілер» (норма казахской орфографии для заимствования «эффект»);")
    L.append("  • S12: убрано повторяющееся «міндетті түрде» во фразе про программиста (рядом есть «міндетті емессіз»).")
    L.append("")
    for sc in plan.SCENES:
        L.append("=" * 72)
        L.append(f"{sc['id'][1:]}. «{sc['title']}»" + (f"   [этап на экране: {sc['stage']}]" if sc["stage"] else ""))
        L.append(f"Интонация: {sc['tone']}")
        L.append("ОЗВУЧКА:")
        for k in sc["vo"]:
            L.append(f"  «{VO[k]}»")
        L.append(f"Монтаж: {sc['plan']}")
        clips = [c for c in plan.CLIPS if c["scene"] == sc["id"]]
        if clips:
            L.append("AI-клипы: " + "; ".join(f"{c['id']} (старт-кадр {c['start']}, {c['dur']} с, камера: {c['camera']})" for c in clips))
        if sc["transition_out"]:
            L.append(f"Переход дальше: {sc['transition_out']}")
        L.append("")
    L.append("ФИНАЛЬНЫЕ НАДПИСИ: " + " · ".join(plan.END_TITLES))
    return "\n".join(L)


def animation_prompts():
    L = [f"{plan.AUTHOR} — «{plan.PROJECT_TITLE}»", "ANIMATION PROMPTS (image-to-video)", "",
         "Модель: MiniMax H3 (через vidIQ), 9:16. Каждый клип стартует с утверждённого кадра из папки «Для монтажа»",
         "(или кропа этого кадра). К каждому промпту добавлены блоки CHARACTER IDENTITY LOCK и SAFETY.", "",
         "IDENTITY LOCK: " + plan.IDENTITY, "SAFETY: " + plan.SAFE, "SAFETY (кадр только с руками): " + plan.SAFE_HANDS, ""]
    for c in plan.CLIPS:
        src = plan.SOURCES.get(c["start"]) or plan.CROPS.get(c["start"]) or {}
        L.append("-" * 72)
        L.append(f"{c['id']} · сцена {c['scene'][1:]} · {c['dur']} с · старт-кадр: {c['start']}")
        if c["start"] in plan.SOURCES:
            L.append(f"  Исходник: {plan.SOURCES[c['start']]['orig']} — {src.get('desc', '')}")
        elif c["start"] in plan.CROPS:
            L.append(f"  Кроп из {plan.CROPS[c['start']]['src']} ({plan.CROPS[c['start']]['geom']}): {src.get('desc', '')}")
        else:
            L.append("  Новый ключевой кадр (см. KEYFRAMES ниже)")
        L.append(f"  Камера: {c['camera']} · Эмоция: {c['emotion']}")
        safe = plan.SAFE_HANDS if c.get("hands_only") else plan.SAFE
        ident = "" if c.get("hands_only") else plan.IDENTITY + " "
        L.append("  PROMPT: " + c["prompt"] + " " + ident + safe)
        L.append("")
    L.append("=" * 72)
    L.append("KEYFRAMES (новые кадры, которых нет в папке)")
    for k in plan.KEYFRAMES:
        L.append(f"{k['id']} · сцена {k['scene'][1:]} · модель {k['model']} · референсы: {', '.join(k['refs'])}")
        L.append("  PROMPT: " + k["prompt"])
    return "\n".join(L)


def manifest():
    L = [f"{plan.AUTHOR} — «{plan.PROJECT_TITLE}»", "SOURCE FILES MANIFEST", "",
         "Источник: Google Drive пользователя. Файлы только прочитаны (скачаны копии); оригиналы не изменялись,",
         "не перемещались и не удалялись.", "",
         "Папка «Для монтажа» (id 1UHFsaSDpSdiIFPlMnbtFw10xhsjzL_C2) — 15 PNG",
         "Папка «Мои работы» (id 1eQuvmWeo6irh1VTMf2trAKgTXGkiKFPz) — 10 PNG (видеофайлов в папке нет)", ""]
    for k, v in plan.SOURCES.items():
        L.append(f"{k}  {v['orig']}  (Drive id {v['drive']})")
        L.append(f"     Содержание: {v['desc']}")
        L.append(f"     Использование: {v['use']}")
    L.append("")
    L.append("Производные (кропы утверждённых кадров, без нового содержания):")
    for k, v in plan.CROPS.items():
        L.append(f"{k}  из {v['src']}, геометрия {v['geom']} — {v['desc']}")
    L.append("W01_frames/f0..f8 — 9 кадров (0–8 с), вырезанных из листа кадров W01 для анимации сетки в сцене 08.")
    return "\n".join(L)


def storyboard_image(path):
    """One card per scene: start frame(s) + stage + Kazakh title."""
    tw, th = 300, 533
    cols = 6
    scenes = plan.SCENES
    rows = (len(scenes) + cols - 1) // cols
    pad = 24
    hdr = 120
    cap = 150
    sheet = Image.new("RGB", (cols * (tw + pad) + pad, hdr + rows * (th + cap + pad) + pad), (18, 10, 30))
    d = ImageDraw.Draw(sheet)
    d.text((pad, 30), f"STORYBOARD · «{plan.PROJECT_TITLE}» · {plan.AUTHOR}", font=gfx.font("Bold", 44), fill=gfx.GOLD)
    for i, sc in enumerate(scenes):
        x = pad + (i % cols) * (tw + pad)
        y = hdr + (i // cols) * (th + cap + pad)
        clips = [c for c in plan.CLIPS if c["scene"] == sc["id"]]
        key = clips[0]["start"] if clips else "M12"
        if key.startswith("K"):
            p = os.path.join(ROOT, "src", "keyframes", key + ".png")
            img = Image.open(p).convert("RGB") if os.path.exists(p) else gfx.src("M03")
        else:
            img = gfx.src(key)
        sheet.paste(gfx.cover_fit(img, tw, th), (x, y))
        d.rectangle((x, y, x + tw - 1, y + th - 1), outline=gfx.GOLD, width=2)
        d.text((x + 8, y + 8), sc["id"], font=gfx.font("Bold", 30), fill=gfx.CREAM, stroke_width=3, stroke_fill=(0, 0, 0))
        size = 24
        while size > 14 and d.textlength(sc["title"], font=gfx.font("SemiBold", size)) > tw - 4:
            size -= 1
        d.text((x, y + th + 10), sc["title"], font=gfx.font("SemiBold", size), fill=gfx.CREAM)
        if sc["stage"]:
            d.text((x, y + th + 44), sc["stage"], font=gfx.font("Bold", 22), fill=gfx.GOLD)
        ids = ", ".join(c["id"] for c in clips)
        d.text((x, y + th + 76), ids, font=gfx.font("Regular", 20, display=False), fill=(200, 190, 210))
        d.text((x, y + th + 104), "переход: " + str(sc["transition_out"] or "финал"), font=gfx.font("Regular", 20, display=False),
               fill=(170, 160, 190))
    sheet.save(path, quality=90)


def storyboard_text():
    L = [f"{plan.AUTHOR} — «{plan.PROJECT_TITLE}»", "STORYBOARD (по сценам; см. STORYBOARD.jpg)", ""]
    tl_path = os.path.join(ROOT, "build", "timeline_final.json")
    if not os.path.exists(tl_path):
        tl_path = os.path.join(ROOT, "build", "timeline_animatic.json")
    tl = json.load(open(tl_path, encoding="utf-8")) if os.path.exists(tl_path) else None
    if tl:
        L.append(f"Длительность (по {'реальной' if tl['real_vo'] else 'расчётной'} озвучке): {tl['duration']:.1f} с")
        L.append("")
        for sc in tl["scenes"]:
            src = next(s for s in plan.SCENES if s["id"] == sc["id"])
            L.append(f"{sc['id']}  {sc['start']:6.2f}–{sc['end']:6.2f} с  «{src['title']}»")
            for seg in tl["segments"]:
                mid = (seg["start"] + seg["end"]) / 2
                if sc["start"] <= mid < sc["end"]:
                    L.append(f"      {seg['start']:6.2f}–{seg['end']:6.2f}  {seg['name']:<20} вход: {seg['trans']}")
        L.append("")
    for sc in plan.SCENES:
        L.append(f"{sc['id']} «{sc['title']}»: {sc['plan']}")
    return "\n".join(L)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "MASTER_SCRIPT.txt"), "w", encoding="utf-8").write(master_script())
    open(os.path.join(OUT, "ANIMATION_PROMPTS.txt"), "w", encoding="utf-8").write(animation_prompts())
    open(os.path.join(OUT, "SOURCE_FILES_MANIFEST.txt"), "w", encoding="utf-8").write(manifest())
    open(os.path.join(OUT, "STORYBOARD.txt"), "w", encoding="utf-8").write(storyboard_text())
    storyboard_image(os.path.join(OUT, "STORYBOARD.jpg"))
    print("docs ->", OUT)
