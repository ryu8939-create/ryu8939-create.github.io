# 연필 편 동작 장면. doll.py 가 실행한다. 장면 이름 r<행>은 rows.json(내레이션 시각)의 행 번호.
ROWS = {int(k): v for k, v in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rows.json"), encoding="utf-8")).items()}
def N(i): return ROWS[i]["n"]
def T(i, k=0): return ROWS[i]["s"][k]          # i행 k번째 문장이 시작하는 프레임
def shot(fn): SHOTS[fn.__name__] = fn; return fn
# ------------------------------------------------------------ 손 자세 (맨손일 때)
def flat(s):
    E = empty(f"hand{s}"); E.rotation_mode = "QUATERNION"; ball(f"lp{s}", (0, 0, .034), (.062, .075, .036), SKIN, E)
    for i in range(4): x = i - 1.5; rtube(f"lf{s}{i}", [(x * .032, -.03, .036), (x * .038, -.085, .032), (x * .040, -.118 + .008 * abs(x), .018)], .018, SKIN, E)
    rtube(f"lt{s}", [(-s * .04, 0, .036), (-s * .085, -.035, .03), (-s * .095, -.065, .02)], .019, SKIN, E); HANDS[s] = (E, V((0, .045, .055)))
def preset(name, s):
    """(위치, 손등 방향, 손끝→손목 방향)"""
    return {"hang": ((s * .37, -.06, .15), (s, 0, .15), (0, .1, 1)), "open": ((s * .43, -.27, .40), (0, 0, -1), (-s * .5, .8, -.1)),
            "up": ((s * .45, -.14, .84), (0, 1, 0), (-s * .2, 0, -1)), "chin": ((s * .13, -.37, .53), (0, -1, .1), (s * .5, .1, -.8)),
            "brow": ((s * .19, -.36, .90), (0, -1, .2), (s * .9, .1, -.4)), "point": ((s * .52, -.24, .62), (0, 0, 1), (-s * .85, .4, 0)),
            "hip": ((s * .31, -.06, .30), (s * .8, 0, .6), (s * .5, .6, .4)), "cheek": ((s * .33, -.20, .80), (s, -.2, 0), (0, .1, -1))}[name]
def quat(z, y): return aim(V(z), V(y)).to_quaternion()
def tracks(keys, f, conv):
    """[(프레임, 값[, 보간])] → 위치·회전 보간"""
    ks = [(k[0], conv(k[1]), k[2] if len(k) > 2 else "s") for k in keys]
    if f <= ks[0][0]: return ks[0][1]
    for a, b in zip(ks, ks[1:]):
        if f <= b[0]:
            t = (f - a[0]) / max(1e-6, b[0] - a[0]); t = {"s": ease(t), "a": t ** 2.2, "l": t, "o": 1 - (1 - t) ** 2}[b[2]]
            return a[1][0].lerp(b[1][0], t), a[1][1].slerp(b[1][1], t)
    return ks[-1][1]
def go(*ks, d=4):
    """[(시작 프레임, 자세)] → 그 프레임에 출발해 d프레임 뒤 도착, 그 사이에는 정지"""
    out = [(1, ks[0][1])]
    for f, v in ks[1:]:
        out += [(f, out[-1][1]), (f + d, v)] if f > out[-1][0] else [(out[-1][0] + d, v)]
    return out
def strikes(up, hit, hits, first=1, rebound=None, gap=5):
    """들어 올림 → 내려침 반복"""
    k = [(first, up)]
    for i, h in enumerate(hits):
        k += [(h - 2, up), (h, hit, "a"), (h + 2, hit)]
        if i < len(hits) - 1: k += [(h + 2 + gap, up)]
    return k
def between(f, hits, d=2): return any(h <= f < h + d for h in hits)
def act(n, cam, R=None, L=None, body_=None, extra=None, dyn=(), light=(-2.6, -2.4, 2.6), floor=0, key=None, root=None, blink=()):
    """R/L: dict(kind=flat|fist|cup|follow, keys=…, tool=빈 오브젝트, r=손잡이 반지름, grip=도구 원점에서 손까지 거리, off=…)
    body_: [(프레임, dict(lean,twist,side,dz)[, 보간])], oh 는 (프레임 범위) 목록"""
    H = {-1: R or dict(kind="flat", keys=[(1, "hang")]), 1: L or dict(kind="flat", keys=[(1, "hang")])}
    for s, h in H.items():
        if h["kind"] == "flat": flat(s)
        elif h["kind"] == "cup": cup(s, h.get("r", .08))
        else: fist(s, h.get("r", .019))
    bk = body_ or [(1, {})]; NM = ("lean", "twist", "side", "dz", "look"); ohs = [k for k in bk if "oh" in k[1]]
    def pose(f):
        if root: ROOT.location, ROOT.rotation_euler.z = root(f)
        v = {m: track([(k[0], k[1].get(m, 0.), *k[2:]) for k in bk], f) for m in NM}
        o = [k[1]["oh"] for k in ohs if k[0] <= f]; body(blink=any(a <= f < a + 2 for a in blink), oh=bool(o and o[-1]), **v)
        W_ = ROOT.matrix_world; tool = {}
        for s in sorted(H, key=lambda q: H[q]["kind"] == "follow"):
            h = H[s]; kd = h["kind"]
            if kd == "flat":
                p, q = tracks(h["keys"], f, lambda x: (lambda a: (V(a[0]), quat(a[1], a[2])))(preset(x, s) if isinstance(x, str) else x)); p = W_ @ p; M3 = (W_.to_quaternion() @ q).to_matrix()
                E, w = HANDS[s]; E.location = p; E.rotation_quaternion = M3.to_quaternion(); arm(s, p + M3 @ w)
            elif kd == "follow":
                p, M3, g = tool[-s]; d = M3.col[2]; hold_fist(s, p + d * h["off"], d)
            else:
                p, q = tracks(h["keys"], f, lambda x: (V(x[0]), quat(x[1], x[2] if len(x) > 2 else (0, -1, .01)))); p = W_ @ p; M3 = (W_.to_quaternion() @ q).to_matrix()
                if h.get("tool"): h["tool"].matrix_world = M.Translation(p) @ M3.to_4x4()
                tool[s] = (p, M3, 0)
                if kd == "fist": hold_fist(s, p + M3.col[2] * h.get("grip", 0), M3.col[2])
                else: hold_cup(s, p, V(h["up"]) if "up" in h else M3.col[2], V(h.get("fwd", (0, -1, -.2))))
        if extra: extra(f)
    tools = [h["tool"] for h in H.values() if h.get("tool")]
    return dict(n=n, pose=pose, cams=cam, dyn=lambda f: tools + list(dyn), light=light, floor=floor, key=key or (lambda f: 0))
FRONT = lambda x=1.0, y=-3.4, z=1.1, to=(0, -.1, .62), lens=50, fs=3.5: [(1, camera((x, y, z), to, lens, fs))]
HIDE = V((0, 0, -5))
def show(o, on): 
    for x in tree_of_(o): x.hide_render = not on
def tree_of_(o): return [o] + [x for c in o.children for x in tree_of_(c)]
def hand_all(*ob): return list(ob)
# ------------------------------------------------------------ 무대
def lights(key, fill=(.7, .82, 1), k=260, sz=1.0, rim=90):
    area((-2.6, -2.4, 2.6), (0, -.2, .5), k, sz, key); area((2.6, -2.4, 2.2), (0, 0, .6), 55, 2.5, fill); area((1.4, 2.4, 2.3), (0, 0, .8), rim, 1.2, key)
def hills(cols, y=6.5, seed=3):
    q = random.Random(seed)
    for i in range(9): ball(f"hill{i}", (-6.5 + i * 1.65, y + q.uniform(-.4, 1.2), -.35), (q.uniform(1.3, 2.2), .9, q.uniform(.8, 1.7)), mat(f"hillm{i % len(cols)}", cols[i % len(cols)], .9, W, .3, .8), seg=32)
def scatter_rocks(n, r0=1.0, r1=3.8, m=None, front=True):
    for i in range(n):
        a, d = rnd.uniform(0, 6.28), rnd.uniform(r0, r1); x, y = d * math.cos(a), d * math.sin(a); s = rnd.uniform(.03, .12)
        if y < -.7 and abs(x) < 1.6: continue
        rock(f"sr{i}", (x, y, s * .25), (s * 1.3, s, s * .7), m or (ROCK if i % 3 else ROCK2), seed=i)
def tufts(n, col, clear=.6):
    g = mat("tuftm", col, .8)
    for _ in range(n):
        x, y = rnd.uniform(-3.2, 3.2), rnd.uniform(-1.4, 3.4)
        if math.hypot(x, y + .1) > clear and not (abs(x) < 1.35 and y < -.1): tuft(x, y, g, rnd.uniform(.07, .14))
def set_plain():      # 아무것도 없는 맨바닥, 이른 아침
    world("evening_meadow", .6, 40); sky(0, 0, (.10, .30, .60), (1.0, .62, .30)); ground((.40, .22, .09), amp=.07); lights((1, .84, .62)); hills([(.42, .30, .20), (.36, .32, .20), (.50, .34, .19)]); scatter_rocks(14, 1.4)
def set_hill():       # 해 질 녘 흙 언덕 (가마)
    world("evening_meadow", .42, 100); sky(0, 0, (.13, .12, .30), (.95, .36, .16)); ground((.34, .19, .10), amp=.09); lights((1, .62, .36), (.45, .5, 1), 230); hills([(.16, .10, .15), (.20, .12, .13)])
    for i in range(12): toytree(-5 + i * .95, 4.6 + rnd.uniform(-.4, .7), rnd.uniform(.9, 1.6), (.10, .15, .10), i, i % 3 == 0)
    scatter_rocks(16); tufts(50, (.30, .22, .08))
def set_yard():       # 한낮 마당 (나무 말리기)
    world("meadow_2", .75, 120); sky(0, 0, (.16, .42, .78), (.74, .88, .95)); ground((.36, .38, .14), amp=.07); lights((1, .93, .78), k=330); tufts(110, (.20, .34, .06))
    for i in range(12): toytree(-5.4 + i * 1.0, 4.4 + rnd.uniform(-.4, .7), rnd.uniform(1.1, 1.9), (.12, .30, .08), i, i % 3 == 0)
    for i in range(14): box(f"fence{i}", (-3.4 + i * .52, 2.5, .24), (.10, .04, .50), HANDLE, bevel=.012)
    for z in (.16, .36): box("rail", (0, 2.54, z), (7.2, .03, .06), HANDLE, bevel=.008)
def set_mine():       # 흑연이 박힌 바위산
    world("autumn_forest_01", .7, 60); sky(0, 0, (.35, .45, .55), (.80, .78, .70)); ground((.23, .21, .19), amp=.10); lights((1, .90, .76), k=300)
    for i in range(13): x = -5.2 + i * .85; rock(f"cl{i}", (x, 3.0 + rnd.uniform(-.3, .7) - .06 * abs(x), .5), (.85, .75, rnd.uniform(1.0, 2.0)), ROCK, seed=40 + i, rough=.34, detail=2)
    for i in range(16): rock(f"vein{i}", (rnd.uniform(-2.6, 2.6), 2.15 + rnd.uniform(-.1, .2), rnd.uniform(.2, 1.4)), (.17, .10, .10), GRAPH, seed=70 + i, rough=.4, detail=2)
    scatter_rocks(34, 1.0, 3.2); [rock(f"gr{i}", (rnd.uniform(-1.6, 1.8), rnd.uniform(.5, 1.5), .03), (.07, .05, .05), GRAPH, seed=90 + i, rough=.4, detail=2) for i in range(12)]
GRAPH = mat("graph", (.035, .037, .045), .28, nscale=9, tint=.5, bump=.5, coat=.3); CLAY = mat("clay", (.42, .20, .10), .9, nscale=12, tint=.3, bump=.6); CEDAR = mat("cedar", (.74, .42, .22), .6, W, .45, 1.2)
SMOKE = mat("smoke", (.55, .53, .50), 1, nscale=14, tint=.15, bump=1); FIRE = mat("fire", (1, .33, .04), 1, emit=7); COAL = mat("coal", (.02, .02, .022), .8, nscale=14, tint=.5, bump=.8); LEAD = mat("leadm", (.045, .045, .055), .35)
DOUGH = mat("dough", (.10, .10, .11), .7, nscale=10, tint=.3, bump=.3)
def smoke(at, n=7, size=.05, rise=.75, period=30):
    P = [rock(f"smk{i}", HIDE, (1, 1, 1), SMOKE, seed=200 + i, rough=.12) for i in range(n)]
    def upd(f, on=True, at=V(at)):
        for i, p in enumerate(P):
            t = ((f / period) + i / n) % 1; k = size * (.45 + 1.5 * t) * (1 if t < .7 else max(.02, (1 - t) / .3)); p.location = at + V((.10 * t * math.sin(i * 2.1 + t * 3) + .16 * t * t, .05 * math.sin(i * 1.3), rise * t)) if on else HIDE; p.scale = (k,) * 3
    return P, upd
def fly(parts, h, at, seed=5, land=.012, sp=1.0):
    """타격 순간 튀는 조각"""
    q = random.Random(seed); vs = [(q.uniform(-1, 1) * sp, q.uniform(-1, .3) * sp, q.uniform(.8, 1.6) * sp) for _ in parts]; at = V(at)
    def upd(f):
        for i, c in enumerate(parts):
            t = f - h; c.location = HIDE
            if t >= 0: v = vs[i]; Tl = (v[2] + math.sqrt(v[2] ** 2 + 19.6 * max(.001, at.z - land))) / 9.8; t = min(t / 12 + .03, Tl); c.location = at + V((v[0] * t, v[1] * t, v[2] * t - 4.9 * t * t)); c.rotation_euler = (t * 11, t * 8, i)
    return upd
def prism(name, poly, h, m, parent=None, bevel=.004):
    bm = bmesh.new(); a = [bm.verts.new((x, y, -h / 2)) for x, y in poly]; b = [bm.verts.new((x, y, h / 2)) for x, y in poly]; n = len(poly)
    bm.faces.new(a[::-1]); bm.faces.new(b); [bm.faces.new((a[i], a[(i + 1) % n], b[(i + 1) % n], b[i])) for i in range(n)]; return obj(name, bm, m, parent, False, bevel)
def slat(name, m=None, parent=None, L=.56, w_=.17, t=.026): return box(name, (0, 0, 0), (L, w_, t), m or CEDAR, parent, .004)
def pencil(parent=None, name="pc"):
    P = parent or empty(name); r = .024; YEL = mat("yellow", (.88, .50, .03), .3, coat=.8)
    cyl("pb", (0, 0, .30), r, .42, YEL, P, 6, smooth=False); cyl("pw", (0, 0, .055), .007, .07, CUT, P, 24, r); cyl("pl", (0, 0, .010), .0008, .020, EYE, P, 16, .007); cyl("pe", (0, 0, .513), r * .98, .008, CUT, P, 6, smooth=False); return P
def axe():
    AX = empty("axe"); L0, LH = -.24, .44; cyl("ah", (0, 0, (L0 + LH + .06) / 2), .019, LH + .06 - L0, HANDLE, AX, 20); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1)
    for v in bm.verts: t = (v.co.y + 1) / 2; v.co = V((v.co.x * .040 * (1 - t) ** .6, v.co.y * .115 + .045, v.co.z * (.045 + .035 * t))) * (1 + .12 * noise.noise(v.co * 2))
    b = obj("blade", bm, ROCK, AX, True); b.location = (0, 0, LH); return AX, LH
