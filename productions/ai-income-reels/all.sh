rm -f work/ch_*.mp4
seq 0 30 570 | xargs -P4 -I{} sh -c 'python3 work/render.py {} $(({}+30))' && for a in $(seq 0 30 570); do printf "file ch_%04d.mp4\n" $a; done > work/list.txt
ffmpeg -v error -y -f concat -i work/list.txt -i voice/final.wav -map 0:v -map 1:a -c:v libx264 -preset slow -crf 17 -maxrate 14M -bufsize 20M -profile:v high -level 4.2 -pix_fmt yuv420p -r 30 -g 60 -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -c:a aac -b:a 256k -ar 48000 -t 20 -movflags +faststart -map_metadata -1 out/01_AI_INCOME_REELS.mp4
echo DONE
