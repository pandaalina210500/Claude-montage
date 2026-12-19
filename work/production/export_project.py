# -*- coding: utf-8 -*-
"""Editable edit project: OpenTimelineIO (.otio) + FCP 7 XML (.xml) for DaVinci Resolve / Premiere Pro.

The finished film is rendered by edit.py (motion graphics, particles, portals and grade are code).
This export rebuilds the same cut for an NLE so it can be re-edited by hand:

  V1  editorial cut: the 16 AI clips (speed-conformed copies) and the portfolio stills;
      the code-made graphics shots (portal, holo card, frame grid, glitch illustration,
      editing timeline, end card) are taken from the CLEAN master at the same time range
  V2  CLEAN master as a reference track (disabled)
  A1  voiceover lines        A2  music        A3+  sound effects
  subtitles: import ALINA_SUBTITLES.srt as a subtitle track

Cuts sit at the middle of each transition of the master; transitions, ducking and levels are
listed in README_PROJECT.txt and in the clip metadata, to be re-applied in the NLE.
"""
import json
import os
import shutil
import subprocess

import opentimelineio as otio

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(ROOT, "final", "edit_project")
MEDIA = os.path.join(OUT, "media")
FPS = 30
MASTER_REL = "../01_FINAL_VIDEO/ALINA_AI_CREATOR_CLEAN.mp4"  # project files sit in 08_EDIT_PROJECT on Drive


def rt(sec):
    return otio.opentime.RationalTime(round(sec * FPS), FPS)


def trange(start, dur):
    return otio.opentime.TimeRange(rt(start), rt(dur))


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True).stdout.strip()
    return float(out)


def conform(src, speed, dst):
    """Slow a clip to `speed` with frame blending and output 30 fps, so any NLE plays it at 100%."""
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-an", "-vf",
                    f"setpts=PTS/{speed:.4f},framerate=fps={FPS}", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                    "-pix_fmt", "yuv420p", dst], check=True)


def ext_ref(rel, dur):
    return otio.schema.ExternalReference(target_url=rel, available_range=trange(0, dur))


