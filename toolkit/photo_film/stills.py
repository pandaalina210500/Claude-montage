import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import engine as E,cv2,time
for x in sys.argv[2:]:
    t=float(x);s=time.time();f=E.frame(int(t*E.BAR*30));cv2.imwrite(f'{sys.argv[1]}_{t:06.2f}.jpg',f[...,::-1],[1,88]);print(x,round(time.time()-s,2))
