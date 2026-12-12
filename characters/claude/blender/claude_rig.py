"""Procedural 3D model of the CLAUDE character (Alina x Claude project).

Builds the character from the locked design spec (rounded terracotta cube,
espresso pill eyes, pixel blush, glowing seams, headphones, stubby limbs) and
renders reference sheets with Cycles. Every render rebuilds the scene from
scratch, so each expression / view is guaranteed to use the identical model.

Run with the `bpy` module (pip install bpy==5.3.1):
  python claude_rig.py --mode turnaround --out turn.png
  python claude_rig.py --mode expression --expr happy --out happy.png
  python claude_rig.py --mode viseme --viseme A --out a.png
  python claude_rig.py --mode glb --out claude.glb
"""
import argparse
import math
import sys

import bpy  # noqa: E402  (bpy must be imported before bmesh/mathutils)
import bmesh
from mathutils import Euler, Vector

# ----------------------------------------------------------------- design spec
BODY_W, BODY_D, BODY_H = 2.0, 1.7, 2.0          # cube body (units ~ 12 cm)
BODY_Z0 = 0.55                                   # bottom of body (legs below)
BODY_ZC = BODY_Z0 + BODY_H / 2                   # 1.55
BODY_BEVEL = 0.3
FRONT_Y = -BODY_D / 2                            # face plane
SHOULDER = (BODY_W / 2 - 0.02, -0.3, 1.2)
EYE_X, EYE_Z = 0.3, BODY_ZC + 0.2
EYE_W, EYE_H = 0.17, 0.42
MOUTH_Z = BODY_ZC - 0.17
BLUSH_X, BLUSH_Z = 0.5, BODY_ZC - 0.07

PALETTE = {
    "body": (0.92, 0.2, 0.045),        # warm terracotta orange (linear)
    "espresso": (0.035, 0.018, 0.012),
    "blush": (1.0, 0.3, 0.3),
    "seam": (1.0, 0.7, 0.35),
    "cream": (0.91, 0.84, 0.72),
    "mouth_in": (0.16, 0.025, 0.02),
    "tongue": (0.85, 0.28, 0.25),
    "teeth": (0.95, 0.93, 0.88),
    "gold": (1.0, 0.72, 0.25),
    "silver": (0.62, 0.62, 0.64),
    "black": (0.01, 0.01, 0.012),
    "sweat": (0.45, 0.75, 1.0),
    "orange_emb": (1.0, 0.33, 0.06),
}


# ----------------------------------------------------------------- utilities
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def material(name, color, rough=0.45, metal=0.0, sss=0.0, coat=0.0,
             emit=0.0, emit_color=None, alpha=1.0):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    p = m.node_tree.nodes.get("Principled BSDF")
    p.inputs["Base Color"].default_value = (*color, 1.0)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = (1.0, 0.45, 0.25)
        p.inputs["Subsurface Scale"].default_value = 0.12
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.12
    if emit:
        p.inputs["Emission Color"].default_value = (*(emit_color or color), 1.0)
        p.inputs["Emission Strength"].default_value = emit
    if alpha < 1.0:
        p.inputs["Alpha"].default_value = alpha
    return m


def M(key, **kw):
    presets = {
        "body": dict(rough=0.42, sss=0.18, coat=0.25),
        "espresso": dict(rough=0.12, coat=1.0),
        "blush": dict(rough=0.6, emit=0.08),
        "seam": dict(rough=0.3, emit=2.2),
        "cream": dict(rough=0.5),
        "mouth_in": dict(rough=0.4),
        "tongue": dict(rough=0.4),
        "teeth": dict(rough=0.3),
        "gold": dict(rough=0.25, emit=4.0),
        "silver": dict(rough=0.25, metal=0.9),
        "black": dict(rough=0.15, coat=1.0),
        "sweat": dict(rough=0.05, coat=1.0, emit=0.3),
        "orange_emb": dict(rough=0.35, emit=0.35),
    }
    args = dict(presets.get(key, {}))
    args.update(kw)
    return material(key, PALETTE[key], **args)


