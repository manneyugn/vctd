#!/usr/bin/env python3
"""Them cac ngoai truyen chi co o ban metruyenchu (khong co trong ban goc piaotia)
thanh chuong 4212+ cuoi truyen. Loc dong quang cao / converter.
  python3 pipeline/them_ngoai_truyen.py"""
import gzip, json, re
from pathlib import Path
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "web" / "data"
MTC = HERE / "nguon-mtc" / "metruyenchu-vctd.json.gz"
# (chi so trong ban mtc, tieu de, so dong dau bo di vi la phu de)
DS = [(687, "Ngoại Truyện 1: Tám Trăm Năm Trước", 1),
      (688, "Ngoại Truyện 2: Kiếm Đế Truyền Nhân", 1),
      (689, "Ngoại Truyện 3: Bộ Thiên Phàm", 0),
      (1816, "Phiên Ngoại Hồng Trần Kiếp: Tiếng Chuông Trong Âm Táng Sơn", 1)]
RAC = re.compile(r"^(Converter:|Truyện về La Mã|Đánh giá điểm|Siêu phẩm|Giới thiệu cho các bạn|Cầu nguyệt phiếu|Ban đêm còn có|Đêm nay còn có)", re.I)

def lam_sach(text, bo):
    ps = [p.strip() for p in text.split("\n") if p.strip()]
    ps = ps[bo:]
    ps = [p for p in ps if not RAC.match(p)]
    ps = [re.sub(r"ch\.ết", "chết", p) for p in ps]
    while ps and ps[-1] in ("...", ". . ."):
        ps.pop()
    return ps

def main():
    mtc = json.load(gzip.open(MTC, "rt", encoding="utf-8"))["chapters"]
    meta = json.loads((DATA / "chapters.json").read_text(encoding="utf-8"))
    chs = [c for c in meta["chapters"] if c["n"] <= 4211]
    sid = chs[-1]["s"]
    f = DATA / f"shard-{sid:03d}.json.gz"
    shard = json.load(gzip.open(f, "rt", encoding="utf-8"))
    for k in [k for k in shard if int(k) > 4211]:
        del shard[k]
    for j, (i, tieu_de, bo) in enumerate(DS):
        n = 4212 + j
        ps = lam_sach(mtc[i]["text"], bo)
        shard[str(n)] = ps
        chs.append({"n": n, "t": tieu_de, "s": sid, "w": sum(p.count(" ") + 1 for p in ps), "p": len(ps)})
        print(n, tieu_de, len(ps), "doan")
    json.dump(shard, gzip.open(f, "wt", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    meta["chapters"] = chs
    meta["totalWords"] = sum(c["w"] for c in chs)
    (DATA / "chapters.json").write_text(json.dumps(meta, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

if __name__ == "__main__":
    main()
