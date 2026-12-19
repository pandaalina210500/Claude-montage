#!/usr/bin/env python3
"""Build the "red thread" montage from the 11 source clips.

Usage:
  python3 montage.py SRC_DIR OUT.mp4 --music MUSIC.mp3 --voice VOICE.mp3

  SRC_DIR  folder with the 11 clips (<id>-*.mp4)
  MUSIC    instrumental bed (ElevenLabs Music, 72 s, starts with ~2.6 s of silence)
  VOICE    isolated dialogue of the proposal clip 855427a1 (ElevenLabs Voice Isolator)

Steps: 1) picture cut with 0.5 s dissolves, 2) audio mix (music trimmed and
stretched to the cut, ducked under the dialogue), 3) two-pass loudness
normalisation to -14 LUFS (Reels / TikTok / Shorts level), 4) mux.
"""
import argparse
import glob
import json
import os
import subprocess
import tempfile

FPS = 24
W, H = 720, 1280

# Story order (as attached): (clip id, cut at seconds or None, dissolve into NEXT clip)
CLIPS = [
    ("6fd33430", None, 0.5),   # babies: the thread is born
    ("e14a431b", None, 0.5),   # childhood: snowman / sledding
    ("3fe1775d", None, 0.5),   # teens: Christmas market walk
    ("cca69934", None, 0.5),   # first look by the tree
    ("325c77f8", None, 0.5),   # bouquet, cafe date
    ("43e92876", None, 0.5),   # spring rain dance
    ("bf39d202", None, 0.5),   # summer sunset picnic
    ("855427a1", None, 0.5),   # proposal (dialogue)
    ("63e4a6e2", None, 0.5),   # wedding
    ("2f7775ef", 7.625, 0.75), # old age: cut at the darkest frame; the source flashes back up after it
    ("b6d8034f", None, None),  # end card: red-thread hearts
]
VOICE_CLIP = "855427a1"
MUSIC_START = 2.56   # first note of the music is at 2.589 s
END_FADE = 0.6       # picture fade to black at the very end


def run(cmd):
    subprocess.check_call(cmd)


def duration(path, stream="v:0"):
    out = subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", stream,
        "-show_entries", "stream=duration", "-of", "csv=p=0", path], text=True)
    return float(out.strip())


def timeline(src):
    files, durs = [], []
    for cid, cut, _ in CLIPS:
        f = glob.glob(os.path.join(src, f"{cid}-*.mp4"))[0]
        files.append(f)
        durs.append(cut if cut else duration(f))
    starts, cur = [0.0], durs[0]
    for i in range(1, len(CLIPS)):
        cur -= CLIPS[i - 1][2]
        starts.append(cur)
        cur += durs[i]
    return files, durs, starts, cur


