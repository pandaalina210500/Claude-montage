"""Edit decision list for THE RED THREAD OF FATE.

Each piece: id, source clip, in, out, speed map [(source_time, speed), ...].
Each transition: (piece_a -> piece_b, kind, seconds of overlap).
"""
FPS = 30
W, H = 1080, 1920

PIECES = [
    # id     clip        in     out    speed map (source time, speed)        scene
    ("p01", "6fd33430", 0.00, 14.95, [(0.00, 1.0)]),                       # S01 the thread is born
    ("p02", "e14a431b", 0.00, 6.00, [(0.00, 1.0)]),                        # S02 childhood
    ("p03", "3fe1775d", 0.00, 5.85, [(0.00, 1.0)]),                        # S03 they pass each other
    ("p04", "cca69934", 0.00, 6.00, [(0.00, 1.0), (3.80, 0.8)]),           # S04 first look (slow at eye contact)
    ("p05a", "325c77f8", 0.00, 2.85, [(0.00, 1.0)]),                       # S05 bouquet
    ("p05b", "325c77f8", 3.45, 6.04, [(3.45, 0.9)]),                       # S05 cafe, laughter, hands
    ("p06", "43e92876", 0.00, 6.04, [(0.00, 1.0), (3.20, 0.85)]),          # S06 rain dance (slow twirl)
    ("p07a", "bf39d202", 0.00, 2.95, [(0.00, 1.0)]),                       # S07 meadow walk + thread close-up
    ("p07b", "bf39d202", 3.70, 6.04, [(3.70, 0.85)]),                      # S07 sunset embrace (skips a distorted whip-pan)
    ("p08", "855427a1", 0.00, 6.04, [(0.00, 1.0), (2.75, 0.8)]),           # S08 proposal (slow from "yes")
    ("p09a", "63e4a6e2", 0.00, 1.60, [(0.00, 1.0)]),                       # S09 bride & groom (cut before the squeezed face)
    ("p09b", "63e4a6e2", 2.10, 6.04, [(2.10, 1.0), (3.45, 0.85)]),         # S09 hands, first dance
    ("p10", "2f7775ef", 0.00, 6.88, [(0.00, 0.9)]),                        # S10 together in old age, thread heart
    ("p11", "b6d8034f", 0.00, 3.20, [(0.00, 0.32)]),                       # S11 promo finale
]

TRANSITIONS = {
    ("p01", "p02"): ("gold", 0.8),      # golden particles: birth -> childhood
    ("p02", "p03"): ("thread", 1.1),    # red thread sweeps: childhood -> grown up
    ("p03", "p04"): ("dissolve", 0.6),
    ("p04", "p05a"): ("dissolve", 0.5),
    ("p05a", "p05b"): ("leak", 0.5),
    ("p05b", "p06"): ("leak_rose", 0.9),  # winter -> spring
    ("p06", "p07a"): ("leak_sun", 0.8),   # spring -> summer
    ("p07a", "p07b"): ("dissolve", 0.35),
    ("p07b", "p08"): ("navy", 0.9),       # sunset -> starry night
    ("p08", "p09a"): ("gold", 0.8),
    ("p09a", "p09b"): ("dissolve", 0.3),
    ("p09b", "p10"): ("memory", 1.4),     # wedding -> old age: a flash of memory
    ("p10", "p11"): ("heart", 1.0),       # heart of thread -> heart of thread
}


def piece_duration(p):
    _, _, t0, t1, smap = p
    d = 0.0
    for i, (s, v) in enumerate(smap):
        e = smap[i + 1][0] if i + 1 < len(smap) else t1
        d += (e - max(s, t0)) / v
    return d


def setpts_expr(p):
    """setpts expression (after PTS-STARTPTS) mapping source time to output time."""
    _, _, t0, t1, smap = p
    # segments in local time (source - t0)
    segs, acc = [], 0.0
    for i, (s, v) in enumerate(smap):
        a = max(s, t0) - t0
        b = (smap[i + 1][0] if i + 1 < len(smap) else t1) - t0
        segs.append((a, b, v, acc))
        acc += (b - a) / v
    expr = None
    for a, b, v, base in reversed(segs):
        e = f"({base:.6f}+(T-{a:.6f})/{v})"
        expr = e if expr is None else f"if(lt(T,{b:.6f}),{e},{expr})"
    return f"({expr})/TB"
