"""Shape the Mixamo avatar (public/models/om.glb) into Om's likeness.

  blender -b -P scripts/om-likeness.py -- <plain.glb> <out.glb>

<plain.glb> is om.glb without meshopt/quantisation/WebP (Blender's importer
cannot read those): scripts/avatar.mjs unpacks it, runs this, and packs the
result again. Works in the rest pose, in the rig's own units (cm, z up, face
towards -y). Steps: warp the head and body (slim jaw, neck and arms, softer
nose, a slight smile), repaint the face (thin moustache, straight brows, clean
skin), replace the fringe with short wavy hair swept up off the forehead, and
switch on the normal maps, which the Mixamo merge had left at strength 0.
"""
import math
import sys

import bmesh
import bpy
import numpy as np
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

src, dst = sys.argv[sys.argv.index("--") + 1:][:2]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=src)
arm = [o for o in bpy.data.objects if o.type == "ARMATURE"][0]
arm.data.pose_position = "REST"
bpy.context.view_layer.update()
for o in list(bpy.data.objects):  # bone-shape helper the importer adds
    if o.type == "MESH" and not o.vertex_groups:
        bpy.data.objects.remove(o)
rnd = np.random.default_rng(7)
CX = 0.5  # the face's centre line


def ss(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def world(o):
    n = len(o.data.vertices)
    v = np.empty(n * 3)
    o.data.vertices.foreach_get("co", v)
    m = np.array(o.matrix_world)
    return v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def set_world(o, w):
    m = np.linalg.inv(np.array(o.matrix_world))
    o.data.vertices.foreach_set("co", (w @ m[:3, :3].T + m[:3, 3]).ravel())
    o.data.update()


# ---------- Shape ----------
def warp(p):
    p = p.copy()
    X, y, z = p[:, 0] - CX, p[:, 1].copy(), p[:, 2].copy()
    ax, sg = np.abs(X), np.sign(X)
    head = ss(149.5, 156, z)
    # Narrower face: below the eyes everything draws in towards the chin; at
    # eye level only the sides do, so the eyes stay on their bones.
    k = 4.3 * ss(163.2, 166.8, z)
    s = np.interp(z, [150, 156, 159, 163, 168, 172, 177], [1, 0.84, 0.85, 0.89, 0.86, 0.92, 0.98])
    ax = np.where(ax > k, k + (ax - k) * s, ax)
    front = ss(-5, -9, y)
    ax *= 1 - 0.12 * ss(160, 156.5, z) * front * head  # tapering chin
    # Neck depth.
    nk = ss(149.5, 153, z) * ss(158, 155, z)
    y += nk * -0.12 * (y - 0.5)
    g = lambda cx, cz, r: np.exp(-((ax - cx) ** 2 + (z - cz) ** 2) / (r * r)) * ss(-7.5, -9.5, p[:, 1])
    # Nose: a little wider at the nostrils, softer bridge and tip.
    n = ss(163.0, 163.9, z) * ss(167, 164.8, z) * ss(2.6, 1.6, ax) * ss(-10.2, -11.2, p[:, 1])
    ax *= 1 + 0.2 * n
    y += 0.55 * g(0, 164.4, 1.5) + 0.25 * g(0, 167, 1.6)
    # Heavy brow ridge back, cheeks forward.
    y += 0.3 * g(1.5, 170, 2.4)
    y -= 0.3 * g(4.0, 164.6, 1.7)
    # Fuller lips, then the smile: corners out, back and up.
    lip = ss(2.7, 1.7, ax) * np.exp(-(((z - 161.15) / 0.95) ** 2)) * ss(-9.5, -10.5, p[:, 1])
    z += lip * (z - 161.15) * 0.16
    y -= 0.2 * lip
    c = g(2.75 * 0.89, 161.2, 1.15)
    z += 0.5 * c
    ax += 0.3 * c
    y += 0.22 * c
    # Lean build: torso, then arms about their own axis.
    t = ss(151, 145, z) * ss(86, 92, z)
    sx = np.interp(z, [88, 100, 118, 138, 150], [0.95, 0.9, 0.88, 0.92, 0.97])
    core = np.minimum(ax, 15)
    sh = core * (1 - sx) * ss(34, 15, ax) * t
    ax = ax - sh
    y += t * ss(24, 15, ax) * -0.12 * (y - 0.5)
    a = ss(17, 24, np.abs(X)) * ss(75, 60, np.abs(X)) * ss(125, 130, z)
    y += a * -0.16 * (y - 4.9)
    z += a * -0.16 * (z - 144.05)
    return np.stack([sg * ax + CX, y, z], 1)


def smooth_normals(o):
    """Normals across UV seams (split vertices) as if the seam were welded."""
    me = o.data
    w = world(o)
    me.calc_loop_triangles()
    t = np.array([x.vertices for x in me.loop_triangles])
    fn = np.cross(w[t[:, 1]] - w[t[:, 0]], w[t[:, 2]] - w[t[:, 0]])
    _, inv = np.unique(np.round(orig[o.name], 3), axis=0, return_inverse=True)
    inv = inv.ravel()
    acc = np.zeros((inv.max() + 1, 3))
    for i in range(3):
        np.add.at(acc, inv[t[:, i]], fn)
    n = acc[inv]
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    me.normals_split_custom_set_from_vertices((n @ np.array(o.matrix_world)[:3, :3]).tolist())
    return n


O = bpy.data.objects
orig = {n: world(O[n]) for n in ["Body", "Tops", "Bottoms", "Eyelashes"]}
for n in orig:
    set_world(O[n], warp(orig[n]))
# The lower lashes read as a kohl line at this size: keep the upper ones only.
lash = O["Eyelashes"]
bm = bmesh.new()
bm.from_mesh(lash.data)
low_faces = [f for f in bm.faces if np.mean([orig["Eyelashes"][v.index][2] for v in f.verts]) < 167.75]
bmesh.ops.delete(bm, geom=low_faces, context="FACES")
bm.to_mesh(lash.data)
bm.free()
nBody = smooth_normals(O["Body"])
smooth_normals(O["Tops"])


# ---------- Face paint ----------
def image_of(o):
    nt = o.data.materials[0].node_tree
    im = [x for x in nt.nodes if x.type == "TEX_IMAGE"]
    bsdf = [x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"][0]
    return bsdf.inputs["Base Color"].links[0].from_node.image


im = image_of(O["Body"])
im.scale(2048, 2048)
S = 2048
px = np.empty(S * S * 4, np.float32)
im.pixels.foreach_get(px)
px = px.reshape(S, S, 4)
rgb = px[:, :, :3].copy()
# Rest-pose position of every texel on the head's UV island.
me = O["Body"].data
me.calc_loop_triangles()
uvs = np.array([l.uv for l in me.uv_layers[0].data])
W = orig["Body"]
pos = np.full((S, S, 3), np.nan)
for t in me.loop_triangles:
    uv = uvs[list(t.loops)]
    if uv[:, 0].max() > 0.5 or uv[:, 1].min() < 0.6:
        continue
    q = uv * S - 0.5
    x0, y0 = np.maximum(np.floor(q.min(0)).astype(int) - 1, 0)
    x1, y1 = np.minimum(np.ceil(q.max(0)).astype(int) + 2, S)
    gx, gy = np.meshgrid(np.arange(x0, x1), np.arange(y0, y1))
    a, b, c = q
    d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
    if abs(d) < 1e-9:
        continue
    l1 = ((gx - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (gy - a[1])) / d
    l2 = ((b[0] - a[0]) * (gy - a[1]) - (gx - a[0]) * (b[1] - a[1])) / d
    ins = (l1 > -0.03) & (l2 > -0.03) & (l1 + l2 < 1.03)
    P = W[list(t.vertices)]
    v = P[0] + l1[..., None] * (P[1] - P[0]) + l2[..., None] * (P[2] - P[0])
    pos[y0:y1, x0:x1][ins] = v[ins]
X, Y, Z = pos[..., 0] - CX, pos[..., 1], pos[..., 2]
AX = np.abs(X)
face = np.nan_to_num(ss(-6.5, -8.5, Y))
X, Y, Z, AX = (np.nan_to_num(v, nan=999) for v in (X, Y, Z, AX))


def blur(a, r):
    for ax in (0, 1):
        for _ in range(2):
            c = np.cumsum(np.concatenate([np.repeat(np.take(a, [0], ax), r + 1, ax), a, np.repeat(np.take(a, [-1], ax), r, ax)], ax), ax)
            a = (np.take(c, np.arange(2 * r + 1, c.shape[ax]), ax) - np.take(c, np.arange(0, c.shape[ax] - 2 * r - 1), ax)) / (2 * r + 1)
    return a


def fill(rgb, mask, r=46):
    """Replace mask with the colour around it plus the skin's own grain."""
    crop = (slice(int(S * 0.6), S), slice(0, S // 2))
    m = mask[crop]
    a = rgb[crop]
    keep = (m < 0.05).astype(float) * (a.mean(-1) > 0.16)
    num = blur(a * keep[..., None], r)
    den = blur(keep, r)[..., None]
    grain = np.repeat(np.repeat(rnd.normal(0, 0.012, (m.shape[0] // 2 + 1, m.shape[1] // 2 + 1)), 2, 0), 2, 1)[: m.shape[0], : m.shape[1], None]
    out = num / np.maximum(den, 1e-3) + grain
    rgb[crop] = a * (1 - m[..., None]) + out * m[..., None]


def hairs(ang, freq, seed):
    """Fine directional streaks, 0..1, in face space (cm)."""
    u = X * np.cos(ang) + Z * np.sin(ang)
    v = -X * np.sin(ang) + Z * np.cos(ang)
    r = np.random.default_rng(seed)
    tab = r.random((512, 64))
    i = np.floor(v * freq).astype(int)
    f = np.floor(u * 1.6 + tab[i % 512, 0] * 9).astype(int)
    fr = v * freq - i
    return (0.35 + 0.65 * tab[i % 512, f % 64]) * (1 - np.abs(fr * 2 - 1) ** 2 * 0.7)


# Old moustache, brows and kohl-dark lids out.
lipz = 161.12
fill(rgb, ss(4.4, 3.6, AX) * ss(159.7, 160.1, Z) * ss(163.5, 163.05, Z) * face)
fill(rgb, ss(0.5, 0.9, AX) * ss(7.0, 6.3, AX) * ss(168.75, 169.0, Z) * ss(171.3, 170.8, Z) * face)
lum = rgb.mean(-1)
skin = np.array(np.median(rgb[(AX < 5) & (Z > 163.5) & (Z < 166) & (face > 0.9)], 0))
lid = ss(1.2, 1.6, AX) * ss(5.6, 5.0, AX) * ss(166.6, 167.0, Z) * ss(167.9, 167.6, Z) * face
lid = lid * ss(0.32, 0.12, lum) * 0.75
rgb = rgb * (1 - lid[..., None]) + skin * 0.72 * lid[..., None]
# Even, slightly less orange skin; stubble shadow kept faint.
isskin = ss(0.16, 0.3, rgb.mean(-1)) * (np.arange(S)[:, None] > S * 0.6) * (np.arange(S)[None] < S // 2)
low = blur(rgb[int(S * 0.6):, : S // 2], 24)
sub = rgb[int(S * 0.6):, : S // 2]
fk = (0.4 * ss(156, 158, Z) * ss(170, 166, Z) * face)[int(S * 0.6):, : S // 2, None]
sub += (skin - low) * fk
g = rgb.mean(-1, keepdims=True)
nail = ss(0.1, 0.25, g)
rgb = rgb * (1 - nail) + (g + (rgb - g) * 0.76) * np.array([1.1, 1.11, 1.13]) * nail
# Lips.
up = ss(0, 0.12, Z - lipz) * ss(0.0, -0.14, Z - (lipz + 0.6 - 0.05 * AX**2 - 0.14 * np.exp(-((AX / 0.35) ** 2))))
lo = ss(0, -0.12, Z - lipz) * ss(0.0, 0.18, Z - (lipz - 0.66 + 0.1 * AX**2))
w = ss(2.95, 2.4, AX) * face
for m, c in ((up, [0.5, 0.3, 0.255]), (lo, [0.57, 0.345, 0.285])):
    a = (m * w * 0.5)[..., None]
    rgb = rgb * (1 - a) + (np.array(c) + rnd.normal(0, 0.01, (S, S, 1))) * a
line = np.exp(-(((Z - lipz) / 0.09) ** 2)) * ss(3.05, 2.6, AX) * face * 0.75
rgb = rgb * (1 - line[..., None]) + np.array([0.2, 0.09, 0.075]) * line[..., None]
# Shade under the nose and in the nostrils.
m = (np.exp(-(((AX - 0.85) / 0.55) ** 2)) * ss(162.75, 163.0, Z) * ss(163.75, 163.4, Z) * face * 0.6)[..., None]
rgb = rgb * (1 - m) + np.array([0.16, 0.08, 0.065]) * m
m = (ss(1.45, 1.25, AX) * ss(163.1, 163.3, Z) * ss(164.4, 164.1, Z) * ss(-12.5, -12.2, Y) * face * 0.85)[..., None]
rgb = rgb * (1 - m) + np.array([0.13, 0.06, 0.05]) * m
ink = np.array([0.055, 0.04, 0.035])
# Moustache: thin, natural, lighter under the nose, ending at the corners.
top = 163.2 - 0.05 * AX**2 - 0.08 * AX
bot = 161.8 - 0.05 * AX**2 + 0.02 * AX
edge = 0.26
m = ss(0, edge * 2, top - Z) * ss(0, edge, Z - bot) * ss(3.35, 2.6, AX) * face
m *= 1 - 0.35 * np.exp(-((AX / 0.3) ** 2))
h = np.maximum(hairs(np.pi / 2 + 0.55 * np.sign(X), 17, 3), hairs(np.pi / 2 + 0.9 * np.sign(X), 23, 4) * 0.9)
a = np.clip(m * (0.46 + 0.6 * h), 0, 0.86)[..., None]
rgb = rgb * (1 - a) + ink * a
# Brows: thick and nearly straight, tapering outwards.
bz = 169.5 + 0.3 * (AX - 1.0) - 0.058 * (AX - 1.0) ** 2
bt = np.interp(AX, [0.8, 1.6, 3.2, 4.6, 5.7], [0.2, 0.34, 0.38, 0.26, 0.05])
m = ss(bt + 0.12, bt - 0.1, np.abs(Z - bz)) * ss(0.75, 1.35, AX) * ss(5.8, 5.3, AX) * face
h = np.maximum(hairs(0.55 * np.sign(X), 15, 5), hairs(0.25 * np.sign(X), 21, 6))
a = np.clip(m * (0.3 + 0.72 * h), 0, 0.88)[..., None]
rgb = rgb * (1 - a) + ink * a
px[:, :, :3] = np.clip(rgb, 0, 1)
im.pixels.foreach_set(px.ravel())
im.pack()

# ---------- Hair ----------
old = O["Hair"]
hmat = old.data.materials[0]
himg = image_of(old)
wB = world(O["Body"])
tris = np.array([x.vertices for x in me.loop_triangles])
Lum = lambda uv: px[np.clip((uv[1] * S).astype(int), 0, S - 1), np.clip((uv[0] * S).astype(int), 0, S - 1), :3].mean(-1)
uvT = np.array([uvs[list(t.loops)].mean(0) for t in me.loop_triangles])
cen, cen0 = wB[tris].mean(1), W[tris].mean(1)
scalp = (uvT[:, 0] < 0.5) & (uvT[:, 1] > 0.6) & (Lum(uvT.T) < 0.14) & (cen0[:, 2] > 159.5)
scalp &= ~((cen0[:, 2] < 171) & (cen0[:, 1] < -8.5))
st = tris[scalp]
bvh = BVHTree.FromPolygons([Vector(v) for v in wB], [list(map(int, t)) for t in tris[(cen0[:, 2] > 155)]])
verts, faces, fuv, norms = [], [], [], []
hc = np.array([CX, -1.2, 170.0])  # middle of the skull, for soft normals


def soft(p, n):
    r = np.array(p) - hc
    r = r / np.linalg.norm(r) * 0.65 + np.array(n) * 0.35
    return r / np.linalg.norm(r)


# Undercoat: the scalp pushed out a little and roughened, opaque dark, so no
# skin shows between locks.
used, inv = np.unique(st, return_inverse=True)
inv = inv.reshape(-1, 3)
cnt = np.zeros(len(W), int)
# Rim vertices of the patch stay on the skin.
edges = {}
wid = {tuple(np.round(W[i], 3)): i for i in range(len(W))}
wv = lambda i: wid[tuple(np.round(W[i], 3))]
for t in st:
    for a, b in ((0, 1), (1, 2), (2, 0)):
        e = tuple(sorted((wv(t[a]), wv(t[b]))))
        edges[e] = edges.get(e, 0) + 1
rimv = {v for e, c in edges.items() if c == 1 for v in e}


def topness(p0):
    return float(ss(172.5, 177.0, p0[2]))


for i in used:
    p, n = wB[i], nBody[i]
    lift = 0.02 if wv(i) in rimv else 0.35 + 0.75 * topness(W[i]) + 0.35 * noise.noise(Vector(p) * 0.45)
    q = p + n * lift
    verts.append(q)
    norms.append(soft(q, n))
for t in inv:
    faces.append([int(i) for i in t])
    fuv.append([(0.81, 0.17)] * 3)
# Locks: (u0, v-top, u1, v-bottom) of strips in the hair atlas, roots at the top.
R = lambda x0, y0, x1, y1: (x0 / 700, 1 - y0 / 700, x1 / 700, 1 - y1 / 700)
LONG = [R(190, 14, 256, 372), R(476, 18, 518, 228), R(534, 6, 596, 176), R(36, 10, 100, 500), R(95, 10, 160, 520)]
WIDE = [R(288, 14, 372, 236), R(372, 14, 456, 240), R(192, 424, 265, 680), R(265, 424, 338, 680), R(486, 258, 575, 436)]
ar = 0.5 * np.linalg.norm(np.cross(wB[st[:, 1]] - wB[st[:, 0]], wB[st[:, 2]] - wB[st[:, 0]]), axis=1)
wgt = ar * np.array([1.0 + 1.3 * topness(c) + 1.4 * float(c[1] < -6.5 and c[2] > 171) for c in cen0[scalp]])
N = 640
SEG = 8
for k in range(N):
    ti = rnd.choice(len(st), p=wgt / wgt.sum())
    b = rnd.dirichlet([1, 1, 1])
    root0, root = b @ W[st[ti]], b @ wB[st[ti]]
    n = b @ nBody[st[ti]]
    n /= np.linalg.norm(n)
    tp = topness(root0)
    fr = float(ss(-3.0, -8.0, root0[1]) * ss(170.5, 174, root0[2]))
    up_ = max(tp, fr)
    x = root0[0] - CX
    # Sides and back lie down and back; the top is swept up, back and to his
    # left, with the front standing off the forehead.
    low_ = np.array([0.0, 0.55 if root0[1] < 2 else 0.0, -1.0])
    top_ = np.array([0.75 + 0.06 * x, 0.6 - 0.45 * fr, 0.12 + 0.3 * fr])
    gdir = low_ * (1 - up_) + top_ * up_
    gdir /= np.linalg.norm(gdir)
    L = (2.2 + 0.5 * rnd.random()) * (1 - up_) + (4.4 + 2.2 * rnd.random()) * up_
    if root0[2] < 169 and root0[1] < 0:  # sideburns stay short
        L *= 0.45
    elif root0[2] < 165:
        L *= 0.6
    wd = (1.5 + 0.6 * rnd.random()) * (0.85 + 0.35 * up_)
    # Neighbouring locks share a phase, so the waves clump.
    ph = 6.0 * noise.noise(Vector(root) * 0.22) + 0.7 * rnd.random()
    amp = 0.55 * up_ + 0.1
    side = np.cross(n, gdir)
    side /= np.linalg.norm(side) + 1e-9
    roll = rnd.normal(0, 0.35)
    layer = rnd.random()
    pts = [root + n * (0.1 + 0.5 * up_ * layer)]
    for s in range(SEG):
        f = (s + 0.5) / SEG
        d = n * (1.15 * (1 - f) ** 1.6 * (0.3 + 0.55 * up_)) + gdir * (0.5 + 0.6 * f)
        d += side * amp * math.cos(ph + f * 6.6) + n * 0.55 * amp * math.sin(ph + f * 6.6)
        d[2] -= 0.7 * f * f * up_
        d /= np.linalg.norm(d)
        p = pts[-1] + d * L / SEG
        loc, nn, _, dist = bvh.find_nearest(Vector(p))
        gap = 0.25 + (0.3 + 0.75 * layer) * up_ * math.sin(math.pi * min(1, f + 0.15)) + 0.25 * layer
        if loc is not None and (Vector(p) - loc).dot(nn) < gap:
            p = np.array(loc + nn * gap)
        pts.append(p)
    for _ in range(2):  # iron out kinks left by the push off the scalp
        pts[1:-1] = [(pts[i - 1] + 2 * pts[i] + pts[i + 1]) / 4 for i in range(1, SEG)]
    u0, v0, u1, v1 = (LONG if rnd.random() < 0.55 + 0.45 * max(up_, fr) else WIDE)[rnd.integers(5)]
    if rnd.random() < 0.5:
        u0, u1 = u1, u0
    base = len(verts)
    for s, p in enumerate(pts):
        f = s / SEG
        d = pts[min(s + 1, SEG)] - pts[max(s - 1, 0)]
        r = p - hc
        r /= np.linalg.norm(r)
        sd = np.cross(d, r)
        sd /= np.linalg.norm(sd) + 1e-9
        sd = sd * math.cos(roll) + r * math.sin(roll)
        hw = wd * 0.5 * (1 - 0.6 * f * f)
        for e in (-1, 1):
            verts.append(p + sd * e * hw)
            norms.append(soft(p, r * 0.8 + sd * e * 0.6))
    for s in range(SEG):
        a = base + s * 2
        va, vb = v0 + (v1 - v0) * s / SEG, v0 + (v1 - v0) * (s + 1) / SEG
        faces.append([a, a + 1, a + 3, a + 2])
        fuv.append([(u0, va), (u1, va), (u1, vb), (u0, vb)])
# Wind every face to agree with its normals; a double-sided material flips the
# normal of a back face, which lit half the locks from the wrong side.
for i, f in enumerate(faces):
    a, b, c = (np.array(verts[j]) for j in f[:3])
    if np.dot(np.cross(b - a, c - a), np.mean([norms[j] for j in f], axis=0)) < 0:
        faces[i] = f[::-1]
        fuv[i] = fuv[i][::-1]
hm = bpy.data.meshes.new("Hair")
mi = np.linalg.inv(np.array(old.matrix_world))
V = np.array(verts) @ mi[:3, :3].T + mi[:3, 3]
hm.from_pydata(V.tolist(), [], faces)
uvl = hm.uv_layers.new(name="UVMap")
i = 0
for f in fuv:
    for c in f:
        uvl.data[i].uv = c
        i += 1
for p in hm.polygons:
    p.use_smooth = True
NN = np.array(norms) @ np.array(old.matrix_world)[:3, :3]
NN /= np.linalg.norm(NN, axis=1, keepdims=True)
hm.normals_split_custom_set_from_vertices(NN.tolist())
hm.materials.append(hmat)
old.data = hm
old.vertex_groups.clear()
old.vertex_groups.new(name="mixamorig:Head").add(list(range(len(V))), 1.0, "REPLACE")
print("hair verts", len(V), "faces", len(faces))

# ---------- Materials ----------
STRENGTH = {"Bodymat": 0.45, "Topmat": 1.0, "Bottommat": 1.0, "Shoesmat": 1.0}
for m in bpy.data.materials:
    if not m.node_tree:
        continue
    for nd in list(m.node_tree.nodes):
        if nd.type == "NORMAL_MAP":
            if m.name in STRENGTH:
                nd.inputs["Strength"].default_value = STRENGTH[m.name]
            else:  # lashes and hair: the map adds nothing, so do not ship it
                m.node_tree.nodes.remove(nd)

arm.data.pose_position = "POSE"
bpy.ops.export_scene.gltf(filepath=dst, export_format="GLB", export_animation_mode="ACTIONS", export_image_format="AUTO", export_yup=True, export_apply=False)
