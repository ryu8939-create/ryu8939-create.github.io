"""나무 인형 스톱모션 방식 시험.
사용: python3 doll.py SHOT OUT [--frames 1,5,9] [--pct 100] [--samples 40] [--threads 4] [--check]
원리: ① 도구 위치를 먼저 정하고 손은 도구에 고정 ② 팔은 길이가 일정한 끈 곡선 ③ 머리와 몸은 한 덩어리(목 없음)
     ④ 12fps ⑤ 배경은 한 번만 렌더하고 움직이는 영역만 다시 렌더 ⑥ 같은 자세는 한 번만 렌더"""
import bpy, bmesh, math, os, sys, random, argparse, json, hashlib, shutil
from mathutils import Vector as V, Matrix as M, Quaternion as Q, noise
ap = argparse.ArgumentParser(); ap.add_argument("shot"); ap.add_argument("out")
ap.add_argument("--frames"); ap.add_argument("--pct", type=int, default=100); ap.add_argument("--samples", type=int, default=40)
ap.add_argument("--threads", type=int, default=4); ap.add_argument("--check", action="store_true")
ap.add_argument("--assets", default=os.environ.get("DOLL_ASSETS", os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")))
ap.add_argument("--device", default="CPU", choices=["CPU", "GPU"])
A = ap.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])   # blender -b -P doll.py -- 장면 출력폴더
A.out = os.path.abspath(A.out)   # Blender는 상대 경로를 C:\\ 기준으로 풀어서 절대 경로로 바꿈
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene; COL = S.collection; rnd = random.Random(7); FPS = 12
def link(o, parent=None):
    COL.objects.link(o)
    if parent: o.parent = parent
    return o
def empty(n, parent=None): return link(bpy.data.objects.new(n, None), parent)
# ------------------------------------------------------------ 재질
_m = {}
TEXR = {}
def texrange(k):
    """텍스처마다 밝기 범위가 달라서 5~95% 구간으로 맞춤"""
    im = bpy.data.images.load(os.path.join(A.assets, k + "_Diffuse.jpg"), check_existing=True); px = im.pixels[:400000]; v = sorted((.2126 * px[i] + .7152 * px[i + 1] + .0722 * px[i + 2]) for i in range(0, len(px), 64))
    lin = lambda c: ((c + .055) / 1.055) ** 2.4; TEXR[k] = (lin(v[len(v) // 20]), lin(v[-len(v) // 20]))
for k in ("fine_grained_wood", "plywood", "wood_table"): texrange(k)
def mat(name, col, rough=.55, tex=None, tint=.5, scale=2.0, bump=.15, coat=0, emit=0, nscale=0):
    """tex: Poly Haven 텍스처 이름, tint: 텍스처 명암을 색에 섞는 정도"""
    if name in _m: return _m[name]
    m = _m[name] = bpy.data.materials.new(name); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links
    b = next(n for n in N if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*col, 1); b.inputs["Roughness"].default_value = rough; b.inputs["Coat Weight"].default_value = coat
    if emit: b.inputs["Emission Color"].default_value = (*col, 1); b.inputs["Emission Strength"].default_value = emit
    tc = N.new("ShaderNodeTexCoord"); fac = None
    if tex:
        mp = N.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (scale,) * 3; L.new(tc.outputs["Object"], mp.inputs[0])
        t = N.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.join(A.assets, tex + "_Diffuse.jpg"), check_existing=True)
        t.projection = "BOX"; t.projection_blend = .3; L.new(mp.outputs[0], t.inputs[0])
        if tint >= 1: L.new(t.outputs[0], b.inputs["Base Color"]); src = t.outputs[0]
        else:
            bw = N.new("ShaderNodeRGBToBW"); L.new(t.outputs[0], bw.inputs[0])
            mr = N.new("ShaderNodeMapRange"); lo_, hi_ = TEXR[tex]; mr.inputs[1].default_value = lo_; mr.inputs[2].default_value = hi_
            mr.inputs[3].default_value = 1 - tint; mr.inputs[4].default_value = 1 + tint * .35; L.new(bw.outputs[0], mr.inputs[0])
            mx = N.new("ShaderNodeVectorMath"); mx.operation = "SCALE"; mx.inputs[0].default_value = col; L.new(mr.outputs[0], mx.inputs["Scale"])
            L.new(mx.outputs[0], b.inputs["Base Color"]); src = bw.outputs[0]
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .01
        L.new(src, bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    elif nscale:
        n = N.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = nscale; n.inputs["Detail"].default_value = 6; L.new(tc.outputs["Object"], n.inputs[0])
        r = N.new("ShaderNodeValToRGB"); r.color_ramp.elements[0].position = .32; r.color_ramp.elements[1].position = .68
        r.color_ramp.elements[0].color = (*[c * (1 - tint) for c in col], 1); r.color_ramp.elements[1].color = (*[min(1, c * (1 + tint * .5)) for c in col], 1)
        L.new(n.outputs[0], r.inputs[0]); L.new(r.outputs[0], b.inputs["Base Color"])
        bp = N.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = .02
        L.new(n.outputs[0], bp.inputs["Height"]); L.new(bp.outputs[0], b.inputs["Normal"])
    return m
W = "fine_grained_wood"
SKIN = mat("skin", (.78, .47, .25), .45, W, .30, 1.6, coat=.25)
HAIR = mat("hair", (.10, .048, .025), .5, W, .5, 2, coat=.2)
TEAL = mat("teal", (.03, .30, .29), .5, W, .35, 1.6, coat=.2)
NAVY = mat("navy", (.03, .05, .11), .5, W, .35, 1.6, coat=.2)
APRON = mat("apron", (.72, .33, .08), .85, nscale=60, tint=.25, bump=.5)
WHITE = mat("white", (.85, .80, .70), .9, nscale=70, tint=.15, bump=.5)
SLEEVE = mat("sleeve", (.03, .30, .29), .9, nscale=60, tint=.3, bump=.6)
SHOE = mat("shoe", (.22, .09, .035), .4, W, .4, 2, coat=.3)
EYE = mat("eye", (.012, .01, .01), .12, coat=1); GLINT = mat("glint", (1, 1, 1), .3, emit=.6)
BLUSH = mat("blush", (.80, .24, .15), .7); MOUTH = mat("mouth", (.28, .05, .03), .6)
BARK = mat("bark", (.30, .16, .08), .8, "plywood", .6, 1.5, .5); CUT = mat("cut", (.83, .60, .36), .6, W, .4, 2)
HANDLE = mat("handle", (.48, .28, .13), .6, W, .5, 3); ROCK = mat("rock", (.30, .31, .33), .85, nscale=7, tint=.4, bump=.5)
ROCK2 = mat("rock2", (.16, .17, .20), .6, nscale=9, tint=.4, bump=.4); STRING = mat("string", (.70, .55, .33), .9)
# ------------------------------------------------------------ 도형
def obj(name, bm, m, parent=None, smooth=True, bevel=0, sub=0):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); o = link(bpy.data.objects.new(name, me), parent)
    for x in (m if isinstance(m, (list, tuple)) else [m]): me.materials.append(x)
    if smooth: me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if bevel: b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 3
    if sub: s = o.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = sub
    return o
def ball(name, loc, sc, m, parent=None, seg=40):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2, radius=1)
    bmesh.ops.scale(bm, vec=(sc,) * 3 if not hasattr(sc, "__len__") else sc, verts=bm.verts); o = obj(name, bm, m, parent); o.location = loc; return o
def box(name, loc, size, m, parent=None, bevel=.01, rot=(0, 0, 0)):
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    o = obj(name, bm, m, parent, False, bevel); o.location = loc; o.rotation_euler = rot; return o
def lathe(name, prof, m, parent=None, seg=56, a0=0., a1=math.tau, sub=0):
    """prof: [(r,z)] 를 부드럽게 돌려 깎은 나무 모양"""
    bm = bmesh.new(); full = abs(a1 - a0 - math.tau) < 1e-6; n = seg if full else seg + 1; rows = []
    for r, z in prof:
        rows.append([bm.verts.new((r * math.sin(a0 + (a1 - a0) * i / seg), -r * math.cos(a0 + (a1 - a0) * i / seg), z)) for i in range(n)])
    for a, b in zip(rows, rows[1:]):
        for i in range(n if full else n - 1): bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i]))
    if full:
        if prof[0][0] > .001: bm.faces.new(rows[0][::-1])
        if prof[-1][0] > .001: bm.faces.new(rows[-1])
    return obj(name, bm, m, parent, sub=sub)
