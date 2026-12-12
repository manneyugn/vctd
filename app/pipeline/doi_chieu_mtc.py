#!/usr/bin/env python3
"""Doi chieu voi ban metruyenchu (nguon-mtc/metruyenchu-vctd.json.gz).

Buoc 1 (can): ghep chuong ta <-> chuong mtc theo tap ten rieng (Jaccard), DP don dieu.
  python3 doi_chieu_mtc.py can   -> nguon-mtc/can.json  {n_ta: k_mtc}
"""
import gzip, json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "web" / "data"
MTC = HERE / "nguon-mtc"

TU = re.compile(r"[^\W\d_]+|[^\w\s]", re.U)

def ten(txt):
    """Cum >=2 tu viet hoa lien nhau (khong tinh tu dau cau neu cum chi 2 tu va tu dau la tu thuong gap)."""
    out = set()
    for line in txt.split("\n"):
        cur = []
        for tok in TU.findall(line) + ["."]:
            if tok[0].isalpha() and tok[0].isupper() and (len(tok) == 1 or tok[1:].islower()):
                cur.append(tok)
                continue
            if len(cur) >= 2:
                out.add(" ".join(cur))
            cur = []
    return out

def nap_ta():
    meta = json.loads((DATA / "chapters.json").read_text())
    ch = {}
    for f in sorted(DATA.glob("shard-*.json.gz")):
        for n, ps in json.load(gzip.open(f, "rt")).items():
            ch[int(n)] = "\n".join(ps)
    return [c["n"] for c in meta["chapters"]], ch

def nap_mtc():
    return json.load(gzip.open(MTC / "metruyenchu-vctd.json.gz", "rt"))["chapters"]

def can():
    ns, ta = nap_ta()
    mtc = nap_mtc()
    A = [ten(ta[n]) for n in ns]
    B = [ten(c["text"]) for c in mtc]
    I, J = len(A), len(B)
    W = 80
    def sim(i, j):
        a, b = A[i], B[j]
        if not a or not b: return 0.0
        return len(a & b) / len(a | b)
    NEG = -1e9
    # DP: diem[i][j] voi i chuong ta, j chuong mtc; cho phep bo qua (gap) phat 0
    import array
    best = {}
    prev = {}
    dp_prev = {j: 0.0 for j in range(J + 1)}
    choice = []
    for i in range(1, I + 1):
        c = round(i * J / I)
        lo, hi = max(0, c - W), min(J, c + W)
        dp = {}
        ch = {}
        for j in range(lo, hi + 1):
            cands = [(dp_prev.get(j, NEG), "skip_ta")]
            if j > 0:
                cands.append((dp.get(j - 1, NEG), "skip_mtc"))
                cands.append((dp_prev.get(j - 1, NEG) + sim(i - 1, j - 1), "match"))
            v, k = max(cands)
            dp[j] = v; ch[j] = k
        choice.append(ch)
        dp_prev = dp
    # truy vet
    i, j = I, max(dp_prev, key=dp_prev.get)
    out = {}
    while i > 0 and j >= 0:
        k = choice[i - 1].get(j)
        if k == "match":
            out[ns[i - 1]] = [j - 1, round(sim(i - 1, j - 1), 3)]
            i -= 1; j -= 1
        elif k == "skip_mtc":
            j -= 1
        else:
            i -= 1
    (MTC / "can.json").write_text(json.dumps(out, ensure_ascii=False))
    s = [v[1] for v in out.values()]
    print("ghep", len(out), "/", I, "| sim<0.15:", sum(x < 0.15 for x in s), "| tb", round(sum(s) / len(s), 3))


def lech():
    """Ten hiem o ta (<=5 chuong) vang mat o mtc  vs  ten pho bien o ta (>=20 chuong) co o mtc ma vang o chuong ta."""
    import collections
    ns, ta = nap_ta()
    mtc = nap_mtc()
    can_ = json.loads((MTC / "can.json").read_text())
    TA = {n: ten(ta[n]) for n in ns}
    df = collections.Counter()
    for s in TA.values(): df.update(s)
    out = []
    for n in ns:
        if str(n) not in can_: continue
        k = can_[str(n)][0]
        tb = mtc[k]["text"]; B = ten(tb); A = TA[n]
        a_only = sorted(x for x in A - B if df[x] <= 5 and x not in tb)
        b_only = sorted(x for x in B - A if df[x] >= 20 and x not in ta[n])
        if a_only or b_only:
            out.append({"n": n, "k": k, "a": a_only, "b": b_only})
    (MTC / "lech.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print("chuong co lech", len(out), "| a", sum(len(o["a"]) for o in out), "| b", sum(len(o["b"]) for o in out))

if __name__ == "__main__":
    {"can": can, "lech": lech}[sys.argv[1]]()
