import sys, os, cv2, time, numpy as np, onnxruntime as ort
nth=int(sys.argv[1]) if len(sys.argv)>1 else 3
so=ort.SessionOptions(); so.intra_op_num_threads=nth; so.inter_op_num_threads=1
s=ort.InferenceSession(os.path.dirname(os.path.abspath(__file__))+'/animev3.onnx',so,providers=['CPUExecutionProvider'])
U='/root/.claude/uploads/7eb840ad-95cd-5df6-bcc9-fc06fb96cd2a/'
OUT='/tmp/claude-0/s/799893087718/scratchpad/work/up/'
order=sys.argv[2].split(',') if len(sys.argv)>2 else ['18484f76-YkCmv','f70b6976-EKkyG','25449145-hB4L9','afa15a2c-2XnIG','865fba2d-ptL4v','c029a913-TGgnM','917e91db-yVqCB','1d7e8449-pYUs4','5d579f52-8cF7D','db5e4acc-TpG5Y','ebe45c40-sEpSh']
for c in order:
    d=OUT+c; os.makedirs(d,exist_ok=True)
    cap=cv2.VideoCapture(U+c+'.mp4'); i=0; t=time.time(); n=0
    while True:
        ok,fr=cap.read()
        if not ok: break
        p=f'{d}/{i:04d}.jpg'
        if not os.path.exists(p):
            x=(fr[:,:,::-1].astype(np.float32)/255.).transpose(2,0,1)[None].copy()
            y=s.run(None,{'x':x})[0][0].transpose(1,2,0)[:,:,::-1]
            cv2.imwrite(p+'.tmp.jpg',(np.clip(y,0,1)*255+0.5).astype(np.uint8),[cv2.IMWRITE_JPEG_QUALITY,94]); os.rename(p+'.tmp.jpg',p); n+=1
        i+=1
    print(c,i,'frames',n,'new',f'{time.time()-t:.0f}s',flush=True)
print('DONE',flush=True)
