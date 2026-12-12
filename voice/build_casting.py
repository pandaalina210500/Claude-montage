# -*- coding: utf-8 -*-
"""Self-contained casting page (voice/casting.html) with every candidate voice."""
import base64
import html
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from cast import CANDIDATES, LINES  # noqa: E402

E = html.escape
ENGINE = {
    "silero": ("Silero v5", "некоммерческая лицензия CC BY-NC 4.0: для рекламы и заработка нужна лицензия Silero"),
    "vosk": ("Vosk TTS 0.9", "Apache 2.0: можно использовать и в коммерческих роликах"),
}
WHO = {"A": ("Алина", "тёплый, живой, эмоциональный женский голос"),
       "C": ("Claude", "спокойный, умный, уверенный мужской голос с иронией")}


def audio(path):
    b = base64.b64encode(open(path, "rb").read()).decode()
    return f'<audio controls preload="none" src="data:audio/mpeg;base64,{b}"></audio>'


blocks = []
for who, cands in CANDIDATES.items():
    name, want = WHO[who]
    rows = []
    for i, (eng, voice) in enumerate(cands, 1):
        cells = "".join(
            f'<div class="ln"><i>«{E(text)}»</i>{audio(os.path.join(HERE, "casting", f"{who}_{eng}_{voice}_{lid}.mp3"))}</div>'
            for lid, text in LINES[who])
        rows.append(f"""<div class="opt"><div class="oh"><b class="num">{who}{i}</b><span>{ENGINE[eng][0]} · голос <code>{voice}</code></span>
  <span class="lic {eng}">{E(ENGINE[eng][1])}</span></div><div class="lines">{cells}</div></div>""")
    blocks.append(f"""<section><h2>{name} <small>{E(want)}</small></h2>{''.join(rows)}</section>""")

HTML = f"""<!DOCTYPE html><html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Alina × Claude — кастинг голосов</title>
<style>
:root {{ --navy:#1C2B48; --ink:#2E211A; --cream:#FBF5EC; --card:#FFFDF9; --gold:#BC6620; --muted:#7A6A5E; --line:#EADCCB; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--cream); color:var(--ink); font:16px/1.55 Inter, "Segoe UI", system-ui, sans-serif; }}
header {{ background:var(--navy); color:#FBF1E3; padding:40px 6vw 32px; }}
header .kicker {{ letter-spacing:.18em; text-transform:uppercase; font-size:13px; color:#F2B65A; }}
header h1 {{ margin:.25em 0 .2em; font-size:clamp(28px,4vw,46px); line-height:1.1; }}
header p {{ max-width:900px; color:#D9CFC2; margin:.4em 0 0; }}
main {{ padding:0 6vw 70px; max-width:1300px; margin:0 auto; }}
section {{ margin-top:44px; }}
h2 {{ font-size:28px; margin:0 0 12px; color:var(--navy); }} h2 small {{ font-size:15px; color:var(--muted); font-weight:500; margin-left:8px; }}
.opt {{ background:var(--card); border:1px solid var(--line); border-radius:14px; padding:14px 16px; margin-top:14px; }}
.oh {{ display:flex; flex-wrap:wrap; align-items:center; gap:6px 12px; }}
.num {{ display:inline-grid; place-items:center; min-width:42px; height:32px; border-radius:999px; background:var(--navy); color:#F2B65A; font-size:15px; }}
.lic {{ font-size:12px; padding:2px 10px; border-radius:999px; }} .lic.silero {{ background:#FBE7D6; }} .lic.vosk {{ background:#E3F0E1; }}
.lines {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(280px,1fr)); gap:10px 16px; margin-top:10px; }}
.ln i {{ display:block; font-style:normal; font-size:14px; color:var(--muted); margin-bottom:4px; }}
audio {{ width:100%; height:36px; }}
.note {{ background:#FFF3E4; border-left:4px solid var(--gold); border-radius:12px; padding:14px 18px; margin-top:28px; }}
.note ul {{ margin:6px 0 0; padding-left:18px; }}
</style></head><body>
<header><div class="kicker">Alina × Claude · Шаг 7 · Озвучка</div>
<h1>Кастинг голосов</h1>
<p>Одни и те же реплики из фильма в исполнении каждого голоса. Выберите один голос для Алины (A1–A6) и один для Claude (C1–C4).
Громкость выровнена, слушайте в наушниках.</p></header>
<main>
<div class="note"><b>Что важно знать</b><ul>
<li>Это бесплатные модели, они работают прямо здесь. Подача у них ровнее, чем у живого актёра. Паузы, темп и интонацию подстроим под каждую реплику, когда голос будет выбран.</li>
<li>Все 30 проб проверены распознаванием речи: слова звучат разборчиво. Ошибки распознавания были только на редком слове «кинематографично».</li>
<li>Если ни один голос не подойдёт, нужен платный сервис с эмоциональной подачей (ElevenLabs с пополненными кредитами, Яндекс SpeechKit, Azure или Google). Для этого понадобится ключ доступа.</li>
</ul></div>
{''.join(blocks)}
</main></body></html>"""

open(os.path.join(HERE, "casting.html"), "w", encoding="utf-8").write(HTML)
print("ok", os.path.getsize(os.path.join(HERE, "casting.html")) // 1024, "KB")