def render_picture(files, durs, total, out):
    inputs, fc = [], []
    for i, f in enumerate(files):
        inputs += ["-i", f]
        fc.append(
            f"[{i}:v:0]trim=0:{durs[i]:.6f},setpts=PTS-STARTPTS,fps={FPS},"
            f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,format=yuv420p[v{i}]")
    prev, acc = "v0", durs[0]
    for i in range(1, len(files)):
        d = CLIPS[i - 1][2]
        off = acc - d
        fc.append(f"[{prev}][v{i}]xfade=transition=fade:duration={d}:offset={off:.6f}[x{i}]")
        prev, acc = f"x{i}", off + durs[i]
    fc.append(f"[{prev}]fade=t=out:st={total - END_FADE:.6f}:d={END_FADE}[vout]")
    run(["ffmpeg", "-y", "-v", "error"] + inputs + [
        "-filter_complex", ";".join(fc), "-map", "[vout]", "-an",
        "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p",
        "-r", str(FPS), "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
        "-t", f"{total:.6f}", out])


def mix_audio(music, voice, voice_start, voice_len, total, out_wav):
    mlen = duration(music, "a:0") - MUSIC_START
    tempo = mlen / total  # stretch the music so its ending lands on the last frame (~2 %)
    ms = int(round(voice_start * 1000))
    if not voice:  # music only, no dialogue
        fc = (f"[0:a]atrim=start={MUSIC_START},asetpts=PTS-STARTPTS,aresample=48000,"
              f"aformat=sample_fmts=fltp:channel_layouts=stereo,rubberband=tempo={tempo:.5f},"
              f"afade=t=in:d=0.03,afade=t=out:st={total - 1.2:.3f}:d=1.2,apad,atrim=0:{total:.6f}[mix]")
        run(["ffmpeg", "-y", "-v", "error", "-i", music, "-filter_complex", fc,
             "-map", "[mix]", "-c:a", "pcm_f32le", out_wav])
        return tempo
    fc = (
        f"[0:a]atrim=start={MUSIC_START},asetpts=PTS-STARTPTS,aresample=48000,"
        f"aformat=sample_fmts=fltp:channel_layouts=stereo,rubberband=tempo={tempo:.5f},"
        f"afade=t=in:d=0.03,afade=t=out:st={total - 1.2:.3f}:d=1.2,apad,atrim=0:{total:.6f}[mus];"
        f"[1:a]atrim=0:{voice_len:.6f},asetpts=PTS-STARTPTS,aresample=48000,"
        f"aformat=sample_fmts=fltp:channel_layouts=stereo,volume=1.0,"
        f"afade=t=out:st={voice_len - 0.3:.3f}:d=0.3,adelay={ms}|{ms},apad,atrim=0:{total:.6f},"
        f"asplit=2[dlg][key];"
        # duck the music only while someone speaks
        f"[mus][key]sidechaincompress=threshold=0.02:ratio=8:attack=15:release=450:makeup=1[duck];"
        f"[duck][dlg]amix=inputs=2:duration=first:normalize=0[mix]")
    run(["ffmpeg", "-y", "-v", "error", "-i", music, "-i", voice,
         "-filter_complex", fc, "-map", "[mix]", "-c:a", "pcm_f32le", out_wav])
    return tempo


def loudnorm(in_wav, out_wav, target=-14.0, tp=-1.5, lra=11.0):
    p = subprocess.run(["ffmpeg", "-hide_banner", "-i", in_wav, "-af",
                        f"loudnorm=I={target}:TP={tp}:LRA={lra}:print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    m = json.loads(p.stderr[p.stderr.rindex("{"):p.stderr.rindex("}") + 1])
    run(["ffmpeg", "-y", "-v", "error", "-i", in_wav, "-af",
         f"loudnorm=I={target}:TP={tp}:LRA={lra}:measured_I={m['input_i']}:"
         f"measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}:"
         f"measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,"
         f"aresample=48000", "-c:a", "pcm_s16le", out_wav])
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("out")
    ap.add_argument("--music", required=True)
    ap.add_argument("--voice", help="isolated proposal dialogue; omit for music only")
    ap.add_argument("--picture", help="reuse an already rendered picture-only file")
    a = ap.parse_args()

    files, durs, starts, total = timeline(a.src)
    vi = [c[0] for c in CLIPS].index(VOICE_CLIP)
    with tempfile.TemporaryDirectory() as tmp:
        pic = a.picture or os.path.join(tmp, "picture.mp4")
        if not a.picture:
            render_picture(files, durs, total, pic)
        mix = os.path.join(tmp, "mix.wav")
        norm = os.path.join(tmp, "norm.wav")
        tempo = mix_audio(a.music, a.voice, starts[vi], durs[vi], total, mix)
        m = loudnorm(mix, norm)
        run(["ffmpeg", "-y", "-v", "error", "-i", pic, "-i", norm, "-map", "0:v", "-map", "1:a",
             "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
             "-t", f"{total:.6f}", a.out])
    for (cid, _, _), s in zip(CLIPS, starts):
        print(f"{s:7.3f}s  {cid}")
    print(f"total {total:.3f}s, music tempo x{tempo:.4f}, mix measured {m['input_i']} LUFS")


if __name__ == "__main__":
    main()
