"""Builds the 13-slide studio catalogue. usage: build.py <art_dir> <fontsource_dir> <out_dir>  -> catalog.html (self-contained)"""
import sys,os,base64,io,html
from PIL import Image
from catalog import *
art,fonts,out=sys.argv[1:4]
b64=lambda b: base64.b64encode(b).decode()
def face(fam,pkg,sub,w,rng): 
    return "@font-face{font-family:'%s';font-weight:%d;src:url(data:font/woff2;base64,%s) format('woff2');unicode-range:%s}"%(fam,w,b64(open(f"{fonts}/{pkg}/files/{pkg}-{sub}-{w}-normal.woff2",'rb').read()),rng)
R={'latin':'U+0000-00FF,U+2013-2014,U+2019,U+201C-201D','cyrillic':'U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116','cyrillic-ext':'U+0460-048F,U+0492-04AF,U+04B2-052F,U+20B8'}
css="".join(face('Unbounded','unbounded',s,w,R[s]) for w in(200,300,400) for s in R if s!='cyrillic')
css+="".join(face('Prata','prata',s,400,R[s]) for s in R)+"".join(face('Onest','onest',s,w,R[s]) for w in(400,500) for s in R)
def img(n,cls=''):
    p=f"{art}/{n}.png"; im=Image.open(p); im=im.crop(im.getbbox()); f=io.BytesIO(); im.save(f,'WEBP',quality=93,method=5)
    return f'<img class="art {cls or n}" alt="" src="data:image/webp;base64,{b64(f.getvalue())}">'
e=html.escape
num=lambda p:f"{p:,}".replace(",","\u00a0")
unit=lambda f:'<span class="u">₸-ден бастап</span>' if f else '<span class="u">₸</span>'
def rows(L,cls=''):
    return f'<ul class="rows {cls}">'+"".join(f'<li><span class="n">{e(n)}{f"<i>{c}</i>" if c else ""}</span><span class="p">{num(p)}</span>{unit(f)}</li>' for n,c,p,f in L)+'</ul>'
HEART='<svg class="h" viewBox="0 0 24 22" aria-hidden="true"><path d="M12 21.5C5 15.6 1 11.900 1 7.200 1 3.700 3.700 1 7 1c2 0 3.900 1 5 2.600C13.100 2 15 1 17 1c3.300 0 6 2.700 6 6.200 0 4.700-4 8.400-11 14.300z" fill="currentColor"/></svg>'
HEAD=f'<header><span>ALINA AI LAB {HEART}</span><span>@kenesbaialina_2121</span></header>'
FROM='«Бастап» — ең төменгі баға. Соңғы құны тапсырысқа қарай нақтыланады.'
S=[]
def sec(name,cls,body): S.append(f'<section class="s {cls}" id="s{len(S)+1}" data-name="{name}">{body}</section>')
SLUG=dict(camera='ai-cinema',bunny='animation',series='ai-series',clapper='mini-film',love='love-story',figure='3d-characters',bottle='commercial-video')
def main(name,title,sub,desc,body,foot=FROM):
    sec(SLUG[name],'black main',f'{HEAD}{img("g_"+name,name)}<div class="tx"><h2>{title}</h2><p class="sub">{sub}</p>{f"<p class=desc>{desc}</p>" if desc else ""}</div>{body}<footer>{foot}</footer>')
def extra(name,sub,art_,body,foot=FROM):
    sec(name,'milk extra',f'{HEAD}{img(art_)}<h2>Қосымша қызметтер</h2><p class="sub">{sub}</p>{body}<footer>{foot}</footer>')
sec('cover','black cover',f'''{img('g_cover','heart')}<h1>ALINA AI LAB</h1><p class="pl">PRICE LIST</p><p class="min">AI шығармашылық студиясы<br><span>@kenesbaialina_2121</span></p>''')
main('camera','AI CINEMA','AI кино және видео','Кинолық кадр, жарық және көңіл күй:<br>идеяңызды экрандағы көрініске айналдырамыз.',rows(CINEMA))
main('bunny','ANIMATION','AI мультфильмдер мен анимациялар','Өз кейіпкері мен оқиғасы бар мультфильм<br>немесе қозғалысқа түскен сүйікті фотоңыз.',rows(ANIMATION))
main('series','AI SERIES','AI сериалдар','Бірнеше сериядан тұратын тұтас оқиға:<br>ортақ кейіпкерлер, ортақ әлем.','<div class="quote"><b>Бағасы жеке есептеледі</b><p>Серия саны, ұзақтығы және сценарийіне қарай</p></div>','Идеяңызды Direct-ке жазыңыз, құнын бірге нақтылаймыз.')
main('clapper','MINI FILM','Кинематографиялық мини-фильмдер','Басы мен соңы бар қысқа кино:<br>жеке оқиғаңызға немесе компанияңызға арналған.',rows(MINIFILM))
main('love','LOVE STORY','Махаббат хикаяңыз туралы фильм','Танысқан сәттен бүгінге дейін:<br>екеуіңіздің оқиғаңыз кино тілінде.',rows(LOVE,'one'))
main('figure','CHARACTERS','Авторлық 3D-персонаждар','Өзіңізге, балаңызға немесе брендіңізге<br>арнайы ойлап табылған кейіпкер.',rows(CHARACTERS))
main('bottle','COMMERCIAL','Жарнамалық AI видеолар','',rows(COMMERCIAL))
tn,tt=PHOTO_TIERS
tiers=f'<div class="tiers"><b>{tn}</b><div>'+"".join(f'<p><span>{c}</span><strong>{num(p)} <small>₸</small></strong></p>' for c,p in tt)+'</div></div>'
extra('photo','Фотосессия','lens',tiers+rows(PHOTO))
extra('design','Дизайн, шақырту, стикерлер','glyph',rows(DESIGN))
soon=f'<div class="soon"><h3>Жақында</h3><p>Дайындалып жатыр. Қазір тек алдын ала сұраныс қабылдаймыз.</p>{rows(BUSINESS_SOON)}</div>'
extra('automation','Автоматтандыру','network',rows(BUSINESS)+soon)
extra('digital-shop','Цифрлық өнімдер','bag',rows(SHOP))
packs='<div class="packs">'+"".join(f'<div><h3>{n}</h3><p>{c}</p><strong>{num(p)} <small>₸</small></strong></div>' for n,c,p in COMBO)+'</div>'
order='''<div class="order"><p class="t">50% алдын ала төлем, бір шағын түзету тегін.<br>Шұғыл тапсырыс +30%, мүмкіндігі<br>алдын ала нақтыланады.</p><p class="c"><span>Тапсырыс беру</span><b>Instagram @kenesbaialina_2121</b><b>Telegram @alina_ai_labb</b></p></div>'''
sec('combo-packages','black combo8',f'{HEAD}<h2>COMBO<br>PACKAGES</h2><p class="sub">Тиімді жинақтар</p>{img("combo")}{packs}{order}')
css+=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'style.css')).read()
open(f"{out}/catalog.html",'w').write(f'<!DOCTYPE html><html lang="kk"><head><meta charset="utf-8"><meta name="viewport" content="width=1080"><title>ALINA AI LAB — AI шығармашылық студиясы</title><style>{css}</style></head><body>\n'+"\n".join(S)+'\n</body></html>')
