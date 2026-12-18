"""Master timeline for "THE SECRET OF THE SEVEN ROBBERS" (80 s, 9:16, 24 fps).

Every other build script (video, audio, subtitles) reads its timing from here,
so a change made in this file moves picture, sound and text together.
"""
import os

FPS = 24
W, H = 1080, 1920
TOTAL_FRAMES = 1920            # 80.000 s exactly

ROOT = os.path.dirname(os.path.abspath(__file__))
WORK = os.environ.get("MONTAGE_WORK", os.path.join(ROOT, "build"))   # temporary build files
SRC = os.path.join(ROOT, "assets", "clips")  # the 10 original clips, renamed s01..s10.mp4
RETIME = os.path.join(WORK, "work")        # motion-interpolated versions of s08..s10

# start/length are OUTPUT frames. src_offset = first source frame used.
# Scenes 8-10 use motion-interpolated copies (5-11 % slower) so the film
# reaches exactly 80 s while keeping real cross-dissolves at the end.
SCENES = [
    dict(id=1,  src=f"{SRC}/s01.mp4",            start=0,    length=192, src_offset=0),
    dict(id=2,  src=f"{SRC}/s02.mp4",            start=192,  length=192, src_offset=0),
    dict(id=3,  src=f"{SRC}/s03.mp4",            start=384,  length=192, src_offset=0),
    dict(id=4,  src=f"{SRC}/s04.mp4",            start=576,  length=192, src_offset=0),
    dict(id=5,  src=f"{SRC}/s05.mp4",            start=768,  length=192, src_offset=0),
    dict(id=6,  src=f"{SRC}/s06.mp4",            start=960,  length=192, src_offset=0),
    dict(id=7,  src=f"{SRC}/s07.mp4",            start=1152, length=193, src_offset=0),
    dict(id=8,  src=f"{RETIME}/s08_retime.mp4",  start=1329, length=203, src_offset=0),
    dict(id=9,  src=f"{RETIME}/s09_retime.mp4",  start=1516, length=207, src_offset=0),
    dict(id=10, src=f"{RETIME}/s10_retime.mp4",  start=1707, length=213, src_offset=0),
]

# Transitions, keyed by the output frame of the cut (or the centre of a dissolve).
TRANSITIONS = {
    "t1_light_sweep":   192,    # 8.00 s  S1 -> S2
    "t2_drum_cut":      384,    # 16.00 s S2 -> S3 (on the music's drum entry, 16.01 s)
    "t3_dark_wipe":     576,    # 24.00 s S3 -> S4
    "t4_dust":          768,    # 32.00 s S4 -> S5
    "t5_midnight":      960,    # 40.00 s S5 -> S6
    "t6_flash":         1152,   # 48.00 s S6 -> S7 (music hit 48.01 s)
    "t7_gold_dissolve": (1329, 1345),   # S7 -> S8, 55.4-56.0 s
    "t8_star_dissolve": (1516, 1532),   # S8 -> S9, 63.2-63.8 s
    "t9_cosmic_dissolve": (1707, 1723), # S9 -> S10, 71.1-71.8 s
}

# Kazakh narration: one recorded line per scene, placed at these times (s).
NARRATION_FILES = [f"line{i:02d}.mp3" for i in range(1, 11)]
NARRATION_START = [0.90, 8.30, 16.45, 24.85, 32.55, 40.60, 48.30, 56.20, 63.70, 71.95]

NARRATION_TEXT = [l.strip() for l in open(os.path.join(ROOT, "narration_kk.txt"), encoding="utf-8") if l.strip()]

# Words shown in warm gold in the subtitles (sparingly).
GOLD_WORDS = ["Жеті қарақшы", "тылсым күш", "аспанға көтерілді", "жеті жұлдызға",
              "Жетіқарақшы", "Темірқазыққа", "мәңгілік қуғында"]

TITLE_OPEN_KK = ("ЖЕТІ ҚАРАҚШЫНЫҢ", "ҚҰПИЯСЫ")      # opening title (Kazakh)
TITLE_TAGLINE_KK = "Қазақ мифологиясындағы Жетіқарақшы туралы аңыз"
CLOSING_TITLE_KK = ("ЖЕТІ ҚАРАҚШЫНЫҢ", "ҚҰПИЯСЫ")
TITLE_IN, TITLE_OUT = 0.45, 5.70
CLOSING_IN, CLOSING_OUT = 77.30, 80.0


def scene_at(frame):
    """Scenes visible at an output frame (one, or two during a dissolve)."""
    return [s for s in SCENES if s["start"] <= frame < s["start"] + s["length"]]
