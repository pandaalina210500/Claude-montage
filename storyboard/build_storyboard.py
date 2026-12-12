# -*- coding: utf-8 -*-
"""Build the storyboard: frames/*.jpg, storyboard.html (self-contained), STORYBOARD.md.

    python storyboard/build_storyboard.py          # needs pillow
"""
import base64
import html
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from shots import SCENES, EPISODES, TIMING, shot_duration  # noqa: E402
APPROX = "" if TIMING else "≈ "   # durations are exact once the voices are recorded
from subtitles import srt  # noqa: E402
from draw import render_shot  # noqa: E402

FR = os.path.join(HERE, "frames")
os.makedirs(FR, exist_ok=True)

SPEAKER = {"A": "Алина", "C": "Claude"}
SIZE_RU = {"ECU": "деталь лица", "CU": "крупный", "MCU": "средне-крупный", "MS": "средний",
           "WS": "общий", "2S": "двойной", "OTS": "через плечо", "INSERT": "вставка"}

DIRECTION = dict(
    logline="Креативная перфекционистка Алина и её невозмутимый AI-напарник Claude — оранжевый кубик в наушниках — "
            "за один вечер в студии проходят путь от «хочу дорого, кинематографично и быстро» до «а если ещё немножко улучшить?».",
    tone=[
        "Дружеская комедия-ситком про двух напарников: тёплая, уютная, без рекламного пафоса и без «урока».",
        "Юмор из контраста: Алина эмоциональная и быстрая, у Claude «каменное лицо», паузы и сарказм.",
        "Правило «покажи, а не расскажи»: каждую «умную» фразу Claude тут же показываем в кадре графикой или гэгом.",
    ],
    arc=[
        ("0", "Пролог", "Мир и тон: тёмная студия, щелчок лампы, Claude «включается»."),
        ("1", "Ставка", "Алина хочет профессиональный монтаж; Claude берёт на себя роль команды."),
        ("2", "Суперсила", "Анализ кадров — наглядно, через HUD-графику."),
        ("3", "Конфликт ожиданий", "«Дорого и быстро» → кнопка «Шедевр за 5 минут», три скорости: быстро, быстрее и магия."),
        ("4", "Мастерство", "Каждый приём монтажа звучит и тут же показан в кадре."),
        ("5", "Комедийный пик", "«Пока не знаю. Просто чувствую» → дёргающийся глаз Claude."),
        ("6", "Мета-гэг", "Объясняют lip-sync, и их губы точно попадают в слова."),
        ("7", "Ложный финал", "«Идеально!» → «А если ещё немножко улучшить?» → «Я так и знал…»"),
        ("8", "Развязка", "Тепло, дружба, последняя шутка про зарплату, общий смех, финальный титр."),
    ],
    camera=[
        "Вертикальный кадр 9:16: основа фильма — крупные и средне-крупные планы, лицо в верхней половине кадра.",
        "Двойной план в вертикали строим в глубину: Алина за столом в глубине слева, Claude на столе на переднем плане справа.",
        "Графика (бейджи, кнопки, чек-листы) — над героем, в верхней части кадра; герой в нижней.",
        "Безопасные зоны Reels / TikTok / Shorts: верхние ~10% и нижние ~20% кадра и правый край заняты интерфейсом — там нет лиц, титров и графики.",
        "Алину снимаем «живой» камерой: лёгкое покачивание, мягкие наезды, уровень глаз.",
        "Claude снимаем статичной симметричной камерой: шутки с «каменным лицом» работают в неподвижном кадре.",
        "Crash zoom и обрыв музыки бережём для панчлайнов: не больше одного на сцену.",
        "На крупных планах малая глубина резкости: фон уходит в тёплое боке студии.",
    ],
    light=[
        "Ключевой свет: тёплая настольная лампа справа (~3200K).",
        "Заполняющий: холодное navy-окно слева, за окном сумеречный город.",
        "Контровой: золотой по волосам Алины и по шву Claude.",
        "Графика (HUD, бейджи, чек-листы) только в палитре фильма: золото, крем, navy. Шрифт Inter.",
    ],
    color_script=[
        ("0", "#0E1424", "#F2B65A", "темнота → тёплая лампа"),
        ("1", "#2E4068", "#E8A15A", "янтарь + navy-окно"),
        ("2", "#1A2440", "#78AADC", "холодный свет монитора"),
        ("3", "#33466E", "#E2402F", "тепло → контраст на сарказме"),
        ("4", "#2A3558", "#FE843D", "самая насыщенная сцена"),
        ("5", "#3A425A", "#C9A27E", "чуть приглушённо"),
        ("6", "#2E3B5C", "#EDC399", "нейтрально-тёплый"),
        ("7", "#4A3A3A", "#F2B65A", "золото, праздник"),
        ("8", "#1C2B48", "#FFC978", "самый тёплый + синие сумерки"),
    ],
    sound=[
        "Основная тема: тёплый lo-fi бит (~90 BPM) с электропиано; в финале разворачивается в пианино и струнные.",
        "Сцена 2: синт-арпеджио «обработки». Сцена 4: самый энергичный трек, монтаж строго в долю.",
        "Комедийная тишина: обрываем музыку перед панчлайном (сцены 3, 5, 7, 8).",
        "«Голос» Claude в звуке: короткие пиксельные «блипы» на моргание и эмоции.",
        "Стингеры: «пфф» сдувающейся кнопки, record scratch, «dun-dun-duuun», «дзынь» бейджа.",
        "Фоли Алины: ткань, кресло, клавиатура, кружка.",
    ],
    edit=[
        "Слушающий персонаж в кадре не замирает: моргает, кивает, пьёт кофе. Реакция не реже чем на каждую вторую реплику.",
        "Комедийная пауза перед панчлайном: 0,8–1,5 с тишины.",
        "Переходы только мотивированные: match cut (кружка → кружка), speed ramp (кресло), whip pan (смена места), "
        "J-cut (реплика начинается раньше кадра). Всё остальное — чистые склейки.",
        "Диалоги не перекрываются: одна реплика — один голос.",
        "Первые 2 секунды — крючок для ленты: сразу крупный Claude, который «включается», без долгой темноты.",
    ],
    subs=[
        "Русские субтитры вшиты в видео, по фразам: до 2 строк, до ~28 знаков в строке.",
        "Inter Bold, кремовый текст на полупрозрачной navy-плашке; полоска слева — цвет говорящего: карамель у Алины, оранжевый у Claude.",
        "Слово, которое сейчас звучит, подсвечивается золотым — по таймингу слов из записи голосов.",
        "Плашка стоит над нижним интерфейсом (низ на 78% высоты кадра) и не закрывает рот говорящего; в сплит-скрине — на линии раздела.",
        "Панчлайн появляется в момент, когда его произносят, не раньше: субтитры не выдают шутку.",
        ("SRT обеих частей собраны по записанным голосам: каждая фраза появляется со своим первым словом и держится, пока её договаривают."
         if TIMING else "Черновые SRT для обеих частей уже собраны по раскадровке; точный тайминг — после записи голосов."),
    ],
    lipsync=[
        "Сначала записываем голоса, потом анимируем: рот следует за готовой фонограммой.",
        "Claude: виземы из Фазы 1 (М-Б-П, А, О, У, И, Э, Ф-В, Л-Д-Т-Н-С, Ш-Ж-Щ-Ч) расставляются по фонемам озвучки.",
        "Алина: аудио-управляемая анимация лица по утверждённому 3D-портрету.",
    ],
)