def maul():
    E = empty("maul"); cyl("mh", (0, 0, .13), .019, .50, HANDLE, E, 20); cyl("mk", (0, 0, .36), .075, .20, BARK, E, 28).rotation_euler = (math.pi / 2, 0, 0)
    for y in (-.101, .101): cyl("mc", (0, y, .36), .068, .004, CUT, E, 28).rotation_euler = (math.pi / 2, 0, 0)
    return E
def bread_mesh(name="bread", parent=None):
    E = parent or empty(name); ball("loaf", (0, 0, 0), (.10, .075, .062), mat("crust", (.62, .30, .09), .7, nscale=9, tint=.3, bump=.3), E); ball("crumb", (0, -.012, -.012), (.088, .066, .058), mat("crumb", (.90, .74, .50), .95, nscale=30, tint=.15, bump=.6), E); return E
def kiln(x=-.80, y=-.30, rows=6, fire=True):
    """흙벽돌 가마. 벽돌 목록을 아래부터 순서대로 돌려줌"""
    bs = []
    for k in range(rows):
        R_ = .30 - .022 * max(0, k - 2) * (1 + .5 * max(0, k - 3)); n = 11
        for i in range(n):
            a = math.tau * (i + .5 * (k % 2)) / n; 
            if k < 2 and abs((a - math.radians(292) + math.pi) % math.tau - math.pi) < .42: continue
            b = box(f"bk{k}_{i}", (x + R_ * math.cos(a), y + R_ * math.sin(a), .055 + k * .098), (.165 * R_ / .30, .11, .092), CLAY, bevel=.018, rot=(0, 0, a + math.pi / 2)); bs.append(b)
    if fire:
        ball("ember", (x, y, .07), (.20, .20, .10), FIRE, seg=24); L = bpy.data.lights.new("fl", "POINT"); L.energy = 14; L.color = (1, .42, .12); L.shadow_soft_size = .08; link(bpy.data.objects.new("fl", L)).location = (x + .16, y - .42, .22)
    return bs
def coalpile(x, y, n=18, m=None): 
    for i in range(n): a, d = rnd.uniform(0, 6.28), rnd.uniform(0, .16); rock(f"cp{i}", (x + d * math.cos(a), y + d * math.sin(a), .035 + .10 * (1 - d / .16)), (.05, .045, .04), m or COAL, seed=300 + i, rough=.4, detail=2)
def mound(x=-.78, y=-.32): rock("mound", (x, y, .02), (.38, .34, .40), mat("soil", (.26, .15, .08), .95, nscale=9, tint=.35, bump=.7), seed=33, rough=.08)
def stack(x, y, n, z0=.10, L=.62):
    for q in (-.2, .2): box("skid", (x + q, y, .05), (.07, .34, .10), BARK, bevel=.01)
    return [slat(f"sk{k}{j}", L=L) for k in range(n) for j in range(2)], [V((x, y + (j - .5) * .20, z0 + .013 + k * .046)) for k in range(n) for j in range(2)]
