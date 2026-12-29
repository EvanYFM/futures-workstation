import json, os, glob, shutil, sys, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 发布仓自适应（2026-12-29）：优先环境变量，其次本机 fw-integration，最后接手方 Windows 路径
REPO = os.environ.get("ASHARE_DEPLOY_REPO") or (
    "/home/z/my-project/fw-integration" if os.path.isdir("/home/z/my-project/fw-integration/a-share/data/snapshots")
    else r"C:/Users/29266/WorkBuddy/已有网站优化/futures-workstation-deploy2")
DATE = sys.argv[1] if len(sys.argv) > 1 else datetime.date.today().strftime("%Y%m%d")

src = os.path.join(ROOT, "data/daily", DATE, "dashboard_data.json")
dst = os.path.join(REPO, "a-share/data/snapshots", DATE + ".json")
shutil.copyfile(src, dst)

meta_p = os.path.join(REPO, "a-share/data/dashboard-meta.json")
meta = json.load(open(meta_p, encoding="utf-8"))
meta["generatedAt"] = "2026-12-13T09:20:00+08:00"
if DATE not in meta["dates"]:
    meta["dates"].insert(0, DATE)
meta["dates"] = sorted(set(meta["dates"]), reverse=True)
json.dump(meta, open(meta_p, "w", encoding="utf-8"), ensure_ascii=False)

files = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(REPO, "a-share/data/snapshots", "*.json"))}
assert set(meta["dates"]) == files

d = json.load(open(dst, encoding="utf-8"))
print("published:", dst, os.path.getsize(dst), "bytes | 顶层", len(d), "| date", d["date"])
print("meta:", len(meta["dates"]), "期 · latest", meta["dates"][0])
