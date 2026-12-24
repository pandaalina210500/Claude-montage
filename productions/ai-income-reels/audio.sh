set -e
f=voice/take1.mp3
seg(){ echo "[$1:a]atrim=$2:$3,asetpts=PTS-STARTPTS,afade=t=in:d=0.02,afade=t=out:st=$(python3 -c "print($3-$2-0.05)"):d=0.05,adelay=$(python3 -c "print(round(($2+$4)*1000))")[a$1];"; }
G="$(seg 0 0 2.05 .12)$(seg 1 2.2 6.08 .15)$(seg 2 6.42 9.82 .65)$(seg 3 9.88 13.15 2.25)$(seg 4 13.36 15.74 2.72)$(seg 5 15.76 16.48 2.87)"
C="highpass=f=75,equalizer=f=250:t=q:w=1:g=-1.2,equalizer=f=3500:t=q:w=1.1:g=1.5,acompressor=threshold=-20dB:ratio=2.2:attack=8:release=120:makeup=1.5"
ffmpeg -v error -y -i $f -i $f -i $f -i $f -i $f -i $f -filter_complex "$G[a0][a1][a2][a3][a4][a5]amix=6:normalize=0,aresample=48000,apad,atrim=0:20,$C[o]" -map "[o]" -ar 48000 -ac 1 -c:a pcm_s24le voice/raw.wav
J=$(ffmpeg -hide_banner -i voice/raw.wav -af loudnorm=I=-14:TP=-1.5:LRA=7:dual_mono=true:print_format=json -f null - 2>&1 | sed -n '/^{/,/^}/p')
g(){ echo "$J" | python3 -c "import json,sys;print(json.load(sys.stdin)['$1'])"; }
ffmpeg -v error -y -i voice/raw.wav -af "loudnorm=I=-14:TP=-1.5:LRA=7:dual_mono=true:measured_I=$(g input_i):measured_TP=$(g input_tp):measured_LRA=$(g input_lra):measured_thresh=$(g input_thresh):offset=$(g target_offset):linear=true,aresample=48000,pan=stereo|c0=c0|c1=c0" -c:a pcm_s24le voice/final.wav
ffmpeg -hide_banner -i voice/final.wav -af ebur128=peak=true -f null - 2>&1 | grep -E "^\s+(I|Peak|LRA):" 
