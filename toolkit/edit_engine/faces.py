import cv2,numpy as np,subprocess,sys,os,glob
from concurrent.futures import ProcessPoolExecutor
S=os.environ.get('EDIT_WORK','.')
def job(c):
    cv2.setNumThreads(1); d=cv2.FaceDetectorYN.create(f'{S}/mdl/face_detection_yunet_2023mar.onnx','',(540,960),.6,.3,50)
    p=subprocess.Popen(['ffmpeg','-v','error','-threads','1','-i',f'{S}/w/sdr/{c}.mp4','-vf','fps=6:round=up,scale=540:960','-f','rawvideo','-pix_fmt','bgr24','-'],stdout=subprocess.PIPE); R=[];n=0
    while True:
        b=p.stdout.read(540*960*3)
        if len(b)<540*960*3: break
        f=d.detect(np.frombuffer(b,np.uint8).reshape(960,540,3))[1]
        for q in ([] if f is None else f): R.append([n/6,q[0]/540,q[1]/960,q[2]/540,q[3]/960,q[14]])
        n+=1
    np.save(f'{S}/w/face/{c}.npy',np.array(R).reshape(-1,6)); return c,n,len(R)
if __name__=='__main__':
    C=[os.path.basename(x)[:-4] for x in glob.glob(f'{S}/w/sdr/*.mp4')]
    with ProcessPoolExecutor(3) as p: print(*p.map(job,C))
