"""Edit decision list. Times in seconds (timeline). Source crops in source px: (cx, cy, H) -> W=H*9/16.
ls: lip-sync spec (speaker line, geometry key or explicit)."""
LINE_START={'N01':0.15,'D01':7.80,'N02':16.05,'M01':21.20,'D06':26.10,'M02':31.10,'D02':34.45,'N03':38.50,'D03':42.30,
 'D04':46.00,'N04':49.35,'D05':55.05,'N05':59.90,'M03':64.25,'G01':68.10,'H01':72.40,'S01':74.80,'N06':77.30,'N07':82.85}
END=90.6
A='18484f76-YkCmv'; B='f70b6976-EKkyG'; C='25449145-hB4L9'; D='5d579f52-8cF7D'; E='db5e4acc-TpG5Y'; F='afa15a2c-2XnIG'
G='865fba2d-ptL4v'; H='c029a913-TGgnM'; I='917e91db-yVqCB'; J='1d7e8449-pYUs4'; K='ebe45c40-sEpSh'
FULL384=(192,368,682.7); FULL416=(208,368,736)
def S(t0,t1,clip,src_in,src_out=None,speed=None,c0=None,c1=None,xfade=0,ls=None,name='',hold=None,note=''):
    if speed is None: speed=(src_out-src_in)/(t1-t0)
    return dict(t0=t0,t1=t1,clip=clip,src_in=src_in,speed=speed,c0=c0,c1=c1 or c0,xfade=xfade,ls=ls,name=name,hold=hold,note=note)
SHOTS=[
 S(0.00,2.40,F,3.85,5.65,c0=(176,560,330),c1=(176,556,300),name='01 hook: hot samsa tray + steam'),
 S(2.40,7.60,A,0.55,5.75,c0=FULL384,c1=(192,360,640),xfade=0.5,name='02 DIL daydreams of samsa'),
 S(7.60,11.60,B,0.0,4.0,c0=FULL384,c1=(196,352,630),name='03 DIL presents AL-BADR (D01a)',ls=dict(line='D01',geo='B')),
 S(11.60,15.75,C,0.0,4.15,c0=FULL384,c1=(198,340,620),name='04 DIL mixes mince (D01b)',ls=dict(line='D01',geo='C')),
 S(15.75,17.95,D,0.0,2.2,c0=FULL384,c1=(192,360,650),name='05 forming samsa'),
 S(17.95,19.35,D,2.9,4.3,c0=(192,456,560),c1=(192,456,540),name='06 hands CU (label cropped)'),
 S(19.35,21.15,E,0.3,2.1,c0=FULL384,name='07 tray into oven'),
 S(21.15,22.45,E,3.7,5.0,c0=FULL384,c1=(192,380,640),name='08 oven CU (M01 J-cut)'),
 S(22.45,26.00,F,2.45,4.25,c0=(235,330,440),c1=(235,322,400),name='09 MIL smells samsa (M01)',ls=dict(line='M01',geo='Fsniff')),
 S(26.00,28.40,F,2.6,3.8,c0=(112,252,400),c1=(112,250,372),name='10 DIL answers (D06)',ls=dict(line='D06',geo='Fdil2')),
 S(28.40,29.65,B,4.75,6.0,c0=FULL384,name='11 AL-BADR dough + mince insert'),
 S(29.65,31.00,F,6.6,8.0,c0=(190,575,320),c1=(190,575,300),name='12 samsa tray CU'),
 S(31.00,34.30,F,6.0,7.9,c0=(255,250,400),c1=(255,254,370),name='13 MIL praises (M02)',ls=dict(line='M02',geo='Fmil_open')),
 S(34.30,38.40,G,0.0,2.95,c0=FULL384,c1=(192,350,630),name='14 DIL serves gherkins (D02)',ls=dict(line='D02',geo='G')),
 S(38.40,40.95,G,3.0,3.98,c0=FULL384,c1=(192,372,640),name='15 NAVI gherkin jar CU'),
 S(40.95,42.25,G,4.0,4.45,c0=(233,400,535),c1=(233,400,520),name='16 gherkin into bowl'),
 S(42.25,43.45,G,4.5,5.25,c0=FULL384,name='17 NAVI cherry jam CU'),
 S(43.45,45.90,G,5.25,6.45,c0=FULL384,c1=(192,380,650),name='18 jam into glass bowl'),
 S(45.90,49.25,H,0.0,3.35,c0=FULL416,c1=(208,360,690),name='19 DIL pours compote (D04)',ls=dict(line='D04',geo='H')),
 S(49.25,52.35,H,3.5,5.15,c0=FULL416,c1=(208,368,680),name='20 VIT-VIT jar CU'),
 S(52.35,54.95,H,5.3,7.0,c0=FULL416,name='21 compote served, MIL watches'),
 S(54.95,58.10,I,0.0,3.0,c0=(175,300,470),c1=(170,295,440),name='22 DIL brews ELEGANT tea (D05)',ls=dict(line='D05',geo='I')),
 S(58.10,59.90,I,3.0,4.5,c0=FULL416,name='23 ELEGANT box CU'),
 S(59.90,64.10,I,4.5,8.0,c0=FULL416,c1=(208,380,660),name='24 tea brewing amber + pouring'),
 S(64.10,67.95,G,1.35,2.95,c0=(300,240,420),c1=(300,236,390),name='25 MIL invites to tea (M03)',ls=dict(line='M03',geo='Gmil')),
 S(67.95,72.35,J,0.4,2.9,c0=(298,318,420),c1=(305,312,400),xfade=0.35,name='26 grandpa (G01)',ls=dict(line='G01',geo='Jgp')),
 S(72.35,74.70,K,0.0,1.1,c0=(330,175,300),c1=(332,172,280),name='27 husband (H01)',ls=dict(line='H01',geo='Khus')),
 S(74.70,77.20,J,3.95,5.05,c0=(300,400,390),c1=(300,396,360),name='28 son wants more samsa (S01)',ls=dict(line='S01',geo='Json')),
 S(77.20,80.10,J,5.4,7.4,c0=(208,420,630),c1=(208,425,600),name='29 family together (N06)'),
 S(80.10,90.60,K,1.2,8.0,speed=0.81,c0=(208,330,600),c1=FULL416,xfade=0.6,name='30 pull back to brand finale (N07)'),
]
CUTS={G:[72,108,156],H:[83,126],D:[65,131]}
