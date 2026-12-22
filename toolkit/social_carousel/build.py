import json,os,glob
P={os.path.basename(f)[:-4] if f.endswith('.png') else os.path.basename(f)[:-4]:os.path.basename(f) for f in glob.glob('photos/*')}
HANDLE=os.environ['HANDLE']; BRAND=os.environ['BRAND']
T={'kz':dict(
 c1=['AI','ФОТОСЕССИЯ','Сенің жаңа образың. Шексіз мүмкіндіктер.','Қысқы және жаңа жылдық топтама'],
 c2=['Фотостудиясыз.','Фотографсыз.','Кез келген образда.','Өзіңнің фотоларың арқылы ерекше AI фотосессияға ие бол.'],
 c3='Қар, жұмсақ жарық және сенің образың',c4='Жаңа жылдық ертегінің ішінде',c5='Екеуіңнің қысқы хикаяларың',
 c6='Бірге өткен жылы сәттер',c7='Салқын қыс. Сенімді көзқарас.',
 c8=['Неге AI фотосессия?','Армандаған образың енді қолжетімді.','Фотостудияға барудың қажеті жоқ','Киім мен локация іздемейсің','Түрлі стильдер мен образдарды таңдай аласың','Бет-бейнең барынша сақталады','Барлығы онлайн форматта'],
 c9=['Қалай тапсырыс беруге болады?','Барлығы оңай','Маған жеке фотоларыңды жібер','Қалаған фотосессия стилін таңда','Дайын ерекше фотосуреттеріңді ал'],
 c10=['Келесі әдемі кадрдың','кейіпкері сен бол!','AI фотосессияға тапсырыс қабылдаймын.','Direct-ке «ФОТО» деп жаз'],
 s1=['Қысқы ертегі','сенің кадрыңда','AI фотосессия. Студиясыз, фотографсыз.'],
 s2=['Менің жұмыстарым','Әр кадр — жаңа образ'],
 s3=['Неге AI фотосессия?','Студия қажет емес','Киім мен локация іздемейсің','Стильді өзің таңдайсың','Бет-бейнең барынша сақталады','Барлығы онлайн'],
 s4=['Тапсырыс беру','үш қадам ғана','Фотоларыңды жібер','Стильді таңда','Дайын кадрларыңды ал'],
 s5=['Келесі кадрда —','сен!','AI фотосессияға тапсырыс қабылдаймын','Direct-ке «ФОТО» деп жаз']),
'ru':dict(
 c1=['AI','ФОТОСЕССИЯ','Твой новый образ. Безграничные возможности.','Зимняя и новогодняя коллекция'],
 c2=['Без фотостудии.','Без фотографа.','В любом образе.','Получи уникальную AI-фотосессию по своим обычным фото.'],
 c3='Снег, мягкий свет и твой образ',c4='Внутри новогодней сказки',c5='Ваша зимняя история на двоих',
 c6='Тёплые моменты вместе',c7='Холодная зима. Уверенный взгляд.',
 c8=['Почему AI-фотосессия?','Образ мечты теперь доступен.','Не нужно ехать в фотостудию','Не нужно искать одежду и локацию','Можно выбрать разные стили и образы','Черты лица максимально сохраняются','Всё проходит онлайн'],
 c9=['Как сделать заказ?','Всё просто','Отправь мне свои личные фото','Выбери желаемый стиль фотосессии','Получи готовые уникальные кадры'],
 c10=['Героем следующего','красивого кадра будешь ты!','Принимаю заказы на AI-фотосессии.','Напиши «ФОТО» в Direct'],
 s1=['Зимняя сказка','в твоём кадре','AI-фотосессия. Без студии и фотографа.'],
 s2=['Мои работы','Каждый кадр — новый образ'],
 s3=['Почему AI-фотосессия?','Студия не нужна','Не нужно искать одежду и локацию','Стиль выбираешь ты','Черты лица максимально сохраняются','Всё онлайн'],
 s4=['Как заказать','всего три шага','Отправь свои фото','Выбери стиль','Получи готовые кадры'],
 s5=['В следующем кадре —','ты!','Принимаю заказы на AI-фотосессии','Напиши «ФОТО» в Direct'])}
def px(**k): return ';'.join(f'{a}:{b}px' for a,b in k.items())
def ph(i,x,y,w,h,pos='50% 50%',c=''):
    return f'<div class="ph {c}" data-src="{P[i]}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px"><img src="photos/{P[i]}" style="object-position:{pos}"></div>'
