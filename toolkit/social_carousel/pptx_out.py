import json,re,sys,os
from io import BytesIO
from PIL import Image
from pptx import Presentation
from pptx.util import Emu,Pt
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN,MSO_ANCHOR
E=9525; info=json.load(open('layers/info.json'))
rgb=lambda s:RGBColor(*[int(float(v)) for v in re.findall(r'[\d.]+',s)[:3]])
# Cormorant/Montserrat табиғи жол биіктігі (hhea)
NAT={'Cormorant Garamond':1.211,'Montserrat':1.219}
def build(ids,out):
    pages=[o for o in info if ids(o['id'])]
    P=Presentation(); P.slide_width=Emu(1080*E); P.slide_height=Emu(int(pages[0]['h'])*E)
    for o in pages:
        s=P.slides.add_slide(P.slide_layouts[6]); s.background.fill.solid(); s.background.fill.fore_color.rgb=rgb(o['bg'])
        def layer(m):
            im=Image.open(f"layers/{o['id']}_{m}.png").convert('RGBA'); bb=im.getchannel('A').getbbox()
            if not bb: return
            b=BytesIO(); im.crop(bb).save(b,'PNG',optimize=True); b.seek(0)
            s.shapes.add_picture(b,bb[0]*E,bb[1]*E,(bb[2]-bb[0])*E,(bb[3]-bb[1])*E)
        layer('under')
        for p in o['ph']:
            x,y,w,h,bd=p['x'],p['y'],p['w'],p['h'],p['b']
            if bd:
                r=s.shapes.add_shape(1,int(x*E),int(y*E),int(w*E),int(h*E)); r.fill.solid(); r.fill.fore_color.rgb=rgb(p['bc']); r.line.fill.background(); r._element.remove(r._element.find('{http://schemas.openxmlformats.org/presentationml/2006/main}style'))
                x+=bd;y+=bd;w-=2*bd;h-=2*bd
            im=Image.open('photos/'+p['src']).convert('RGB'); W,H=im.size; k=max(w/W,h/H); px,py=[float(v)/100 for v in re.findall(r'[\d.]+',p['pos'])]
            cw,ch=w/k,h/k; cx,cy=(W-cw)*px,(H-ch)*py
            z=min(1,1.3*k)
            if z<1: im=im.resize((round(W*z),round(H*z)),Image.LANCZOS)
            b=BytesIO(); im.save(b,'JPEG',quality=88,optimize=True); b.seek(0)
            pic=s.shapes.add_picture(b,int(x*E),int(y*E),int(w*E),int(h*E))
            pic.crop_left=cx/W; pic.crop_right=1-(cx+cw)/W; pic.crop_top=cy/H; pic.crop_bottom=1-(cy+ch)/H
        layer('over')
        for t in o['t']:
            w,h=t['w'],t['h']; x,y=t['x'],t['y']
            if t['v']:
                cx,cy=x+w/2,y+h/2; w,h=h,w; x,y=cx-w/2,cy-h/2
            extra=0 if (t['al']=='center' or t['v']) else 60
            tb=s.shapes.add_textbox(int(x*E),int(y*E),int((w+extra)*E),int(h*E)); tf=tb.text_frame; tf.word_wrap=not t['v']
            tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0; tf.vertical_anchor=MSO_ANCHOR.MIDDLE
            if t['v']: tb.rotation=90
            for i,l in enumerate(t['lines']):
                pp=tf.paragraphs[0] if i==0 else tf.add_paragraph()
                if t['al']=='center': pp.alignment=PP_ALIGN.CENTER
                if t['lh']: pp.line_spacing=round(t['lh']/t['size']/NAT[t['fam']],3)
                r=pp.add_run(); r.text=l; f=r.font; f.size=Pt(round(t['size']*.75,1)); f.name=t['fam']+({500:' Medium',600:' SemiBold'}.get(t['wt'],'') )
                f.italic=t['it']; f.color.rgb=rgb(t['col'])
                if t['ls']: r._r.get_or_add_rPr().set('spc',str(int(t['ls']*75)))
    P.save(out); print(out,len(pages),os.path.getsize(out)//1048576,'MB')
os.makedirs('pptx',exist_ok=True)
for l,n in (('kz','KZ'),('ru','RU')):
    build(lambda i:i.startswith(l+'_c'),f'pptx/Carousel_{n}.pptx'); build(lambda i:i.startswith(l+'_s'),f'pptx/Stories_{n}.pptx')
build(lambda i:i[0]=='h',f'pptx/Highlights.pptx')
