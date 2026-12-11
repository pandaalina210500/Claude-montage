"""Single source of truth for the BEAUTY MASTER reel edit.

All times are seconds on the final 24 fps timeline unless marked `src` (seconds in the
source clip) or `file` (seconds inside a voiceover take).
Music: 96 BPM -> beat = 0.625 s, bar = 2.5 s. Every cut point below sits on a beat.
"""
import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
# folder with the 11 source clips, and a scratch folder for intermediates (override with env vars)
UPLOADS = os.environ.get("REEL_SOURCES", "/root/.claude/uploads/faa21ac7-a808-56e2-a474-25a278e86dab")
WORK = os.environ.get("REEL_WORK", "/tmp/claude-0/s/086454758073/scratchpad/work")
ASSETS = os.path.join(ROOT, "project_assets")

FPS = 24
W, H = 1080, 1920
BPM = 96
BEAT = 60.0 / BPM          # 0.625
BAR = 4 * BEAT             # 2.5
END = 70.625               # 113 beats

# ---------------------------------------------------------------- source clips
# n: story order; file: uploaded file; what: content found during analysis
CLIPS = {
    1:  dict(file="f08a13b3-EFLY6.mp4", what="Morning: master wakes up in a sunlit bedroom, stretches, smiles"),
    2:  dict(file="f1c90da5-RxOTa.mp4", what="Kitchen: coffee cup + phone (schedule), sips, excited smile at phone"),
    3:  dict(file="6cfed7af-CnS2L.mp4", what="Opens salon door, walks in, switches on lights, turns to camera smiling"),
    4:  dict(file="12174a05-Q2ydf.mp4", what="Puts on gloves, UV sterilizer with tools, arranges polishes, lays towel",
             clean=os.path.join(WORK, "clip04_clean.mkv")),
    5:  dict(file="0b71044f-F1ilb.mp4", what="First client arrives at reception, greeting and warm hug"),
    6:  dict(file="1c176b25-g0lGX.mp4", what="Manicure: filing (wide) | navy polish close-up | gold detail brush | master smiles",
             shots=[(0.0, 2.0), (2.0, 3.5), (3.5, 4.75), (4.75, 6.0417)]),
    7:  dict(file="ac4b76a6-AT8sM.mp4", what="Lash lamination on a relaxed client, slow push-in to eye close-up"),
    8:  dict(file="393a6adf-scene08_sugaring.mp4", what="Sugaring: master stretches golden sugar paste in gloved hands"),
    9:  dict(file="11ad4b15-scene08b_sugaring_client.mp4", what="Sugaring: paste applied to client's forearm, both smile"),
    10: dict(file="c1800d19-scene09_result.mp4", what="Result: client sees navy nails in mirror, delighted, hugs master"),
    11: dict(file="47de8224-scene10_evening.mp4", what="Evening outside the salon: coat, keys, warm smile to camera"),
}

# Per-clip colour correction (ffmpeg). Unifies white balance toward a warm-natural target
# (R/G ~1.33, B/G ~0.78), trims saturation on the hottest clips, lifts the two darkest clips.
GRADE = {
    1:  dict(r=1.015, b=1.02, sat=0.97, gamma=1.00),
    2:  dict(r=1.03,  b=0.97, sat=1.00, gamma=1.03),
    3:  dict(r=1.03,  b=0.97, sat=1.00, gamma=1.10),
    4:  dict(r=1.02,  b=0.99, sat=1.00, gamma=1.00),
    5:  dict(r=0.98,  b=1.04, sat=0.97, gamma=1.06),
    6:  dict(r=0.96,  b=1.01, sat=0.95, gamma=1.02),
    7:  dict(r=0.95,  b=1.07, sat=0.95, gamma=1.02),
    8:  dict(r=0.95,  b=1.07, sat=0.96, gamma=1.03),
    9:  dict(r=0.95,  b=1.06, sat=0.95, gamma=1.02),
    10: dict(r=0.95,  b=1.08, sat=0.90, gamma=1.00),
    11: dict(r=0.97,  b=1.02, sat=0.96, gamma=1.03),
}
# Gentle filmic curve shared by all clips: soft (lifted) blacks, rolled-off highlights.
CURVE = "0/0.025 0.25/0.24 0.5/0.505 0.75/0.765 1/0.975"

