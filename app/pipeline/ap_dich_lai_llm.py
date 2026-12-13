#!/usr/bin/env python3
"""Ap ban dich lai (nguon-mtc/dich-ap.json, da loc) vao shard va hieu-dinh/dich-lai/<n>.done.json.
Khoa trong done.json: 100000+idx (khong trung chi so cu), khop khi build theo van ban goc."""
import gzip, json
from pathlib import Path
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "web" / "data"; DL = HERE / "hieu-dinh" / "dich-lai"
ap = json.loads((HERE / "nguon-mtc" / "dich-ap.json").read_text())
sh = {}; dem = 0
for n, doan in ap.items():
    if not doan: continue
    s = (int(n) - 1) // 100
    if s not in sh: sh[s] = json.load(gzip.open(DATA / f"shard-{s:03d}.json.gz", "rt"))
    ps = sh[s][n]
    f = DL / f"{n}.done.json"
    done = json.loads(f.read_text()) if f.exists() else {"so_doan": -1, "doan": {}}
    cu_dich = {v["dich"] for v in done["doan"].values()}
    for k, d in doan.items():
        i = int(k)
        goc = ps[i]
        if goc in cu_dich:      # doan nay da la ban dich lai tu truoc
            continue
        done["doan"][str(100000 + i)] = {"goc": goc, "dich": d}
        ps[i] = d; dem += 1
    f.write_text(json.dumps(done, ensure_ascii=False, indent=0), encoding="utf-8")
for s, d in sh.items():
    json.dump(d, gzip.open(DATA / f"shard-{s:03d}.json.gz", "wt"), ensure_ascii=False, separators=(",", ":"))
meta_p = DATA / "chapters.json"; meta = json.loads(meta_p.read_text())
for c in meta["chapters"]:
    s = (c["n"] - 1) // 100
    if str(c["n"]) in ap and s in sh:
        ps = sh[s][str(c["n"])]; c["w"] = sum(p.count(" ") + 1 for p in ps); c["p"] = len(ps)
meta["totalWords"] = sum(c["w"] for c in meta["chapters"])
meta_p.write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("ap", dem, "doan /", len([n for n in ap if ap[n]]), "chuong")
