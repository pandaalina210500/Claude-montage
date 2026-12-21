import numpy as np
from scipy.interpolate import PchipInterpolator
# --- Winter Romance look -----------------------------------------------------
WB = np.array([1.035, 1.0, 0.958])          # neutralise overcast blue cast in snow
# luminance tone curve: soft matte toe, gentle mid lift, bright-but-unclipped snow
TC = PchipInterpolator([0,0.05,0.15,0.35,0.55,0.70,0.80,0.88,0.95,1.0],
                       [0.018,0.058,0.158,0.368,0.585,0.745,0.855,0.925,0.965,0.982])
LW = np.array([0.2126,0.7152,0.0722])
def hue_deg(rgb):
    r,g,b=rgb[...,0],rgb[...,1],rgb[...,2]
    mx=rgb.max(-1); mn=rgb.min(-1); d=mx-mn+1e-9
    h=np.where(mx==r, ((g-b)/d)%6, np.where(mx==g,(b-r)/d+2,(r-g)/d+4))*60
    return h, (mx-mn)/(mx+1e-9)
def bump(h, c, w):  # smooth hue window weight (degrees)
    d=np.abs(((h-c+180)%360)-180); return np.clip(1-d/w,0,1)**2*(3-2*np.clip(1-d/w,0,1))
def grade(rgb):
    x=np.clip(rgb*WB,0,1.2)
    Y=(x*LW).sum(-1,keepdims=True)
    Yn=TC(np.clip(Y,0,1))
    # multiplicative tone mapping in mids/highs, additive lift in deep shadows
    # (multiplying near-black pixels would amplify chroma noise -> blue/green shadows)
    x_mul=x*(Yn/np.maximum(Y,1e-5))
    x_add=x+(Yn-Y)
    w=np.clip((Y-0.04)/(0.16-0.04),0,1); w=w*w*(3-2*w)
    x=w*x_mul+(1-w)*x_add
    # saturation shaping around new luminance
    h,s=hue_deg(np.clip(x,0,1))
    sat = 0.94*np.ones_like(h)
    sat += 0.08*bump(h,335,35)     # rose pink / magenta: keep rich
    sat += 0.05*bump(h,355,12)     # festive red headband
    sat -= 0.10*bump(h,215,40)     # residual blue (cold cast in shadows/snow)
    sat -= 0.06*bump(h,95,40)      # green junk (fence, tarps) calmer
    hl = np.clip((Yn[...,0]-0.80)/0.15,0,1)   # cleaner whites: desat neutral-ish highlights
    sat *= 1-0.35*hl*(s<0.18)
    x = Yn + (x-Yn)*sat[...,None]
    # subtle split tone: warm-cream shadows/mids, neutral highlights
    sh = np.clip(1-Yn/0.45,0,1)
    x[...,0]+=0.010*sh[...,0]; x[...,1]+=0.004*sh[...,0]; x[...,2]-=0.006*sh[...,0]
    # soft highlight shoulder per channel to avoid hard clipping
    x=np.where(x>0.96, 0.96+0.022*np.tanh((x-0.96)/0.022), x)
    return np.clip(x,0,1)
def write_cube(path,N=33):
    g=np.linspace(0,1,N)
    b,gg,r=np.meshgrid(g,g,g,indexing='ij')   # r fastest
    rgb=np.stack([r,gg,b],-1).reshape(-1,3)
    out=grade(rgb)
    with open(path,'w') as f:
        f.write('TITLE "WinterRomance"\nLUT_3D_SIZE %d\n'%N)
        for v in out: f.write('%.6f %.6f %.6f\n'%tuple(v))
if __name__=='__main__':
    write_cube('/tmp/claude-0/s/852716883331/scratchpad/grade/winter_romance.cube')
    print('cube written')