def t(s,x,y,w,cls='',size=None,fit=False,st=''):
    f=f'font-size:{size}px;' if size else ''
    return f'<div class="t {cls}" {"data-fit" if fit else ""} style="left:{x}px;top:{y}px;width:{w}px;{f}{st}"><span>{s}</span></div>'
def box(x,y,w,h,bg,c=''): return f'<div class="b {c}" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;background:{bg}"></div>'
def heart(x,y,s,dark): # қара жүрек; қара фонда жұқа шампань жиек
    return f'<svg class="b" style="left:{x}px;top:{y}px" width="{s}" height="{s}" viewBox="-1 -1 26 26"><path d="M12 21.5C5.2 16.2 1.5 12.5 1.5 8.1 1.5 4.9 4 2.8 6.8 2.8c2.1 0 4 1.1 5.2 3.2 1.2-2.1 3.1-3.2 5.2-3.2 2.8 0 5.3 2.1 5.3 5.3 0 4.4-3.7 8.1-10.5 13.4z" fill="#0c0a09" stroke="{"#d9bd87" if dark else "#0c0a09"}" stroke-width="1.5"/></svg>'
def brand(x,y,dark,size=26):
    w=round(size*9.0)
    return t(BRAND,x,y,w+10,'sans '+('milk' if dark else 'ink'),size,st='letter-spacing:.16em;font-weight:500;white-space:nowrap')+heart(x+w+4,y-1,size+8,dark)