# ---------------------------------------------------------------- scenes
# win: [start, end] the clip is on screen (incl. half of each dissolve)
# cut_in/cut_out: beat-aligned edit points; xin/xout: dissolve length at that edit (0 = cut)
# remap: (t_local, t_src) keyframes, monotone-cubic interpolated -> speed ramps
# kb: Ken Burns (zoom_start, zoom_end, cx0, cy0, cx1, cy1) centre as fraction of source
# interp: 'mci' = motion-compensated slow motion from a 96 fps interpolated source; wherever two
#         neighbouring source frames differ too much (fast hands) the renderer falls back to the
#         nearest real frame, so no warped/"melting" hands are ever shown.
#         'nearest' = plain frames (speed >= ~0.85 or fast motion)
MCI_MAX_MOTION = 9.0   # mean abs RGB difference (1/4 res) between neighbouring source frames
SCENES = [
    dict(n=1, clip=1, cut_in=0.0, cut_out=4.375, xin=0, xout=0.5,
         remap=[(0, 0.0), (4.625, 4.625)], kb=(1.00, 1.06, .5, .44, .5, .40), interp="nearest"),
    dict(n=2, clip=2, cut_in=4.375, cut_out=10.0, xin=0.5, xout=0,
         remap=[(0, 0.0), (5.875, 5.875)], kb=(1.00, 1.05, .5, .42, .47, .40), interp="nearest"),
    dict(n=3, clip=3, cut_in=10.0, cut_out=15.625, xin=0, xout=0,
         remap=[(0, 0.0), (1.4, 1.4), (2.6, 3.0), (5.625, 6.0)], kb=(1.00, 1.03, .5, .45, .5, .42),
         interp="nearest"),
    dict(n=4, clip=4, cut_in=15.625, cut_out=23.75, xin=0, xout=0,
         # gloves 0.6x | UV sterilizer 0.45x (on "әр құралды мұқият…") | polishes + towel ~1x (fast hands)
         remap=[(0, 0.0), (2.5, 1.5), (4.7, 2.5), (8.125, 6.0)],
         kb=(1.035, 1.08, .52, .55, .53, .58), interp="mci", min_x0=14),
    dict(n=5, clip=5, cut_in=23.75, cut_out=29.375, xin=0, xout=0.5,
         remap=[(0, 0.0), (5.875, 5.875)], kb=(1.00, 1.04, .5, .45, .5, .42), interp="nearest"),
    # manicure: four internal shots, each slowed differently and kept inside its own shot
    # mci_max 12: the filing shot's motion is a smooth global drift, which interpolates cleanly
    dict(n=6, clip=6, cut_in=29.375, cut_out=39.375, xin=0.5, xout=0, mci_max=12.0,
         shots=[  # (local_start, local_end, src_start, src_end, interp, kb)
             (0.0, 2.75, 0.0, 2.0, "mci", (1.00, 1.04, .5, .5, .5, .5)),
             (2.75, 5.875, 2.0, 3.5, "mci", (1.03, 1.10, .45, .55, .42, .58)),
             (5.875, 8.375, 3.5, 4.75, "mci", (1.05, 1.11, .5, .52, .48, .55)),
             (8.375, 10.25, 4.75, 6.0, "mci", (1.00, 1.04, .5, .42, .5, .40)),
         ]),
    dict(n=7, clip=7, cut_in=39.375, cut_out=45.0, xin=0, xout=0,
         remap=[(0, 0.15), (5.625, 5.85)], kb=(1.00, 1.03, .5, .45, .5, .45), interp="nearest"),
    dict(n=8, clip=8, cut_in=45.0, cut_out=51.25, xin=0, xout=0,
         remap=[(0, 0.0), (6.25, 5.0)], kb=(1.00, 1.06, .5, .45, .5, .42), interp="mci"),
    dict(n=9, clip=9, cut_in=51.25, cut_out=56.875, xin=0, xout=0.5,
         remap=[(0, 0.0), (5.875, 5.0)], kb=(1.05, 1.00, .45, .5, .45, .5), interp="mci"),
    dict(n=10, clip=10, cut_in=56.875, cut_out=62.5, xin=0.5, xout=0.75,
         # slow on the mirror reaction, real speed through the fast hug, slow again on the embrace
         remap=[(0, 0.0), (2.9, 2.1), (4.2, 3.4), (6.25, 5.0)], kb=(1.00, 1.05, .45, .45, .45, .42), interp="mci"),
    dict(n=11, clip=11, cut_in=62.5, cut_out=END, xin=0.75, xout=0, mci_max=13.0,   # clean camera drift
         remap=[(0, 0.0), (6.0, 4.55), (7.4, 5.0), (8.5, 5.0)], kb=(1.00, 1.09, .5, .40, .5, .34),
         interp="mci"),
]
FADE_IN = 0.25          # from black at the very start
FADE_OUT = (69.6, END)  # to black at the end