# ============================================================ 1장 훅
@shot
def r0():        # 연필 한 자루, 천천히 돌아감
    set_workshop(); P = pencil()
    def ex(f): a = math.radians(-24 + f * .9); P.matrix_world = M.Translation(V((.26 * math.cos(a), -.62 - .26 * math.sin(a), TZ + .0215))) @ aim(V((-math.cos(a), math.sin(a), .0)), V((0, 0, 1))).to_4x4()
    o = act(N(0), [(1, camera((.35, -1.75, .86), (0, -.60, TZ + .03), 62, 3))], extra=ex, dyn=[P], light=(-1.9, -2.7, 2.3), floor=TZ, body_=[(1, dict(dz=-3))]); return hide_doll(o)
def hide_doll(o):
    """인형 없는 물건 장면"""
    p0 = o["pose"]
    def pose(f):
        p0(f)
        for b in [ROOT] + [HANDS[k][0] for k in HANDS] + list(ARMS.values()) + list(CUFF.values()) + list(SHB.values()):
            for x in tree_of_(b): x.hide_render = True
    o["pose"] = pose; return o
@shot
def r1():        # 심·나무판·칠로 나뉘어 떠오름
    set_workshop(); E = empty("ex"); YEL = mat("yellow", (.88, .50, .03), .3, coat=.8); r = .026; hexa = [(r * math.cos(math.radians(60 * i)), r * math.sin(math.radians(60 * i))) for i in range(6)]
    up = prism("hu", [(-r, 0)] + [p for p in hexa if p[1] > .001][::-1] + [(r, 0)], .46, CEDAR, E, .001); dn = prism("hd", [(r, 0)] + [(p[0], p[1]) for p in hexa if p[1] < -.001][::-1] + [(-r, 0)], .46, CEDAR, E, .001)
    for o in (up, dn): bmesh_fix(o)
    ld = cyl("ld", (0, 0, 0), .0075, .50, LEAD, E, 20); sk = [box(f"sk{i}", (0, 0, 0), (r * 1.0, .0022, .46), YEL, E, .0005, (0, 0, math.radians(60 * i + 120))) for i in range(6)]
    def ex(f):
        t = ease((f - 6) / 16); E.matrix_world = M.Translation(V((0, -.60, TZ + .06 + .17 * t))) @ aim(V((-1, .10, 0)), V((0, 0, 1))).to_4x4()
        up.location = (0, .060 * t, 0); dn.location = (0, -.060 * t, 0)
        for i, q in enumerate(sk): a = math.radians(60 * i + 30); R_ = r * .87 + .001 + .125 * t; q.location = (R_ * math.cos(a), R_ * math.sin(a), 0)
    return hide_doll(act(N(1), [(1, camera((.30, -1.95, .92), (0, -.60, TZ + .19), 58, 4))], extra=ex, dyn=[E], light=(-1.9, -2.7, 2.3), floor=TZ, body_=[(1, dict(dz=-3))]))
def bmesh_fix(o):
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()
@shot
def r2():        # 왼쪽·오른쪽을 둘러보고 빈손을 펴 보임
    set_plain(); a, b = T(2), T(2, 1)
    return act(N(2), FRONT(.7), R=dict(kind="flat", keys=go((1, "hang"), (a + 22, "open"), (b, "hang"), (b + 30, "hip"))), L=dict(kind="flat", keys=go((1, "hang"), (a + 22, "open"), (b, "hang"), (b + 30, "hip"))),
               body_=[(1, {}), (3, {}), (7, dict(twist=26)), (12, dict(twist=26)), (17, dict(twist=-26)), (22, dict(twist=-26)), (26, {})], blink=(9, 60))
@shot
def r3():
    set_plain(); return act(N(3), FRONT(.5, -3.0, 1.0), R=dict(kind="flat", keys=go((1, "hip"), (T(3, 1), "chin"))), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {}), (T(3, 1), {}), (T(3, 1) + 4, dict(side=-5))], blink=(36,))
@shot
def r4():
    set_plain(); c = T(4, 2); return act(N(4), FRONT(.9, -3.1, 1.05), R=dict(kind="flat", keys=go((1, "chin"), (T(4), "up"), (T(4, 1), "hip"), (c, "open"))), L=dict(kind="flat", keys=go((1, "hip"), (c, "open"))), body_=[(1, dict(side=-5)), (T(4), dict(side=-5)), (T(4) + 4, {}), (c, {}), (c + 4, dict(side=4))], blink=(30,))
@shot
def r5():        # 인사
    set_plain(); u = preset("up", -1); w1 = (u[0], u[1], (.35, 0, -1)); w2 = (u[0], u[1], (-.35, 0, -1)); return act(N(5), FRONT(.6, -3.0, 1.0), R=dict(kind="flat", keys=[(1, "hang"), (3, "hang"), (8, w1), (11, w2), (14, w1), (17, w2), (20, w1), (23, w2), (26, w2), (31, "hang")]), body_=[(1, {}), (4, {}), (8, dict(side=4)), (26, dict(side=4)), (31, {})], blink=(28,))
@shot
def r6():
    set_plain(); return act(N(6), FRONT(1.5, -3.2, 1.1), R=dict(kind="flat", keys=go((1, "hang"), (T(6), "point"))), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {}), (T(6), {}), (T(6) + 4, dict(twist=-10))], blink=(40, 88))
@shot
def r7():
    set_plain(); return act(N(7), FRONT(-.8, -3.2, 1.1), L=dict(kind="flat", keys=go((1, "hang"), (T(7, 1), "point"))), R=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {}), (T(7, 1), {}), (T(7, 1) + 4, dict(twist=10))], blink=(20, 66))
@shot
def r8():        # 빈 두 손을 내려다봄
    set_plain(); b = T(8) + 16; h = lambda s: ((s * .17, -.42, .46), (0, 0, -1), (s * .1, 1, 0)); return act(N(8), FRONT(.7, -2.7, 1.25, (0, -.15, .60)), R=dict(kind="flat", keys=go((1, "hang"), (b, h(-1)))), L=dict(kind="flat", keys=go((1, "hang"), (b, h(1)))), body_=[(1, {}), (b, {}), (b + 4, dict(lean=9))], blink=(b + 8,))
# ============================================================ 2장 맨손
def bigtree(x, y):
    """줄기가 드러나는 큰 나무"""
    cyl("bt", (x, y, .5), .095, 1.0, BARK, seg=32, r2=.07); m = mat("leafbig", (.13, .34, .07), .6, W, .35, 1.5, coat=.1)
    for k in range(3): z = 1.12 + .34 * k; R_ = .50 - .11 * k; lathe("cone", smooth([(R_ * .85, z), (R_, z + .05), (R_ * .5, z + .28), (.015, z + .56)], 6), m, seg=48).location = (x, y, 0)
@shot
def r9():        # 나무 앞에서 올려다보고, 손날로 톡 쳐 봄
    set_forest(); bigtree(0, -.84); k = T(9) + 6; u = ((-.24, -.42, .62), (-1, 0, .2), (0, 1, .3)); h = ((-.13, -.64, .46), (-1, 0, .2), (.1, 1, .25))
    return act(N(9), [(1, camera((-3.6, -2.2, 1.2), (0, -.55, .70), 42, 4, (0, 0, .6)))], R=dict(kind="flat", keys=[(1, "hang"), (k, "hang"), (k + 5, u), (k + 7, h, "a"), (k + 10, h), (k + 14, "chin")]), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {}), (k + 5, {}), (k + 7, dict(lean=6, oh=1), "a"), (k + 10, dict(lean=6)), (k + 14, dict(side=-4, oh=0))], blink=(k + 7,), light=(-3.0, -2.6, 3.6))
@shot
def r10b():      # 날을 자루에 끈으로 묶음 (뒷 문장)
    set_river(); stump(); AX, LH = axe(); d = V((.62, -.35, .52)).normalized(); P = V((-.16, -.42, .40)); n = N(10) - T(10, 1) + 1; wraps = [cyl(f"wr{i}", (0, 0, LH - .045 + i * .013), .029, .012, STRING, AX, 20) for i in range(8)]; st = tube("strg", [(0, 0, 0), (0, 0, .1)], .009, STRING)
    A3 = aim(d, V((0, -1, .2))); hd = P + d * (LH - .02)
    def c(f): a = (f - 4) * math.tau / 7 if f > 4 else 0.; a = min(a, math.tau * 4); return hd + A3.col[0] * (.10 * math.cos(a)) + A3.col[1] * (.10 * math.sin(a)) + d * .01, a
    def ex(f):
        p, a = c(f)
        for i, w in enumerate(wraps): w.hide_render = a < math.tau * i / 2 * .98
        k = min(7, int(a / math.pi)); setpts(st, [P + d * (LH - .045 + k * .013) + (p - hd).normalized() * .03, p])
    ks = [(f, (tuple(c(f)[0] - V((0, 0, 0))), (.2, .2, 1), (0, -1, 0)), "l") for f in range(1, n + 1)]
    # 왼손이 끈을 돌리고 오른손은 자루를 쥠
    return act(n, [(1, camera((1.0, -2.15, 1.05), (.10, -.35, .60), 55, 3.2, (.1, -.45, .6)))], R=dict(kind="fist", tool=AX, r=.019, grip=0, keys=[(1, (tuple(P), tuple(d), (0, -1, .2)))]), L=dict(kind="cup", r=.022, up=(.75, .45, .5), fwd=(-.6, -.6, -.3), keys=ks), body_=[(1, dict(lean=5))], extra=ex, dyn=[st], blink=(20,))
