"""Write final_subtitles.srt with exactly the timing and line breaks burned into the video."""
import os, sys
sys.path.insert(0, os.path.dirname(__file__))
import edit_plan as P
import render as R


def ts(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    out = []
    for i, ev in enumerate(R.subtitle_events(), 1):
        _, lines = R.subtitle_image(ev["text"])
        out.append(f"{i}\n{ts(ev['s'])} --> {ts(ev['e'])}\n" + "\n".join(lines) + "\n")
    path = os.path.join(P.ROOT, "final_subtitles.srt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(open(path, encoding="utf-8").read())


if __name__ == "__main__":
    main()
