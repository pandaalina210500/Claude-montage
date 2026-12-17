#!/usr/bin/env bash
# Full cinematic pass for IMG_5549 (vertical 720x1280 phone clip, 31.4 s).
# Usage: pipeline/build.sh /path/to/IMG_5549.mp4
# Result: output/IMG_5549_cinematic.mp4 (1080x1920, same 942 frames, same audio timing)
set -euo pipefail
IN="$1"
HERE="$(cd "$(dirname "$0")" && pwd)"
SC="$HERE/scripts"; WK="$HERE/work"; MD="$HERE/models"; OUT="$HERE/../output"
mkdir -p "$WK" "$MD" "$OUT"

# 0. tools and models -------------------------------------------------------
pip install -q opencv-python-headless numpy mediapipe
[ -f "$MD/std.rnnn" ] || curl -sSL -o "$MD/std.rnnn" https://raw.githubusercontent.com/richardpl/arnndn-models/master/std.rnnn
[ -f "$MD/pose_heavy.task" ] || curl -sSL -o "$MD/pose_heavy.task" \
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task

# 1. audio: rumble cut, speech denoise, clarity EQ, levelling, -14 LUFS -------
# arnndn adds 480 samples of delay and afftdn 1200: the signal is padded and trimmed back by 1680
ffmpeg -v error -y -i "$IN" -vn -c:a pcm_s16le "$WK/orig.wav"
NS=$(python3 -c "import wave,sys;print(wave.open(sys.argv[1]).getnframes())" "$WK/orig.wav")
ffmpeg -v error -y -i "$WK/orig.wav" -af "pan=mono|c0=c0,apad=pad_len=4800,\
highpass=f=105:poles=2,highpass=f=105:poles=2,arnndn=m=$MD/std.rnnn:mix=0.85,afftdn=nr=8:nf=-50:tn=1,\
equalizer=f=320:t=q:w=1.0:g=-2.5,equalizer=f=3200:t=q:w=1.2:g=3.5,highshelf=f=6500:g=2,deesser=i=0.25,\
acompressor=threshold=-24dB:ratio=3:attack=8:release=150:knee=4:makeup=3,dynaudnorm=f=400:g=21:p=0.9:m=3,\
atrim=start_sample=1680,asetpts=PTS-STARTPTS,atrim=end_sample=$NS" -ar 48000 -c:a pcm_f32le "$WK/clean_pre.wav"
read -r MI MTP MLRA MTH MOFF < <(ffmpeg -hide_banner -i "$WK/clean_pre.wav" -af "loudnorm=I=-14:TP=-1.5:LRA=9:print_format=json" -f null - 2>&1 \
  | sed -n '/{/,/}/p' | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['input_i'],d['input_tp'],d['input_lra'],d['input_thresh'],d['target_offset'])")
ffmpeg -v error -y -i "$WK/clean_pre.wav" -af "loudnorm=I=-14:TP=-1.5:LRA=9:measured_I=$MI:measured_TP=$MTP:measured_LRA=$MLRA:measured_thresh=$MTH:offset=$MOFF:linear=true,\
aresample=48000,afade=t=in:d=0.02,afade=t=out:st=31.39:d=0.02,pan=stereo|c0=c0|c1=c0" -c:a pcm_s16le "$WK/clean.wav"

# 2. stabilisation (vid.stab, two passes) -----------------------------------
ffmpeg -v error -i "$IN" -vf "vidstabdetect=shakiness=6:accuracy=15:stepsize=6:mincontrast=0.2:result=$WK/transforms.trf" -f null -
ffmpeg -v error -y -i "$IN" -vf "vidstabtransform=input=$WK/transforms.trf:smoothing=40:optzoom=1:interpol=bicubic,fps=30000/1001,format=yuv420p" \
  -an -c:v libx264 -qp 0 -preset veryfast "$WK/stab.mkv"

# 3. tracking: both women (pose + mask) and the licence plate (car anchor) ---
python3 -I "$SC/track_any.py" "$WK/stab.mkv" "$MD/pose_heavy.task" "$WK/right.json" 505 640
python3 -I "$SC/track_any.py" "$WK/stab.mkv" "$MD/pose_heavy.task" "$WK/left.json" 245 640
python3 -I "$SC/plate_track.py" "$WK/stab.mkv" "$WK/plate.json"

# 4. retouch + push-in + upscale + car/bow light + flares + reveal/fade -----
python3 "$SC/render.py" video "$WK/fx.mkv"

# 5. grade, glow, sharpening, vignette, fine grain; mux the cleaned audio ---
GRADE=$(cat "$SC/grade.txt")
ffmpeg -v error -y -i "$WK/fx.mkv" -i "$WK/clean.wav" \
  -filter_complex "[0:v]$GRADE,noise=alls=2:allf=t,setsar=1[v];[1:a]volume=-1.7dB[a]" -map "[v]" -map "[a]" \
  -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.2 -pix_fmt yuv420p \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -r 30000/1001 \
  -c:a aac -b:a 256k -ar 48000 -movflags +faststart "$OUT/IMG_5549_cinematic.mp4"

# 6. subtitles (Kazakh): Whisper large-v3 draft, text checked by hand in scripts/make_subs.py
#    (model download needs huggingface.co and us.aws.cdn.hf.co; run with HF_HUB_DISABLE_XET=1)
python3 "$SC/make_subs.py" "$WK/subs_kk.ass" "$OUT/IMG_5549_subtitles_kk.srt"
ffmpeg -v error -y -i "$WK/fx.mkv" -i "$WK/clean.wav" \
  -filter_complex "[0:v]$GRADE,noise=alls=2:allf=t,ass=$WK/subs_kk.ass,setsar=1[v];[1:a]volume=-1.7dB[a]" -map "[v]" -map "[a]" \
  -c:v libx264 -preset slow -crf 16 -profile:v high -level 4.2 -pix_fmt yuv420p \
  -color_primaries bt709 -color_trc bt709 -colorspace bt709 -color_range tv -r 30000/1001 \
  -c:a aac -b:a 256k -ar 48000 -movflags +faststart "$OUT/IMG_5549_cinematic_subtitles.mp4"
echo "done: $OUT/IMG_5549_cinematic.mp4 and $OUT/IMG_5549_cinematic_subtitles.mp4"