def cyl(name, loc, r, h, m, parent=None, seg=32, r2=None, smooth=True):
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    o = obj(name, bm, m, parent, False); o.location = loc
    if smooth:
        for p in o.data.polygons: p.use_smooth = len(p.vertices) == 4
    return o
def tube(name, pts, r, m, parent=None):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"; cu.bevel_depth = r; cu.bevel_resolution = 6; cu.use_fill_caps = True
    o = link(bpy.data.objects.new(name, cu), parent); cu.materials.append(m); setpts(o, pts); return o
def rtube(name, pts, r, m, parent=None):
    """끝이 둥근 관 (손가락)"""
    t = tube(name, pts, r, m, parent)
    for i in (0, -1): ball(name + "e", pts[i], r, m, parent, 24)
    return t
def setpts(o, pts):
    cu = o.data; cu.splines.clear(); sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    sp.use_smooth = True
def rock(name, loc, sc, m, parent=None, seed=1, rough=.22, detail=3):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=1)
    for v in bm.verts:
        k = noise.noise(v.co * 1.3 + V((seed * 3.1, seed, 0))) * rough * 1.6 + noise.noise(v.co * 3 + V((0, seed * 2.7, 0))) * rough * .5
        v.co = V([c * s for c, s in zip(v.co * (1 + k), sc)])
    o = obj(name, bm, m, parent, detail > 2); o.location = loc; return o
# ------------------------------------------------------------ 인형 (정면 -Y, 목 관절 없음)
ROOT = empty("root"); BODY = empty("body", ROOT); BODY.location = (0, 0, .10)
def smooth(prof, n=8):
    out = []
    for i in range(len(prof) - 1):
        p = [prof[max(0, i - 1)], prof[i], prof[i + 1], prof[min(len(prof) - 1, i + 2)]]
        for k in range(n):
            t = k / n; out.append(tuple(.5 * (2 * p[1][j] + (p[2][j] - p[0][j]) * t + (2 * p[0][j] - 5 * p[1][j] + 4 * p[2][j] - p[3][j]) * t * t + (3 * p[1][j] - p[0][j] - 3 * p[2][j] + p[3][j]) * t ** 3) for j in (0, 1)))
    return out + [prof[-1]]
TOR = smooth([(.17, 0), (.235, .03), (.262, .12), (.255, .25), (.225, .38), (.185, .49), (.14, .57)])
lathe("legs", [p for p in TOR if p[1] < .135], NAVY, BODY); lathe("torso", [p for p in TOR if p[1] >= .115], TEAL, BODY)
ap_ = lathe("apron", [(r + .006, z) for r, z in TOR if .05 < z < .42], APRON, BODY, a0=-1.15, a1=1.15); ap_.modifiers.new("t", "SOLIDIFY").thickness = -.014
box("pocket", (0, -.272, .17), (.17, .014, .095), APRON, BODY, .006, (.05, 0, 0)); tube("strap", [(math.sin(a) * .19, -math.cos(a) * .19, .42 + .09 * (1 - math.cos(a)) / 2) for a in [math.radians(x) for x in range(-150, 151, 10)]], .011, APRON, BODY)
for s in (-1, 1): ball(f"foot{s}", (s * .115, -.055, .045), (.095, .145, .062), SHOE, ROOT)
HEAD = empty("head", BODY); HEAD.location = (0, 0, .80); HR = .285
ball("skull", (0, 0, 0), (HR, HR * .97, HR * .95), SKIN, HEAD, 64)
hair = lathe("hair", [(HR * 1.045 * math.cos(a), HR * 1.03 * math.sin(a)) for a in [math.radians(x) for x in range(14, 91, 4)]], HAIR, HEAD)
hb = lathe("hairback", [(HR * 1.035 * math.cos(a), HR * 1.0 * math.sin(a)) for a in [math.radians(x) for x in range(-32, 17, 4)]], HAIR, HEAD, a0=math.radians(78), a1=math.radians(282))
bandr = HR * 1.0
tube("band", [(math.sin(a) * bandr, -math.cos(a) * bandr, .078 + .018 * math.cos(a)) for a in [math.tau * i / 64 for i in range(65)]], .024, WHITE, HEAD)
ball("knot", (.03, .305, .06), (.04, .03, .035), WHITE, HEAD); tube("t1", [(.03, .31, .06), (.07, .345, .0), (.075, .35, -.07)], .018, WHITE, HEAD); tube("t2", [(.03, .31, .06), (.0, .345, -.01), (-.02, .34, -.09)], .018, WHITE, HEAD)
def face(x, z, off=0.):
    y = -math.sqrt(max(0, 1 - (x / HR) ** 2 - (z / (HR * .95)) ** 2)) * HR * .97; n = V((x, y, z)).normalized(); return V((x, y, z)) + n * off
