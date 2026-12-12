import torch, numpy as np
from torch import nn
import torch.nn.functional as F
class SRVGGNetCompact(nn.Module):
    def __init__(self, num_feat=64, num_conv=16, upscale=4):
        super().__init__(); self.upscale=upscale
        b=[nn.Conv2d(3,num_feat,3,1,1), nn.PReLU(num_parameters=num_feat)]
        for _ in range(num_conv): b+=[nn.Conv2d(num_feat,num_feat,3,1,1), nn.PReLU(num_parameters=num_feat)]
        b.append(nn.Conv2d(num_feat,3*upscale*upscale,3,1,1))
        self.body=nn.ModuleList(b); self.upsampler=nn.PixelShuffle(upscale)
    def forward(self,x):
        o=x
        for l in self.body: o=l(o)
        return self.upsampler(o)+F.interpolate(x,scale_factor=self.upscale,mode='nearest')
def load(path, num_conv):
    m=SRVGGNetCompact(num_conv=num_conv)
    sd=torch.load(path,map_location='cpu',weights_only=False)
    sd=sd.get('params_ema',sd.get('params',sd))
    m.load_state_dict(sd); return m.eval()
@torch.no_grad()
def upscale(m, bgr):
    x=torch.from_numpy(bgr[:,:,::-1].astype(np.float32)/255.).permute(2,0,1)[None]
    y=m(x).clamp(0,1)[0].permute(1,2,0).numpy()[:,:,::-1]
    return (y*255+0.5).astype(np.uint8)
