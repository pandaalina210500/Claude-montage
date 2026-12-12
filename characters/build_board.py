"""Build the Phase 1 approval board (self-contained HTML with embedded images).

  python3 characters/build_board.py   ->  characters/phase1_board.html
"""
import base64
import io
import os

from PIL import Image

ROOT = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(ROOT)


def img(rel, max_side=1500, q=86):
    path = os.path.join(REPO, rel)
    im = Image.open(path).convert("RGB")
    im.thumbnail((max_side, max_side))
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=q)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()


SW = lambda c, n: f'<div class="sw"><span style="background:{c}"></span><b>{n}</b><i>{c}</i></div>'

ALINA_PAL = "".join(SW(c, n) for c, n in [("#1C2B48", "Navy"), ("#BC6620", "Caramel"),
                                           ("#FDDFBA", "Cream"), ("#EDC399", "Beige"), ("#FDDDC4", "Peach")])
CLAUDE_PAL = "".join(SW(c, n) for c, n in [("#FE843D", "Claude orange"), ("#372017", "Espresso"),
                                            ("#FEE6CF", "Cream"), ("#FCC391", "Apricot"), ("#F2B65A", "Seam glow")])

html = f"""<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ALINA × CLAUDE — Фаза 1: дизайн персонажей</title>
<style>
:root {{ --navy:#1C2B48; --ink:#2E211A; --cream:#FBF5EC; --card:#FFFDF9; --gold:#BC6620; --orange:#E8743B; --muted:#7A6A5E; --line:#EADCCB; }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--cream); color:var(--ink); font:16px/1.55 Inter, "Segoe UI", system-ui, sans-serif; }}
header {{ background:var(--navy); color:#FBF1E3; padding:48px 6vw 40px; }}
header .kicker {{ letter-spacing:.18em; text-transform:uppercase; font-size:13px; color:#F2B65A; }}
header h1 {{ margin:.25em 0 .2em; font-size:clamp(30px,4.4vw,54px); line-height:1.1; }}
header p {{ max-width:880px; color:#D9CFC2; margin:.4em 0 0; }}
.chips {{ display:flex; gap:10px; flex-wrap:wrap; margin-top:20px; }}
.chip {{ border:1px solid #4A5A7C; border-radius:999px; padding:5px 14px; font-size:13px; }}
.chip.ok {{ border-color:#7FB47F; color:#BFE3BF; }} .chip.wait {{ border-color:#E7B25B; color:#F4D29B; }}
main {{ padding:0 6vw 80px; max-width:1500px; margin:0 auto; }}
section {{ margin-top:64px; }}
h2 {{ font-size:32px; margin:0 0 6px; color:var(--navy); }}
h2 small {{ font-size:16px; color:var(--muted); font-weight:500; margin-left:10px; }}
h3 {{ font-size:19px; margin:0 0 10px; color:var(--navy); }}
.lead {{ color:var(--muted); max-width:900px; margin:0 0 22px; }}
.row {{ display:grid; gap:20px; }}
.r2 {{ grid-template-columns: 1fr 1.35fr; }} .r3 {{ grid-template-columns: repeat(3,1fr); }}
@media (max-width:900px) {{ .r2,.r3 {{ grid-template-columns:1fr; }} }}
figure {{ margin:0; background:var(--card); border:1px solid var(--line); border-radius:16px; overflow:hidden; }}
figure img {{ width:100%; display:block; }}
figcaption {{ padding:10px 14px 12px; font-size:14px; color:var(--muted); }}
figcaption b {{ color:var(--ink); }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:16px; padding:20px 22px; }}
.specs {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(300px,1fr)); gap:18px; margin-top:20px; }}
.card ul {{ margin:0; padding-left:18px; }} .card li {{ margin:3px 0; }}
.dna {{ background:#FFF3E4; border-left:4px solid var(--gold); }}
.pal {{ display:flex; gap:14px; flex-wrap:wrap; }}
.sw {{ display:flex; flex-direction:column; align-items:center; font-size:12px; }}
.sw span {{ width:54px; height:54px; border-radius:50%; border:1px solid var(--line); }}
.sw b {{ margin-top:5px; }} .sw i {{ color:var(--muted); font-style:normal; }}
.pending {{ border:2px dashed #E1C08F; background:#FFF8EC; border-radius:16px; padding:18px 22px; }}
table {{ border-collapse:collapse; width:100%; font-size:14px; }}
td,th {{ border-bottom:1px solid var(--line); padding:7px 8px; text-align:left; vertical-align:top; }}
th {{ color:var(--navy); }}
.q li {{ margin:8px 0; }}
.tag {{ display:inline-block; font-size:12px; padding:2px 9px; border-radius:999px; background:#EFE4D6; color:var(--ink); margin-right:6px; }}
.tag.ai {{ background:#E7ECF7; }} .tag.b3d {{ background:#FBE2D2; }}
footer {{ margin-top:70px; color:var(--muted); font-size:13px; }}
</style></head><body>
<header>
  <div class="kicker">Alina × Claude — My AI Creative Team · анимационный диалоговый фильм</div>
  <h1>Фаза 1 · Дизайн персонажей<br>на утверждение</h1>
  <p>Ваши 2D-листы переведены в премиальный 3D-стиль. Ниже — утверждаемые «якорные» образы, разворот и эмоции Claude, спецификации и правила консистентности.
  Сториборд не начинаем, пока вы не утвердите дизайн.</p>
  <div class="chips">
    <span class="chip ok">✓ Алина — 3D-якорь</span><span class="chip ok">✓ Claude — 3D-якорь</span>
    <span class="chip ok">✓ Claude — разворот, 8 эмоций, 9 визем (3D-модель)</span>
    <span class="chip wait">◷ Алина — разворот и эмоции: промпты готовы, нужны кредиты генерации</span>
    <span class="chip wait">◷ Общий кадр «Алина + Claude»: готов к запуску</span>
  </div>
</header>
<main>

<section id="alina">
  <h2>Алина <small>главная героиня · креативный режиссёр</small></h2>
  <p class="lead">Задача — сохранить узнаваемость из вашего листа (стрелки, родинки, волосы, клетчатая рубашка) и перевести образ в 3D уровня анимационного фильма.</p>
  <div class="row r2">
    <figure><img src="{img('references/crops/alina_face.png', 900)}"><figcaption><b>Было:</b> ваш 2D-референс</figcaption></figure>
    <figure><img src="{img('characters/alina/01_hero_3d.jpg', 1400)}"><figcaption><span class="tag ai">AI-рендер · Nano Banana 3</span><b>Стало:</b> 3D-якорь Алины — от него генерируются все будущие кадры</figcaption></figure>
  </div>
  <div class="specs">
    <div class="card"><h3>Внешность</h3><ul>
      <li>Стилизованные пропорции, ~6,5 головы; мягкий силуэт</li>
      <li>Мягкий овал лица, полные щёки, мягкий подбородок</li>
      <li>Крупные тёплые карие глаза, <b>тонкие стрелки</b></li>
      <li>Густые тёмно-каштановые брови дугой — главный «эмоциональный» инструмент</li>
      <li>Румянец, лёгкие веснушки, естественная текстура кожи</li>
      <li>Длинные волнистые каштановые волосы с карамельными прядями, полухвост с золотой заколкой-крабом</li>
    </ul></div>
    <div class="card"><h3>Костюм (на весь фильм)</h3><ul>
      <li>Оверсайз фланель в клетку: крем / беж / лавандово-серый, деревянные пуговицы, рукава подвёрнуты</li>
      <li>Белая футболка с V-вырезом</li>
      <li>Бежевые широкие брюки, чёрный ремень с серебряной пряжкой</li>
      <li>Белые кроссовки с оранжевым акцентом</li>
      <li>Серебряная цепочка с кулоном, жемчужные гвоздики, кремовые часы на левой руке</li>
    </ul></div>
    <div class="card dna"><h3>ДНК — не меняется никогда</h3><ul>
      <li>2 родинки над правым уголком верхней губы + 1 у носа на левой щеке</li>
      <li>Стрелки, цвет глаз, клетка рубашки, кулон, часы слева, заколка сзади</li>
    </ul><h3 style="margin-top:14px">Палитра</h3><div class="pal">{ALINA_PAL}</div></div>
    <div class="card"><h3>Характер и игра</h3><ul>
      <li>Креативная, амбициозная, эмоциональная, перфекционистка, иногда нетерпеливая</li>
      <li>Фирменная поза — подбородок на ладони, хитрая полуулыбка</li>
      <li>Нетерпение — стук пальцами/ручкой; «что-то не так» — прищур + наклон головы</li>
      <li>Голос: тёплый, живой, молодой, естественный русский</li>
    </ul></div>
  </div>
  <div class="pending" style="margin-top:20px">
    <h3>◷ Ожидает генерации: разворот (4 вида) и лист из 8 эмоций Алины</h3>
    Промпты написаны и подключены к утверждённому якорю на холсте ElevenLabs (узлы «ALINA 02», «ALINA 03»), но кредиты генерации закончились.
    Эмоции те же, что в вашем листе: Восторг · Размышляет · Сомневается · Смеётся · Удивление · Концентрация · Идея! · Правки… снова?!
  </div>
</section>

<section id="claude">
  <h2>Claude <small>AI-агент Алины · режиссёр-монтажёр с сарказмом</small></h2>
  <p class="lead">Сохраняем ваш образ (оранжевый куб, глаза-пилюли, пиксельный румянец, наушники, кружка) и добавляем премиальную отделку: soft-touch винил с подсветкой изнутри и светящийся шов как единственную «техно-деталь».</p>
  <div class="row r3">
    <figure><img src="{img('references/crops/claude_hero.png', 900)}"><figcaption><b>Было:</b> ваш 2D-референс</figcaption></figure>
    <figure><img src="{img('characters/claude/01_hero_3d.jpg', 1100)}"><figcaption><span class="tag ai">AI-рендер</span><b>Стало:</b> киношный 3D-якорь Claude</figcaption></figure>
    <figure><img src="{img('characters/claude/renders/claude_model_neutral.jpg', 1100)}"><figcaption><span class="tag b3d">Настоящая 3D-модель · Blender</span>Та же модель используется для разворота, эмоций и визем</figcaption></figure>
  </div>
  <figure style="margin-top:20px"><img src="{img('characters/claude/renders/claude_turnaround.jpg', 2200)}"><figcaption><span class="tag b3d">3D-модель</span><b>Разворот:</b> спереди · 3/4 · профиль · сзади</figcaption></figure>
  <figure style="margin-top:20px"><img src="{img('characters/claude/renders/claude_expressions.jpg', 2000)}"><figcaption><span class="tag b3d">3D-модель</span><b>8 эмоций</b> из вашего листа — один и тот же персонаж в каждом кадре</figcaption></figure>
  <div class="specs">
    <div class="card"><h3>Форма</h3><ul>
      <li>Тело = голова: мягкий скруглённый куб, Ш 2 : Г 1,7 : В 2</li>
      <li>Две короткие ноги-блоки, руки-«варежки» с большим пальцем</li>
      <li>Рост ~30–35 см — «размером с термокружку», живёт на столе</li>
    </ul></div>
    <div class="card"><h3>Лицо = «дисплей под поверхностью»</h3><ul>
      <li>Глаза-пилюли эспрессо меняют форму: ^ ^ · &gt; &lt; · звёзды · линии</li>
      <li>Без зрачков, носа и бровей — эмоции формой глаз, рта и телом</li>
      <li>Пиксельный румянец: 2 квадратика на щеку</li>
      <li>Squash &amp; stretch: сплющивается от смеха, вытягивается от удивления</li>
    </ul></div>
    <div class="card dna"><h3>ДНК — не меняется никогда</h3><ul>
      <li>Цвет корпуса, светящийся шов, наушники с оранжевыми «искрами»</li>
      <li>Реквизит: белая кружка с «искрой», пиксельное облачко мысли, пиксельные очки для сарказма</li>
    </ul><h3 style="margin-top:14px">Палитра</h3><div class="pal">{CLAUDE_PAL}</div></div>
    <div class="card"><h3>Характер и игра</h3><ul>
      <li>Умный, спокойный, терпеливый (почти всегда), остроумный, слегка саркастичный</li>
      <li>Комедия через паузы: каменное лицо → медленный взгляд в камеру; глоток кофе перед колкостью</li>
      <li>Когда слушает — моргает и покачивается, никогда не «замирает»</li>
      <li>Голос: спокойный, интеллигентный, уверенный, с лёгкой иронией</li>
    </ul></div>
  </div>
  <figure style="margin-top:20px"><img src="{img('characters/claude/renders/claude_visemes.jpg', 2000)}"><figcaption><span class="tag b3d">3D-модель</span><b>Виземы для lip-sync</b> по русским группам звуков. Рот Claude будет двигаться строго по фонемам озвучки, а не случайно.</figcaption></figure>
</section>

<section id="together">
  <h2>Вместе <small>масштаб и химия</small></h2>
  <div class="row r2">
    <figure><img src="{img('references/user_original/alina_x_claude_2d.png', 1200)}"><figcaption><b>Ваш референс сцены.</b> Claude стоит на стопке книг — его макушка на уровне плеча сидящей Алины.</figcaption></figure>
    <div class="pending"><h3>◷ 3D-кадр «Алина + Claude в студии»</h3>
      Промпт готов и подключён к обоим якорям (узел «DUO 04»): студия в сумерках, navy-стены, неоновая хлопушка, монитор с таймлайном,
      Claude на книгах с кружкой делает остроумное замечание, Алина смеётся с подбородком на ладони. Запустим сразу после пополнения кредитов.
      <h3 style="margin-top:16px">Динамика дуэта</h3>
      <ul><li>Друзья-коллеги: она — идеи и эмоции, он — система и ирония</li>
      <li>Она удивляет его просьбами; он отвечает колкостью, но всегда делает</li>
      <li>Реакции слушающего персонажа обязательны в каждом кадре</li></ul>
    </div>
  </div>
</section>

<section id="approve">
  <h2>Что нужно от вас</h2>
  <div class="card q"><ol>
    <li><b>Алина:</b> узнаёте себя? В 3D лицо получилось немного уже, чем в 2D — сделать щёки круглее, а черты мягче?</li>
    <li><b>Claude:</b> оставляем «премиальный оранжевый куб» как в вашем листе, или нужен вариант более футуристичный и элегантный (например, с парящей подсветкой и стеклянной «маской» лица)?</li>
    <li><b>Детали:</b> наушники всегда на голове или снимаются в некоторых сценах? Голос Claude — мужской, как подразумевает лист («Удивлён», «Устал»)?</li>
    <li><b>Генерация:</b> как продолжаем — пополнить кредиты ElevenLabs (на оставшиеся 3 листа нужно ≈2 000 кредитов) или разрешить работу через fal.ai?</li>
  </ol></div>
</section>

<section id="pipeline">
  <h2>Как будем делать фильм <small>честно о технологиях</small></h2>
  <div class="card"><table>
    <tr><th>Этап</th><th>Инструмент</th><th>Зачем</th></tr>
    <tr><td>Кадры-якоря и раскадровка</td><td>Nano Banana 3 (ElevenLabs / fal.ai)</td><td>Лучшее удержание персонажа по референсам</td></tr>
    <tr><td>Анимация сцен</td><td>Image-to-video: Kling / Veo 3.1 / Seedance с якорями</td><td>Движение камеры, жесты, волосы; клипы по 5–10 с</td></tr>
    <tr><td>Голоса (RU)</td><td>ElevenLabs v3 — два отдельных голоса</td><td>Естественное русское произношение и эмоции; альтернативы проверим на пробах</td></tr>
    <tr><td>Lip-sync Алины</td><td>Специализированная lip-sync-модель по готовому клипу</td><td>Губы по реальным словам</td></tr>
    <tr><td>Lip-sync Claude</td><td>Своя 3D-модель + виземы по таймкодам озвучки</td><td>Точная артикуляция без «случайного рта»</td></tr>
    <tr><td>Монтаж, звук, цвет</td><td>ffmpeg-пайплайн / DaVinci Resolve</td><td>Склейки, speed ramp, музыка, SFX, цветокоррекция</td></tr>
  </table>
  <p style="margin:12px 0 0;color:var(--muted)">Важно: «3D» Алины — это AI-рендер в 3D-стиле, а не риг-модель. Claude — настоящая 3D-модель, плюс AI-рендер для киношных кадров.</p></div>
</section>

<footer>Файлы: characters/CHARACTER_BIBLE.md · characters/prompts/ · characters/claude/blender/claude_rig.py · холст ElevenLabs «Alina × Claude — Phase 1 Characters».</footer>
</main></body></html>
"""

out = os.path.join(ROOT, "phase1_board.html")
open(out, "w", encoding="utf-8").write(html)
print("wrote", out, os.path.getsize(out) // 1024, "KB")