TOOL = {
    "C": ("3D · Blender", "Готовая 3D-модель Claude: анимация, виземы по фонограмме, рендер. Делается здесь."),
    "A": ("ИИ-видео", "Анимация Алины из утверждённого портрета (image-to-video) и синхронизация губ по голосу. Нужен сервис генерации с кредитами."),
    "G": ("Моушн-графика", "HUD, бейджи, спидометры, титры: Python / Blender / ffmpeg. Делается здесь."),
}


def tool_of(shot):
    who = {s[0] for s in shot["subj"]}
    if "A" in who:
        return "A"
    if "C" in who:
        return "C"
    return "G"


def tc(sec):
    m, s = divmod(int(round(sec)), 60)
    return f"{m}:{s:02d}"


def fname(sid):
    return "shot_" + sid.replace(".", "-") + ".jpg"


# ------------------------------------------------------------------ render frames
EP_OF = {n: ep for ep in EPISODES for n in ep["scenes"]}
for ep in EPISODES:
    t = 0.0
    ep["shots"] = []
    for sc in SCENES:
        if sc["n"] not in ep["scenes"]:
            continue
        sc["start"] = t
        for s in sc["shots"]:
            d = shot_duration(s)
            s["_dur"], s["_tc"], s["_ep_tc"], s["_tool"] = d, t, t, tool_of(s)
            im = render_shot(s, d)
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=86, optimize=True)
            open(os.path.join(FR, fname(s["id"])), "wb").write(buf.getvalue())
            s["_b64"] = "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
            ep["shots"].append(s)
            t += d
        sc["dur"] = t - sc["start"]
    ep["dur"] = t
    os.makedirs(os.path.join(HERE, "subtitles"), exist_ok=True)
    open(os.path.join(HERE, "subtitles", f"part{ep['n']}.srt"), "w", encoding="utf-8").write(srt(ep["shots"]))