def link(obj, parent=None):
    if obj.name not in bpy.context.scene.collection.objects:
        bpy.context.scene.collection.objects.link(obj)
    if parent is not None:
        obj.parent = parent
    return obj


def rounded_box(name, size, loc, bevel, mat, segs=8, parent=None, rot=(0, 0, 0)):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co.x *= size[0]
        v.co.y *= size[1]
        v.co.z *= size[2]
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    link(ob, parent)
    bev = ob.modifiers.new("bevel", "BEVEL")
    bev.width = min(bevel, min(size) / 2 - 1e-3)
    bev.segments = segs
    bev.limit_method = "NONE"
    ob.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
    ob.data.materials.append(mat)
    return ob


def flat_shape(name, polys, mat, thickness=0.01, parent=None, loc=(0, 0, 0),
               rot=(0, 0, 0)):
    """polys: list of 2D outlines (u, v) drawn in the XZ plane. The shape is
    extruded toward -Y (toward the viewer), occupying y in [-thickness, 0]."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for poly in polys:
        verts = [bm.verts.new((u, 0.0, v)) for u, v in poly]
        bm.faces.new(verts)
    ext = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    moved = [e for e in ext["geom"] if isinstance(e, bmesh.types.BMVert)]
    bmesh.ops.translate(bm, verts=moved, vec=(0, -thickness, 0))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    link(ob, parent)
    ob.data.materials.append(mat)
    return ob


def tube(name, pts, radius, mat, parent=None, loc=(0, 0, 0), res=12, smooth=True):
    """A rounded stroke through 3D points (local coords)."""
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 6
    cu.use_fill_caps = True
    cu.resolution_u = res
    if smooth:
        sp = cu.splines.new("BEZIER")
        sp.bezier_points.add(len(pts) - 1)
        for bp, p in zip(sp.bezier_points, pts):
            bp.co = p
            bp.handle_left_type = bp.handle_right_type = "AUTO"
    else:
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for sp_pt, p in zip(sp.points, pts):
            sp_pt.co = (*p, 1.0)
    ob = bpy.data.objects.new(name, cu)
    ob.location = loc
    link(ob, parent)
    ob.data.materials.append(mat)
    return ob


def ellipse(cx, cz, rx, rz, n=40, a0=0.0, a1=2 * math.pi):
    return [(cx + rx * math.cos(a0 + (a1 - a0) * i / n),
             cz + rz * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n)]


def rrect(cx, cz, w, h, r, n=6):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    out = []
    for (ox, oz, a) in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90),
                        (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(n + 1):
            t = math.radians(a + 90 * i / n)
            out.append((cx + ox + r * math.cos(t), cz + oz + r * math.sin(t)))
    return out


def star4(cx, cz, r, inner=0.28):
    pts = []
    for i in range(8):
        rr = r if i % 2 == 0 else r * inner
        a = math.radians(90 + 45 * i)
        pts.append((cx + rr * math.cos(a), cz + rr * math.sin(a)))
    return pts


def starburst(r_in=0.06, r_out=0.24, rays=12, w=0.035):
    polys = [ellipse(0, 0, r_in * 0.9, r_in * 0.9, 24)]
    for i in range(rays):
        a = 2 * math.pi * i / rays
        d = Vector((math.cos(a), math.sin(a)))
        n = Vector((-d.y, d.x)) * (w / 2)
        p0, p1 = d * r_in * 0.7, d * r_out
        polys.append([tuple(p0 + n), tuple(p1 + n), tuple(p1 - n), tuple(p0 - n)])
    return polys


# ----------------------------------------------------------------- character
class Claude:
    def __init__(self, yaw=0.0, loc=(0, 0, 0), lean=0.0, squash=1.0):
        self.root = link(bpy.data.objects.new("CLAUDE", None))
        self.root.location = loc
        self.root.rotation_euler = Euler((math.radians(lean), 0, math.radians(yaw)))
        # body pivot sits at the feet so squash / lean read naturally
        self.body_pivot = link(bpy.data.objects.new("body_pivot", None), self.root)
        self.body_pivot.location = (0, 0, BODY_Z0)
        self.body_pivot.scale = (1 / math.sqrt(squash), 1 / math.sqrt(squash), squash)
        P = self.body_pivot
        zc = BODY_ZC - BODY_Z0
        self.body = rounded_box("body", (BODY_W, BODY_D, BODY_H), (0, 0, zc),
                                BODY_BEVEL, M("body"), segs=10, parent=P)
        # glowing seam lines on front and back faces
        seam = M("seam")
        for y, nm in ((FRONT_Y - 0.004, "seam_front"), (-FRONT_Y + 0.004, "seam_back")):
            outline = rrect(0, zc, BODY_W - 0.62, BODY_H - 0.62, 0.16, 8)
            tube(nm, [(u, y, v) for u, v in outline + outline[:1]], 0.012, seam,
                 parent=P, smooth=False)
        self.face = link(bpy.data.objects.new("face", None), P)
        self.face.location = (0, FRONT_Y, zc)
        self.legs()
        self.headphones()
        self.arm_l = self.arm(-1)
        self.arm_r = self.arm(+1)

    # --- parts
    def legs(self):
        for s in (-1, 1):
            rounded_box(f"leg_{s}", (0.46, 0.56, 0.62), (s * 0.46, -0.02, 0.31), 0.12,
                        M("body"), parent=self.root)

    def headphones(self):
        P = self.body_pivot
        zc = BODY_ZC - BODY_Z0
        esp = material("hp", (0.06, 0.035, 0.025), rough=0.35, coat=0.4)
        cush = material("hp_cushion", (0.09, 0.055, 0.04), rough=0.8)
        cup_z = zc + 0.5
        for s in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=0.47, depth=0.24,
                                                location=(s * (BODY_W / 2 + 0.17), 0, cup_z),
                                                rotation=(0, math.radians(90), 0))
            cup = bpy.context.object
            cup.name = f"cup_{s}"
            cup.parent = P
            cup.data.materials.append(esp)
            bev = cup.modifiers.new("bevel", "BEVEL")
            bev.width, bev.segments = 0.06, 6
            bpy.ops.object.shade_smooth()
            cup.modifiers.new("wn", "WEIGHTED_NORMAL").keep_sharp = True
            bpy.ops.mesh.primitive_torus_add(major_radius=0.36, minor_radius=0.095,
                                             major_segments=64, minor_segments=24,
                                             location=(s * (BODY_W / 2 + 0.04), 0, cup_z),
                                             rotation=(0, math.radians(90), 0))
            cu = bpy.context.object
            cu.parent = P
            cu.data.materials.append(cush)
            bpy.ops.object.shade_smooth()
            # orange starburst emblem on the outer face of the cup
            flat_shape(f"emblem_{s}", starburst(0.06, 0.29, 12, 0.045), M("orange_emb"),
                       0.01, parent=P, loc=(s * (BODY_W / 2 + 0.295), 0, cup_z),
                       rot=(0, 0, 90 * s))
            ring = ellipse(0, 0, 0.42, 0.42, 64)
            tube(f"cup_ring_{s}", [(s * (BODY_W / 2 + 0.295), u, cup_z + v) for u, v in ring + ring[:1]],
                 0.01, M("orange_emb"), parent=P, smooth=False)
        band = []
        for i in range(41):
            a = math.pi * i / 40
            band.append(((BODY_W / 2 + 0.16) * math.cos(a), 0, cup_z + 0.2 + 0.47 * math.sin(a)))
        band_ob = tube("band", band, 0.1, esp, parent=P)
        band_ob.scale = (1, 1.7, 1)

    def arm(self, s):
        sh = link(bpy.data.objects.new(f"shoulder_{s}", None), self.root)
        sh.location = (s * SHOULDER[0], SHOULDER[1], SHOULDER[2])
        rounded_box(f"arm_{s}", (0.3, 0.3, 0.42), (0, 0, -0.18), 0.12, M("body"), parent=sh)
        rounded_box(f"hand_{s}", (0.38, 0.34, 0.34), (0, 0, -0.5), 0.15, M("body"), parent=sh)
        rounded_box(f"thumb_{s}", (0.13, 0.14, 0.2), (-s * 0.17, -0.12, -0.44), 0.06,
                    M("body"), parent=sh, rot=(0, s * 20, 0))
        self.pose_arm(sh, s, 22)
        return sh

    @staticmethod
    def pose_arm(sh, s, spread, forward=0.0, twist=0.0):
        """spread: degrees away from the body in the front plane (0 = down,
        90 = horizontal, 160 = up). forward: degrees swung toward the camera."""
        sh.rotation_mode = "XYZ"
        sh.rotation_euler = Euler((math.radians(-forward), math.radians(-s * spread),
                                   math.radians(twist)))

    def aim_arm(self, sh, target, max_stretch=1.25):
        """Point the arm so the hand reaches a root-space target."""
        d = Vector(target) - sh.location
        q = (-d).to_track_quat("Z", "Y")
        sh.rotation_mode = "QUATERNION"
        sh.rotation_quaternion = q
        stretch = min(max(d.length / 0.5, 0.8), max_stretch)
        sh.scale = (1, 1, stretch)

    # --- face
    def eyes(self, kind="normal", **kw):
        F, esp = self.face, M("espresso")
        y = -0.012
        dx, dz = kw.get("look", (0, 0))
        for s in (-1, 1):
            k = kind if kind != "wink" else ("normal" if s < 0 else "arc")
            if kind == "laugh":
                k = "chev_r" if s < 0 else "chev_l"
            if kind == "uneven":
                k = "tall" if s < 0 else "short"
            x, z = s * EYE_X + dx, EYE_Z - BODY_ZC + dz
            if k in ("normal", "tall", "short"):
                h = {"normal": EYE_H, "tall": EYE_H * 1.25, "short": EYE_H * 0.8}[k]
                w = EYE_W * (1.15 if k == "tall" else 1.0)
                h *= kw.get("h_scale", 1.0)
                flat_shape(f"eye_{s}", [rrect(x, z, w, h, w / 2, 8)], esp, 0.025, F, (0, y, 0))
                flat_shape(f"eyehl_{s}", [ellipse(x - w * 0.18, z + h * 0.28, w * 0.13, w * 0.17, 20)],
                           material("eye_hl", (1, 1, 1), rough=0.2, emit=1.5), 0.004, F, (0, y - 0.026, 0))
            elif k == "arc":
                pts = [(x - 0.13, y - 0.02, z - 0.03), (x, y - 0.02, z + 0.07), (x + 0.13, y - 0.02, z - 0.03)]
                tube(f"eye_{s}", pts, 0.032, esp, F)
            elif k in ("chev_l", "chev_r"):
                d = 1 if k == "chev_r" else -1
                pts = [(x - d * 0.1, y - 0.02, z + 0.11), (x + d * 0.08, y - 0.02, z), (x - d * 0.1, y - 0.02, z - 0.11)]
                tube(f"eye_{s}", pts, 0.034, esp, F, smooth=False)
            elif k == "flat":
                flat_shape(f"eye_{s}", [rrect(x, z - 0.1, 0.24, 0.07, 0.035, 6)], esp, 0.025, F, (0, y, 0))
            elif k == "star":
                flat_shape(f"eye_{s}", [star4(x, z, 0.2, 0.3)], M("gold"), 0.03, F, (0, y, 0))

    def blush(self):
        F, m = self.face, M("blush")
        for s in (-1, 1):
            for i in (0, 1):
                cx = s * BLUSH_X + (i - 0.5) * 0.085
                flat_shape(f"blush_{s}{i}", [rrect(cx, BLUSH_Z - BODY_ZC, 0.075, 0.075, 0.012, 2)],
                           m, 0.006, F, (0, -0.008, 0))

    def mouth(self, kind="smile", w=1.0):
        F, esp = self.face, M("espresso")
        z, y = MOUTH_Z - BODY_ZC, -0.01

        def line(pts, r=0.024):
            tube("mouth", [(u, y - 0.012, z + v) for u, v in pts], r, esp, F)

        def opening(outline, tongue=True, teeth=False):
            flat_shape("mouth", [[(u, z + v) for u, v in outline]], M("mouth_in"), 0.012, F, (0, y, 0))
            rim = [(u, y - 0.013, z + v) for u, v in outline + outline[:1]]
            tube("mouth_rim", rim, 0.011, esp, F, smooth=False)
            xs = [u for u, _ in outline]
            zs = [v for _, v in outline]
            mw, mh = max(xs) - min(xs), max(zs) - min(zs)
            if tongue and mh > 0.07:
                tz = min(zs) + mh * 0.22
                flat_shape("tongue", [ellipse(sum(xs) / len(xs), z + tz, mw * 0.3, mh * 0.2, 24)],
                           M("tongue"), 0.004, F, (0, y - 0.013, 0))
            if teeth:
                flat_shape("teeth", [rrect(sum(xs) / len(xs), z + max(zs) - 0.022, mw * 0.62, 0.032, 0.01, 3)],
                           M("teeth"), 0.004, F, (0, y - 0.013, 0))

        def dshape(wd, dp, top=0.0):
            arc = [(wd / 2 * math.cos(a), top - dp * math.sin(a))
                   for a in [math.pi * i / 24 for i in range(25)]]
            return arc[::-1] if False else arc

        if kind == "smile":
            line([(-0.14 * w, 0.03), (0, -0.045), (0.14 * w, 0.03)])
        elif kind == "smirk":
            line([(-0.12, -0.02), (0.04, -0.03), (0.15, 0.05)])
        elif kind == "flat":
            line([(-0.08, 0.0), (0.0, -0.008), (0.08, 0.0)])
        elif kind == "wavy":
            line([(-0.16, 0.0), (-0.08, 0.035), (0.0, -0.01), (0.08, 0.035), (0.16, 0.0)], 0.02)
        elif kind == "open_smile":
            opening(dshape(0.3 * w, 0.17 * w, 0.03))
        elif kind == "laugh":
            opening(dshape(0.36, 0.26, 0.06))
        elif kind == "o":
            opening(ellipse(0, -0.02, 0.055, 0.07, 32), tongue=False)
        # --- visemes for lip-sync (Russian phoneme groups)
        elif kind == "V_MBP":
            line([(-0.11, 0.0), (0, -0.004), (0.11, 0.0)], 0.022)
        elif kind == "V_A":
            opening(ellipse(0, -0.05, 0.12, 0.12, 40), teeth=True)
        elif kind == "V_O":
            opening(ellipse(0, -0.04, 0.085, 0.1, 40))
        elif kind == "V_U":
            opening(ellipse(0, -0.02, 0.045, 0.055, 32), tongue=False)
        elif kind == "V_I":
            opening(rrect(0, -0.01, 0.28, 0.07, 0.035, 6), tongue=False, teeth=True)
        elif kind == "V_E":
            opening(rrect(0, -0.025, 0.24, 0.11, 0.05, 6), teeth=True)
        elif kind == "V_FV":
            opening(rrect(0, -0.005, 0.22, 0.05, 0.025, 6), tongue=False, teeth=True)
        elif kind == "V_LTDN":
            opening(rrect(0, -0.03, 0.2, 0.11, 0.05, 6), teeth=True)
        elif kind == "V_SH":
            opening(rrect(0, -0.025, 0.14, 0.1, 0.045, 6), tongue=False, teeth=True)


# ----------------------------------------------------------------- props
def pixel_bubble(loc, cell=0.085, yaw=0):
    root = link(bpy.data.objects.new("bubble", None))
    root.location = loc
    root.rotation_euler = (0, 0, math.radians(yaw))
    rows = ["..XXXXX..", ".XXXXXXX.", "XXXXXXXXX", "XXXXXXXXX", "XXXXXXXXX", ".XXXXXXX.", "..XXXXX.."]
    orange = {(2, 3), (3, 3), (2, 4), (3, 4), (5, 2), (6, 2), (5, 3), (6, 3), (4, 5)}
    outline = material("bubble_line", (0.05, 0.03, 0.025), rough=0.5)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch != "X":
                continue
            m = M("orange_emb") if (c, r) in orange else M("cream", emit=0.6)
            rounded_box(f"px_{r}_{c}", (cell * 0.96, cell * 0.5, cell * 0.96),
                        ((c - 4) * cell, 0, (3 - r) * cell), 0.01, m, segs=2, parent=root)
    for i, (dx, dz, s) in enumerate(((-0.55, -0.42, 0.11), (-0.72, -0.6, 0.075))):
        rounded_box(f"trail_{i}", (s, s * 0.5, s), (dx, 0, dz), 0.01, M("cream", emit=0.6),
                    segs=2, parent=root)
    return root


def text3d(body, loc, size, mat, rot=(90, 0, 0), extrude=0.03):
    cu = bpy.data.curves.new("txt", "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.bevel_depth = 0.008
    cu.align_x = "CENTER"
    ob = bpy.data.objects.new("txt", cu)
    ob.location = loc
    ob.rotation_euler = Euler([math.radians(a) for a in rot])
    link(ob)
    ob.data.materials.append(mat)
    return ob


def spark_lines(center, n=5, r0=0.25, r1=0.45, a0=30, a1=150, mat=None):
    for i in range(n):
        a = math.radians(a0 + (a1 - a0) * i / max(n - 1, 1))
        p0 = Vector(center) + Vector((math.cos(a) * r0, -0.3, math.sin(a) * r0))
        p1 = Vector(center) + Vector((math.cos(a) * r1, -0.3, math.sin(a) * r1))
        tube(f"spark{i}", [tuple(p0), tuple(p1)], 0.025, mat or M("gold"), smooth=False)


def sunglasses(face):
    cell = 0.07
    rows = ["XXXXXXXXXXXXXXXX",
            ".XXXXXX..XXXXXX.",
            ".XWWXXX..XWWXXX.",
            ".XXXXXX..XXXXXX.",
            "..XXXX....XXXX.."]
    blk = M("black")
    wht = material("shine", (1, 1, 1), rough=0.2, emit=1.0)
    for r, row in enumerate(rows):
        for c, ch in enumerate(row):
            if ch == ".":
                continue
            m = wht if ch == "W" else blk
            rounded_box(f"sg_{r}_{c}", (cell, 0.04, cell),
                        ((c - 7.5) * cell, -0.05, EYE_Z - BODY_ZC + 0.2 - r * cell), 0.008, m,
                        segs=2, parent=face)


def sweat(loc, scale=1.0):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07 * scale, location=loc, segments=24, ring_count=16)
    d = bpy.context.object
    d.scale = (0.75, 0.75, 1.25)
    bpy.ops.object.shade_smooth()
    d.data.materials.append(M("sweat"))
    bpy.ops.mesh.primitive_cone_add(radius1=0.052 * scale, depth=0.12 * scale,
                                    location=(loc[0], loc[1], loc[2] + 0.1 * scale))
    c = bpy.context.object
    bpy.ops.object.shade_smooth()
    c.data.materials.append(M("sweat"))


def laptop(loc, yaw=0, open_deg=105, scale=1.0):
    root = link(bpy.data.objects.new("laptop", None))
    root.location = loc
    root.scale = (scale, scale, scale)
    root.rotation_euler = (0, 0, math.radians(yaw))
    rounded_box("lt_base", (1.5, 1.0, 0.06), (0, 0, 0.03), 0.02, M("silver"), segs=3, parent=root)
    hinge = link(bpy.data.objects.new("hinge", None), root)
    hinge.location = (0, 0.5, 0.06)
    hinge.rotation_euler = (math.radians(open_deg - 90), 0, 0)
    rounded_box("lt_lid", (1.5, 0.05, 1.0), (0, 0, 0.5), 0.02, M("silver"), segs=3, parent=hinge)
    flat_shape("lt_screen", [rrect(0, 0.5, 1.36, 0.86, 0.02)],
               material("screen", (0.25, 0.35, 0.6), rough=0.2, emit=1.2), 0.004,
               hinge, (0, -0.03, 0))
    return root


# ----------------------------------------------------------------- scene
def setup_scene(res, samples=96):
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = samples
    sc.cycles.use_denoising = True
    try:
        sc.cycles.denoiser = "OPENIMAGEDENOISE"
    except Exception:
        pass
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.film_transparent = True
    sc.view_settings.view_transform = "Standard"
    sc.view_settings.exposure = -0.35
    world = bpy.data.worlds.new("world")
    sc.world = world
    try:
        world.use_nodes = True
    except Exception:
        pass
    bg = world.node_tree.nodes.get("Background")
    bg.inputs["Color"].default_value = (*PALETTE["cream"], 1)
    bg.inputs["Strength"].default_value = 0.4
    # shadow-catcher floor
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    bpy.context.object.is_shadow_catcher = True

    def area(name, loc, energy, color, size, target=(0, 0, 1.5), shadow=True):
        li = bpy.data.lights.new(name, "AREA")
        li.energy, li.color, li.size = energy, color, size
        li.use_shadow = shadow
        ob = link(bpy.data.objects.new(name, li))
        ob.location = loc
        d = Vector(target) - Vector(loc)
        ob.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        return ob

    area("key", (-5, -6, 6.5), 1500, (1.0, 0.86, 0.7), 4)
    area("fill", (6, -5, 2.5), 450, (0.78, 0.84, 1.0), 5, shadow=False)
    area("rim", (2.5, 6, 6), 1400, (1.0, 0.78, 0.55), 3, shadow=False)
    area("rim2", (-4, 5, 3), 600, (0.65, 0.72, 1.0), 3, shadow=False)
    area("top", (0.5, -1, 9), 700, (1.0, 0.95, 0.9), 5, target=(0, 0, 0))
    return sc


def camera(loc, target, lens=50, ortho_scale=None):
    cam = bpy.data.cameras.new("cam")
    if ortho_scale:
        cam.type = "ORTHO"
        cam.ortho_scale = ortho_scale
    else:
        cam.lens = lens
    ob = link(bpy.data.objects.new("cam", cam))
    ob.location = loc
    ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.camera = ob
    return ob


# ----------------------------------------------------------------- expressions
def build_expression(expr):
    c = None
    if expr == "neutral":
        c = Claude(yaw=-18)
        c.eyes("normal"); c.blush(); c.mouth("smile")
    elif expr == "happy":
        c = Claude(yaw=-15, squash=1.03)
        c.eyes("arc"); c.blush(); c.mouth("open_smile")
        c.pose_arm(c.arm_l, -1, 150); c.pose_arm(c.arm_r, 1, 150)
        spark_lines((-1.5, 0, 2.4), 4, 0.15, 0.4, 100, 200)
        spark_lines((1.5, 0, 2.4), 4, 0.15, 0.4, -20, 80)
    elif expr == "thinking":
        c = Claude(yaw=-18)
        c.eyes("normal", look=(0.07, 0.06), h_scale=0.9); c.blush(); c.mouth("flat")
        c.aim_arm(c.arm_r, (0.42, -1.12, 1.05))
        pixel_bubble((1.15, -0.4, 3.55), 0.085, -18)
    elif expr == "surprised":
        c = Claude(yaw=-15, squash=1.07)
        c.eyes("tall"); c.blush(); c.mouth("o")
        c.pose_arm(c.arm_l, -1, 70); c.pose_arm(c.arm_r, 1, 70)
        text3d("!!", (1.25, -0.6, 3.15), 0.7, M("orange_emb"), rot=(90, 0, -15))
    elif expr == "laughing":
        c = Claude(yaw=-15, squash=0.93, lean=-7)
        c.eyes("laugh"); c.blush(); c.mouth("laugh")
        c.aim_arm(c.arm_l, (-0.55, -1.15, 0.75)); c.aim_arm(c.arm_r, (0.55, -1.15, 0.75))
        spark_lines((1.4, 0, 2.6), 3, 0.15, 0.4, 0, 70, M("orange_emb"))
    elif expr == "tired":
        c = Claude(yaw=-25, lean=9, squash=0.9, loc=(0.35, 0, 0))
        c.eyes("flat"); c.blush(); c.mouth("flat")
        c.pose_arm(c.arm_l, -1, 6, forward=8); c.pose_arm(c.arm_r, 1, 6, forward=8)
        laptop((-1.2, -1.45, 0), yaw=20, open_deg=100, scale=0.55)
        text3d("z", (1.3, -0.5, 2.55), 0.4, M("cream", emit=0.6), rot=(90, 0, -12))
        text3d("Z", (1.68, -0.5, 2.9), 0.55, M("cream", emit=0.6), rot=(90, 0, -12))
    elif expr == "excited":
        c = Claude(yaw=-15, loc=(0, 0, 0.3), squash=1.05)
        c.eyes("star"); c.blush(); c.mouth("open_smile", 1.1)
        c.pose_arm(c.arm_l, -1, 125); c.pose_arm(c.arm_r, 1, 125)
        for p, s in (((-1.45, -0.5, 3.3), 0.22), ((1.5, -0.5, 3.0), 0.28), ((-1.7, -0.5, 1.6), 0.16), ((1.75, -0.5, 1.8), 0.14)):
            flat_shape("sparkle", [star4(p[0], p[2], s, 0.25)], M("gold"), 0.03, loc=(0, p[1], 0), rot=(0, 0, -15))
    elif expr == "sarcastic":
        c = Claude(yaw=-20)
        c.eyes("normal", h_scale=0.7); c.blush(); c.mouth("smirk")
        sunglasses(c.face)
        c.aim_arm(c.arm_l, (0.35, -1.12, 1.05)); c.aim_arm(c.arm_r, (-0.3, -1.2, 1.15))
        flat_shape("sparkle", [star4(-1.35, 2.75, 0.22, 0.25)], M("gold"), 0.03, loc=(0, -0.5, 0))
    elif expr == "panic":
        c = Claude(yaw=-15, lean=-4, squash=1.04)
        c.eyes("uneven"); c.blush(); c.mouth("wavy")
        c.pose_arm(c.arm_l, -1, 155, forward=10); c.pose_arm(c.arm_r, 1, 105, forward=-10)
        for p, s in (((-1.3, -0.4, 3.1), 1.3), ((1.35, -0.4, 3.25), 1.1), ((1.6, -0.4, 2.7), 0.9), ((-1.55, -0.4, 2.55), 0.8)):
            sweat(p, s)
    else:
        raise SystemExit(f"unknown expression {expr}")
    return c


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", required=True, choices=["turnaround", "expression", "viseme", "glb"])
    ap.add_argument("--expr", default="neutral")
    ap.add_argument("--viseme", default="V_A")
    ap.add_argument("--out", required=True)
    ap.add_argument("--res", type=int, nargs=2)
    ap.add_argument("--samples", type=int, default=96)
    a = ap.parse_args(argv)

    reset()
    if a.mode == "glb":
        c = Claude()
        c.eyes("normal"); c.blush(); c.mouth("smile")
        bpy.ops.export_scene.gltf(filepath=a.out, export_apply=True)
        return
    if a.mode == "turnaround":
        setup_scene(tuple(a.res or (2700, 1000)), a.samples)
        for x, yaw in ((-4.2, 0), (-1.4, -45), (1.4, -90), (4.2, 180)):
            c = Claude(yaw=yaw, loc=(x, 0, 0))
            c.eyes("normal"); c.blush(); c.mouth("smile")
        camera((0, -30, 1.55), (0, 0, 1.55), ortho_scale=12.0)
    elif a.mode == "expression":
        setup_scene(tuple(a.res or (900, 900)), a.samples)
        build_expression(a.expr)
        camera((0.3, -6.3, 2.45), (0, 0, 1.72), lens=50)
    elif a.mode == "viseme":
        setup_scene(tuple(a.res or (500, 500)), a.samples)
        c = Claude(yaw=0)
        c.eyes("normal"); c.blush(); c.mouth(a.viseme)
        camera((0, -12, BODY_ZC + 0.05), (0, 0, BODY_ZC + 0.05), ortho_scale=1.65)
    bpy.context.scene.render.filepath = a.out
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
