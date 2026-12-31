A="atrim=0:177.366,afade=t=out:st=174.4:d=2.9"
M=$(ffmpeg -hide_banner -i aud/mix.wav -af "$A,loudnorm=I=-14:TP=-1.5:LRA=14:print_format=json" -f null - 2>&1 | sed -n '/{/,/}/p')
g(){ echo "$M" | grep "\"$1\"" | cut -d'"' -f4; }
I=$(g input_i); echo in $I $(g input_tp) lra $(g input_lra)
# plain gain + transparent limiter keeps the arc (no dynamic loudnorm)
G=$(python3 -c "print(-14-($I))")
ffmpeg -v error -y -i aud/mix.wav -af "$A,volume=${G}dB,aresample=192000,alimiter=limit=0.83:attack=4:release=80:level=false,aresample=48000" -c:a pcm_s16le aud/final.wav
ffmpeg -hide_banner -i aud/final.wav -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|LRA:|Peak:"
