"""3D 빌더(Claude 3D Builds) 소품을 Blender 장면에 넣는 도구. 이 파일 하나로 돌고, 소재·캐릭터 방식·폴더 위치와 상관없이 쓸 수 있음.
쓰는 때: 톱니·나사·속 구조를 가까이 보여 주는 장면만(2026-12-25 Riu 승인). 넓은 화면과 단순한 소품은 Blender 기본 도형 코드로 충분. 모델을 만들기 전에 검토 ①에서 묻기.

1) 작게 바꾸기:  python3 built_model.py convert built.json 소품.json      (built.json = 3D 빌더의 --built 결과, numpy 필요)
2) 부품·관절 이름 보기:  python3 built_model.py show 소품.json
3) Blender 장면 스크립트에서:
     sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); from built_model import load_built
     moving, update = load_built("소품.json", lambda 부품이름: 재질, scale=.0038, at=(x, y, z), turn=-90)
     update(turn=1.57)      # 관절 이름=값. 회전은 라디안, 미끄러짐은 mm. 물린 톱니는 비율대로 따라 돎
     # moving = 움직이는 부품. 움직이는 영역만 다시 렌더할 때 씀(doll.py라면 act(..., dyn=moving))
"""
import base64, json, math, re, sys
import numpy as np

FORMAT = "built 1"   # 베타라 바뀔 수 있음. 다르면 멈추고 convert를 고치기


def _b64(a): return base64.b64encode(a.tobytes()).decode()
def _raw(s, t): return np.frombuffer(base64.b64decode(s), t)


def _moves(b):
    """부품마다 움직이는 관절을 뿌리부터 순서대로 [관절 번호, 방향]"""
    lk = b["plan"]["linkage"]
    if lk.get("closes") or any(h.get("free") for h in lk["hinges"]):
        raise ValueError("고리형 링크나 자유 관절이 있는 모델은 아직 못 가져옴")
    done = {}
    for body, via in lk["steps"]:
        if via is None: done[body] = []; continue
        j, fwd = lk["joints"][via[0]], via[1]
        hs = [[h, 1 if fwd else -1] for h in range(j["hinges"]["start"], j["hinges"]["end"])]
        done[body] = done[j["ends"][0 if fwd else 1]["body"]] + (hs if fwd else hs[::-1])
    return done


def convert(b):
    """built.json → 작은 모델(좌표 16비트, 법선 8비트, mm, Z가 위). youtube-studio engine/pipeline/builder.py와 같은 형식"""
    if b.get("format") != FORMAT: raise ValueError(f"3D 빌더 형식이 {b.get('format')!r}: 이 도구는 {FORMAT!r}만 읽음")
    if b.get("problems"): raise ValueError(f"빌더 모델에 오류가 남아 있음: {b['problems'][:3]}")
    short = {k: f"s{i}" for i, k in enumerate(b["shapes"])}; shapes = {}; moves = _moves(b)
    for k, s in b["shapes"].items():
        p, n = (_raw(s[x], "<f4").reshape(-1, 3) for x in ("positions", "normals")); ix = _raw(s["indices"], "<u4")
        lo = p.min(0); size = np.maximum(p.max(0) - lo, 1e-6); wide = len(p) > 65535
        shapes[short[k]] = {"min": [round(float(x), 5) for x in lo], "size": [round(float(x), 5) for x in size], "wide": wide,
                            "pos": _b64(np.round((p - lo) / size * 65535).astype("<u2")), "nor": _b64(np.round(np.clip(n, -1, 1) * 127).astype("i1")),
                            "idx": _b64(ix.astype("<u4" if wide else "<u2"))}
    joints = []
    for j, h in zip(b["joints"], b["plan"]["linkage"]["hinges"]):
        f = h.get("follows")
        joints.append({"name": j["name"], "slides": j["slides"], "value": j["value"], "limits": j["limits"], "origin": j["axis"][0], "dir": j["axis"][1],
                       "follows": {"joint": b["joints"][f[0]]["name"], "ratio": f[1]} if f else None})
    parts, seen = [], {}
    for i, x in enumerate(b["bodies"]):
        name = re.sub(r"^.*?#", "", x["id"]); seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1: name += f"_{seen[name]}"
        parts.append({"name": name, "shape": short[x["shape"]], "matrix": x["matrix"], "color": x.get("color") or "#B9C0CA",
                      "moves": [[joints[h]["name"], sg] for h, sg in moves[i]]})
    return {"v": 1, "unit": "mm", "up": b.get("up", "z"), "loop": False, "parts": parts, "joints": joints, "shapes": shapes}