OPEN, SHUT = [], []
for s in (-1, 1):
    x = s * .092; OPEN += [ball(f"eye{s}", face(x, -.01, -.004), (.026, .014, .036), EYE, HEAD), ball(f"gl{s}", face(x - .008, .006, .010), (.007, .004, .008), GLINT, HEAD)]
    SHUT.append(tube(f"shut{s}", [face(x + dx, -.012 - .012 * (1 - (dx / .032) ** 2), .002) for dx in [i * .008 for i in range(-4, 5)]], .0065, EYE, HEAD))
    b = ball(f"blush{s}", face(s * .152, -.075, -.001), (.034, .034, .004), BLUSH, HEAD); b.rotation_mode = "QUATERNION"; b.rotation_quaternion = V(b.location).to_track_quat("Z", "Y")
    tube(f"brow{s}", [face(x + dx, .046 + .008 * (1 - (dx / .035) ** 2), .003) for dx in [i * .0087 for i in range(-4, 5)]], .0075, HAIR, HEAD)
    ball(f"ear{s}", (s * .28, .0, -.02), (.03, .045, .055), SKIN, HEAD)
ball("nose", face(0, -.05, .008), (.027, .027, .025), SKIN, HEAD)
SMILE = tube("smile", [face(dx, -.125 + .55 * dx * dx / .1, .002) for dx in [i * .01 for i in range(-5, 6)]], .0065, MOUTH, HEAD)
OH = ball("oh", face(0, -.125, -.004), (.018, .010, .022), MOUTH, HEAD)
SH = {-1: V((-.185, -.03, .47)), 1: V((.185, -.03, .47))}
ARM_L = .60; ARMS = {s: tube(f"arm{s}", [(0, 0, 0), (0, 0, 1)], .046, SLEEVE) for s in (-1, 1)}
CUFF = {s: ball(f"cuff{s}", (0, 0, 0), (.056, .056, .03), WHITE) for s in (-1, 1)}
SHB = {s: ball(f"shb{s}", (0, 0, 0), .0475, SLEEVE) for s in (-1, 1)}
for o in CUFF.values(): o.rotation_mode = "QUATERNION"
HANDS = {}
def fist(s, r, m=SKIN):
    """도구 축(로컬 Z)을 감싸는 C자 나무 손. 구멍 반지름 = 도구 반지름이라 뚫리거나 뜨지 않음. 손등은 로컬 -Y"""
    E = empty(f"hand{s}"); E.rotation_mode = "QUATERNION"; R0 = r + .030
    bm = bmesh.new(); n, k = 40, 16; g = math.radians(28); vs = []       # 엄지 쪽이 조금 벌어진 C
    for i in range(n + 1):
        a = g + (math.tau - 2 * g) * i / n; e = min(1, math.sin(math.pi * i / n) * 3 + .55)
        vs.append([bm.verts.new(((R0 + .034 * e * math.cos(b)) * math.sin(a), (R0 + .034 * e * math.cos(b)) * math.cos(a), .062 * e * math.sin(b))) for b in [math.tau * j / k for j in range(k)]])
    for p, q in zip(vs, vs[1:]):
        for j in range(k): bm.faces.new((p[j], q[j], q[(j + 1) % k], p[(j + 1) % k]))
    bm.faces.new(vs[0]); bm.faces.new(vs[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); obj(f"c{s}", bm, m, E, sub=1)
    ball(f"palm{s}", (0, -R0 - .012, 0), (.056, .040, .062), m, E)
    rtube(f"thumb{s}", [(s * -.035, -R0 + .01, .05), (s * -.03, -.2 * R0, .066), (s * -.008, R0 * .75, .060)], .021, m, E)
    HANDS[s] = (E, V((0, -R0 - .045, 0))); return E
def cup(s, r, m=SKIN):
    """둥근 물건을 위에서 감싸 쥔 손 (물건 중심 = 원점, 손등은 +Z)"""
    E = empty(f"hand{s}"); E.rotation_mode = "QUATERNION"
    ball(f"palm{s}", (0, 0, r * .95), (.072, .078, .046), m, E)
    for i, a in enumerate((-60, -20, 20, 60)):
        c = math.radians(a); d = V((math.sin(c), -math.cos(c), 0))
        rtube(f"f{s}{i}", [d * .035 + V((0, 0, r * 1.05)), d * (r * .85) + V((0, 0, r * .72)), d * (r + .012) + V((0, 0, r * .12))], .021, m, E)
    rtube(f"th{s}", [V((0, .04, r)), V((0, r * .88, r * .65)), V((0, r + .012, r * .05))], .023, m, E)
    HANDS[s] = (E, V((0, .01, r + .035))); return E
LOG = {"stretch": 0., "gap": 0.}
ELBOW = {"down": -1.}   # 책상 장면에서는 팔꿈치가 책상 위로
def arm(s, wrist, out=.6):
    """어깨→손목. 길이는 항상 ARM_L, 남는 길이는 바깥·아래로 휘어 처리"""
    a = BODY.matrix_world @ SH[s]; d = (wrist - a).length
    LOG["stretch"] = max(LOG["stretch"], d / ARM_L); side = (BODY.matrix_world.to_3x3() @ V((s * out, .25, ELBOW["down"]))).normalized()
    ax = (wrist - a).normalized(); side = (side - ax * side.dot(ax)).normalized()
    def cur(k): return [a.lerp(wrist, t) + side * k * math.sin(math.pi * t) ** .85 for t in [i / 24 for i in range(25)]]
    lo, hi = 0., .5
    for _ in range(24):
        mid = (lo + hi) / 2; p = cur(mid); L = sum((q - r).length for q, r in zip(p, p[1:])); lo, hi = (mid, hi) if L < ARM_L else (lo, mid)
    p = cur(lo); setpts(ARMS[s], p); SHB[s].location = a; CUFF[s].location = p[-2]; CUFF[s].rotation_quaternion = (p[-1] - p[-3]).to_track_quat("Z", "Y")
def aim(zdir, ydir):
    z = zdir.normalized(); y = (ydir - z * ydir.dot(z)).normalized(); x = y.cross(z); return M((x, y, z)).transposed()
def hold_fist(s, pos, zdir):
    E, w = HANDS[s]; sh = BODY.matrix_world @ SH[s]; R = aim(zdir, pos - sh); E.location = pos; E.rotation_quaternion = R.to_quaternion(); arm(s, pos + R @ w)
def hold_cup(s, pos, up, fwd):
    E, w = HANDS[s]; R = aim(up, -fwd); E.location = pos; E.rotation_quaternion = R.to_quaternion(); arm(s, pos + R @ w)
def body(lean=0, twist=0, side=0, blink=False, oh=False, dz=0, look=0):
    side += globals().get('WALK', {}).get('side', 0.); BODY.rotation_euler = [math.radians(a) for a in (lean, side, twist)]; BODY.location.z = .10 + dz; HEAD.rotation_euler = (0, 0, math.radians(look))
    for o in OPEN: o.hide_render = blink
    for o in SHUT: o.hide_render = not blink
    SMILE.hide_render = oh; OH.hide_render = not oh; bpy.context.view_layer.update()
def ease(t): t = max(0, min(1, t)); return t * t * (3 - 2 * t)
def track(keys, f):
    """[(프레임, 값, 보간)] 보간: s=부드럽게, a=가속(타격), l=일정"""
    if f <= keys[0][0]: return keys[0][1]
    for (f0, v0, *_), (f1, v1, *k) in zip(keys, keys[1:]):
        if f <= f1:
            t = (f - f0) / (f1 - f0); k = k[0] if k else "s"; t = {"s": ease(t), "a": t ** 2.2, "l": t, "o": 1 - (1 - t) ** 2}[k]
            return v0 + (v1 - v0) * t if not isinstance(v0, V) else v0.lerp(v1, t)
    return keys[-1][1]
# ------------------------------------------------------------ 무대
def area(loc, to, e, size, col):
    L = bpy.data.lights.new("a", "AREA"); L.energy = e; L.size = size; L.color = col; o = link(bpy.data.objects.new("a", L)); o.location = loc
    o.rotation_euler = (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler(); return o
def world(hdr, strength, rot=0):
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; N, L = w.node_tree.nodes, w.node_tree.links
    e = N.new("ShaderNodeTexEnvironment"); e.image = bpy.data.images.load(os.path.join(A.assets, hdr + ".hdr")); mp = N.new("ShaderNodeMapping"); tc = N.new("ShaderNodeTexCoord")
    mp.inputs["Rotation"].default_value[2] = math.radians(rot); L.new(tc.outputs["Generated"], mp.inputs[0]); L.new(mp.outputs[0], e.inputs[0])
    b = next(n for n in N if n.type == "BACKGROUND"); L.new(e.outputs[0], b.inputs[0]); b.inputs[1].default_value = strength
def sky(cx, cy, top, low, r=9, zmid=1.0):
    """종이 하늘 배경판 (위아래 그라데이션)"""
    m = bpy.data.materials.new("sky"); m.use_nodes = True; N, L = m.node_tree.nodes, m.node_tree.links; N.clear()
    o = N.new("ShaderNodeOutputMaterial"); e = N.new("ShaderNodeEmission"); g = N.new("ShaderNodeNewGeometry"); sx = N.new("ShaderNodeSeparateXYZ"); mr = N.new("ShaderNodeMapRange"); rp = N.new("ShaderNodeValToRGB")
    mr.inputs[1].default_value = zmid - 1; mr.inputs[2].default_value = zmid + 4; rp.color_ramp.elements[0].color = (*low, 1); rp.color_ramp.elements[1].color = (*top, 1)
    L.new(g.outputs["Position"], sx.inputs[0]); L.new(sx.outputs[2], mr.inputs[0]); L.new(mr.outputs[0], rp.inputs[0]); L.new(rp.outputs[0], e.inputs[0]); L.new(e.outputs[0], o.inputs[0])
    c = lathe("skywall", [(r, -1), (r, 8)], m); c.location = (cx, cy, 0); c.visible_shadow = c.visible_diffuse = c.visible_glossy = False
def ground(col, m2=None, r=9.5, amp=.05, tint=.35, flat=1.5):
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=120, y_segments=120, size=r)
    for v in bm.verts:
        d = max(0, v.co.length - flat); v.co.z = noise.noise(v.co * .7) * amp * min(1, d) + noise.noise(v.co * 2.3) * amp * .15 * min(1, d)
    return obj("ground", bm, mat("ground", col, .95, nscale=5, tint=tint, bump=.6))
def tuft(x, y, m, h=.1, n=6):
    bm = bmesh.new()
    for _ in range(n):
        a = rnd.uniform(0, 6.28); d = V((math.cos(a), math.sin(a), 0)); p = V((x, y, 0)) + d * rnd.uniform(0, .03); w = V((-d.y, d.x, 0)) * .008; hh = h * rnd.uniform(.6, 1.1)
        v = [bm.verts.new(q) for q in (p - w, p + w, p + w * .6 + d * hh * .2 + V((0, 0, hh * .6)), p + d * hh * .5 + V((0, 0, hh)), p - w * .6 + d * hh * .2 + V((0, 0, hh * .6)))]; bm.faces.new(v)
    obj("tuft", bm, m)
def toytree(x, y, h, col, i, kind=0):
    """돌려 깎은 나무 장난감 나무"""
    T = empty("tree"); T.location = (x, y, 0); cyl("tr", (0, 0, h * .15), .05 * h, h * .32, BARK, T, 16); m = mat(f"leaf{i % 4}", [c * (.8 + .13 * (i % 4)) for c in col], .6, W, .35, 1.5, coat=.1)
    if kind == 0:
        for k in range(3): z = h * (.28 + .21 * k); R = h * (.27 - .06 * k); lathe("cone", smooth([(R * .85, z), (R, z + .025 * h), (R * .5, z + .16 * h), (.012, z + .32 * h)], 5), m, T, 32)
    else: ball("crown", (0, 0, h * .62), (h * .27, h * .27, h * .36), m, T, 32)
    return T
def camera(loc, to, lens, fstop, focus=None):
    c = bpy.data.cameras.new("c"); o = link(bpy.data.objects.new("c", c)); o.location = loc; o.rotation_euler = (V(to) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    c.lens = lens; c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = (V(focus or to) - V(loc)).length; return o
STATIC = set()
def place(o, pos, R): o.matrix_world = M.Translation(pos) @ R.to_4x4()
# ============================================================ 장면 1: 돌 깨기 (새벽 강가)
def set_river():
    world("evening_meadow", .55, 40); sky(0, 0, (.10, .22, .42), (1.0, .52, .28)); ground((.30, .27, .22), amp=.08)
    area((-2.6, -2.0, 1.9), (0, -.2, .5), 170, 1.0, (1, .70, .45)); area((2.5, -2.5, 2.4), (0, 0, .6), 60, 2.5, (.6, .75, 1)); area((1.2, 2.6, 2.2), (0, 0, .8), 120, 1.2, (1, .6, .4))
    water = box("water", (0, 3.6, .0), (18, 2.6, .07), mat("water", (.05, .16, .22), .08, coat=1), bevel=0)
    for i in range(60):
        a, d = rnd.uniform(0, 6.28), rnd.uniform(.9, 3.6); x, y = d * math.cos(a), d * math.sin(a)
        if y < -.9 and abs(x) < 1.1: continue
        s = rnd.uniform(.03, .14); rock(f"r{i}", (x, y, s * .25), (s * 1.3, s, s * .7), ROCK if i % 3 else ROCK2, seed=i)
    for i in range(16): toytree(-6 + i * .8 + rnd.uniform(-.2, .2), 5.6 + rnd.uniform(-.3, .8), rnd.uniform(1.0, 1.9), (.05, .16, .13), i)
    g = mat("reed", (.33, .34, .13), .8)
    for _ in range(60):
        a, d = rnd.uniform(0, 6.28), rnd.uniform(1.0, 3.2)
        if d * math.sin(a) > -.7: tuft(d * math.cos(a), d * math.sin(a), g, .16)
def stump():
    cyl("stump", (0, -.50, .16), .24, .32, BARK, seg=40); cyl("stop", (0, -.50, .322), .225, .012, CUT, seg=40)
def shot_knap():
    set_river(); stump()
    core = rock("core", (0, 0, 0), (.115, .095, .085), ROCK2, seed=12, rough=.34, detail=2); ham = rock("ham", (0, 0, 0), (.085, .078, .075), ROCK, seed=9, rough=.12)
    cup(-1, .075); cup(1, .085); ROOT.rotation_euler.z = 0
    chips = [rock(f"ch{i}", (0, 0, -5), (.022, .016, .009), ROCK2, seed=20 + i, rough=.5, detail=1) for i in range(9)]; cd = [(rnd.uniform(-1, .5), rnd.uniform(-1, .1), rnd.uniform(.9, 1.7)) for _ in chips]
    HITS = [11, 20, 29]; C = V((.03, -.50, .405)); HP = V((-.045, -.515, .535)); UP = V((-.40, -.42, .74))
    def pose(f):
        k = [(1, UP * .5 + HP * .5), (5, UP)]
        for h in HITS: k += [(h - 2, UP), (h, HP, "a"), (h + 1, HP), (h + 3, HP + V((-.05, .03, .08)), "o"), (h + 6, UP)]
        p = track(k[:-1] if f > HITS[-1] else k, f); near = 1 - min(1, (p - HP).length / (UP - HP).length); hit = any(h <= f <= h + 1 for h in HITS)
        body(lean=5 + 9 * near, twist=-8 * (1 - near), blink=hit, oh=f > 33)
        ch = C + V((0, 0, -.006 if hit else 0)); core.location = ch; core.rotation_euler = (0, 0, .5 * sum(f > h + 3 for h in HITS))
        hold_cup(1, ch + V((.045, .02, 0)), V((.8, .45, .55)), V((-.2, -1, 0))); ham.location = p; hold_cup(-1, p, V((-.45, .35, .9)), V((.1, -1, -.2)))
        for i, c in enumerate(chips):
            t = f - HITS[i // 3]; c.location = (0, 0, -5)
            if t >= 0:
                v = V(cd[i]); T = t / 12 + .04; q = C + V((-.06, -.03, .07)) + V((v.x * T, v.y * T, v.z * T - 4.9 * T * T)); land = .335 if (V((q.x, q.y)) - V((0, -.5))).length < .22 else .012
                if q.z < land:
                    T2 = (v.z + math.sqrt(v.z ** 2 + 19.6 * (C.z + .07 - land))) / 9.8; q = V((C.x - .06 + v.x * T2, C.y - .03 + v.y * T2, land)); T = T2
                c.location = q; c.rotation_euler = (T * 14, T * 9, i)
    return dict(dyn=lambda f: [core, ham] + chips, light=(-2.6, -2.0, 1.9), floor=0, key=lambda f: 0, n=38, pose=pose, cams=[(1, camera((1.25, -3.25, 1.10), (-.04, -.18, .57), 50, 2.8, (0, -.45, .6)))])
# ============================================================ 장면 2: 나무 베기 (낮 숲)
def set_forest():
    world("meadow_2", .8, 120); sky(0, 0, (.16, .42, .78), (.72, .88, .95)); ground((.20, .34, .08), amp=.10)
    area((-3.0, -2.6, 3.6), (0, -.4, .5), 420, .8, (1, .93, .78)); area((-2.5, 2.0, 2.2), (0, -.2, .7), 70, 2.5, (.75, .88, 1))
    g = mat("grass", (.16, .33, .05), .8); CAM = V((-3.9, -2.1, 1.25))
    for i in range(46):
        a, d = rnd.uniform(-2.2, 1.7), rnd.uniform(2.0, 6.5); x, y = d * math.cos(a), d * math.sin(a) - .5
        if x < .7 or abs(x) < 1.0: continue
        toytree(x, y, rnd.uniform(1.1, 2.3), (.10, .30, .07) if i % 4 else (.04, .20, .12), i, i % 3 == 0)
    for _ in range(170):
        x, y = rnd.uniform(-1.9, 4), rnd.uniform(-3.5, 2.5)
        if (V((x, y)) - V((0, -.4))).length > .55 and (V((x, y)) - V((CAM.x, CAM.y))).length > 1.0: tuft(x, y, g, rnd.uniform(.07, .14))
    for i in range(14): x, y = rnd.uniform(-1.6, 3), rnd.uniform(-3, 2); s = rnd.uniform(.03, .08); (V((x, y)) - V((0, -.4))).length > .75 and rock(f"r{i}", (x, y, s * .2), (s * 1.3, s, s * .7), ROCK, seed=i)
def shot_chop():
    set_forest(); Y = V((0, -.93, 0)); CAM = V((-3.9, -2.1, 1.25))
    st_ = cyl("st", (Y.x, Y.y, .20), .10, .40, BARK, seg=32, r2=.088); st_.data.transform(M.Translation((0, 0, -.75))); st_.location.z = .95   # 위 줄기와 무늬 좌표를 맞춰 경계선을 없앰
    STC = cyl("stc", (Y.x, Y.y, .402), .082, .008, CUT, seg=32)
    TR = empty("fell"); TR.location = (Y.x, Y.y, .40); cyl("tk", (0, 0, .55), .086, 1.10, BARK, TR, 32, .06); TKC = cyl("tkc", (0, 0, .002), .080, .008, CUT, TR, 32)
    LF = mat("leafbig", (.13, .34, .07), .6, W, .35, 1.5, coat=.1)
    for k in range(3): z = .72 + .34 * k; R = .50 - .11 * k; lathe("cone", smooth([(R * .85, z), (R, z + .05), (R * .5, z + .28), (.015, z + .56)], 6), LF, TR, 48)
    notch = [ball(f"no{i}", (-.088, 0, .41), (.040 + .016 * i, .11, .030 + .010 * i), CUT) for i in range(3)]
    for o in notch: o.location = (Y.x - .088, Y.y, .41)
    AX = empty("axe"); L0, LH = -.24, .44; cyl("ah", (0, 0, (L0 + LH + .06) / 2), .019, LH + .06 - L0, HANDLE, AX, 20)
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    for v in bm.verts: t = (v.co.y + 1) / 2; v.co = V((v.co.x * .040 * (1 - t) ** .6, v.co.y * .115 + .045, v.co.z * (.045 + .035 * t))) * (1 + .12 * noise.noise(v.co * 2))
    b = obj("blade", bm, ROCK, AX, True); b.location = (0, 0, LH); [cyl(f"ls{i}", (0, 0, LH - .03 + i * .02), .027, .013, STRING, AX, 16) for i in range(4)]
    fist(-1, .019); fist(1, .019); FALL = 45; HITS = [19, 30, 41]
    chips = [box(f"wc{i}", (0, 0, -5), (.035, .022, .010), CUT, bevel=.002) for i in range(9)]; cd = [(rnd.uniform(-1.3, -.3), rnd.uniform(-.5, .9), rnd.uniform(.8, 1.7)) for _ in chips]
    def pose(f):
        th = [(1, 95.), (12, 95.), (16, 128.)]; 
        for i, h in enumerate(HITS): th += [(h - 2, 128.), (h, 0., "a"), (h + 3, 0.)] + ([(h + 7, 128.)] if i < 2 else [(h + 9, 60.)])
        a = track(th, f); u = a / 128; hit = any(h <= f <= h + 1 for h in HITS); el = math.radians(-3 + 42 * u); az = math.radians(a)
        d = V((-math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))); G = V((-.085, -.455, .43)).lerp(V((-.30, -.20, .70)), ease(u))
        body(lean=9 * (1 - u) + 1, twist=-32 * u + 4, blink=hit, oh=f >= FALL + 3)
        # 날은 회전 방향(+X 쪽)을 향함
        tang = V((math.cos(az), -math.sin(az), 0)); R = aim(d, tang); AX.matrix_world = M.Translation(G) @ R.to_4x4()
        hold_fist(-1, G + d * .03, d); hold_fist(1, G - d * .15, d)
        n = sum(f >= h for h in HITS)
        for i, o in enumerate(notch): o.hide_render = not (i == n - 1) or f > FALL
        STC.hide_render = TKC.hide_render = f <= FALL
        shake = next((math.sin((f - h) * 2.2) * 1.6 * (1 - (f - h) / 4) for h in HITS if 0 < f - h < 4), 0)
        T = (f - FALL) / 12; ang = 0 if T <= 0 else min(84, 6 * T + 105 * T ** 2.4); 
        if ang >= 84: t2 = f - FALL - 11; ang = 84 - (3 if t2 == 1 else 0)
        sl = ease((ang - 35) / 49) if f > FALL else 0; TR.rotation_euler = (math.radians(ang - 14 * sl), math.radians(shake), 0); TR.location = (Y.x, Y.y - .24 * sl, .40 - .30 * sl)   # 넘어지며 밑동에서 미끄러져 땅에 닿음
        for i, c in enumerate(chips):
            t = f - HITS[i // 3]; c.location = (0, 0, -5)
            if t >= 0:
                v = V(cd[i]); T1 = t / 12 + .03; z0 = .42; Tl = (v.z + math.sqrt(v.z ** 2 + 19.6 * (z0 - .015))) / 9.8; T1 = min(T1, Tl); c.location = (Y.x - .1 + v.x * T1, Y.y + v.y * T1, z0 + v.z * T1 - 4.9 * T1 * T1); c.rotation_euler = (T1 * 11, T1 * 8, i)
    return dict(dyn=lambda f: [AX] + chips + ([TR] if f > FALL or abs(TR.rotation_euler.y) > 1e-6 else []), light=(-3.0, -2.6, 3.6), floor=0, key=lambda f: (sum(f >= h for h in HITS), f > FALL), n=62, pose=pose, cams=[(1, camera(CAM, (0, -.80, .78), 38, 4, (0, -.4, .6)))])
# ============================================================ 장면 3: 연필로 그리기 (밤 작업실)
TZ = .46
def set_workshop():
    world("autumn_forest_01", .10, 0); wall = mat("wall", (.42, .27, .16), .8, "plywood", .5, .8, .3)
    for i in range(22): box(f"pl{i}", (-3.3 + i * .31, 1.25, 1.2), (.30, .05, 3.0), wall, bevel=.008).rotation_euler.z = rnd.uniform(-.01, .01)
    ground((.16, .10, .06), amp=0); FR_ = mat("frame", (.30, .16, .08), .5, W, .5, 2)
    box("night", (-.95, 1.20, 1.42), (.72, .02, .78), mat("nightsky", (.05, .10, .30), 1, emit=1.2), bevel=0); ball("moon", (-.78, 1.18, 1.60), (.07, .01, .07), mat("moon", (1, .92, .70), 1, emit=5))
    for x, z, w, h in ((-.95, 1.82, .84, .07), (-.95, 1.02, .90, .08), (-1.33, 1.42, .07, .84), (-.57, 1.42, .07, .84), (-.95, 1.42, .03, .8), (-.95, 1.42, .74, .03)): box("wf", (x, 1.17, z), (w, .07, h), FR_)
    box("shelf", (.95, 1.08, 1.28), (1.2, .26, .05), FR_); cols = [(.55, .14, .07), (.70, .48, .16), (.12, .30, .28), (.62, .58, .48), (.10, .11, .13)]
    for i in range(6): h = rnd.uniform(.12, .24); lathe(f"jar{i}", smooth([(.05, 0), (.075, .03), (.075, h * .7), (.045, h * .9), (.052, h)], 5), mat(f"jar{i % 5}", cols[i % 5], .25, coat=.6), seg=32).location = (.48 + i * .19, 1.06, 1.305)
    box("desk", (0, -.62, TZ - .035), (2.3, .82, .07), mat("desk", (.5, .5, .5), .5, "wood_table", 1, .9, .2), bevel=.012)
    for x in (-1.05, 1.05): box("leg", (x, -.62, .2), (.09, .6, .42), FR_)
    cyl("lb", (.62, -.55, TZ + .02), .10, .04, FR_, seg=32); tube("lp", [(.62, -.55, TZ), (.66, -.50, TZ + .30), (.56, -.52, TZ + .50)], .014, FR_); lathe("shade", [(.13, 0), (.05, .13), (.015, .14)], mat("shade", (.70, .20, .08), .5, coat=.3)).location = (.54, -.53, TZ + .42)
    ball("bulb", (.54, -.53, TZ + .43), .04, mat("bulb", (1, .75, .42), 1, emit=14)); area((.54, -.53, TZ + .40), (.1, -.62, TZ), 9, .14, (1, .72, .42))
    area((-1.9, -2.7, 2.3), (0, -.3, .75), 95, 1.6, (1, .80, .58)); area((-1.4, .9, 1.9), (0, -.1, .9), 45, .8, (.45, .62, 1)); area((1.8, -.2, 1.9), (0, 0, .9), 40, .8, (1, .7, .45))
    ELBOW["down"] = .25
def paper():
    P0 = V((-.10, -.66, TZ + .004)); box("paper", (P0.x, P0.y, TZ + .002), (.50, .40, .004), mat("paper", (.87, .83, .74), .9, nscale=80, tint=.05, bump=.2), bevel=.001, rot=(0, 0, .10))
def shot_draw():
    set_workshop(); paper()
    for i in range(8): s = tube(f"sh{i}", [V((.27 + .03 * math.cos(t) + .02 * i, -.80 + .03 * math.sin(t) + (i % 3) * .06, TZ + .012 + .004 * t)) for t in [j * .5 for j in range(8)]], .005, CUT)
    PC = empty("pencil"); r = .024; YEL = mat("yellow", (.88, .50, .03), .3, coat=.8)
    cyl("pb", (0, 0, .30), r, .42, YEL, PC, 6, smooth=False); cyl("pw", (0, 0, .055), .007, .07, CUT, PC, 24, r); cyl("pl", (0, 0, .010), .0008, .020, EYE, PC, 16, .007); cyl("pe", (0, 0, .513), r * .98, .008, CUT, PC, 6, smooth=False)
    fist(-1, r - .001); LH_ = empty("lh"); LH_.rotation_mode = "QUATERNION"; ball("lp_", (0, 0, .034), (.062, .075, .036), SKIN, LH_)
    for i in range(4): rtube(f"lf{i}", [((i - 1.5) * .032, -.03, .036), ((i - 1.5) * .038, -.085, .032), ((i - 1.5) * .040, -.118 + .008 * abs(i - 1.5), .018)], .018, SKIN, LH_)
    rtube("lth", [(-.04, 0, .036), (-.085, -.035, .03), (-.095, -.065, .02)], .019, SKIN, LH_); HANDS[1] = (LH_, V((0, .045, .055)))
    c = V((-.13, -.68)); PT = [c + .125 * V((math.sin(a), math.cos(a))) for a in [math.radians(36 + 144 * i) for i in range(6)]]
    line = tube("line", [(0, 0, -5), (0, 0, -5.1)], .0042, mat("lead", (.03, .03, .035), .5)); ST = 6; PER = 6
    def tip(f):
        t = max(0, min(5, (f - ST) / PER)); i = min(4, int(t)); return PT[i].lerp(PT[i + 1], ease(t - i)), t, i
    def pose(f):
        p, t, i = tip(f); lift = track([(1, .10), (ST - 1, 0., "s"), (ST + 5 * PER, 0.), (ST + 5 * PER + 5, .16)], f); q = V((p.x, p.y, TZ + .008 + lift))
        off = p - c; d = V((-.42 + off.x * .8, .40 + off.y * .5, .80)).normalized(); body(lean=9 - 5 * ease((f - 38) / 5), side=0, blink=f in (24, 25), look=0)
        PC.matrix_world = M.Translation(q) @ aim(d, V((0, 1, 0))).to_4x4(); LOG["gap"] = max(LOG["gap"], abs(q.z - TZ - .008) if ST <= f <= ST + 5 * PER else 0)
        hold_fist(-1, q + d * .165, d); lp = V((.14, -.60, TZ + .004)); Rz = M.Rotation(.35, 3, "Z"); LH_.location = lp; LH_.rotation_quaternion = Rz.to_quaternion(); arm(1, lp + Rz @ HANDS[1][1])
        pts = [V((*a, TZ + .005)) for a in PT[:i + 1]] + [V((*p, TZ + .005))]; f > ST and setpts(line, pts); line.data.splines[0].use_smooth = False
    return dict(dyn=lambda f: [PC, line], light=(-1.9, -2.7, 2.3), floor=TZ, key=lambda f: 0, n=48, pose=pose, cams=[(1, camera((.95, -2.75, 1.32), (-.02, -.30, .74), 52, 2.8, (-.05, -.45, .7))), (22, camera((.42, -1.52, 1.02), (-.15, -.63, .555), 60, 4, (-.17, -.62, .56)))])
# ============================================================ 렌더
SHOTS = {"knap": shot_knap, "chop": shot_chop, "draw": shot_draw}
_sp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pencil_scenes.py")
if os.path.exists(_sp): exec(compile(open(_sp, encoding="utf-8").read(), _sp, "exec"))
if A.shot == "list": print("SHOTS", " ".join(SHOTS)); sys.exit()
SH_ = SHOTS[A.shot]()
S.render.engine = "CYCLES"; cy = S.cycles; cy.device = "CPU"; cy.samples = A.samples; cy.use_denoising = True; cy.denoiser = "OPENIMAGEDENOISE"; cy.max_bounces = 4; cy.diffuse_bounces = 2; cy.glossy_bounces = 2
cy.use_adaptive_sampling = True; cy.adaptive_threshold = .05; cy.caustics_reflective = cy.caustics_refractive = False; cy.seed = 3
if A.device == "GPU":
    pr = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("CUDA", "OPTIX"):   # PC 드라이버(560.94)가 OptiX 초기화에 실패해서 CUDA 먼저
        try: pr.compute_device_type = kind; pr.get_devices()
        except Exception: continue
        g = [d for d in pr.devices if d.type == kind]
        if g:
            for d in pr.devices: d.use = d.type == kind
            cy.device = "GPU"; print("DEVICE", kind, [d.name for d in g], flush=True); break
    else: sys.exit("GPU를 찾지 못함")
S.render.use_persistent_data = True; S.render.threads_mode = "FIXED"; S.render.threads = A.threads
S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = 1920, 1080, A.pct
S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - High Contrast"; S.view_settings.exposure = -.25; S.render.image_settings.file_format = "PNG"; S.render.image_settings.compression = 15
os.makedirs(A.out, exist_ok=True); FR = [int(x) for x in A.frames.split(",")] if A.frames else range(1, SH_["n"] + 1)
if A.check:
    for f in range(1, SH_["n"] + 1): SH_["pose"](f)
    print("CHECK", A.shot, "최대 팔 뻗음(1 이하여야 함) %.3f" % LOG["stretch"], "연필 끝-종이 간격 %.4f" % LOG["gap"]); sys.exit()
def sig():
    """움직이는 모든 것의 상태 → 같은 자세면 다시 렌더하지 않음"""
    bpy.context.view_layer.update(); h = hashlib.md5()
    for o in bpy.data.objects:
        if o.hide_render: h.update(b"h"); continue
        h.update(repr([round(x, 4) for r in o.matrix_world for x in r]).encode())
        if o.type == "CURVE": h.update(repr([[round(c, 4) for c in p.co] for s in o.data.splines for p in s.points]).encode())
    h.update(S.camera.name.encode()); return h.hexdigest()
import time, numpy as np
from bpy_extras.object_utils import world_to_camera_view as w2c
def load(p):
    """PNG → (높이, 너비, 3) uint8, 위에서 아래 순서. Blender 내장 파이썬에는 PIL이 없어 bpy로 읽음"""
    im = bpy.data.images.load(p); im.colorspace_settings.name = "Non-Color"; w, h = im.size; a = np.empty(w * h * im.channels, np.float32); im.pixels.foreach_get(a)
    a = np.rint(a.reshape(h, w, im.channels)[::-1, :, :3] * 255).astype(np.uint8); bpy.data.images.remove(im); return a
def save(p, a):
    h, w = a.shape[:2]; im = bpy.data.images.new("out", w, h, alpha=False); im.colorspace_settings.name = "Non-Color"; q = np.ones((h, w, 4), np.float32); q[..., :3] = a[::-1] / np.float32(255)
    im.pixels.foreach_set(q.ravel()); t = p[:-4] + "_part.tmp"; im.filepath_raw = t; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im); os.replace(t, p)
RX, RY = S.render.resolution_x * A.pct // 100, S.render.resolution_y * A.pct // 100
def tree_of(o): return [o] + [x for c in o.children for x in tree_of(c)]
def dynamic(f):
    base = [ROOT] + [HANDS[k][0] for k in HANDS] + list(ARMS.values()) + list(CUFF.values()) + list(SHB.values()) + SH_["dyn"](f)
    return [x for b in base for x in tree_of(b) if x.type in ("MESH", "CURVE")]
def region(objs):
    """움직이는 물체와 그 그림자가 들어가는 화면 영역 (여유 포함)"""
    L = V(SH_["light"]); fl = SH_["floor"]; us, vs = [], []
    for o in objs:
        if o.hide_render or o.matrix_world.translation.z < -1: continue
        for c in o.bound_box:
            q = o.matrix_world @ V(c); pts = [q]
            if q.z < -1: continue
            if L.z > q.z + .1: d = (q - L); g = L + d * ((L.z - fl) / (L.z - q.z)); pts.append(q + (g - q) * min(1, 1.1 / max(1e-6, (g - q).length)))
            for x in pts: u = w2c(S, S.camera, x); us.append(u.x); vs.append(u.y)
    m = .045; x0, x1, y0, y1 = max(0, min(us) - m), min(1, max(us) + m), max(0, min(vs) - m * 1.6), min(1, max(vs) + m * 1.6)
    return x0, x1, y0, y1
def rend(path, box=None):
    S.render.use_border = S.render.use_crop_to_border = box is not None
    if box: S.render.border_min_x, S.render.border_max_x, S.render.border_min_y, S.render.border_max_y = box
    S.render.filepath = path; bpy.ops.render.render(write_still=True)
seen, plates = {}, {}; tp = tr = 0.; n = 0; area_ = 0.; os.makedirs(A.out + "/tmp", exist_ok=True)
for f in FR:
    S.camera = [c for a, c in SH_["cams"] if f >= a][-1]; SH_["pose"](f); k = sig(); p = os.path.join(A.out, f"{f:04d}.png")
    if k in seen:
        if not os.path.exists(p): shutil.copy(seen[k], p)
        continue
    seen[k] = p
    if os.path.exists(p): continue
    dyn = dynamic(f); pk = "plate_%s_%s.png" % (S.camera.name, "".join(c for c in str(SH_["key"](f)) + str(len(dyn)) if c.isalnum())); pp = os.path.join(A.out, "tmp", pk)
    if not os.path.exists(pp):
        t1 = time.time(); keep = [(o, o.hide_render) for o in dyn]
        for o in dyn: o.hide_render = True
        cy.samples = A.samples * 2; rend(pp); cy.samples = A.samples
        for o, h in keep: o.hide_render = h
        tp += time.time() - t1; print("PLATE", pk, flush=True)
    t1 = time.time(); b = region(dyn); c = os.path.join(A.out, "tmp", "crop.png"); rend(c, b)
    pl = load(pp); cr = load(c); ch_, cw_ = cr.shape[:2]; x = int(b[0] * RX); y = max(0, RY - int(b[2] * RY) - ch_)
    fe = max(4, RX // 80); e = [x > 2, y > 2, x + cw_ < RX - 2, y + ch_ < RY - 2]; mk = np.full((ch_, cw_), 255, np.uint8); rmp = (np.arange(fe) * 255 // fe).astype(np.uint8)
    if e[0]: mk[:, :fe] = np.minimum(mk[:, :fe], rmp)
    if e[2]: mk[:, -fe:] = np.minimum(mk[:, -fe:], rmp[::-1])
    if e[1]: mk[:fe] = np.minimum(mk[:fe], rmp[:, None])
    if e[3]: mk[-fe:] = np.minimum(mk[-fe:], rmp[::-1][:, None])
    w_ = mk[..., None].astype(np.uint16); ro = pl[y:y + ch_, x:x + cw_]; ro[:] = ((cr * w_ + ro * (255 - w_) + 127) // 255).astype(np.uint8); save(p, pl); dt = time.time() - t1; tr += dt; n += 1; area_ += (b[1] - b[0]) * (b[3] - b[2]); print("FRAME", f, "%.1fs 영역 %.0f%%" % (dt, 100 * (b[1] - b[0]) * (b[3] - b[2])), flush=True)
print("DONE", A.shot, "전체", len(list(FR)), "서로 다른 자세", len(seen), "이번 렌더", n, "배경 %.0fs 동작 %.0fs" % (tp, tr), "평균 영역 %.0f%%" % (100 * area_ / max(1, n)), flush=True)
