import sys,os;sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import engine as E,cv2
from multiprocessing import Pool
def f(k): cv2.imwrite(f'{E.ROOT}/enh/{k}.png',E.photo(k)[...,::-1])
if __name__=='__main__':
    os.makedirs(E.ROOT+'/enh',exist_ok=True);Pool(4).map(f,list(E.CROP))
