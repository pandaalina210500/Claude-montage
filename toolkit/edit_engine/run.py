import sys,importlib,subprocess,os,time
from concurrent.futures import ProcessPoolExecutor
import engine as e
m=sys.argv[1]; M=importlib.import_module(m); O=e.S+'/out'
def job(a): e.render(M.S_,M.W,M.H,a[0],a[1],f'{O}/{m}_{a[0]:05d}.mp4',M.over,crf=16,preset='fast'); return a
if __name__=='__main__':
    t=time.time(); n=int(M.TOT*30); st=sorted({min(int(round(s['start']*30)),n) for s in M.S_}); c=[0]     # split on cuts so that no transition is broken
    for x in st:
        if x-c[-1]>=n/14: c.append(x)
    c=c+[n] if n-c[-1]>20 else c[:-1]+[n]; J=list(zip(c,c[1:]))
    with ProcessPoolExecutor(4) as p: list(p.map(job,J))
    open(f'{O}/{m}.txt','w').write(''.join(f"file '{m}_{a:05d}.mp4'\n" for a,_ in J))
    subprocess.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i',f'{O}/{m}.txt','-c','copy',f'{O}/{m}_v.mp4'],check=True); print(m,'done',round(time.time()-t),'s',flush=True)