def arrow(x,y,col): return f'<svg class="b" style="left:{x}px;top:{y}px" width="84" height="24" viewBox="0 0 84 24" fill="none" stroke="{col}" stroke-width="2"><path d="M0 12h81M71 3l10 9-10 9"/></svg>'
G='#c9a86a'; D={}
def page(k,bg,h,body): D[k]=(bg,h,body)
def make(lang):
    L=T[lang]; k=lang; W='white-space:nowrap;'
    # 1 cover
    page(f'{k}_c01','#120c0b',1350, ph('D500D502',0,0,1080,1350,'50% 0%')+box(0,640,1080,710,'linear-gradient(180deg,rgba(18,8,8,0),rgba(18,8,8,.62) 42%,rgba(14,7,7,.93))')
      +box(0,0,1080,190,'linear-gradient(180deg,rgba(10,6,6,.6),rgba(10,6,6,0))')+brand(72,66,1)
      +t(L['c1'][0],72,838,300,'serif it gold',150,st='line-height:1;')+t(L['c1'][1],68,962,944,'serif milk',None,True,'font-weight:500;line-height:1;')
      +t(L['c1'][2],72,1140,936,'serif milk',46,st='line-height:1.15;')+box(72,1222,936,1,'rgba(217,189,135,.6)')+t(L['c1'][3],72,1246,780,'sans cream',27)+arrow(924,1250,'#d9bd87'))
    # 2 intro
    a=L['c2']
    page(f'{k}_c02','#f3ece1',1350, ph('AA0F635C',400,0,680,1000,'50% 62%')+ph('1FF7F6B8',72,470,412,515,'50% 40%','bd milkb')
      +brand(72,72,0,20)+t('AI',66,150,320,'serif it goldd',250,st='line-height:.9;')
      +t(a[0],72,1040,560,'serif ink',64,st='line-height:1.08;'+W)+t(a[1],72,1112,560,'serif ink',64,st='line-height:1.08;'+W)+t(a[2],72,1184,600,'serif it goldd',64,st='line-height:1.08;'+W)
      +box(664,1056,1,200,'#b99a63')+t(a[3],692,1050,340,'sans ink',29,st='line-height:1.42;'))
    # 3 winter
    page(f'{k}_c03','#efe7da',1350, ph('A039C6FB',0,0,790,1350,'46% 0%')+ph('8890E6C0',630,72,276,366,'60% 30%','bd creamb')+ph('E453017E',630,912,276,366,'50% 15%','bd creamb')
      +'<div class="v" style="left:926px;top:72px;height:1206px"><span class="t vt serif ink" style="font-size:108px">WINTER WONDERLAND</span></div>')
    # 4 christmas
    page(f'{k}_c04','#4a0d16',1350, ph('EF017FCA',72,72,600,968,'33% 50%')+ph('92469148',700,72,308,410,'48% 30%')+ph('A5912D8C',700,510,308,530,'50% 30%')
      +t('CHRISTMAS MAGIC',68,1078,944,'serif milk',None,True,'font-weight:500;line-height:1;')+box(72,1216,936,1,'rgba(217,189,135,.6)')+t(L['c4'],72,1240,780,'sans cream',29)+arrow(924,1246,'#d9bd87'))
    # 5 love
    page(f'{k}_c05','#f7f2ea',1350, ph('B6C3E191',0,0,700,875,'50% 50%')+ph('8065DDDE',738,428,270,337,'50% 50%')+ph('1396C550',524,800,494,488,'50% 60%','bd milkw')
      +t('Love',724,96,330,'serif it ink',178,st='line-height:1;'+W)+t('Story',60,930,450,'serif it ink',212,st='line-height:1;'+W)
      +t(L['c5'],72,1170,400,'sans ink',30,st='line-height:1.42;'))
    # 6 family
    page(f'{k}_c06','#d9c6ac',1350, t('FAMILY MOMENTS',68,66,560,'serif ink',94,st='line-height:.96;font-weight:500;')
      +ph('B87BDEB4',72,282,572,836,'60% 50%')+ph('4AF3E7EF',672,72,336,420,'50% 50%')+ph('C637AAFC',672,520,336,420,'50% 50%')+ph('8DAF8D32',672,968,336,310,'50% 6%')
      +t(L['c6'],72,1150,572,'serif it ink',58,st='line-height:1.1;'))
    # 7 men
    holes=''.join(box(x,y,16,22,'#efe7da','hole') for x in (62,320) for y in range(-8,1350,48))
    page(f'{k}_c07','#0d0b0a',1350, box(48,0,302,1350,'#1b1715')+holes+ph('M3',92,24,214,390)+ph('M5',92,438,214,390)+ph('M6',92,852,214,390)+ph('M1',92,1266,214,84,'50% 0%')
      +ph('43AB1D15',392,0,688,905,'60% 40%')+t('MEN’S',388,940,640,'serif milk',150,st='line-height:.95;font-weight:500;'+W)+t('EDITORIAL',388,1070,624,'serif it gold',None,True,'line-height:1;')
      +t(L['c7'],392,1236,620,'sans cream',29))
    # 8 why
    a=L['c8']; b=''
    for i,s in enumerate(a[2:]):
        y=600+i*132; b+=box(72,y,470,1,'rgba(217,189,135,.45)')+t(s,72,y+24,470,'sans milk',30,st='line-height:1.32;')
    page(f'{k}_c08','#1f130d',1350, ph('2422E27D',600,0,480,1350,'58% 50%')+t(a[0],72,76,480,'sans gold',28)+t(a[1],72,136,510,'serif milk',90,st='line-height:1.02;font-weight:500;')+b)
    # 9 how
    a=L['c9']; b=''
    for i,s in enumerate(a[2:]):
        x=72+i*324; b+=t(str(i+1),x,1000,200,'serif it goldd',130,st='line-height:.8;')+t(s,x,1120,314,'sans ink',28,st='line-height:1.38;')+box(x,1277,288,1,'#b99a63')
    page(f'{k}_c09','#f7f2ea',1350, ph('4B643CA9',0,0,1080,740,'50% 30%')+t(a[1],72,790,600,'sans goldd',30)+t(a[0],68,834,944,'serif ink',None,True,'font-weight:500;line-height:1.1;').replace('data-fit','data-fit data-max="104"')+b)
    # 10 cta
    a=L['c10']
    page(f'{k}_c10','#170d0a',1350, ph('D39EA2F8',0,0,1080,1350,'50% 50%')+box(0,560,1080,790,'linear-gradient(180deg,rgba(22,9,8,0),rgba(22,9,8,.74) 36%,rgba(18,8,7,.95))')
      +t(a[0],72,830,944,'serif milk',84,st='line-height:1.05;font-weight:500;'+W)+t(a[1],72,916,944,'serif it gold',84,st='line-height:1.05;'+W)
      +t(a[2],72,1030,936,'sans cream',30)+box(72,1096,560,88,'#f3ece1')+t(a[3],72,1119,560,'sans ink ctr',31,st='font-weight:600;')
      +t(HANDLE,72,1234,520,'sans milk',29)+brand(694,1235,1,24))
    # stories: қауіпсіз аймақ 250..1580
    a=L['s1']
    page(f'{k}_s1','#141010',1920, ph('F9E52222',0,0,1080,1920)+box(0,900,1080,1020,'linear-gradient(180deg,rgba(20,14,12,0),rgba(20,14,12,.78) 34%,rgba(20,14,12,.88))')
      +box(0,0,1080,420,'linear-gradient(180deg,rgba(20,14,12,.8),rgba(20,14,12,0))')+brand(80,1100,1)+t(a[0],76,1168,928,'serif milk',128,st='line-height:1;font-weight:500;'+W)+t(a[1],76,1294,928,'serif it gold',116,st='line-height:1;'+W)
      +t(a[2],80,1450,900,'sans cream',34)+t(HANDLE,80,1516,900,'sans milk',32))
    a=L['s2']
    page(f'{k}_s2','#f3ece1',1920, t(a[0],76,256,928,'serif ink',None,True,'line-height:1.05;font-weight:500;').replace('data-fit','data-fit data-max="138"')+t(a[1],80,420,900,'sans goldd',34)
      +ph('2AE60325',80,490,540,640,'50% 40%')+ph('1572F2FB',644,490,356,440,'45% 30%')+ph('D3B4F3C5',644,954,356,440,'50% 30%')+ph('37EFCFFD',80,1154,264,400,'52% 50%')+ph('550A207B',368,1154,252,400,'45% 30%')
      +brand(644,1440,0,24)+t(HANDLE,644,1494,420,'sans ink',29))
    a=L['s3']; b=''
    for i,s in enumerate(a[1:]):
        y=1010+i*108; b+=box(80,y,920,1,'rgba(217,189,135,.45)')+t(s,80,y+30,920,'sans milk',37)
    page(f'{k}_s3','#1f130d',1920, ph('788DD886',0,0,1080,850,'50% 12%')+box(0,600,1080,254,'linear-gradient(180deg,rgba(31,19,13,0),#1f130d)')+t(a[0],76,846,928,'serif milk',None,True,'line-height:1.1;font-weight:500;')+b)
    a=L['s4']
    page(f'{k}_s4','#f7f2ea',1920, t(a[0],76,258,928,'serif ink',128,st='line-height:1;font-weight:500;'+W)+t(a[1],80,392,900,'serif it goldd',84,st='line-height:1;'+W)
      +box(80,520,920,1,'#b99a63')+t('1',76,560,140,'serif it goldd',170,st='line-height:.8;')+t(a[2],240,592,760,'sans ink',44,st='font-weight:500;')
      +box(80,730,920,1,'#b99a63')+t('2',76,770,140,'serif it goldd',170,st='line-height:.8;')+t(a[3],240,774,760,'sans ink',44,st='font-weight:500;')
      +ph('4AF3E7EF',240,860,240,300,'50% 50%')+ph('2B3A6370',500,860,240,300,'50% 50%')+ph('43AB1D15',760,860,240,300,'62% 30%')
      +box(80,1200,920,1,'#b99a63')+t('3',76,1240,140,'serif it goldd',170,st='line-height:.8;')+t(a[4],240,1272,760,'sans ink',44,st='font-weight:500;')
      +box(80,1410,920,1,'#b99a63')+brand(80,1462,0,26)+t(HANDLE,80,1520,900,'sans ink',32))
    a=L['s5']
    page(f'{k}_s5','#120c0b',1920, ph('D500D502',0,0,1080,1920)+box(0,820,1080,1100,'linear-gradient(180deg,rgba(18,8,8,0),rgba(18,8,8,.7) 38%,rgba(14,7,7,.92))')
      +t(a[0],76,1050,928,'serif milk',104,st='line-height:1;font-weight:500;'+W)+t(a[1],76,1150,928,'serif it gold',150,st='line-height:1;'+W)
      +t(a[2],80,1330,920,'sans cream',35)+box(80,1410,920,110,'#f3ece1')+t(a[3],80,1440,920,'sans ink ctr',38,st='font-weight:600;')+t(HANDLE,80,1534,920,'sans milk ctr',32))