def load_built(path, material, scale, at=(0, 0, 0), turn=0):
    """소품을 불러와 (움직이는 부품 목록, 관절값을 받아 자세를 바꾸는 함수)를 돌려줌.
    material(부품 이름) → Blender 재질. scale = 1mm가 장면에서 몇 m인지. turn = 세로축 회전(도)"""
    import bpy
    from mathutils import Matrix as M, Vector as V
    d = json.load(open(path, encoding="utf-8")); J = {j["name"]: j for j in d["joints"]}; mesh, objs = {}, []
    if d.get("loop"): raise ValueError("고리형 링크 모델은 관절이 자동으로 움직이지 않음")
    for k, s in d["shapes"].items():
        p = (_raw(s["pos"], "<u2").reshape(-1, 3) / 65535 * np.array(s["size"]) + np.array(s["min"])) * scale
        ix = _raw(s["idx"], "<u4" if s["wide"] else "<u2").reshape(-1, 3).astype(int)
        m = mesh[k] = bpy.data.meshes.new(k); m.from_pydata(p.tolist(), [], ix.tolist())
        m.polygons.foreach_set("use_smooth", [True] * len(m.polygons))
        m.normals_split_custom_set_from_vertices((_raw(s["nor"], "i1").reshape(-1, 3) / 127).tolist())
    for x in d["parts"]:
        o = bpy.data.objects.new(x["name"], mesh[x["shape"]].copy()); bpy.context.scene.collection.objects.link(o)
        o.data.materials.append(material(x["name"])); a = x["matrix"]
        T = M([a[i::4] for i in range(4)]); T.translation *= scale; objs.append((o, x["moves"], T))
    base = M.Translation(V(at)) @ M.Rotation(math.radians(turn), 4, "Z")

    def value(n, g):
        f = J[n]["follows"]; return value(f["joint"], g) * f["ratio"] if f else g.get(n, 0.)

    def update(**g):
        bad = [n for n in g if n not in J or J[n]["follows"]]
        if bad: raise KeyError(f"직접 움직일 수 없는 관절 {bad}. 쓸 수 있는 이름: {[n for n in J if not J[n]['follows']]}")
        for o, mv, T in objs:
            X = base.copy()
            for n, sg in mv:
                j = J[n]; q = value(n, g) * sg; c = V(j["origin"]) * scale; a = V(j["dir"]).normalized()
                X = X @ (M.Translation(a * q * scale) if j["slides"] else M.Translation(c) @ M.Rotation(q, 4, a) @ M.Translation(-c))
            o.matrix_world = X @ T
    update(); return [o for o, mv, _ in objs if mv], update


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) == 3 and a[0] == "convert":
        try: m = convert(json.load(open(a[1], encoding="utf-8")))
        except ValueError as e: sys.exit(str(e))
        json.dump(m, open(a[2], "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":")); a = ["show", a[2]]
    if len(a) != 2 or a[0] != "show": sys.exit("사용: built_model.py convert built.json 소품.json | show 소품.json")
    m = json.load(open(a[1], encoding="utf-8"))
    print("부품", ", ".join(x["name"] for x in m["parts"]))
    for j in m["joints"]: print("관절", j["name"], "미끄러짐(mm)" if j["slides"] else "회전(라디안)", f"← {j['follows']['joint']} × {j['follows']['ratio']:.3f}" if j["follows"] else "직접 움직임")