TOTAL = sum(ep["dur"] for ep in EPISODES)
NSHOTS = sum(len(sc["shots"]) for sc in SCENES)
COUNT = {k: sum(1 for sc in SCENES for s in sc["shots"] if s["_tool"] == k) for k in TOOL}
print(f"{NSHOTS} shots, {TOTAL:.1f}s ({tc(TOTAL)})", [tc(ep["dur"]) for ep in EPISODES], COUNT)

E = html.escape


def li(items):
    return "".join(f"<li>{E(x)}</li>" for x in items)


def shot_card(s):
    line = ""
    if s.get("line"):
        who, txt = s["line"]
        line = f'<p class="line {who}"><b>{SPEAKER[who]}:</b> «{E(txt)}»</p>'
    gfx = f'<p class="meta"><b>Графика:</b> {E(s["gfx"])}</p>' if s.get("gfx") else ""
    tool, _ = TOOL[s["_tool"]]
    if s["_tool"] == "A" and s.get("line") and s["line"][0] == "A":
        tool += " + lip-sync"
    return f"""<article class="shot">
  <img src="{s['_b64']}" alt="Кадр {s['id']}">
  <div class="sb">
    <div class="hd"><span class="id">{s['id']}</span><span>{s['size']} · {SIZE_RU[s['size']]}</span><span>{E(s['cam'])}</span>
      <span class="dur">{s['_dur']:.1f} с · {tc(s['_tc'])}</span></div>
    {line}
    <p class="act">{E(s['action'])}</p>
    {gfx}
    <p class="meta"><b>Звук:</b> {E(s['sfx'])} &nbsp;·&nbsp; <b>Переход:</b> {E(s['trans'])}</p>
    <span class="tag t{s['_tool']}">{tool}</span>
  </div>
</article>"""