def scene_window(sc):
    return sc["cut_in"] - sc["xin"] / 2.0, sc["cut_out"] + sc["xout"] / 2.0


# ---------------------------------------------------------------- voiceover
# take: chosen ElevenLabs take; file_start/file_end: part of the take used (default whole file);
# at: timeline position of file_start, so a word at file time w is heard at at + (w - file_start).
# chunks: subtitle chunks with (file_start, file_end) from ElevenLabs word timestamps;
#         '|' marks a hand-set line break (keeps phrases such as "табиғи әсемдік" together).
VOICE = dict(provider="ElevenLabs (eleven_v3)", voice="Azhar - Calm & Friendly (native Kazakh, female)",
             voice_id="biokABXKofsvZPlKbROC")
VO = [
    dict(n=1, take="L01_a", at=0.40,
         text="Таңғы сағат жеті. Менің күнім осылай басталады.",
         chunks=[("Таңғы сағат жеті.", 0.069, 1.04), ("Менің күнім осылай басталады.", 1.48, 3.68)]),
    # line 2 is split in the ellipsis pause so the punch line lands on her excited reaction
    dict(n=2, take="L02_a", at=4.62, file_end=2.84,
         text="Бір кесе кофе, бүгінгі жоспарларым…",
         chunks=[("Бір кесе кофе, бүгінгі жоспарларым…", 0.063, 2.70)]),
    dict(n=2, take="L02_a", at=8.368, file_start=2.84, part="b",   # "Бүгін" lands at 8.40 s
         text="Бүгін де бос орын жоқ!",
         chunks=[("Бүгін де бос орын жоқ!", 2.872, 4.16)]),
    dict(n=3, take="L03_a", at=10.30,
         text="Салон — менің екінші үйім. Мұнда әр күнім ерекше өтеді.",
         chunks=[("Салон — менің екінші үйім.", 0.072, 1.68), ("Мұнда әр күнім ерекше өтеді.", 1.96, 3.92)]),
    dict(n=4, take="L04_a", at=15.88,
         text="Ең алдымен — тазалық пен қауіпсіздік. Әр құралды мұқият залалсыздандырып, жұмыс орнымды дайындаймын.",
         chunks=[("Ең алдымен — тазалық пен қауіпсіздік.", 0.073, 2.80),
                 ("Әр құралды мұқият залалсыздандырып,", 2.88, 5.36),
                 ("жұмыс орнымды дайындаймын.", 5.40, 6.96)]),
    dict(n=5, take="L05_a", at=23.90,
         text="Міне, алғашқы клиентім де келді! Енді сұлулық сыйлайтын сәт басталады.",
         chunks=[("Міне, алғашқы клиентім де келді!", 0.139, 2.0),
                 ("Енді сұлулық сыйлайтын сәт басталады.", 2.78, 4.96)]),
    dict(n=6, take="L06_a", at=29.65,
         text="Тырнақ күтімі — мен үшін жай жұмыс емес, нағыз өнер. Әр пішін, әр түс, әрбір ұсақ детальға ерекше көңіл бөлемін.",
         chunks=[("Тырнақ күтімі —|мен үшін жай жұмыс емес,", 0.069, 2.80),
                 ("нағыз өнер.", 2.853, 4.24),
                 ("Әр пішін, әр түс,", 4.32, 6.24),
                 ("әрбір ұсақ детальға ерекше көңіл бөлемін.", 6.28, 8.96)]),
    dict(n=7, take="L07_a", at=39.62,
         text="Ал кірпік ламинациясы жанарыңызға ерекше мәнер мен табиғи әсемдік сыйлайды.",
         chunks=[("Ал кірпік ламинациясы жанарыңызға", 0.069, 2.32),
                 ("ерекше мәнер мен|табиғи әсемдік сыйлайды.", 2.40, 5.12)]),
    dict(n=8, take="L08_a", at=45.12,
         text="Шугаринг — табиғи қант пастасымен жасалатын нәзік әрі ұқыпты күтім.",
         chunks=[("Шугаринг — табиғи|қант пастасымен жасалатын", 0.15, 3.12),
                 ("нәзік әрі ұқыпты күтім.", 3.32, 5.36)]),
    dict(n=9, take="L09_a", at=51.45,
         text="Мұнда да басты назар — тазалық, жайлылық және сапалы нәтиже.",
         chunks=[("Мұнда да басты назар —|тазалық, жайлылық", 0.073, 3.00),
                 ("және сапалы нәтиже.", 3.06, 5.04)]),
    dict(n=10, take="L10_a", at=57.05,
         text="Ал клиентімнің риза болып, күлімсіреп шыққаны — мен үшін ең үлкен сыйлық!",
         chunks=[("Ал клиентімнің риза болып, күлімсіреп шыққаны —", 0.204, 3.12),
                 ("мен үшін ең үлкен сыйлық!", 3.20, 5.04)]),
    dict(n=11, take="L11_a", at=62.75,
         text="Осымен бүгінгі күнім аяқталды. Ертең сіздерге тағы да сұлулық сыйлауға дайынмын! Күтемін!",
         chunks=[("Осымен|бүгінгі күнім аяқталды.", 0.144, 2.0),
                 ("Ертең сіздерге тағы да сұлулық сыйлауға дайынмын!", 2.469, 5.282),
                 ("Күтемін!", 5.362, 6.002)]),
]

# speech span of each take inside its file (first word start, last word end)
SPEECH_SPAN = {
    "L01_a": (0.069, 3.68), "L02_a": (0.063, 4.16), "L03_a": (0.072, 3.92), "L04_a": (0.073, 6.96),
    "L05_a": (0.139, 4.96), "L06_a": (0.069, 8.96), "L07_a": (0.069, 5.12), "L08_a": (0.15, 5.36),
    "L09_a": (0.073, 5.04), "L10_a": (0.204, 5.04), "L11_a": (0.144, 6.002),
}

# Subtitles sit low (box bottom y=1505, clear of the Reels caption/buttons). Where that band would
# cover the procedure itself they move: scene 8 (sugar paste held low in the hands) -> top band;
# scene 9 (paste on the forearm) -> a little higher.
SUB_POS = {8: dict(cx=560, bottom=420), 9: dict(bottom=1425)}

# original clip sound kept as subtle salon ambience (others: music-like tones or dialogue -> muted)
AMBIENCE = {2: 0.55, 3: 0.55, 4: 0.50, 8: 0.35, 9: 0.35, 11: 0.35}