@shot
def r11():       # 막대를 두 손바닥으로 비벼 불 피우기
    set_river(); stump(); board = box("fb", (0, -.50, .345), (.30, .10, .035), CEDAR, bevel=.006); sp = empty("sp"); cyl("spn", (0, 0, .20), .016, .40, HANDLE, sp, 12); [cyl(f"mark{i}", (.0145, 0, .1 + i * .09), .005, .03, CUT, sp, 8) for i in range(4)]
    S_, U = smoke((.03, -.52, .37), 6, .036, .55, 26); on = T(11, 1) + 24; n = N(11)
    def h(f): ph = math.sin(f * math.tau / 6); return ph, .62 - .10 * (((f - 1) % 24) / 24)
    def keys(s): return [(f, ((s * .024, -.50 + s * .055 * h(f)[0], h(f)[1]), (s, 0, 0), (0, .75, .65)), "l") for f in range(1, n + 1)]
    def ex(f): sp.location = (0, -.50, .36); sp.rotation_euler = (0, 0, h(f)[0] * 2.4); U(f, f >= on)
    return act(n, [(1, camera((1.25, -2.7, 1.05), (0, -.25, .58), 52, 3.2, (0, -.45, .6)))], R=dict(kind="flat", keys=keys(-1)), L=dict(kind="flat", keys=keys(1)), body_=[(1, dict(lean=9)), (on, dict(lean=9)), (on + 1, dict(lean=9, oh=1))], extra=ex, dyn=[sp] + S_, blink=(18, 46))
@shot
def r12():       # 숯가마 흙더미를 삽으로 다짐
    set_hill(); mound(); S_, U = smoke((-.76, -.32, .42), 8, .06, .9, 34); E = empty("sh"); cyl("shh", (0, 0, .05), .019, .62, HANDLE, E, 20); bl = box("shb", (0, 0, .42), (.17, .022, .20), CUT, E, .010); hits = [14, 26, 38, 50]
    up = ((-.34, -.30, .66), (-.80, -.05, .28), (0, 0, 1)); dn = ((-.33, -.33, .55), (-.85, -.02, -.12), (.2, 0, 1)); return act(N(12), FRONT(.9, -3.4, 1.2, (-.30, -.15, .58), 48), R=dict(kind="fist", tool=E, r=.019, grip=0, keys=strikes(up, dn, hits)), L=dict(kind="follow", off=-.17, r=.019), body_=[(1, dict(twist=-24, lean=3))] + sum([[(h - 2, dict(twist=-24, lean=3)), (h, dict(twist=-28, lean=8), "a"), (h + 2, dict(twist=-28, lean=8)), (h + 7, dict(twist=-24, lean=3))] for h in hits], []), extra=lambda f: U(f), dyn=S_)
@shot
def r13():       # 한 달 뒤, 땀을 닦음
    set_hill(); mound(); S_, U = smoke((-.76, -.32, .42), 5, .04, .7, 34); coalpile(.72, -.30); b = T(13, 1); return act(N(13), FRONT(.6, -3.3, 1.05), R=dict(kind="flat", keys=go((1, "hang"), (T(13), "brow"), (T(13) + 16, "hang"), (T(13, 2), "open"))), L=dict(kind="flat", keys=go((1, "hang"), (T(13, 2), "open"))), body_=[(1, dict(lean=5)), (b, dict(lean=5)), (b + 6, dict(lean=10, dz=-.02)), (T(13, 2), dict(lean=10, dz=-.02)), (T(13, 2) + 4, dict(side=4))], extra=lambda f: U(f), dyn=S_, blink=(6, b + 4, b + 24))
# ============================================================ 3장 나무
def logstage():
    cyl("blk", (0, -.55, .10), .27, .20, BARK, seg=40); cyl("blkt", (0, -.55, .202), .255, .008, CUT, seg=40)
@shot
def r14b():      # 쐐기를 박아 통나무 쪼개기 (뒷 구절)
    set_forest(); logstage(); n = N(14) - 62; hits = [9, 19]; R_ = .10; arc = [(R_ * math.cos(math.radians(a)), R_ * math.sin(math.radians(a))) for a in range(-90, 91, 10)]; hv = []
    for s in (-1, 1):
        E = empty(f"half{s}"); o = prism(f"hl{s}", [(s * x, y) for x, y in (arc if s > 0 else arc[::-1])], .26, BARK, E, .004); bmesh_fix(o); q = box(f"hc{s}", (s * .001, 0, 0), (.004, R_ * 1.94, .256), CUT, E, .001); prism_top = prism(f"ht{s}", [(s * x * .92, y * .92) for x, y in (arc if s > 0 else arc[::-1])], .004, CUT, E, .0005); prism_top.location.z = .131; bmesh_fix(prism_top); hv.append(E)
    wd = lathe("wedge", [(.004, -.09), (.030, .05), (.030, .06), (0, .06)], ROCK2, seg=4); mk = maul()
    def ex(f):
        k = sum(f >= h for h in hits); wd.location = (0, -.55, .206 + .26 + .075 - .05 * k)
        if k == 2: wd.location.z = max(.23, .44 - .09 * (f - hits[1])) 
        t = ease((f - hits[1]) / 5) if k == 2 else 0; op = .010 * (k >= 1)
        for s, E in zip((-1, 1), hv): a = math.radians(74 * t); E.location = (s * (op + .13 * t), -.55, .206 + .13 * math.cos(a) + .055 * math.sin(a)); E.rotation_euler = (0, s * a, 0)
    up = ((-.36, -.24, .68), (-.42, .05, .90), (.9, -.3, .4)); dn1 = ((-.06, -.24, .60), (.10, -.98, .03), (0, 0, 1)); hh = lambda z: ((-.05, -.20, z), (.13, -.98, .0), (0, 0, 1))
    ks = [(1, up), (hits[0] - 2, up), (hits[0], hh(.575), "a"), (hits[0] + 2, hh(.575)), (hits[1] - 4, up), (hits[1] - 2, up), (hits[1], hh(.53), "a"), (hits[1] + 6, hh(.53)), (hits[1] + 10, up)]
    return act(n, [(1, camera((-1.9, -2.5, 1.15), (0, -.38, .56), 50, 3.6, (0, -.5, .5)))], R=dict(kind="fist", tool=mk, r=.019, grip=0, keys=ks), L=dict(kind="follow", off=-.11), body_=[(1, dict(lean=-2)), (hits[0] - 2, dict(lean=-2)), (hits[0], dict(lean=8), "a"), (hits[0] + 2, dict(lean=8)), (hits[1] - 4, dict(lean=-2)), (hits[1] - 2, dict(lean=-2)), (hits[1], dict(lean=10), "a"), (hits[1] + 6, dict(lean=10)), (hits[1] + 10, dict(oh=1))], extra=ex, dyn=[wd] + hv, blink=hits, light=(-3.0, -2.6, 3.6))
def carry(i, setf, keys, cam, x0=.0, extra=None, dyn=(), body_=None, blink=(), st=None, oh=None):
    """얇은 판을 두 손으로 들고 하는 동작. keys: (판 중심, 기울기) 위치"""
    E = empty("plk"); slat("plkm", parent=E)
    # 판: 로컬 X=길이. 손은 양 끝을 위에서 감싸 쥠
    def conv(v): return V(v[0]), quat(v[1] if len(v) > 1 else (0, 0, 1), (0, 1, .01))
    def ex(f): p, q = tracks(keys, f, conv); E.matrix_world = M.Translation(p) @ q.to_matrix().to_4x4(); extra and extra(f)
    def hk(s): return [(f, (lambda p, q: (tuple(p + q @ V((s * .20, .0, 0))), tuple(q @ V((s * .35, .2, .9))), (0, -1, -.3)))(*tracks(keys, f, conv)), "l") for f in range(1, i + 1)]
    return dict(n=i, cam=cam, R=dict(kind="cup", r=.024, keys=hk(-1), fwd=(0, -1, -.6)), L=dict(kind="cup", r=.024, keys=hk(1), fwd=(0, -1, -.6)), body_=body_, extra=ex, dyn=[E] + list(dyn), blink=blink)
@shot
def r15():       # 얇은 판을 들어 보임
    set_forest(); logstage(); return act(**carry(N(15), None, [(1, ((0, -.44, .40), (0, 0, 1))), (4, ((0, -.44, .40), (0, 0, 1))), (10, ((0, -.40, .50), (0, -.75, .65)))], [(1, camera((-.8, -2.9, 1.0), (0, -.2, .60), 50, 3.6, (0, -.4, .5)))], blink=(24,)))
def dry(i, k0, cam, seq, lay=None, sun=None, body_=None, blink=(), R=None, L=None):
    set_yard(); bs, ps = stack(.0, -.50, 4); [setattr(b, "location", p) for b, p in zip(bs, ps)]
    for b in bs[k0:]: b.location = HIDE
    return bs, ps