scene_html = []
for sc in SCENES:
    ep = EP_OF[sc["n"]]
    if sc["n"] == ep["scenes"][0]:
        nsh = len(ep["shots"])
        scene_html.append(f"""<section class="ep" id="ep{ep['n']}">
  <div class="eph"><h2>{E(ep['title'])} <small>из {len(EPISODES)}</small></h2>
    <span>сцены {ep['scenes'][0]}–{ep['scenes'][-1]} · {APPROX}{tc(ep['dur'])} · {nsh} планов · субтитры: <code>storyboard/subtitles/part{ep['n']}.srt</code></span></div>
  <p><b>Начало:</b> {E(ep['hook'])}<br><b>Конец:</b> {E(ep['ending'])}</p>
</section>""")
    cards = "\n".join(shot_card(s) for s in sc["shots"])
    scene_html.append(f"""<section class="scene" id="s{sc['n']}">
  <div class="sh"><h2><span class="n">{sc['n']}</span>{E(sc['title'])}</h2>
    <span class="sd">{tc(sc['start'])}–{tc(sc['start'] + sc['dur'])} · {sc['dur']:.0f} с · {len(sc['shots'])} планов</span></div>
  <div class="sm"><p><b>Задача сцены:</b> {E(sc['goal'])}</p><p><b>Свет и цвет:</b> {E(sc['mood'])}</p><p><b>Музыка:</b> {E(sc['music'])}</p></div>
  <div class="grid">{cards}</div>
</section>""")

cs = "".join(f'<div class="cs"><div style="background:linear-gradient(135deg,{a} 0%,{a} 45%,{b} 100%)"><b>{n}</b></div><i>{E(t_)}</i></div>'
             for n, a, b, t_ in DIRECTION["color_script"])
arc = "".join(f"<li><b>{n} · {E(a)}</b> — {E(b)}</li>" for n, a, b in DIRECTION["arc"])
toolrows = "".join(f"<tr><td><span class='tag t{k}'>{TOOL[k][0]}</span></td><td>{COUNT[k]}</td><td>{E(TOOL[k][1])}</td></tr>" for k in TOOL)
nav = "".join((f'<a class="epn" href="#ep{EP_OF[sc["n"]]["n"]}">{E(EP_OF[sc["n"]]["title"])}</a>' if sc["n"] == EP_OF[sc["n"]]["scenes"][0] else "")
              + f'<a href="#s{sc["n"]}">{sc["n"]} · {E(sc["title"])}</a>' for sc in SCENES)

