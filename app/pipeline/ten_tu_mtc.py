#!/usr/bin/env python3
"""Lay ten rieng tu ban metruyenchu, giu cau chu ban ta.
  python3 ten_tu_mtc.py can   -> nguon-mtc/can2.json  ghep lai theo noi dung (nhieu chuong ta -> 1 chuong mtc bi gop)
  python3 ten_tu_mtc.py cap   -> nguon-mtc/ten-mtc.json  cap {sai,dung,chuong,han} da qua kiem chu Han piaotia
Cap duoc giu khi: ten ta khong co trong chuong mtc, ten mtc khong co trong chuong ta, hai ten la bien dang nhe
(ap_llm_mtc.khop), ban goc co cum chu Han doc nhu ten mtc ma khong co cum doc nhu ten ta, va so lan
xuat hien khong vuot qua so lan cum chu Han trong ban goc.
"""
import collections, json, re, sys
import doi_chieu_mtc as D, doi_chieu_han as H, ap_llm_mtc as A

def can():
    ns, ta = D.nap_ta(); mtc = D.nap_mtc()
    old = {int(k): v[0] for k, v in json.load(open(D.MTC / "can.json")).items()}
    TM = [D.ten(x["text"]) for x in mtc]
    out = {}; last = 0
    for n in ns:
        if n > 4211: continue
        a = D.ten(ta[n])
        if not a: continue
        g = old.get(n, last + 1)
        best = max(range(max(0, g - 8), min(len(mtc), g + 9)),
                   key=lambda i: (len(a & TM[i]) / len(a), -abs(i - g)))
        sc = len(a & TM[best]) / len(a)
        if sc >= 0.15:
            out[n] = [best, round(sc, 3)]; last = best
    (D.MTC / "can2.json").write_text(json.dumps(out))
    doi = sum(1 for n in out if old.get(n) != out[n][0])
    print("ghep", len(out), "/", len(ns), "doi so voi can.json", doi)

def cap():
    ns, ta = D.nap_ta(); mtc = D.nap_mtc(); han = H.nap_han()
    c2 = {int(k): v[0] for k, v in json.load(open(D.MTC / "can2.json")).items()}
    ch = {int(k): v for k, v in json.load(open(D.MTC / "can-han.json")).items()}
    CHU = "A-Za-zÀ-ỹĐđ"
    def dem(s, t): return len(re.findall(rf"(?<![{CHU}]){re.escape(s)}(?![{CHU}])", t))
    st = collections.Counter(); out = []
    for n in ns:
        if n not in c2 or n not in ch: continue
        a = D.ten(ta[n]); b = D.ten(mtc[c2[n]]["text"])
        tl = {x.lower() for x in b}; al = {x.lower() for x in a}
        A_ = [x for x in a if x.lower() not in tl and x not in A.BO]
        B_ = [y for y in b if y.lower() not in al]
        if not A_ or not B_: continue
        k = ch[n]; goc = "\n".join(han[i]["text"] for i in range(max(0, k - 1), min(len(han), k + 2)))
        for x in A_:
            ys = [y for y in B_ if A.khop(x, y) and len(y.split()) >= 2]
            if len(ys) != 1: st["mo_ho" if ys else "khong_cap"] += 1; continue
            y = ys[0]
            if f" {x} " in f" {y} " or x in A.DA_CHOT: st["bo"] += 1; continue
            md, ms = H.mau(y), H.mau(x)
            if not md: st["khong_hv"] += 1; continue
            hd = md.findall(goc)
            if not hd: st["goc_khong_co"] += 1; continue
            if ms and ms.search(goc): st["goc_co_ca_sai"] += 1; continue
            if dem(x, ta[n]) + dem(y, ta[n]) > len(hd) + 1: st["qua_nhieu"] += 1; continue
            out.append(dict(sai=x, dung=y, chuong=n, han=hd[0])); st["giu"] += 1
    g = collections.defaultdict(lambda: {"chuong": [], "han": ""})
    for r in out:
        e = g[(r["sai"], r["dung"])]; e["chuong"].append(r["chuong"]); e["han"] = r["han"]
    res = [dict(sai=s, dung=d, chuong=sorted(set(v["chuong"])), han=v["han"]) for (s, d), v in g.items()]
    (D.MTC / "ten-mtc.json").write_text(json.dumps(res, ensure_ascii=False, indent=0))
    print(dict(st)); print("cap", len(res), "luot", len(out))

if __name__ == "__main__":
    {"can": can, "cap": cap}[sys.argv[1]]()