YCAM = lambda: [(1, camera((1.2, -3.3, 1.15), (0, -.25, .52), 48, 3.6, (0, -.4, .5)))]
@shot
def r17():       # 판을 쌓음
    bs, ps = dry(17, 6, None, None); q = ps[6] + V((0, .06, .0)); return act(**carry(N(17), None, [(1, ((0, -.42, .56),)), (6, ((0, -.42, .56),)), (14, (tuple(q + V((0, 0, .06))),)), (17, (tuple(q),), "a")], YCAM(), body_=[(1, dict(lean=3)), (6, dict(lean=3)), (14, dict(lean=12))], blink=(26,)))
@shot
def r18():       # 기다림. 턱을 괴고 옆으로 기울임
    dry(18, 8, None, None); return act(N(18), YCAM(), R=dict(kind="flat", keys=go((1, "hip"), (T(18) + 18, "chin"))), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {}), (T(18) + 18, {}), (T(18) + 23, dict(side=-6))], blink=(12, 34))
@shot
def r19():       # 판을 두고 돌아서 걸어감
    dry(19, 8, None, None); g = T(19) + 26; return act(N(19), YCAM(), R=dict(kind="flat", keys=go((1, "chin"), (T(19), "hang"))), root=lambda f: walk(f, g, V((0, 0, 0)), V((1.45, .35, 0)), 5), blink=(14,))
def walk(f, f0, a, b, step=5, hop=.035, L=.17):
    """뒤뚱걸음: 한 발씩 들고 몸이 좌우로 기울어짐"""
    d = b - a; ns = max(1, round(d.length / L)); t = max(0., (f - f0) / step); i = min(ns, int(t)); u = ease(t - i) if i < ns else 0; p = a + d * ((i + u) / ns); yaw = math.atan2(d.x, -d.y) * ease((f - f0 + 4) / 4)
    for s in (-1, 1): bpy.data.objects[f"foot{s}"].location.z = .045 + (hop * math.sin(math.pi * u) if (i % 2 == (s > 0)) and i < ns else 0)
    BODY.location.z = .10; WALK["side"] = (4.5 if i % 2 else -4.5) * math.sin(math.pi * u) if i < ns else 0; return p, yaw
WALK = {"side": 0.}
@shot
def r36():       # 마른 정도를 두드려 봄
    dry(36, 8, None, None); a = T(36, 1); u = ((-.12, -.42, .46), (0, 0, 1), (0, 1, .4)); d = ((-.12, -.44, .335), (0, 0, 1), (0, 1, .4)); return act(N(36), YCAM(), R=dict(kind="flat", keys=[(1, "hang"), (6, "hang"), (10, u), (12, d, "a"), (14, d), (17, u), (19, d, "a"), (a, d), (a + 5, "hip")]), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {}), (6, {}), (10, dict(lean=9)), (a, dict(lean=9)), (a + 5, dict(side=-5))], blink=(28,))
@shot
def r37():       # 다 마른 판을 번쩍 들어 올림
    bs, ps = dry(37, 6, None, None); return act(**carry(N(37), None, [(1, (tuple(ps[6] + V((0, .06, 0))),)), (3, (tuple(ps[6] + V((0, .06, 0))),)), (9, ((0, -.40, .74),))], YCAM(), body_=[(1, dict(lean=10)), (3, dict(lean=10)), (9, dict(oh=1))], blink=()))
# ============================================================ 4장 흑연
@shot
def r20():       # 검은 흑연 덩어리를 들어 보임
    set_mine(); G_ = rock("lump", (0, 0, 0), (.095, .085, .085), GRAPH, seed=61, rough=.3, detail=2); return act(N(20), FRONT(.9, -2.9, 1.0), R=dict(kind="cup", r=.080, tool=G_, up=(-.9, .3, -.25), fwd=(.2, -.4, 1), keys=go((1, ((-.32, -.34, .38), (0, 0, 1))), (3, ((-.36, -.40, .66), (0, 0, 1))))), L=dict(kind="flat", keys=[(1, "hip")]), blink=(18,))