make('kz'); make('ru')
IC={'PORTFOLIO':'<rect x="6" y="14" width="26" height="36"/><path d="M32 18l22 5-7 31-15-4M11 42l8-11 8 11"/><circle cx="24" cy="22" r="2.6"/>',
'AI PHOTO':'<path d="M8 20h11l4-7h18l4 7h11v31H8z"/><path d="M32 23c1.4 7.6 3.900 10.100 11.500 11.500C35.900 35.900 33.400 38.400 32 46c-1.400-7.600-3.900-10.100-11.500-11.500C28.100 33.100 30.600 30.600 32 23z"/>',
'LOVE STORY':'<path d="M25 47C13 38 7 32 7 24.500 7 19 11 15.500 15.700 15.500c3.700 0 7 2 9.300 5.700 2.300-3.700 5.600-5.700 9.300-5.700C39 15.500 43 19 43 24.500 43 32 37 38 25 47z"/><path d="M46 27c1.300-1 2.800-1.500 4.400-1.500 3.700 0 6.900 2.800 6.900 7.200C57.300 38.500 52.500 43.300 43 50.500c-3.300-2.500-6-4.700-8-6.700"/>',
'WINTER':'<path d="M32 7v50M10.300 19.500l43.400 25M53.700 19.500l-43.400 25M25 11l7 6 7-6M25 53l7-6 7 6M10.500 28.500l8.700-3.300-1.500-9.200M53.500 35.500l-8.700 3.300 1.500 9.200M53.500 28.500l-8.700-3.300 1.500-9.200M10.500 35.500l8.700 3.300-1.500 9.200"/>',
'PRICE':'<path d="M33 9h20v20L29 54 9 33z"/><circle cx="44.500" cy="18" r="3.400"/><path d="M22 33l9 9M27 28l9 9"/>',
'ORDER':'<path d="M55 9L8 27l18 8 8 19z"/><path d="M55 9L26 35"/>'}
for i,(n,s) in enumerate(IC.items()):
    page(f'h{i+1}_{n.replace(" ","-")}','#17100c',1920, box(250,670,580,580,'transparent','ring')+f'<svg class="b" style="left:385px;top:805px" width="310" height="310" viewBox="0 0 64 64" fill="none" stroke="#e3cb9b" stroke-width="1.500" stroke-linejoin="round" stroke-linecap="round">{s}</svg>'+t(n,90,1400,900,'serif milk ctr',74,st='letter-spacing:.06em;'))
