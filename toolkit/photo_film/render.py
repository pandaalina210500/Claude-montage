import sys,subprocess,os
a,b,out=int(sys.argv[1]),int(sys.argv[2]),sys.argv[3]
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import engine as E
p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','rgb24','-s',f'{E.W}x{E.H}','-r','30','-i','-','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-c:v','libx264','-preset','veryfast','-crf','12','-threads','2','-g','30','-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709',out],stdin=subprocess.PIPE)
for n in range(a,b): p.stdin.write(E.frame(n).tobytes())
p.stdin.close();sys.exit(p.wait())