@shot
def r22():       # 쥐면 흙처럼 부서짐
    set_mine(); b = T(22, 1) + 6; G_ = empty("lumpE"); full = rock("lump", (0, 0, 0), (.095, .085, .085), GRAPH, G_, seed=61, rough=.3, detail=2); cr = [rock(f"cr{i}", HIDE, (.028, .024, .02), GRAPH, seed=120 + i, rough=.5, detail=1) for i in range(16)]; at = V((-.36, -.42, .62)); ups = [fly(cr[i::4], b + 2 + i * 3, at - V((0, 0, .05)), 50 + i, sp=.35) for i in range(4)]
    def ex(f): full.scale = (1 - .16 * min(4, max(0, (f - b) // 3 + 1)) if f >= b else 1,) * 3; [u(f) for u in ups]
    return act(N(22), FRONT(.9, -2.8, 1.0), R=dict(kind="cup", r=.080, tool=G_, up=(-.55, .3, .75), fwd=(.3, -1, -.1), keys=[(1, (tuple(at), (0, 0, 1)))]), L=dict(kind="flat", keys=go((1, "hip"), (b + 14, "open"))), body_=[(1, {}), (b + 2, {}), (b + 3, dict(oh=1))], extra=ex, dyn=cr, blink=(20, b + 10))
@shot
def r24():       # 지팡이 짚고 걷기
    set_mine(); n = N(24); E = empty("staff"); cyl("stf", (0, 0, 0), .018, .95, HANDLE, E, 14); ball("bnd", (.0, .30, .30), (.15, .13, .14), mat("cloth", (.62, .22, .12), .9, nscale=50, tint=.2, bump=.5), BODY); tube("bns", [(-.16, -.16, .47), (-.05, .19, .42), (.10, .27, .36)], .016, WHITE, BODY)
    rt = lambda f: walk(f, 1, V((-1.55, -.05, 0)), V((1.5, -.35, 0)), 4, L=.17)
    ks = [(f, ((-.36, -.30 - .05 * math.sin(f * math.tau / 16), .475 + .03 * max(0, math.sin(f * math.tau / 8))), (0, -.10 * math.sin(f * math.tau / 16), 1), (0, -1, 0)), "l") for f in range(1, n + 1)]
    return act(n, [(1, camera((.3, -4.3, 1.15), (0, -.1, .62), 46, 4, (0, -.2, .6)))], R=dict(kind="fist", tool=E, r=.018, grip=.06, keys=ks), root=rt, blink=(22, 50))
@shot
def r25():       # 흑연 조각으로 선을 그으면 손에 묻음
    o = shot_draw_with("graphite", N(25)); return o
@shot
def r41():
    return shot_draw_with("pencil", N(41))
def shot_draw_with(kind, n):
    set_workshop(); paper(); PC = pencil() if kind == "pencil" else empty("gs"); r = .024
    if kind != "pencil": rk = rock("gstick", (0, 0, .17), (.028, .026, .19), GRAPH, PC, seed=77, rough=.12); r = .026
    DS = mat("dirtyskin", (.78, .47, .25), .5, W, .30, 1.6, coat=.15); DN = next(x for x in DS.node_tree.nodes if x.type == "VECT_MATH")
    fist(-1, r - .001, SKIN if kind == "pencil" else DS); flat(1); c = V((-.13, -.68)); PT = [c + .125 * V((math.sin(a), math.cos(a))) for a in [math.radians(36 + 144 * i) for i in range(6)]]
    if kind != "pencil": PT = [c + V(((-.12 if i % 2 else .12), .10 - .035 * i)) for i in range(6)]
    line = tube("line", [(0, 0, -5), (0, 0, -5.1)], .0042 if kind == "pencil" else .008, mat("lead", (.03, .03, .035), .5)); ST, PER = 6, 6 if kind == "pencil" else 4; END = ST + 5 * PER
    def pose(f):
        t = max(0, min(5, (f - ST) / PER)); i = min(4, int(t)); p = PT[i].lerp(PT[i + 1], ease(t - i)); lift = track([(1, .10), (ST - 1, 0.), (END, 0.), (END + 5, .16)], f); q = V((p.x, p.y, TZ + .008 + lift)); off = p - c
        d = V((-.42 + off.x * .8, .40 + off.y * .5, .80)).normalized(); body(lean=9 - 5 * ease((f - END - 2) / 5), blink=f in (24, 25), oh=kind != "pencil" and f > END + 3)
        PC.matrix_world = M.Translation(q) @ aim(d, V((0, 1, 0))).to_4x4(); LOG["gap"] = max(LOG["gap"], abs(q.z - TZ - .008) if ST <= f <= END else 0); hold_fist(-1, q + d * (.165 if kind == "pencil" else .20), d)
        lp = V((.14, -.60, TZ + .004)); Rz = M.Rotation(.35, 3, "Z"); E, w = HANDS[1]; E.location = lp; E.rotation_quaternion = Rz.to_quaternion(); arm(1, lp + Rz @ w)
        if kind != "pencil":       # 손이 점점 흑연 가루로 검어짐
            u = ease((f - ST) / 22) * .55; DN.inputs[0].default_value = [a_ + (b_ - a_) * u for a_, b_ in zip((.78, .47, .25), (.07, .065, .07))]
        pts = [V((*a, TZ + .005)) for a in PT[:i + 1]] + [V((*p, TZ + .005))]; f > ST and setpts(line, pts); line.data.splines[0].use_smooth = False
    return dict(dyn=lambda f: [PC, line], light=(-1.9, -2.7, 2.3), floor=TZ, key=lambda f: 0, n=n, pose=pose, cams=[(1, camera((.95, -2.75, 1.32), (-.02, -.30, .74), 52, 2.8, (-.05, -.45, .7))), (22, camera((.42, -1.52, 1.02), (-.15, -.63, .555), 60, 4, (-.17, -.62, .56))) if kind == "pencil" else (16, camera((.62, -1.95, 1.22), (-.10, -.50, .62), 52, 4, (-.17, -.60, .58)))])
@shot
def r27():       # 흑연 반죽
    set_workshop(); box("kb", (0, -.62, TZ + .012), (.56, .42, .024), CUT, bevel=.006); D = ball("dgh", (0, -.62, TZ + .09), 1, DOUGH, seg=48); z = TZ + .024; n = N(27); ball("cly", (.50, -.72, TZ + .05), (.10, .09, .06), CLAY)
    def p(s): return lambda f: max(0, math.sin((f / 14 + (.5 if s > 0 else 0)) * math.tau))
    def ks(s): return [(f, ((s * .085, -.60, z + .135 - .055 * p(s)(f)), (s * .12, -.1, 1), (s * .15, 1, .25)), "l") for f in range(1, n + 1)]
    def ex(f): a, b = p(-1)(f), p(1)(f); h = .078 - .012 * max(a, b); D.scale = (.185 + .015 * max(a, b), .145, h); D.location = (0, -.62, z + h * .86); D.rotation_euler = (0, (a - b) * -.13, 0)
    return act(n, [(1, camera((1.0, -2.65, 1.30), (0, -.35, .68), 54, 3, (0, -.55, .6)))], R=dict(kind="flat", keys=ks(-1)), L=dict(kind="flat", keys=ks(1)), body_=[(1, dict(lean=10))], extra=ex, dyn=[D], light=(-1.9, -2.7, 2.3), floor=TZ, blink=(30, 70))
@shot
def r28():       # 심 세 자루: 가운데가 HB
    set_workshop(); box("tray", (0, -.62, TZ + .012), (.60, .36, .024), CUT, bevel=.006); rs = [cyl(f"rd{i}", (0, -.70 + i * .085, TZ + .036 + 0), .013, .46, mat(f"rdm{i}", c, .4), seg=20) for i, c in enumerate([(.16, .16, .17), (.05, .05, .055), (.012, .012, .014)])]
    for o in rs: o.rotation_euler = (0, math.pi / 2, 0)
    def ex(f): rs[1].location.z = TZ + .038 + .07 * ease((f - 5) / 6)
    return hide_doll(act(N(28), [(1, camera((.30, -1.75, .98), (0, -.60, TZ + .05), 60, 3.5))], extra=ex, dyn=rs, light=(-1.9, -2.7, 2.3), floor=TZ, body_=[(1, dict(dz=-3))]))
# ============================================================ 5장 가마
KCAM = lambda: [(1, camera((.95, -3.4, 1.15), (-.32, -.15, .56), 47, 3.6, (-.2, -.3, .5)))]
@shot
def r29():       # 부지깽이로 불을 살핌
    set_hill(); kiln(); coalpile(.62, -.35); S_, U = smoke((-.80, -.30, .60), 7, .05, .9, 32); E = empty("pk"); cyl("pkr", (0, 0, .10), .013, .66, HANDLE, E, 12); a = ((-.36, -.62, .42), (-.50, .25, -.38), (0, 0, 1)); b = ((-.44, -.58, .36), (-.50, .25, -.38), (0, 0, 1)); n = N(29)
    ks = [(1, a)] + [(4 + 5 * i, b if i % 2 else a) for i in range(1, n // 5)]; return act(n, KCAM(), R=dict(kind="fist", tool=E, r=.013, grip=-.08, keys=ks), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, dict(twist=-22, lean=8))], extra=lambda f: U(f), dyn=S_, blink=(20,))
@shot
def r30():       # 벽돌을 하나씩 쌓음
    set_hill(); bs = kiln(fire=False); P = [b.location.copy() for b in bs]; coalpile(.70, -.30, m=CLAY); BR = empty("br"); box("brm", (0, 0, 0), (.165, .11, .092), CLAY, BR, .018); n = N(30); per = 16; base = len(bs) - 27
    tg = [base + 9 * i for i in range(4)]; near = lambda i: min((j for j in range(i, min(len(bs), i + 9))), key=lambda j: (P[j] - V((-.45, -.45, P[j].z))).length)
    pick = ((-.20, -.46, .46), (0, 0, 1)); ks = [(1, pick)]
    for c in range(min(4, n // per + 1)):
        q = P[near(min(tg[c], len(bs) - 9))]; ks += [(c * per + 2, pick), (c * per + 8, (tuple(q + V((.02, -.02, .13))), (0, 0, 1))), (c * per + 10, (tuple(q + V((0, 0, .004))), (0, 0, 1)), "a"), (c * per + 12, (tuple(q + V((0, 0, .004))), (0, 0, 1))), (c * per + 16, pick)]
    def ex(f):
        c = (f - 1) // per; ph = (f - 1) % per; k = min(len(bs), base + 9 * (c + (ph >= 11))); 
        for i, b in enumerate(bs): b.location = P[i] if i < k else HIDE
        for x in BR.children: x.hide_render = 11 <= ph <= 14
    return act(n, KCAM(), R=dict(kind="cup", r=.060, tool=BR, up=(.1, .25, 1), keys=ks), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, dict(twist=-18, lean=7))], extra=ex, dyn=bs, blink=(26, 58))
@shot
def r31():       # 가마가 무너짐
    set_hill(); bs = kiln(); P = [b.location.copy() for b in bs]; R0 = [b.rotation_euler.copy() for b in bs]; h = T(31) + 14; q = random.Random(4); vv = [(q.uniform(-.5, .5), q.uniform(-.6, .2), q.uniform(-2, 2)) for _ in bs]; S_, U = smoke((-.80, -.30, .30), 8, .07, .8, 28)
    def ex(f):
        for i, b in enumerate(bs):
            lv = P[i].z; t = max(0, (f - h - (.55 - lv) * 5) / 12); fall = P[i].z > .20; b.location = P[i]; b.rotation_euler = R0[i]
            if f in (h - 6, h - 5, h - 2) and fall: b.location = P[i] + V((.012, 0, 0))
            if t > 0 and fall: z = lv - 4.9 * t * t; g = .06 + .09 * (i % 3) * (i % 2); T1 = math.sqrt(max(0, lv - g) / 4.9); t = min(t, T1); b.location = P[i] + V((vv[i][0] * t * 1.6, vv[i][1] * t * 1.6, -4.9 * t * t)); b.rotation_euler = (R0[i].x + vv[i][2] * t * 2, R0[i].y + vv[i][0] * t * 5, R0[i].z)
        U(f, f > h)
    ck = lambda s: go((1, "hip"), (h + 1, "cheek"), (T(31, 1), "hang"), (T(31, 1) + 18, "open"), d=3); return act(N(31), KCAM(), R=dict(kind="flat", keys=ck(-1)), L=dict(kind="flat", keys=ck(1)), body_=[(1, dict(twist=-15)), (h, dict(twist=-15)), (h + 3, dict(twist=-15, lean=-6, oh=1)), (T(31, 1), dict(twist=-15, lean=-6)), (T(31, 1) + 5, dict(lean=9, oh=0))], extra=ex, dyn=bs + S_, blink=(T(31, 1) + 6, T(31, 1) + 26))
def rods(E, n=5, bend=0): return [tube(f"rod{i}", [((i - (n - 1) / 2) * .024 + bend * math.sin(t * 3.1) * (-1) ** i, 0, -.02 + .34 * t) for t in [j / 8 for j in range(9)]], .0095, LEAD, E) for i in range(n)]
@shot
def r32():       # 잘 구워진 심을 들어 올림
    set_hill(); kiln(); E = empty("rd"); rods(E, 3); cyl("tie", (0, 0, .03), .034, .05, STRING, E, 20); return act(N(32), KCAM(), R=dict(kind="fist", tool=E, r=.032, grip=.03, keys=go((1, ((-.30, -.38, .36), (0, -.2, 1))), (T(32) + 6, ((-.42, -.30, .80), (-.1, -.1, 1))))), L=dict(kind="flat", keys=go((1, "hip"), (T(32) + 6, "up"))), body_=[(1, dict(lean=5)), (T(32) + 6, dict(lean=5)), (T(32) + 10, dict(oh=1))], blink=(4,))
# ============================================================ 6장 심 밀기·밀랍
def rolling(i, bad):
    set_workshop(); box("kb", (0, -.62, TZ + .012), (.66, .44, .024), CUT, bevel=.006); n = N(i); z = TZ + .024; rd = tube("rr", [(-.26 + .52 * j / 12, 0, 0) for j in range(13)], .011, LEAD); per = 14
    # 손바닥 아래에서 실제 굴러간 거리만큼 회전
    pile = [tube(f"pl{j}", [(-.17 + .34 * t, .05 * math.sin(t * 3.1 + j) * (1 + .3 * (j % 3)), 0) for t in [q / 10 for q in range(11)]], .011, LEAD) for j in range(9)]
    def y(f): return -.60 + .075 * math.sin(f / per * math.tau)
    ks = lambda s: [(f, ((s * .13, y(f), z + .020), (0, 0, 1), (s * .15, 1, .2)), "l") for f in range(1, n + 1)]
    def ex(f):
        rd.location = (0, -.62 + (y(f) + .60) * .5, z + .011); rd.rotation_euler = ((y(f) + .60) * .5 / .011, 0, 0); b = .012 + .012 * math.sin(f * .3) if bad else 0; k = min(9, f // 9) if bad else 0
        if bad: setpts(rd, [(-.26 + .52 * j / 12, 0, 0) for j in range(13)])
        for j, p in enumerate(pile): p.location = (.62 + .02 * (j % 2), -.86 + .035 * (j % 4), TZ + .012 + .020 * (j // 3)) if j < k else HIDE; p.rotation_euler = (0, 0, .5 * (j % 3) - .4)
    return act(n, [(1, camera((.75, -2.1, 1.35), (.10, -.55, .54), 50, 3.4, (0, -.6, .5)))], R=dict(kind="flat", keys=ks(-1)), L=dict(kind="flat", keys=ks(1)), body_=[(1, dict(lean=11))], extra=ex, dyn=[rd] + pile, light=(-1.9, -2.7, 2.3), floor=TZ, blink=(20, 60))
@shot
def r33(): return rolling(33, False)
@shot
def r34(): return rolling(34, True)
@shot
def r35():       # 녹인 밀랍에 담갔다 꺼냄
    set_workshop(); lathe("pot", smooth([(.12, 0), (.17, .04), (.18, .13), (.165, .19), (.180, .20)], 5) + [(.165, .20), (.150, .18)], mat("potm", (.10, .10, .11), .45, coat=.4), seg=48).location = (-.32, -.56, TZ); cyl("waxs", (-.32, -.56, TZ + .155), .155, .004, mat("wax", (.86, .55, .12), .15, coat=1), seg=48)
    E = empty("dip"); [cyl(f"dr{i}", ((i - 1.5) * .028, 0, -.12), .0095, .30, LEAD, E, 16) for i in range(4)]; box("clamp", (0, 0, .035), (.14, .034, .05), HANDLE, E, .006); cyl("clh", (0, 0, .12), .018, .16, HANDLE, E, 16); n = N(35); up = ((-.32, -.53, TZ + .38), (0, .05, 1), (0, -1, 0)); dn = ((-.32, -.545, TZ + .28), (0, .05, 1), (0, -1, 0)); ks = [(1, up)]
    for f in range(8, n - 14, 28): ks += [(f, up), (f + 6, dn), (f + 12, dn), (f + 19, up)]
    return act(n, [(1, camera((.95, -2.65, 1.30), (-.02, -.35, .74), 54, 3, (-.1, -.6, .6)))], R=dict(kind="fist", tool=E, r=.018, grip=.13, keys=ks), L=dict(kind="flat", keys=[(1, ((.24, -.58, TZ + .004), (0, 0, 1), (.2, 1, 0)))]), body_=[(1, dict(lean=7))], light=(-1.9, -2.7, 2.3), floor=TZ, blink=(24, 56))
# ============================================================ 7장 조립
@shot
def r38():       # 끌로 홈 파기
    set_workshop(); n = N(38); sl = slat("bs", L=.70, w_=.24, t=.040); sl.location = (0, -.64, TZ + .02); z = TZ + .0405; gv = box("gv", (0, -.64, z), (.01, .022, .0014), mat("groove", (.20, .09, .04), .9), bevel=0); E = empty("chi"); cyl("chh", (0, 0, .19), .022, .15, HANDLE, E, 20); box("chb", (0, 0, .06), (.020, .007, .12), ROCK2, E, .001); cur = [tube(f"cu{i}", [V((.026 * math.cos(t), .004 * t, .026 * math.sin(t))) for t in [j * .5 for j in range(11)]], .005, CUT) for i in range(6)]
    def x(f): s = (f - 4) / 8; i = max(0, int(s)); u = s - i if s > 0 else 0; return max(-.31, min(.17, -.31 + .115 * (i + ease(min(1, u * 1.6)))))
    ks = [(f, ((x(f), -.64, z), (-.62, .18, .76), (0, 1, 0)), "l") for f in range(1, n + 1)]
    def ex(f):
        w = x(f) + .325; gv.scale = (max(.001, w / .01), 1, 1); gv.location.x = -.325 + w / 2
        for i, c in enumerate(cur): c.location = V((-.25 + .115 * i, -.79 - .03 * (i % 2), TZ + .044)) if f > 9 + 8 * i else HIDE
    return act(n, [(1, camera((.70, -2.05, 1.22), (-.02, -.55, .60), 52, 3.2, (0, -.62, .5)))], R=dict(kind="fist", tool=E, r=.021, grip=.19, keys=ks), L=dict(kind="flat", keys=[(1, ((.29, -.565, z + .002), (0, 0, 1), (.3, 1, 0)))]), body_=[(1, dict(lean=10))], extra=ex, dyn=[gv] + cur, light=(-1.9, -2.7, 2.3), floor=TZ, blink=(26,))
@shot
def r39():       # 심을 눕히고 위판을 덮음
    set_workshop(); n = N(39); sl = slat("bs", L=.62, w_=.20, t=.036); sl.location = (0, -.66, TZ + .018); z = TZ + .036; box("gv", (0, -.66, z + .0005), (.62, .026, .0014), mat("groove", (.20, .09, .04), .9), bevel=0); ld = cyl("ldr", (0, 0, 0), .0115, .60, LEAD, seg=20); b = 24; TOP = empty("top"); slat("tps", parent=TOP, L=.62, w_=.20, t=.036)
    lk = [(1, V((0, -.60, z + .22))), (4, V((0, -.60, z + .22))), (11, V((0, -.66, z + .05))), (13, V((0, -.66, z + .008)), "a")]; tk = [(b, V((0, -.42, z + .34))), (b + 10, V((0, -.64, z + .10))), (b + 13, V((0, -.66, z + .026)), "a")]
    def ex(f): ld.location = track(lk, f); ld.rotation_euler = (0, math.pi / 2, 0); TOP.location = track(tk, f) if f >= b else HIDE
    def ks(s):
        out = []
        for f in range(1, n + 1):
            p = track(lk, f) + V((s * .20, 0, 0)) if f < 16 else track(tk, f) + V((s * .30, 0, .0)) if f >= b else V((s * .20, -.66, z + .008)).lerp(V((s * .30, -.42, z + .34)), ease((f - 16) / 8)); out.append((f, (tuple(p), (s * .25, .25, 1), (0, -1, 0)), "l"))
        return out
    return act(n, [(1, camera((.75, -2.25, 1.28), (0, -.48, .62), 50, 3.2, (0, -.6, .5)))], R=dict(kind="cup", r=.022, keys=ks(-1)), L=dict(kind="cup", r=.022, keys=ks(1)), body_=[(1, dict(lean=9))], extra=ex, dyn=[ld, TOP], light=(-1.9, -2.7, 2.3), floor=TZ, blink=(20,))
def bench_pencil(paint):
    """왼손이 막대를 쥐고 오른손이 깎거나 칠함"""
    set_workshop(); n0 = ROWS[40]["s"][1] if len(ROWS[40]["s"]) > 1 else 44; n = N(40) - n0 + 1 if paint else n0; d = V((-.93, -.18, .20)).normalized(); P = V((.12, -.60, TZ + .10)); A3 = aim(d, V((0, 0, 1))); ST_ = empty("stk"); r = .027; YEL = mat("yellow", (.88, .50, .03), .3, coat=.8); L_ = .46
    raw = cyl("sraw", (0, 0, .14), r, L_, CEDAR, ST_, 6, smooth=False); cyl("sld", (0, 0, .14), .0085, L_ + .004, LEAD, ST_, 16); yb = cyl("syl", (0, 0, 0), r + .0012, 1, YEL, ST_, 6, smooth=False); E = empty("kn")
    if paint: cyl("brh", (0, 0, .15), .013, .20, HANDLE, E, 16); lathe("brt", smooth([(.004, 0), (.022, .025), (.017, .06)], 4), YEL, E, 20); lathe("cup", [(.055, 0), (.07, .10), (.062, .10), (.05, .02)], CUT, seg=32).location = (-.42, -.80, TZ); cyl("pnt", (-.42, -.80, TZ + .085), .062, .004, YEL, seg=32)
    else: cyl("knh", (0, 0, .12), .020, .13, HANDLE, E, 20); box("knb", (0, 0, .0), (.007, .036, .13), ROCK2, E, .002)
    sh = [tube(f"shv{i}", [V((.024 * math.cos(t), .004 * t, .024 * math.sin(t))) for t in [j * .5 for j in range(9)]], .0045, CUT) for i in range(7)]; per = 10
    def u(f): k = (f - 1) % per; return track([(0, 0.), (6, 1., "l"), (10, 0.)], k)
    def ex(f):
        ST_.matrix_world = M.Translation(P) @ (A3 @ M.Rotation((((f - 1) // per) * math.pi / 3) if not paint else 0, 3, "Z")).to_4x4(); w = L_ * min(1, ((f - 1) // per + u(f) * (1 if (f - 1) % per <= 6 else 1)) / 3) if paint else 0
        if paint: ex.w = max(getattr(ex, "w", 0) if f > ex.f else 0, .07 + w * .72); ex.f = f; w = min(L_ - .03, .07 + (L_ - .1) * min(1, f / 34)); yb.scale = (1, 1, w); yb.location.z = .14 + L_ / 2 - w / 2
        yb.hide_render = not paint
        for i, c in enumerate(sh): c.location = V((-.30 + .07 * i, -.80 + .05 * (i % 3), TZ + .026)) if not paint and f > per * i + 6 else HIDE
    ex.f = 0
    def ks():
        out = []
        for f in range(1, n + 1):
            s = .12 + .22 * u(f); p = P + d * s + A3.col[1] * ((r * .87 - .003 if paint else r + .004) if (f - 1) % per <= 6 else r + .05); out.append((f, (tuple(p), tuple((A3.col[1] * .8 + V((-.35, .45, .25))).normalized()) if paint else tuple(V((-.15, .95, .28)).normalized()), tuple(d) if not paint else (0, -1, 0)), "l"))
        return out
    return act(n, [(1, camera((.55, -2.15, 1.10), (-.05, -.42, .68), 54, 3.2, (0, -.55, .65)))], R=dict(kind="fist", tool=E, r=.019 if not paint else .013, grip=.12 if not paint else .17, keys=ks()), L=dict(kind="fist", r=r, keys=[(1, (tuple(P - d * .03), tuple(d), (0, 0, 1)))]), body_=[(1, dict(lean=7))], extra=ex, dyn=[ST_] + sh, light=(-1.9, -2.7, 2.3), floor=TZ, blink=(18, 40))
@shot
def r40a(): return bench_pencil(False)
@shot
def r40b(): return bench_pencil(True)
# ============================================================ 8장 지우개
@shot
def r43():       # 지구본의 적도 띠
    set_workshop(); G_ = empty("glb"); G_.location = (0, -.60, TZ + .36); gm = mat("globe", (1, 1, 1), .4, coat=.4); Nn, Ln = gm.node_tree.nodes, gm.node_tree.links; tc = Nn.new("ShaderNodeTexCoord"); ti = Nn.new("ShaderNodeTexImage"); ti.image = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "globe_tex.png")); Ln.new(tc.outputs["UV"], ti.inputs[0]); Ln.new(ti.outputs[0], next(x for x in Nn if x.type == "BSDF_PRINCIPLED").inputs["Base Color"])
    bm = bmesh.new(); bm.loops.layers.uv.new("UVMap"); bmesh.ops.create_uvsphere(bm, u_segments=64, v_segments=32, radius=.24, calc_uvs=True); obj("gsp", bm, gm, G_); bd = tube("band", [(.243 * math.cos(a), .243 * math.sin(a), 0) for a in [math.tau * i / 72 for i in range(73)]], .012, mat("bandm", (.95, .35, .05), .5, emit=.6), G_); cyl("gbs", (0, -.60, TZ + .02), .15, .04, HANDLE, seg=40); cyl("gst", (0, -.60, TZ + .08), .018, .10, HANDLE, seg=16)
    def ex(f): G_.rotation_euler = (math.radians(12), 0, math.radians(145 - 150 * (1 - min(f, 34) / 34) ** 3 + max(0, f - 34) * .25)); bd.hide_render = f < 10
    return hide_doll(act(N(43), [(1, camera((.35, -2.2, 1.05), (0, -.60, TZ + .30), 55, 3.5))], extra=ex, dyn=[G_], light=(-1.9, -2.7, 2.3), floor=TZ, body_=[(1, dict(dz=-3))]))
@shot
def r45():       # 빵으로 연필 자국 지우기
    set_workshop(); paper(); n = N(45); b = T(45, 1); z = TZ + .004; line = tube("ln", [(0, 0, -5), (0, 0, -5.1)], .0042, mat("lead", (.03, .03, .035), .5)); X0, X1 = -.30, .06; pts = [V((X0 + (X1 - X0) * j / 30, -.66 + .045 * math.sin(j * .9), z + .003)) for j in range(31)]; BR = bread_mesh(); up = V((-.24, -.58, z + .17))
    def e(f): return max(0., min(1., (f - b - 30) / max(1, n - b - 44)))
    def pos(f):
        if f < b + 22: return up
        t = e(f); x = X1 - (X1 - X0) * t + .035 * math.sin(f * math.tau / 6) * (0 < t < 1); q = V((x, -.655, z + .062)); return up.lerp(q, ease((f - b - 22) / 7)) if f < b + 30 else q
    cr = [rock(f"cb{i}", HIDE, (.012, .010, .008), mat("crumb", (.90, .74, .50), .95), seed=400 + i, rough=.4, detail=1) for i in range(14)]
    def ex(f):
        t = e(f); k = [p for p in pts if p.x < X1 - (X1 - X0) * t - .02] if t > 0 else pts; setpts(line, k if len(k) > 1 else [HIDE, HIDE + V((0, 0, -.1))])
        for i, c in enumerate(cr): c.location = V((X1 - (X1 - X0) * i / 13 + .02 * (i % 2), -.74 + .16 * (i % 3) / 2, z + .008)) if t > (i + 1) / 14 else HIDE
    return act(n, [(1, camera((.60, -2.20, 1.25), (-.06, -.48, .64), 54, 3.2, (-.1, -.6, .55)))], R=dict(kind="cup", r=.062, tool=BR, up=(-.1, .35, 1), keys=[(f, (tuple(pos(f)), (0, 0, 1), (0, 1, 0)), "l") for f in range(1, n + 1)]), L=dict(kind="flat", keys=[(1, ((.20, -.60, z), (0, 0, 1), (.35, 1, 0)))]), body_=[(1, dict(lean=6)), (b + 22, dict(lean=6)), (b + 29, dict(lean=10))], extra=ex, dyn=[line] + cr, light=(-1.9, -2.7, 2.3), floor=TZ, blink=(16, 60))
def result(i, keys, cam, pose_=None, blink=(), L=None):
    """완성한 연필을 들고 있는 장면. 책상 위에는 빵"""
    set_workshop(); PC = pencil(); br = bread_mesh(); br.location = (.32, -.66, TZ + .062); return act(N(i), cam, R=dict(kind="fist", tool=PC, r=.023, grip=.20, keys=keys), L=L or dict(kind="flat", keys=[(1, ((.16, -.56, TZ + .004), (0, 0, 1), (.3, 1, 0)))]), body_=pose_, light=(-1.9, -2.7, 2.3), floor=TZ, blink=blink)
UPP = ((-.33, -.40, .56), (0, -.12, 1), (0, -1, 0)); LOWP = ((-.20, -.60, .56), (-.35, .1, .9), (0, -1, 0)); WCAM = lambda x=.9: [(1, camera((x, -2.75, 1.25), (-.02, -.28, .78), 52, 3, (-.1, -.4, .7)))]
@shot
def r46(): g = ((.30, -.60, TZ + .15), (0, 0, 1), (.3, 1, .2)); return result(46, [(1, UPP)], WCAM(.6), L=dict(kind="flat", keys=go((1, ((.16, -.56, TZ + .004), (0, 0, 1), (.3, 1, 0))), (T(46) + 14, g))), blink=(12,))
@shot
def r47(): hi = ((-.36, -.32, .74), (.05, -.05, 1), (0, -1, 0)); return result(47, go((1, LOWP), (T(47) + 6, hi)), WCAM(.5), pose_=[(1, {}), (T(47) + 6, {}), (T(47) + 10, dict(oh=1)), (T(47) + 24, dict(oh=0))], blink=(30,))
@shot
def r48(): return result(48, [(1, UPP)], WCAM(.25), pose_=[(1, {}), (T(48) + 34, {}), (T(48) + 38, dict(lean=-4, oh=1))], blink=(22,))
@shot
def r49(): return result(49, go((1, UPP), (T(49, 1) if len(ROWS[49]["s"]) > 1 else 40, LOWP)), WCAM(.7), pose_=[(1, dict(side=0)), (20, {}), (24, dict(side=-5))], blink=(14, 48))
# ============================================================ 10장 마무리
@shot
def r54():
    set_hill(); kiln(x=1.15, y=.7, fire=False); PC = pencil(); return act(N(54), FRONT(.5, -3.2, 1.0), R=dict(kind="fist", tool=PC, r=.023, grip=.20, keys=[(1, ((-.33, -.36, .38), (0, -.12, 1), (0, -1, 0)))]), L=dict(kind="flat", keys=[(1, "hip")]), body_=[(1, {})], blink=(14,))
@shot
def r55():       # 손 흔들며 마무리
    set_hill(); kiln(x=1.15, y=.7, fire=False); PC = pencil(); b = T(55, 1); u = preset("up", 1); w1 = (u[0], u[1], (-.35, 0, -1)); w2 = (u[0], u[1], (.35, 0, -1)); return act(N(55), FRONT(.5, -3.2, 1.0), R=dict(kind="fist", tool=PC, r=.023, grip=.20, keys=[(1, ((-.33, -.36, .38), (0, -.12, 1), (0, -1, 0)))]), L=dict(kind="flat", keys=go((1, "hip"), (T(55), "open"), (b, "hip"))[:] + [(b + 26, "hip"), (b + 30, w1), (b + 33, w2), (b + 36, w1), (b + 39, w2), (b + 42, w1)]), body_=[(1, {}), (T(55), {}), (T(55) + 4, dict(side=5)), (b, dict(side=5)), (b + 4, {})], blink=(20, b + 10))