face=''
for fam,name,ws in (('cormorant-garamond','Cormorant Garamond',[('500','normal'),('500','italic')]),('montserrat','Montserrat',[('400','normal'),('500','normal'),('600','normal')])):
    for w,s in ws:
        for sub,r in (('cyrillic-ext','U+0460-052F,U+1C80-1C8A,U+20B4'),('cyrillic','U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116'),('latin','U+0000-00FF,U+2000-206F')):
            face+=f"@font-face{{font-family:'{name}';font-weight:{w};font-style:{s};src:url(fonts/{fam}-{sub}-{w}-{s}.woff2);unicode-range:{r}}}"
css=face+'''
*{box-sizing:border-box;margin:0}body{background:#2a2522;font-family:Montserrat}
.page{position:relative;width:1080px;overflow:hidden;margin:0 0 40px}
.ph,.b,.t,.v{position:absolute}.t{text-wrap:balance}.ph{overflow:hidden}.ph img{width:100%;height:100%;object-fit:cover;display:block}
.bd{border:10px solid}.milkb{border-color:#f3ece1}.creamb{border-color:#efe7da}.milkw{border-color:#f7f2ea}
.hole{border-radius:4px}.ring{border:2px solid rgba(217,189,135,.55);border-radius:50%}
.serif{font-feature-settings:'lnum' 1;font-family:'Cormorant Garamond',serif;font-weight:500}.sans{font-family:Montserrat,sans-serif;font-weight:400;line-height:1.3}
.it{font-style:italic}.milk{color:#f7f2ea}.cream{color:#e9dcc7}.ink{color:#1c130e}.gold{color:#dcc08a}.goldd{color:#8c6a34}.ctr{text-align:center}
.v .vt{writing-mode:vertical-rl;white-space:nowrap;line-height:1;position:static;display:block;height:100%}
'''
js='''document.fonts.ready.then(()=>{for(const e of document.querySelectorAll('[data-fit]')){const s=e.firstChild;e.style.whiteSpace='nowrap';e.style.fontSize='100px';e.style.fontSize=Math.min(+(e.dataset.max||170),Math.floor(100*e.clientWidth/s.getBoundingClientRect().width*10)/10)+'px'}document.body.dataset.ok=1})'''
html='<!DOCTYPE html><html><head><meta charset="utf-8"><title>editable</title><style>'+css+'</style></head><body>'+''.join(f'<section class="page" id="{k}" style="height:{h}px;background:{bg}">{b}</section>' for k,(bg,h,b) in D.items())+f'<script>{js}</script></body></html>'
open('design.html','w').write(html)
