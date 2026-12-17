import sys
out_ass, out_srt = sys.argv[1], sys.argv[2]
CUES = [
    (0.05, 2.44, "Қайырлы күн! Бүгін бізде\\NСкайкар Астана филиалында"),
    (2.44, 3.60, "кезекті сатылым болып жатыр."),
    (3.64, 6.46, "Haval M6 автокөлігі\\NАяжан ханымға бұйырыпты."),
    (6.54, 8.30, "Аяжан ханым,\\Nкөлігіңіз құтты болсын!"),
    (8.30, 10.26, "Жолыңыз тегіс,\\Nсапарыңыз сәтті болсын!"),
    (10.28, 12.00, "Бізге айтар бір-екі ауыз\\Nтілегіңіз бар болса."),
    (12.40, 15.62, "Рахмет! Скайкар ұжымына\\Nкөптен-көп рахмет."),
    (15.62, 18.54, "Осылай өзімізге\\Nұнаған көлікті"),
    (18.54, 21.04, "тез рәсімдеп,\\Nкөмектесіп берді."),
    (21.84, 24.42, "Алдағы уақытта сіздерге\\Nмол табыс тілеймін,"),
    (24.46, 26.12, "өркендей беріңіздер!"),
    (26.84, 29.04, "Барлықтарыңызға осындай\\Nкөлік алу бұйырсын,"),
    (29.04, 29.94, "құтты болсын!"),
    (29.94, 30.66, "Рахмет!"),
]
def ts_ass(t):
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"
def ts_srt(t):
    ms = int(round(t * 1000)); h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Main,Inter SemiBold,58,&H00FFFFFF,&H00FFFFFF,&H64000000,&H8C000000,0,0,0,0,100,100,0.5,0,1,2.2,2,2,80,80,440,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
with open(out_ass, "w", encoding="utf-8") as f:
    f.write(head)
    for a, b, t in CUES:
        f.write(f"Dialogue: 0,{ts_ass(a)},{ts_ass(b)},Main,,0,0,0,,{{\\fad(120,120)\\blur1.2}}{t}\n")
with open(out_srt, "w", encoding="utf-8") as f:
    for i, (a, b, t) in enumerate(CUES, 1):
        f.write(f"{i}\n{ts_srt(a)} --> {ts_srt(b)}\n{t.replace(chr(92) + 'N', chr(10))}\n\n")