def main():
    tl_data = json.load(open(os.path.join(BUILD, "timeline_final.json"), encoding="utf-8"))
    # keep already conformed clips (slow to make); rebuild everything else
    if os.path.isdir(OUT):
        for name in os.listdir(OUT):
            path = os.path.join(OUT, name)
            if name == "media":
                for sub in os.listdir(path):
                    if sub != "clips":
                        shutil.rmtree(os.path.join(path, sub))
            elif os.path.isdir(path):
                shutil.rmtree(path)
            else:
                os.remove(path)
    for sub in ("clips", "works", "vo", "sfx", "music"):
        os.makedirs(os.path.join(MEDIA, sub), exist_ok=True)

    timeline = otio.schema.Timeline(name="ALINA AI CREATOR — Идеядан дайын видеоға дейін")
    timeline.global_start_time = rt(0)
    v1 = otio.schema.Track(name="V1 cut", kind=otio.schema.TrackKind.Video)
    v2 = otio.schema.Track(name="V2 master reference", kind=otio.schema.TrackKind.Video)
    a_vo = otio.schema.Track(name="A1 voiceover", kind=otio.schema.TrackKind.Audio)
    a_mu = otio.schema.Track(name="A2 music", kind=otio.schema.TrackKind.Audio)
    a_fx = [otio.schema.Track(name=f"A{3 + i} sfx", kind=otio.schema.TrackKind.Audio) for i in range(6)]

    segs = tl_data["segments"]
    dur_total = tl_data["duration"]
    # cut points: middle of each overlap
    cuts = [0.0]
    for a, b in zip(segs, segs[1:]):
        cuts.append(max(cuts[-1], (b["start"] + a["end"]) / 2 if b["start"] < a["end"] else b["start"]))
    cuts.append(dur_total)

    conformed = {}
    pos = 0
    for i, s in enumerate(segs):
        t0, t1 = cuts[i], cuts[i + 1]
        f0, f1 = round(t0 * FPS), round(t1 * FPS)
        if f1 <= f0:
            continue
        if f0 > pos:
            v1.append(otio.schema.Gap(source_range=otio.opentime.TimeRange(rt(0), otio.opentime.RationalTime(f0 - pos, FPS))))
        length = otio.opentime.RationalTime(f1 - f0, FPS)
        meta = {"alina": {"transition_in": s["trans"], "transition_in_sec": s.get("trans_dur", 0)}}
        if s["kind"] == "clip":
            cid = os.path.basename(s["source"])[:-4]
            key = (cid, s["speed"])
            if key not in conformed:
                name = f"{cid}.mp4" if s["speed"] >= 0.999 else f"{cid}_speed{int(round(s['speed'] * 100))}.mp4"
                dst = os.path.join(MEDIA, "clips", name)
                if os.path.exists(dst) and os.path.getsize(dst) > 0:
                    pass
                elif s["speed"] >= 0.999:
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(ROOT, s["source"]), "-an",
                                    "-vf", f"framerate=fps={FPS}", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                                    "-pix_fmt", "yuv420p", dst], check=True)
                else:
                    conform(os.path.join(ROOT, s["source"]), s["speed"], dst)
                conformed[key] = (f"media/clips/{name}", probe(dst))
            rel, mdur = conformed[key]
            # time inside the conformed clip that corresponds to timeline t0
            src_t = s["src_in"] / s["speed"] + max(0.0, t0 - s["start"])
            src_t = min(src_t, max(0.0, mdur - (f1 - f0) / FPS))
            meta["alina"].update(source_clip=cid, speed=s["speed"])
            clip = otio.schema.Clip(name=f"{i + 1:02d} {s['name']}", media_reference=ext_ref(rel, mdur),
                                    source_range=otio.opentime.TimeRange(rt(src_t), length), metadata=meta)
        elif s["kind"] == "still":
            sub = "works" if s["source"].startswith("W") else "montage"
            src = os.path.join(ROOT, "src", sub)
            fn = next(f for f in sorted(os.listdir(src)) if f.startswith(s["source"] + "_") and f.endswith(".png"))
            if not os.path.exists(os.path.join(MEDIA, "works", fn)):
                shutil.copy2(os.path.join(src, fn), os.path.join(MEDIA, "works", fn))
            note = ("portfolio still" if sub == "works" else "approved ALINA frame (static, before animation)")
            meta["alina"].update(note=note + "; in the master it has a slow push-in")
            clip = otio.schema.Clip(name=f"{i + 1:02d} {s['name']}", media_reference=ext_ref(f"media/works/{fn}", 3600),
                                    source_range=otio.opentime.TimeRange(rt(0), length), metadata=meta)
        else:
            meta["alina"].update(note="code-made graphics shot, taken from the CLEAN master")
            clip = otio.schema.Clip(name=f"{i + 1:02d} GFX {s['name']}", media_reference=ext_ref(MASTER_REL, dur_total),
                                    source_range=otio.opentime.TimeRange(otio.opentime.RationalTime(f0, FPS), length),
                                    metadata=meta)
        v1.append(clip)
        pos = f1

    master = otio.schema.Clip(name="CLEAN master (reference)", media_reference=ext_ref(MASTER_REL, dur_total),
                              source_range=trange(0, dur_total))
    v2.append(master)
    v2.enabled = False

    # voiceover lines
    pos = 0.0
    for v in tl_data["vo"]:
        src = os.path.join(ROOT, "audio", "vo", v["key"] + ".wav")
        shutil.copy2(src, os.path.join(MEDIA, "vo", v["key"] + ".wav"))
        d = probe(src)
        if v["start"] > pos:
            a_vo.append(otio.schema.Gap(source_range=trange(0, v["start"] - pos)))
        a_vo.append(otio.schema.Clip(name=v["key"], media_reference=ext_ref(f"media/vo/{v['key']}.wav", d),
                                     source_range=trange(0, d)))
        pos = v["start"] + d

    # music (same placement as the final mix: its own ending lands on the last frame)
    mus = os.path.join(ROOT, "audio", "music", "MUSIC_TRACK.mp3")
    shutil.copy2(mus, os.path.join(MEDIA, "music", "MUSIC_TRACK.mp3"))
    md = probe(mus)
    lead = max(0.0, dur_total - md + 0.1) if 0 < dur_total - md <= 6 else 0.0
    if lead > 0:
        a_mu.append(otio.schema.Gap(source_range=trange(0, lead)))
    a_mu.append(otio.schema.Clip(name="MUSIC_TRACK", media_reference=ext_ref("media/music/MUSIC_TRACK.mp3", md),
                                 source_range=trange(0, min(md, dur_total - lead)),
                                 metadata={"alina": {"level": "-4 dB, ducked -18 dB under the voice"}}))

    # sound effects on two lanes
    ends = [0.0] * len(a_fx)
    placed = 0
    for k, e in enumerate(tl_data["sfx"]):
        src = os.path.join(ROOT, "audio", "sfx", e["name"] + ".wav")
        dst = os.path.join(MEDIA, "sfx", e["name"] + ".wav")
        if not os.path.exists(dst):
            shutil.copy2(src, dst)
        d = probe(src)
        t = max(0.0, e["t"])
        lane = next((j for j, end in enumerate(ends) if end <= t + 1e-6), None)
        if lane is None:
            print("sfx skipped (all lanes busy):", e["name"], t)
            continue
        placed += 1
        if t > ends[lane]:
            a_fx[lane].append(otio.schema.Gap(source_range=trange(0, t - ends[lane])))
        a_fx[lane].append(otio.schema.Clip(name=f"{e['name']} #{k + 1:02d}", media_reference=ext_ref(f"media/sfx/{e['name']}.wav", d),
                                           source_range=trange(0, d),
                                           metadata={"alina": {"gain_db": e["gain"] - 4, "ducked_under_voice_db": -5}}))
        ends[lane] = round((t + d) * FPS) / FPS

    print(f"sfx placed: {placed}/{len(tl_data['sfx'])}")
    a_fx = [tr for tr in a_fx if len(tr)]
    for tr in [v1, v2, a_vo, a_mu] + a_fx:
        timeline.tracks.append(tr)
    otio.adapters.write_to_file(timeline, os.path.join(OUT, "ALINA_EDIT.otio"))
    otio.adapters.write_to_file(timeline, os.path.join(OUT, "ALINA_EDIT_fcp7.xml"), adapter_name="fcp_xml")
    shutil.copy2(os.path.join(ROOT, "subs", "ALINA_SUBTITLES.srt"), os.path.join(OUT, "ALINA_SUBTITLES.srt"))

    trans = "\n".join(f"  {s['start']:7.2f}s  {s['name']:<16} <- {s['trans']} {s.get('trans_dur', 0):.2f}s"
                      for s in segs)
    open(os.path.join(OUT, "README_PROJECT.txt"), "w", encoding="utf-8").write(f"""РЕДАКТИРУЕМЫЙ МОНТАЖНЫЙ ПРОЕКТ — «Идеядан дайын видеоға дейін»

Файлы
  ALINA_EDIT_fcp7.xml   — для DaVinci Resolve (File > Import > Timeline) и Adobe Premiere Pro (File > Import)
  ALINA_EDIT.otio       — тот же таймлайн в формате OpenTimelineIO (Resolve 18+ импортирует .otio)
  ALINA_SUBTITLES.srt   — субтитры: импортируйте как дорожку субтитров
  media/                — исходники: AI-клипы (уже приведены к 30 к/с и нужной скорости), кадры работ и M04,
                          реплики озвучки, музыка, звуковые эффекты

Как открыть
  1. Скачайте папку 08_EDIT_PROJECT целиком (с папкой media) и папку 01_FINAL_VIDEO — положите их рядом,
     как на Google Drive. Файл ALINA_AI_CREATOR_CLEAN.mp4 (~390 МБ) не проходит через коннектор Drive
     (лимит ~7 МБ на файл): он передан отдельно — положите его в 01_FINAL_VIDEO.
  2. Импортируйте XML. Если программа попросит найти файлы (Relink), укажите папку media
     и файл 01_FINAL_VIDEO/ALINA_AI_CREATOR_CLEAN.mp4.
  3. Настройки таймлайна: 1080×1920, 30 к/с.

Дорожки
  V1  монтаж: 16 AI-клипов и кадры из «Мои работы». Графические кадры (портал, голограмма, сетка кадров,
      иллюстрация «ошибки генерации», монтажная шкала, финальная карточка) взяты из готового CLEAN-мастера.
  V2  CLEAN-мастер целиком — эталон для сравнения (выключен).
  A1  озвучка по репликам    A2  музыка    A3 и далее — звуковые эффекты (все 60, по свободным дорожкам)

Что сделано кодом и в XML не переносится (повторите в монтажке при необходимости)
  • переходы (список ниже), частицы, плашки этапов, движение камеры по кадрам работ;
  • цветокоррекция: тёплые светлые тона, мягкие фиолетовые тени, лёгкая виньетка и зерно;
  • музыка: −4 дБ и приглушение (ducking) на −18 дБ под голосом; эффекты приглушаются на −5 дБ под голосом;
    громкость всего микса −14 LUFS.
  Склейки на V1 стоят в середине переходов мастера.

Переходы мастера
{trans}
""")
    print("project ->", OUT)


if __name__ == "__main__":
    main()
