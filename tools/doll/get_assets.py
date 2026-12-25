"""Poly Haven(CC0) 텍스처·HDRI를 assets/ 에 받는다. 이미 있으면 건너뛴다."""
import json, os, urllib.request
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets"); os.makedirs(D, exist_ok=True)
def get(u): return urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "curl/8"}), timeout=60).read()
def fetch(name, pick, path):
    p = os.path.join(D, path)
    if os.path.exists(p): return
    data = get(pick(json.loads(get("https://api.polyhaven.com/files/" + name)))["url"]); open(p, "wb").write(data); print(path, len(data))
for k, res in (("fine_grained_wood", "1k"), ("plywood", "1k"), ("wood_table", "2k")): fetch(k, lambda d: d["Diffuse"][res]["jpg"], k + "_Diffuse.jpg")
for k in ("meadow_2", "evening_meadow", "autumn_forest_01"): fetch(k, lambda d: d["hdri"]["1k"]["hdr"], k + ".hdr")
