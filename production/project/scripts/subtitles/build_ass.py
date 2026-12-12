import json, sys
sys.path.insert(0,'.')
from build_subs import wrap
ev=json.load(open('events.json'))
TOP={31,32,33}   # 1-based event numbers over the brand finale card
def ts(t): h=int(t//3600); m=int(t%3600//60); s=t%60; return f'{h}:{m:02d}:{s:05.2f}'
hdr='''[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Bottom,Inter SemiBold,60,&H00E8F6FF,&H000000FF,&H00101830,&H96000000,0,0,0,0,100,100,0.5,0,1,4,2.5,2,70,70,118,204
Style: Top,Inter SemiBold,60,&H00E8F6FF,&H000000FF,&H00101830,&H96000000,0,0,0,0,100,100,0.5,0,1,4,2.5,8,70,70,190,204

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
with open('berekeli_dastarkhan_kk.ass','w',encoding='utf-8') as f:
    f.write(hdr)
    for i,(a,b,s,lid,sp) in enumerate(ev,1):
        st='Top' if i in TOP else 'Bottom'
        f.write(f'Dialogue: 0,{ts(a)},{ts(b)},{st},{sp},0,0,0,,{{\\fad(120,150)}}'+'\\N'.join(wrap(s))+'\n')
print('ok')
