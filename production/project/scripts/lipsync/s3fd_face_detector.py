import torch, numpy as np, cv2
from torch import nn
import torch.nn.functional as F

class L2Norm(nn.Module):
    def __init__(self, n, scale):
        super().__init__(); self.weight = nn.Parameter(torch.Tensor(n)); self.eps=1e-10
        nn.init.constant_(self.weight, scale)
    def forward(self, x):
        norm = x.pow(2).sum(dim=1, keepdim=True).sqrt() + self.eps
        return x / norm * self.weight.view(1, -1, 1, 1)

class S3FD(nn.Module):
    def __init__(self):
        super().__init__()
        C=nn.Conv2d
        self.conv1_1=C(3,64,3,1,1); self.conv1_2=C(64,64,3,1,1)
        self.conv2_1=C(64,128,3,1,1); self.conv2_2=C(128,128,3,1,1)
        self.conv3_1=C(128,256,3,1,1); self.conv3_2=C(256,256,3,1,1); self.conv3_3=C(256,256,3,1,1)
        self.conv4_1=C(256,512,3,1,1); self.conv4_2=C(512,512,3,1,1); self.conv4_3=C(512,512,3,1,1)
        self.conv5_1=C(512,512,3,1,1); self.conv5_2=C(512,512,3,1,1); self.conv5_3=C(512,512,3,1,1)
        self.fc6=C(512,1024,3,1,3); self.fc7=C(1024,1024,1,1,0)
        self.conv6_1=C(1024,256,1,1,0); self.conv6_2=C(256,512,3,2,1)
        self.conv7_1=C(512,128,1,1,0); self.conv7_2=C(128,256,3,2,1)
        self.conv3_3_norm=L2Norm(256,10); self.conv4_3_norm=L2Norm(512,8); self.conv5_3_norm=L2Norm(512,5)
        self.conv3_3_norm_mbox_conf=C(256,4,3,1,1); self.conv3_3_norm_mbox_loc=C(256,4,3,1,1)
        self.conv4_3_norm_mbox_conf=C(512,2,3,1,1); self.conv4_3_norm_mbox_loc=C(512,4,3,1,1)
        self.conv5_3_norm_mbox_conf=C(512,2,3,1,1); self.conv5_3_norm_mbox_loc=C(512,4,3,1,1)
        self.fc7_mbox_conf=C(1024,2,3,1,1); self.fc7_mbox_loc=C(1024,4,3,1,1)
        self.conv6_2_mbox_conf=C(512,2,3,1,1); self.conv6_2_mbox_loc=C(512,4,3,1,1)
        self.conv7_2_mbox_conf=C(256,2,3,1,1); self.conv7_2_mbox_loc=C(256,4,3,1,1)
    def forward(self,x):
        r=F.relu
        h=r(self.conv1_1(x)); h=r(self.conv1_2(h)); h=F.max_pool2d(h,2,2)
        h=r(self.conv2_1(h)); h=r(self.conv2_2(h)); h=F.max_pool2d(h,2,2)
        h=r(self.conv3_1(h)); h=r(self.conv3_2(h)); h=r(self.conv3_3(h)); f3=h; h=F.max_pool2d(h,2,2)
        h=r(self.conv4_1(h)); h=r(self.conv4_2(h)); h=r(self.conv4_3(h)); f4=h; h=F.max_pool2d(h,2,2)
        h=r(self.conv5_1(h)); h=r(self.conv5_2(h)); h=r(self.conv5_3(h)); f5=h; h=F.max_pool2d(h,2,2)
        h=r(self.fc6(h)); h=r(self.fc7(h)); ff=h
        h=r(self.conv6_1(h)); h=r(self.conv6_2(h)); f6=h
        h=r(self.conv7_1(h)); h=r(self.conv7_2(h)); f7=h
        f3=self.conv3_3_norm(f3); f4=self.conv4_3_norm(f4); f5=self.conv5_3_norm(f5)
        c1=self.conv3_3_norm_mbox_conf(f3); l1=self.conv3_3_norm_mbox_loc(f3)
        ch=torch.chunk(c1,4,1); bmax=torch.max(torch.max(ch[0],ch[1]),ch[2]); c1=torch.cat([bmax,ch[3]],1)
        outs=[(c1,l1),(self.conv4_3_norm_mbox_conf(f4),self.conv4_3_norm_mbox_loc(f4)),
              (self.conv5_3_norm_mbox_conf(f5),self.conv5_3_norm_mbox_loc(f5)),
              (self.fc7_mbox_conf(ff),self.fc7_mbox_loc(ff)),
              (self.conv6_2_mbox_conf(f6),self.conv6_2_mbox_loc(f6)),
              (self.conv7_2_mbox_conf(f7),self.conv7_2_mbox_loc(f7))]
        return outs

def load(path):
    m=S3FD(); sd=torch.load(path,map_location='cpu',weights_only=False)
    m.load_state_dict(sd); return m.eval()

def nms(dets, thresh):
    if len(dets)==0: return []
    x1,y1,x2,y2,sc=dets[:,0],dets[:,1],dets[:,2],dets[:,3],dets[:,4]
    areas=(x2-x1+1)*(y2-y1+1); order=sc.argsort()[::-1]; keep=[]
    while order.size>0:
        i=order[0]; keep.append(i)
        xx1=np.maximum(x1[i],x1[order[1:]]); yy1=np.maximum(y1[i],y1[order[1:]])
        xx2=np.minimum(x2[i],x2[order[1:]]); yy2=np.minimum(y2[i],y2[order[1:]])
        w=np.maximum(0,xx2-xx1+1); h=np.maximum(0,yy2-yy1+1)
        ovr=w*h/(areas[i]+areas[order[1:]]-w*h)
        order=order[np.where(ovr<=thresh)[0]+1]
    return keep

@torch.no_grad()
def detect(net, img_bgr, thresh=0.5):
    img=img_bgr.astype(np.float32)-np.array([104,117,123],dtype=np.float32)
    x=torch.from_numpy(img.transpose(2,0,1)).unsqueeze(0)
    outs=net(x); boxes=[]
    for i,(cls,loc) in enumerate(outs):
        cls=F.softmax(cls,dim=1)
        stride=2**(i+2); anchor=stride*4
        pos=torch.nonzero(cls[0,1]>0.05)
        for hy,wx in pos.tolist():
            sc=cls[0,1,hy,wx].item()
            cx,cy=wx*stride+stride/2, hy*stride+stride/2
            l=loc[0,:,hy,wx].numpy()
            bx=cx+l[0]*0.1*anchor; by=cy+l[1]*0.1*anchor
            bw=anchor*np.exp(l[2]*0.2); bh=anchor*np.exp(l[3]*0.2)
            boxes.append([bx-bw/2,by-bh/2,bx+bw/2,by+bh/2,sc])
    boxes=np.array(boxes) if boxes else np.zeros((0,5))
    keep=nms(boxes,0.3); boxes=boxes[keep] if len(keep) else boxes
    return boxes[boxes[:,4]>thresh] if len(boxes) else boxes
