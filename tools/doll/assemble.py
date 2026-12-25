"""렌더한 장면(out/<장면>/0001.png…)을 행별 24fps 영상 shots/row_XX.mp4 로 묶는다.  python assemble.py out shots [ffmpeg 경로]"""
import json, os, subprocess, sys
O, D = sys.argv[1], sys.argv[2]; FF = sys.argv[3] if len(sys.argv) > 3 else "ffmpeg"; H = os.path.dirname(os.path.abspath(__file__))
R = {int(k): v for k, v in json.load(open(os.path.join(H, "rows.json"), encoding="utf-8")).items()}; os.makedirs(D, exist_ok=True)
SPLIT = {10: [("knap", R[10]["s"][1] - 1), ("r10b", 999)], 14: [("chop", 62), ("r14b", 999)], 40: [("r40a", R[40]["s"][1] if len(R[40]["s"]) > 1 else 44), ("r40b", 999)]}
bad = 0
for i, r in sorted(R.items()):
    seq = []
    for s, lim in SPLIT.get(i, [(f"r{i}", 999)]):
        d = os.path.join(O, s)
        if not os.path.isdir(d): break
        fs = sorted(f for f in os.listdir(d) if f[:4].isdigit() and f.endswith(".png"))
        if not fs: break
        k = min(lim, r["n"] - len(seq)); seq += [os.path.join(d, fs[min(j, len(fs) - 1)]) for j in range(k)]
    if not seq: continue
    if len(seq) < r["n"]: print("SHORT row", i, len(seq), r["n"]); bad = 1; continue
    lst = os.path.join(D, f"row_{i:02d}.txt"); open(lst, "w", encoding="utf-8").write("".join(f"file '{os.path.abspath(p).replace(chr(92), '/')}'\nduration {1 / 12:.8f}\n" for p in seq) + f"file '{os.path.abspath(seq[-1]).replace(chr(92), '/')}'\n")
    subprocess.run([FF, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-vf", "fps=24,scale=1280:720:flags=lanczos,format=yuv420p", "-frames:v", str(len(seq) * 2), "-c:v", "libx264", "-crf", "14", "-preset", "fast", os.path.join(D, f"row_{i:02d}.mp4")], check=True); print("row", i, len(seq))
print("ASSEMBLE", "FAILED" if bad else "DONE")
