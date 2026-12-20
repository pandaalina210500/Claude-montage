"""Edit decision list for the family montage (9:16, 30 fps, silent).

Every shot: kind, source, duration, camera move, grade tweaks, FX and the
transition that leads INTO it (tin = (type, seconds)).  Overlapping
transitions shorten the timeline, so total = sum(dur) - sum(tin seconds).
Sources are referred to by the file names used in the work folder
(p_* = photo, v_* = video).
"""

# ---------------------------------------------------------------- helpers
def mv(z=(1.0, 1.06), c=((0.5, 0.5), (0.5, 0.5)), r=(0.0, 0.0), ease="inout"):
    return dict(z=z, c=c, r=r, ease=ease)


def V(id, src, tin, dur, speed=1.0, move=None, **kw):
    d = dict(id=id, kind="video", src=src, tin=tin, dur=dur, speed=speed,
             move=move or mv())
    d.update(kw)
    return d


def P(id, src, tin, dur, move=None, **kw):
    d = dict(id=id, kind="photo", src=src, tin=tin, dur=dur, move=move or mv())
    d.update(kw)
    return d


MOV = "v_IMG_{}.mov"

SHOTS = [
    # ============================ 00:00-00:10  HOOK ==========================
    V("s01", MOV.format(9721), ("fade_in", 0.0), 3.4, in_=12.85, speed=0.5,
      move=mv((1.0, 1.10), ((0.5, 0.47), (0.5, 0.43))), fx=["leak_soft"]),
    P("s02", "p_f8541ba4.jpg", ("flash", 0.3), 2.8,
      move=mv((1.0, 1.13), ((0.52, 0.56), (0.55, 0.52))), fx=["sparkle"]),
    V("s03", "v_23cdcead.mp4", ("whip_l", 0.35), 2.8, in_=9.3, speed=0.8,
      move=mv((1.0, 1.06), ((0.5, 0.5), (0.5, 0.48)))),
    V("s04", "v_b1b789e8.mp4", ("zoom", 0.45), 3.0, in_=95.4, speed=0.6,
      move=mv((1.0, 1.07), ((0.45, 0.55), (0.42, 0.55)))),

    # ===================== 00:10-00:40  FAMILY & TENDERNESS ==================
    P("s05", "p_IMG_9274.jpg", ("leak", 0.8), 4.2,
      move=mv((1.0, 1.10), ((0.5, 0.52), (0.5, 0.47))), fx=["dust"]),
    V("s06", MOV.format(9281), ("dissolve", 0.7), 4.6, in_=6.0, speed=0.9,
      move=mv((1.14, 1.0), ((0.58, 0.42), (0.5, 0.5)))),
    dict(id="s07", kind="stack", tin=("blur", 0.6), dur=5.2,
         cards=[dict(src="p_IMG_9276.jpg", t=0.0, rot=(-9.0, -3.0), off=(-0.02, -0.01)),
                dict(src="p_IMG_9279.jpg", t=2.3, rot=(10.0, 3.5), off=(0.03, 0.02))],
         bg="p_IMG_9276.jpg"),
    V("s08", MOV.format(9717), ("dissolve", 0.7), 4.8, in_=0.8, speed=0.6,
      move=mv((1.0, 1.10), ((0.55, 0.42), (0.6, 0.38)))),
    V("s09", MOV.format(9716), ("push_up", 0.45), 3.8, in_=1.15, speed=0.85,
      move=mv((1.07, 1.0), ((0.5, 0.47), (0.5, 0.5)))),
    # the two near-identical sofa portraits become one photo-booth diptych:
    # full width is kept so no face at the edges is ever cropped
    dict(id="s10", kind="split", tin=("burn", 0.7), dur=5.6, bg="p_cd47c1b7.jpg", panels=[
        dict(kind="photo", src="p_cd47c1b7.jpg", enter="left", t=0.25,
             move=mv((1.0, 1.035), ((0.5, 0.68), (0.5, 0.66))), crop_w=1.0),
        dict(kind="photo", src="p_IMG_9935.jpg", enter="right", t=0.8,
             move=mv((1.035, 1.0), ((0.5, 0.66), (0.5, 0.68))), crop_w=1.0),
    ]),
    # girl on uncle's chest; the standing child's legs (left half) are framed out
    V("s12", MOV.format(9715), ("swipe_l", 0.5), 3.6, in_=2.6, speed=0.8,
      move=mv((2.0, 2.06), ((0.75, 0.27), (0.75, 0.26)))),
    P("s13", "p_dc7ba6c5.jpg", ("iris", 0.7), 3.2,
      move=mv((1.06, 1.12), ((0.47, 0.55), (0.45, 0.52))), persp=(-0.06, 0.06), fx=["sparkle"]),
    P("s14", "p_89591d15.jpg", ("spin", 0.5), 3.2,
      move=mv((1.18, 1.10), ((0.52, 0.52), (0.5, 0.5)), r=(-9.0, -4.0))),
    P("s15", "p_06006d03.jpg", ("whip_v", 0.4), 1.9,
      move=mv((1.0, 1.05), ((0.5, 0.46), (0.5, 0.45)), ease="linear")),
    P("s16", "p_4f21942b.jpg", ("cut", 0.0), 1.9,
      move=mv((1.05, 1.10), ((0.5, 0.45), (0.5, 0.44)), ease="linear")),

    # ===================== 00:40-01:20  DYNAMIC: PLAY & DANCE ================
    V("s17", "v_95d85f53.mp4", ("cut", 0.0), 4.2, in_=0.15,
      speed=[(0.0, 1.0), (2.2, 1.0), (3.2, 1.5), (4.0, 1.5)],
      move=mv((1.0, 1.04))),
    V("s18", "v_2f1f2a3c.mp4", ("whip_r", 0.35), 3.6, in_=11.0, stab=True,
      move=mv((1.02, 1.08), ((0.5, 0.5), (0.48, 0.48)))),
    V("s19", "v_a2aa6001.mp4", ("seamless", 0.6), 4.0, in_=24.9, stab=True,
      move=mv((1.02, 1.07), ((0.5, 0.52), (0.5, 0.5)))),
    dict(id="s20", kind="split", tin=("swipe_r", 0.5), dur=3.8, bg="p_108347a2.jpg", panels=[
        dict(kind="photo", src="p_6563ed54.jpg", enter="left", t=0.0,
             move=mv((1.0, 1.05), ((0.48, 0.52), (0.48, 0.52))), crop_w=1.0),
        dict(kind="photo", src="p_108347a2.jpg", enter="right", t=0.3,
             move=mv((1.0, 1.05), ((0.52, 0.36), (0.52, 0.36))), crop_w=1.0),
        dict(kind="photo", src="p_84278543.jpg", enter="left", t=0.6,
             move=mv((1.0, 1.05), ((0.52, 0.45), (0.52, 0.45))), crop_w=1.0),
    ]),
    P("s21", "p_01e5d121.jpg", ("flash", 0.3), 2.2,
      move=mv((1.0, 1.14), ((0.5, 0.42), (0.5, 0.38)), ease="out")),
    P("s22", "p_d4d999c9.jpg", ("whip_l", 0.35), 2.4,
      move=mv((1.14, 1.0), ((0.5, 0.45), (0.5, 0.5)))),
    dict(id="s23", kind="card", src="p_d6f96afc.jpg", tin=("push_up", 0.45), dur=3.0,
         style="polaroid", width=0.80, scale=(1.25, 1.0), rot=(-12.0, -2.5), pos=(0.5, 0.47),
         land=0.7, fx=["sparkle"]),
    V("s24", MOV.format(9722), ("zoom", 0.45), 3.4, in_=0.0,
      move=mv((1.0, 1.06), ((0.42, 0.52), (0.45, 0.5)))),
    V("s25", MOV.format(9719), ("whip_r", 0.35), 3.2, in_=3.8,
      move=mv((1.04, 1.0), ((0.5, 0.5), (0.5, 0.5)))),
    V("s26", MOV.format(9718), ("dissolve", 0.6), 4.0, in_=13.4,
      move=mv((1.0, 1.08), ((0.5, 0.48), (0.48, 0.46)))),
    V("s27", "v_b1b789e8.mp4", ("leak", 0.8), 3.8, in_=10.4,
      move=mv((1.0, 1.06), ((0.55, 0.45), (0.6, 0.42)))),
    V("s28", "v_cec34f23.mp4", ("spin", 0.5), 3.8, in_=0.6,
      speed=[(0.0, 1.0), (2.6, 1.0), (3.2, 0.45), (3.8, 0.45)],
      move=mv((1.0, 1.08), ((0.45, 0.5), (0.45, 0.45)))),

    # =============== 01:20-02:00  CINEMATIC & EMOTIONAL: BIRTHDAY ============
    V("s29", "v_f21ec1ea.mp4", ("fade_black", 0.9), 5.3, in_=5.3,
      move=mv((1.0, 1.14), ((0.5, 0.42), (0.5, 0.36))), fx=["particles", "flare"],
      grade=dict(exp=1.0)),
    # landscape table photo: wide cinematic pan across the faces (no wall-only frames)
    dict(id="s30", kind="card", src="p_01160b3c.jpg", tin=("dissolve", 0.8), dur=5.0,
         style="feather", width=1.9, scale=(1.0, 1.0), rot=(0.0, 0.0), pos=(0.93, 0.40),
         pos_end=(0.07, 0.40), fx=["dust"]),
    V("s31", "v_f21ec1ea.mp4", ("blur", 0.6), 3.8, in_=22.4, stab=True,
      move=mv((1.0, 1.08), ((0.5, 0.42), (0.5, 0.40)))),
    V("s32", "v_f21ec1ea.mp4", ("seamless", 0.5), 3.4, in_=38.15, speed=0.8,
      freeze=1.3, stab=True, move=mv((1.02, 1.06), ((0.5, 0.42), (0.5, 0.42)))),
    # the baby looks around: slowed, then held (gentle freeze) while the camera keeps drifting
    V("s32b", "v_f21ec1ea.mp4", ("dissolve", 0.6), 2.2, in_=41.5, speed=0.3, freeze=1.0,
      freeze_style="hold", stab=True, move=mv((1.0, 1.10), ((0.60, 0.38), (0.62, 0.36)))),
    V("s33", MOV.format(9720), ("particles", 0.8), 4.4, in_=10.5, speed=0.55,
      move=mv((1.0, 1.10), ((0.5, 0.45), (0.45, 0.42))), fx=["dust"]),
    V("s34", MOV.format(9718), ("dissolve", 0.7), 4.2, in_=22.5, speed=0.55,
      move=mv((1.08, 1.0), ((0.5, 0.42), (0.5, 0.45)))),
    V("s34b", MOV.format(9720), ("iris", 0.7), 3.8, in_=22.8, speed=0.6,
      move=mv((1.0, 1.08), ((0.45, 0.42), (0.42, 0.40)))),
    V("s35", "v_cec34f23.mp4", ("leak", 0.8), 4.4, in_=77.0, speed=0.5,
      move=mv((1.0, 1.08), ((0.45, 0.42), (0.42, 0.40)))),
    V("s36", "v_b1b789e8.mp4", ("blur", 0.6), 3.8, in_=35.4, speed=0.5,
      move=mv((1.04, 1.0), ((0.6, 0.45), (0.6, 0.45)))),
    V("s36b", "v_a2aa6001.mp4", ("swipe_r", 0.5), 3.8, in_=32.2, stab=True,
      move=mv((1.0, 1.06), ((0.5, 0.55), (0.5, 0.52)))),
    V("s37", "v_2f1f2a3c.mp4", ("push_up", 0.45), 3.4, in_=22.7, stab=True,
      move=mv((1.0, 1.06), ((0.5, 0.6), (0.5, 0.58)))),

    # ======================= 02:00-02:20  CLIMAX =============================
    V("s38", MOV.format(9721), ("flash", 0.3), 3.6, in_=5.0,
      speed=[(0.0, 1.0), (1.0, 1.0), (1.6, 0.35), (3.6, 0.35)],
      move=mv((1.0, 1.10), ((0.5, 0.45), (0.5, 0.42))), fx=["leak_soft"]),
    V("s39", MOV.format(9722), ("zoom", 0.45), 2.8, in_=15.9, speed=0.7,
      move=mv((1.0, 1.10), ((0.5, 0.4), (0.5, 0.36)))),
    V("s40", MOV.format(9718), ("whip_l", 0.35), 2.8, in_=31.4, speed=0.8,
      move=mv((1.0, 1.06), ((0.5, 0.42), (0.5, 0.40)))),
    V("s41", "v_cec34f23.mp4", ("spin", 0.5), 2.8, in_=86.8, speed=0.8,
      move=mv((1.0, 1.06), ((0.5, 0.55), (0.5, 0.52)))),
    V("s42", "v_23cdcead.mp4", ("leak", 0.7), 2.8, in_=0.9, speed=0.8,
      move=mv((1.0, 1.06), ((0.5, 0.45), (0.5, 0.45)))),
    V("s43", "v_95d85f53.mp4", ("swipe_l", 0.45), 2.6, in_=13.3, speed=0.85,
      move=mv((1.0, 1.05), ((0.5, 0.42), (0.5, 0.4)))),
    V("s43b", "v_b1b789e8.mp4", ("burn", 0.6), 2.8, in_=88.3, speed=0.8,
      move=mv((1.0, 1.06), ((0.4, 0.55), (0.38, 0.52)))),
    V("s44", MOV.format(9717), ("whip_v", 0.4), 3.0, in_=4.4, speed=0.7,
      move=mv((1.0, 1.08), ((0.55, 0.4), (0.58, 0.38)))),

    # ======================= 02:20-02:30  FINALE =============================
    dict(id="s45", kind="card", src="p_dd9de598.jpg", tin=("particles", 0.9), dur=8.9,
         style="polaroid", width=0.90, scale=(1.18, 1.04), rot=(6.0, -1.5), pos=(0.5, 0.46),
         land=1.2, push=(1.0, 1.2), fx=["particles", "sparkle"], fade_out=2.2),
]

TRANSITION_TYPES = sorted({s["tin"][0] for s in SHOTS})


def timeline():
    """Return list of (shot, start, end) in seconds plus total length."""
    out, t = [], 0.0
    for i, s in enumerate(SHOTS):
        td = s["tin"][1] if i > 0 else 0.0
        start = t - td
        end = start + s["dur"]
        out.append((s, start, end))
        t = end
    return out, t


if __name__ == "__main__":
    tl, total = timeline()
    for s, a, b in tl:
        print(f"{s['id']}  {a:7.2f} - {b:7.2f}  ({s['dur']:.2f})  {s['tin'][0]:<10} {s.get('src', s['kind'])}")
    print("TOTAL", round(total, 2), "s")
    from collections import Counter
    print(Counter(s["tin"][0] for s in SHOTS))