HTML = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Alina × Claude — раскадровка</title>
<style>
:root {{ --navy:#1C2B48; --ink:#2E211A; --cream:#FBF5EC; --card:#FFFDF9; --gold:#BC6620; --orange:#E8743B; --muted:#7A6A5E; --line:#EADCCB; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--cream); color:var(--ink); font:16px/1.55 Inter, "Segoe UI", system-ui, sans-serif; }}
header {{ background:var(--navy); color:#FBF1E3; padding:48px 6vw 36px; }}
header .kicker {{ letter-spacing:.18em; text-transform:uppercase; font-size:13px; color:#F2B65A; }}
header h1 {{ margin:.25em 0 .2em; font-size:clamp(30px,4.4vw,54px); line-height:1.1; }}
header p {{ max-width:900px; color:#D9CFC2; margin:.4em 0 0; }}
.chips {{ display:flex; gap:10px; flex-wrap:wrap; margin-top:20px; }}
.chip {{ border:1px solid #4A5A7C; border-radius:999px; padding:5px 14px; font-size:13px; }}
.chip.ok {{ border-color:#7FB47F; color:#BFE3BF; }}
.chip.wait {{ border-color:#E7B25B; color:#F4D29B; }}
nav {{ position:sticky; top:0; z-index:5; background:rgba(251,245,236,.95); backdrop-filter:blur(6px); border-bottom:1px solid var(--line);
  display:flex; gap:6px; overflow-x:auto; padding:10px 6vw; }}
nav a {{ white-space:nowrap; font-size:13px; color:var(--navy); text-decoration:none; padding:4px 10px; border-radius:999px; background:#EFE4D6; }}
main {{ padding:0 6vw 80px; max-width:1600px; margin:0 auto; }}
section {{ margin-top:56px; scroll-margin-top:64px; }}
h2 {{ font-size:30px; margin:0; color:var(--navy); display:flex; align-items:center; gap:12px; }}
h2 .n {{ display:inline-grid; place-items:center; width:40px; height:40px; border-radius:50%; background:var(--navy); color:#F2B65A; font-size:20px; }}
h3 {{ font-size:18px; margin:0 0 8px; color:var(--navy); }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:18px; margin-top:18px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:18px 20px; }}
.card ul, .card ol {{ margin:0; padding-left:18px; }} .card li {{ margin:4px 0; }}
.logline {{ font-size:19px; line-height:1.5; background:#FFF3E4; border-left:4px solid var(--gold); }}
.csrow {{ display:grid; grid-template-columns:repeat(9,1fr); gap:8px; margin-top:6px; }}
.cs div {{ height:64px; border-radius:10px; display:flex; align-items:flex-end; padding:6px 8px; }}
.cs b {{ color:#fff; text-shadow:0 1px 3px rgba(0,0,0,.5); }}
.cs i {{ display:block; font-style:normal; font-size:12px; color:var(--muted); margin-top:4px; line-height:1.3; }}
@media (max-width:800px) {{ .csrow {{ grid-template-columns:repeat(3,1fr); }} }}
.sh {{ display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:8px; border-bottom:2px solid var(--line); padding-bottom:10px; }}
.sd {{ color:var(--muted); font-size:14px; }}
.sm {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(260px,1fr)); gap:4px 20px; margin:12px 0 4px; font-size:14px; color:var(--muted); }}
.sm p {{ margin:0; }} .sm b {{ color:var(--ink); }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(440px,1fr)); gap:18px; margin-top:16px; }}
.shot {{ background:var(--card); border:1px solid var(--line); border-radius:14px; overflow:hidden; display:grid; grid-template-columns:170px 1fr; }}
.shot img {{ width:100%; display:block; aspect-ratio:9/16; }}
@media (max-width:520px) {{ .grid {{ grid-template-columns:1fr; }} .shot {{ grid-template-columns:120px 1fr; }} }}
.sb {{ padding:10px 14px 14px; font-size:14px; display:flex; flex-direction:column; gap:6px; flex:1; }}
.sb p {{ margin:0; }}
.hd {{ display:flex; flex-wrap:wrap; gap:4px 10px; font-size:12px; color:var(--muted); }}
.hd .id {{ font-weight:700; color:var(--navy); }} .hd .dur {{ margin-left:auto; font-weight:600; color:var(--ink); }}
.line {{ padding:8px 10px; border-radius:10px; font-size:15px; }}
.line.A {{ background:#FBEBDD; border-left:3px solid var(--gold); }} .line.C {{ background:#FFE6D6; border-left:3px solid #FE843D; }}
.act {{ color:var(--ink); }} .meta {{ color:var(--muted); font-size:13px; }}
.tag {{ align-self:flex-start; margin-top:auto; font-size:12px; padding:2px 10px; border-radius:999px; }}
.tC {{ background:#FBE2D2; }} .tA {{ background:#E7ECF7; }} .tG {{ background:#EFE4D6; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; }}
td,th {{ border-bottom:1px solid var(--line); padding:8px; text-align:left; vertical-align:top; }}
th {{ color:var(--navy); }}
.ep {{ margin-top:72px; background:var(--navy); color:#FBF1E3; border-radius:18px; padding:22px 26px; }}
.ep h2 {{ color:#FBF1E3; }} .ep h2 small {{ color:#F2B65A; font-size:16px; margin-left:8px; }}
.eph {{ display:flex; justify-content:space-between; align-items:baseline; flex-wrap:wrap; gap:8px; }}
.eph span {{ color:#D9CFC2; font-size:14px; }} .eph a {{ color:#F2B65A; }}
.ep p {{ margin:10px 0 0; color:#E8DFD3; font-size:15px; }}
nav a.epn {{ background:var(--navy); color:#F2B65A; }}
.legend {{ font-size:13px; color:var(--muted); margin-top:8px; }}
.q li {{ margin:8px 0; }}
footer {{ margin-top:60px; color:var(--muted); font-size:13px; }}
</style></head><body>
<header>
  <div class="kicker">Alina × Claude · Шаг 5 · Режиссёрский замысел и раскадровка</div>
  <h1>Раскадровка фильма</h1>
  <p>Вертикальный фильм из двух частей с русскими субтитрами. Схемы кадров по всем сценам с вашими репликами без изменений: крупность и движение камеры, мизансцена, эмоция, графика, субтитры, звук и переход.
  Эскизы схематичные, финальная картинка будет в утверждённом 3D-стиле персонажей.</p>
  <div class="chips"><span class="chip">{len(SCENES)} сцен (пролог + 8)</span><span class="chip">{NSHOTS} планов</span>
  <span class="chip">2 части: {APPROX}{tc(EPISODES[0]['dur'])} + {tc(EPISODES[1]['dur'])}</span><span class="chip">русские субтитры</span><span class="chip">9:16 · 1080×1920 · 24 fps</span><span class="chip">Reels · TikTok · Shorts</span><span class="chip">язык: русский</span>
  <span class="chip ok">✓ утверждено</span></div>
</header>
<nav><a href="#idea">Замысел</a><a href="#prod">Производство</a>{nav}<a href="#q">Решения</a></nav>
<main>
<section id="idea">
  <h2>Замысел</h2>
  <div class="cards">
    <div class="card logline" style="grid-column:1/-1">{E(DIRECTION['logline'])}</div>
    <div class="card"><h3>Тон</h3><ul>{li(DIRECTION['tone'])}</ul></div>
    <div class="card"><h3>Драматургия</h3><ul>{arc}</ul></div>
    <div class="card"><h3>Камера</h3><ul>{li(DIRECTION['camera'])}</ul></div>
    <div class="card"><h3>Свет и графика</h3><ul>{li(DIRECTION['light'])}</ul></div>
    <div class="card" style="grid-column:1/-1"><h3>Цветовой сценарий по сценам</h3><div class="csrow">{cs}</div></div>
    <div class="card"><h3>Музыка и звук</h3><ul>{li(DIRECTION['sound'])}</ul></div>
    <div class="card"><h3>Монтаж</h3><ul>{li(DIRECTION['edit'])}</ul></div>
    <div class="card"><h3>Lip-sync</h3><ul>{li(DIRECTION['lipsync'])}</ul></div>
    <div class="card" style="grid-column:1/-1"><h3>Субтитры</h3><ul>{li(DIRECTION['subs'])}</ul></div>
  </div>
</section>
<section id="prod">
  <h2>Как будем производить</h2>
  <div class="cards"><div class="card" style="grid-column:1/-1">
  <table><tr><th>Тип плана</th><th>Планов</th><th>Инструмент и статус</th></tr>{toolrows}</table>
  <p class="legend">Порядок работ: озвучка → разметка слов по времени (для lip-sync и субтитров) → аниматик (эскизы + голоса, чтобы проверить ритм) → анимация планов → монтаж обеих частей → музыка и звук → субтитры → цветокоррекция → финальная проверка.
  {"Хронометраж точный: длина каждого плана с репликой = записанная реплика + паузы до и после неё (комедийные паузы заданы в <code>voice/dialogue.py</code>), с точностью до кадра." if TIMING else "Хронометраж пока примерный, по длине реплик. Точный появится после записи голосов."}</p></div></div>
</section>
{''.join(scene_html)}
<section id="q">
  <h2>Ваши решения</h2>
  <div class="cards"><div class="card" style="grid-column:1/-1"><ol class="q">
    <li><b>Раскадровка утверждена</b> вместе с добавленными гэгами: сдувающаяся кнопка «Шедевр за 5 минут», спидометры «быстро / быстрее / магия», документ «ТЗ: женская интуиция», падение Claude лицом на ноутбук, бейдж «Главный монтажёр».</li>
    <li><b>Пролог без слов и финальный титр</b> остаются.</li>
    <li><b>Формат:</b> вертикальный 9:16.</li>
    <li><b>Две части</b> вместо одного фильма длиннее 3 минут.</li>
    <li><b>Русские субтитры</b> вшиты в кадр.</li>
    <li><b>Лицо Алины</b> — без изменений, как в первом 3D-портрете.</li>
    <li><b>Голоса</b> выбирает Claude по вашему поручению: Алина — Vosk female_1 (A5, самая живая интонация), Claude — Vosk male_1 (C4, низкий и спокойный). Лицензия Apache 2.0, коммерческое использование разрешено.</li>
  </ol></div></div>
</section>
<footer>Сгенерировано скриптом storyboard/build_storyboard.py из storyboard/shots.py.</footer>
</main></body></html>"""

open(os.path.join(HERE, "storyboard.html"), "w", encoding="utf-8").write(HTML)

# ------------------------------------------------------------------ markdown
md = [f"# Alina × Claude — режиссёрский замысел и раскадровка\n",
      f"**2 части ({APPROX}{tc(EPISODES[0]['dur'])} + {tc(EPISODES[1]['dur'])}) · {len(SCENES)} сцен · {NSHOTS} планов · русские субтитры · 9:16, 1080×1920, 24 fps · Reels / TikTok / Shorts · русский язык.** "
      "Удобнее смотреть доску `storyboard/storyboard.html`. Эскизы схематичные; " + ("хронометраж по записанным голосам.\n" if TIMING else "хронометраж примерный, по длине реплик.\n"),
      f"> {DIRECTION['logline']}\n"]
for title, key in [("Тон", "tone"), ("Камера", "camera"), ("Свет и графика", "light"), ("Музыка и звук", "sound"),
                   ("Монтаж", "edit"), ("Lip-sync", "lipsync"), ("Субтитры", "subs")]:
    md.append(f"## {title}\n" + "\n".join(f"- {x}" for x in DIRECTION[key]) + "\n")
md.append("## Драматургия\n" + "\n".join(f"- **{n} · {a}** — {b}" for n, a, b in DIRECTION["arc"]) + "\n")
md.append("## Цветовой сценарий\n" + "\n".join(f"- **{n}** — {t_} (`{a}` → `{b}`)" for n, a, b, t_ in DIRECTION["color_script"]) + "\n")
md.append("## Производство\n| Тип плана | Планов | Инструмент |\n|---|---|---|\n" +
          "\n".join(f"| {TOOL[k][0]} | {COUNT[k]} | {TOOL[k][1]} |" for k in TOOL) + "\n")
for sc in SCENES:
    ep = EP_OF[sc["n"]]
    if sc["n"] == ep["scenes"][0]:
        md.append(f"# {ep['title']} из {len(EPISODES)} · сцены {ep['scenes'][0]}–{ep['scenes'][-1]} · {APPROX}{tc(ep['dur'])}\n")
        md.append(f"*Начало:* {ep['hook']}  \n*Конец:* {ep['ending']}  \n*Субтитры:* [`subtitles/part{ep['n']}.srt`](subtitles/part{ep['n']}.srt)\n")
    md.append(f"## Сцена {sc['n']} · {sc['title']}  ({tc(sc['start'])}–{tc(sc['start'] + sc['dur'])})\n")
    md.append(f"*Задача:* {sc['goal']}  \n*Свет и цвет:* {sc['mood']}  \n*Музыка:* {sc['music']}\n")
    md.append("| Кадр | План · камера | Реплика / действие | Звук · переход | с |\n|---|---|---|---|---|")
    for s in sc["shots"]:
        line = f"**{SPEAKER[s['line'][0]]}:** «{s['line'][1]}»<br>" if s.get("line") else ""
        gfx = f"<br>*Графика:* {s['gfx']}" if s.get("gfx") else ""
        md.append(f"| <img src=\"frames/{fname(s['id'])}\" width=\"130\"><br>**{s['id']}** | {s['size']} · {s['cam']} | "
                  f"{line}{s['action']}{gfx} | {s['sfx']} · *{s['trans']}* | {s['_dur']:.1f} |")
    md.append("")
open(os.path.join(HERE, "STORYBOARD.md"), "w", encoding="utf-8").write("\n".join(md))
print("ok", os.path.getsize(os.path.join(HERE, "storyboard.html")) // 1024, "KB")
