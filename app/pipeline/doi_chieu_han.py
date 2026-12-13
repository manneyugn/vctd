#!/usr/bin/env python3
"""Doi chieu voi ban goc tieng Trung (nguon-mtc/piaotia-vctd.json.gz).
  python3 doi_chieu_han.py can            -> nguon-mtc/can-han.json {n_ta: k_piaotia} (ghep theo tieu de Han Viet)
  python3 doi_chieu_han.py xet <cap.json> -> nguon-mtc/xet-han.json: moi cap {sai,dung,chuong} danh dau
        dung_co (co cum chu Han doc dung nhu 'dung') / sai_co (doc nhu 'sai') trong chuong goc tuong ung (+-1)
"""
import collections, gzip, json, re, sys, unicodedata
from pathlib import Path
import doi_chieu_mtc as D

HD = D.HERE / "hieu-dinh"
def chuan(w):
    w = unicodedata.normalize("NFD", w.lower())
    return unicodedata.normalize("NFC", "".join(c for c in w if c not in "̣̀́̃̉"))
HV = json.load(open(HD / "han-viet.json", encoding="utf-8"))
REV = collections.defaultdict(set)
for c, rs in HV.items():
    for r in rs: REV[chuan(r)].add(c)

def nap_han():
    return json.load(gzip.open(D.MTC / "piaotia-vctd.json.gz", "rt"))["chapters"]

def mau(ten):
    cls = []
    for w in ten.split():
        cs = REV.get(chuan(w))
        if not cs: return None
        cls.append("[" + "".join(sorted(cs)) + "]")
    return re.compile("".join(cls))

SO = "零〇一二三四五六七八九十百千两"
def tieu_de(t):
    t = re.sub(r"^.*?第[" + SO + r"\d]+章\s*", "", t)
    return re.sub(r"[（(【].*?[）)】]", "", t).strip()

def khop_td(ta_t, han_t):
    S = [chuan(w) for w in ta_t.split()]
    H = [c for c in tieu_de(han_t) if "一" <= c <= "鿿"]
    if not S or not H: return 0
    ok = sum(1 for i, c in enumerate(H[:len(S)]) if S[i] in {chuan(r) for r in HV.get(c, [])})
    return ok / max(len(S), len(H))

CN = {c: i for i, c in enumerate("零一二三四五六七八九")}; CN.update({"〇": 0, "两": 2})
def so_tq(t):
    m = re.search(r"第([" + SO + r"\d]+)章", t)
    if not m: return None
    x = m.group(1)
    if x.isdigit(): return int(x)
    tot, cur = 0, 0
    for c in x:
        if c in CN: cur = CN[c]
        elif c in "十百千":
            tot += (cur or 1) * {"十": 10, "百": 100, "千": 1000}[c]; cur = 0
    return tot + cur

def can():
    meta = json.loads((D.DATA / "chapters.json").read_text())["chapters"]
    han = nap_han()
    N = [so_tq(h["t"]) for h in han]
    ns = [c["n"] for c in meta]; T = {c["n"]: c["t"] for c in meta}
    # buoc 1: moc chac chan theo tieu de (cua so rong theo so chuong)
    moc = []
    for n in ns:
        best = (0, None)
        for k in range(max(0, n - 20), min(len(han), n + 120)):
            sc = khop_td(T[n], han[k]["t"])
            if sc > best[0]: best = (sc, k)
        if best[0] >= 0.6: moc.append((n, best[1]))
    # day con tang dai nhat theo k
    import bisect
    tails, idx, prev = [], [], [-1] * len(moc)
    for i, (n, k) in enumerate(moc):
        j = bisect.bisect_left(tails, k)
        if j == len(tails): tails.append(k); idx.append(i)
        else: tails[j] = k; idx[j] = i
        prev[i] = idx[j - 1] if j else -1
    keep = []; i = idx[-1] if idx else -1
    while i >= 0: keep.append(moc[i]); i = prev[i]
    keep.reverse()
    out = {n: k for n, k in keep}
    # buoc 2: noi suy giua cac moc
    pos = {n: i for i, n in enumerate(ns)}
    for (n1, k1), (n2, k2) in zip(keep, keep[1:]):
        gap_n = pos[n2] - pos[n1]; gap_k = k2 - k1
        for t in range(1, gap_n):
            n = ns[pos[n1] + t]
            if gap_n == gap_k: out[n] = k1 + t
            else:
                # chon k trong khoang (k1,k2) co tieu de khop nhat, khong thi theo ty le
                cand = range(k1 + 1, k2)
                if cand:
                    k = max(cand, key=lambda k: (khop_td(T[n], han[k]["t"]), -abs((k - k1) / max(1, gap_k) - t / gap_n)))
                    out[n] = k
    (D.MTC / "can-han.json").write_text(json.dumps(out))
    print("moc", len(keep), "ghep", len(out), "/", len(ns))

def xet(f):
    cap = json.load(open(f))
    han = nap_han(); ch = {int(k): v for k, v in json.loads((D.MTC / "can-han.json").read_text()).items()}
    out = []; st = collections.Counter()
    for x in cap:
        ms, md = mau(x["sai"]), mau(x["dung"])
        for n in x["chuong"]:
            k = ch.get(n)
            if k is None: st["khong_ghep"] += 1; continue
            t = "\n".join(han[i]["text"] for i in range(max(0, k - 1), min(len(han), k + 2)))
            dc = bool(md and md.search(t)); sc = bool(ms and ms.search(t))
            st[(dc, sc)] += 1
            out.append(dict(sai=x["sai"], dung=x["dung"], chuong=n, dung_co=dc, sai_co=sc,
                            han=(md.search(t).group(0) if dc else "")))
    (D.MTC / "xet-han.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print(dict((str(k), v) for k, v in st.items()))

if __name__ == "__main__":
    {"can": lambda: can(), "xet": lambda: xet(sys.argv[2])}[sys.argv[1]]()
