#!/usr/bin/env python3
"""Loc ket qua LLM doi chieu metruyenchu (nguon-mtc/llm-ket-qua.jsonl) va ap sua.
  python3 ap_llm_mtc.py thong-ke   -> nguon-mtc/de-xuat.json (tu dong) + can-xem.json (can nguoi duyet)
  python3 ap_llm_mtc.py ap         -> ap de-xuat.json qua ap_theo_chuong_nhanh.py
Tu dong ap khi: LLM bao "loi", dang sua gom toan am Han Viet, va dang sua da xuat hien
>= 3 chuong trong ban ta (tuc la ban ta co dung dang nay o cho khac).
"""
import collections, json, re, subprocess, sys, unicodedata
from pathlib import Path
import doi_chieu_mtc as D

HD = D.HERE / "hieu-dinh"
DAU = '̣̀́̃̉'
def chuan(w):
    w = unicodedata.normalize('NFD', w.lower())
    return unicodedata.normalize('NFC', ''.join(c for c in w if c not in DAU))
HV = {chuan(x) for v in json.load(open(HD / 'han-viet.json', encoding='utf-8')).values() for x in v}
_O = json.load(open(D.HERE / 'name-overrides.json', encoding='utf-8'))
_C = json.load(open(HD / 'chinh-ta.json', encoding='utf-8'))
# ten da chot truoc day (dich dung cua cac lan sua tay) -> khong de LLM/mtc doi lai
DA_CHOT = {r['dung'] for r in _O['theo_chuong']} | {v for v in _C.get('ten_dich_nghia', {}).values() if isinstance(v, str)}
BO = {l.strip() for l in open(HD / 'ten-nghi-bo-qua.txt', encoding='utf-8') if l.strip() and not l.startswith('#')}

def toan_hv(s):
    return all(chuan(w) in HV for w in s.split())

def doc_kq():
    kq = {}
    for line in open(D.MTC / "llm-ket-qua.jsonl", encoding="utf-8"):
        try:
            r = json.loads(line)
        except Exception:
            continue
        if any(x.get("loai") == "LOI_GOI" for x in r["kq"]) and r["n"] in kq:
            continue
        kq[r["n"]] = r
    return kq

def am(s):
    return [chuan(w) for w in s.split()]

def gan(x, y):
    """so am tiet chung (theo vi tri neu cung do dai, nguoc lai theo tap)."""
    X, Y = am(x), am(y)
    if len(X) == len(Y):
        return sum(p == q for p, q in zip(X, Y))
    return len(set(X) & set(Y))

def bo_dau(w):
    w = unicodedata.normalize('NFD', w.lower().replace('đ', 'd'))
    return ''.join(c for c in w if unicodedata.category(c) != 'Mn')

def lev(x, y):
    d = list(range(len(y) + 1))
    for i, cx in enumerate(x, 1):
        p, d[0] = d[0], i
        for j, cy in enumerate(y, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (cx != cy))
    return d[-1]

def gan_am(p, q):
    p, q = bo_dau(p), bo_dau(q)
    return lev(p, q) <= (1 if min(len(p), len(q)) <= 3 else 2)

def khop(x, y):
    """x (sai) va y (dung) co phai cung mot ten bi bien dang nhe?"""
    X, Y = x.split(), y.split()
    if len(X) == len(Y):
        khac = sum(not gan_am(p, q) for p, q in zip(X, Y))
        return khac == 0 or (len(X) >= 3 and khac == 1)
    if abs(len(X) - len(Y)) == 1:
        if len(Y) < len(X) and not any(chuan(X[i]) == chuan(X[i + 1]) for i in range(len(X) - 1)):
            return False   # chi cho bo bot am tiet khi do la am lap (Tây Viện Viện)
        ngan, dai = (X, Y) if len(X) < len(Y) else (Y, X)
        it = iter(chuan(w) for w in dai)
        return all(chuan(w) in it for w in ngan)
    return False

def thong_ke():
    ns, ta = D.nap_ta()
    mtc = D.nap_mtc()
    df = collections.Counter()
    for n in ns: df.update(D.ten(ta[n]))
    dfm = collections.Counter()
    for c in mtc: dfm.update(D.ten(c["text"]))
    # chi muc ten pho bien cua ban ta theo so am tiet, de "nan" dang mtc ve dang quen dung cua ta
    pho = collections.defaultdict(list)
    for t, c in df.items():
        if c >= 3: pho[len(t.split())].append(t)
    def nan(s):
        if df[s] >= 3: return s
        S = am(s); best = None
        for t in pho[len(S)]:
            T = am(t)
            k = [i for i, (p, q) in enumerate(zip(S, T)) if p != q]
            if len(k) == 1 and (bo_dau(s.split()[k[0]]) == bo_dau(t.split()[k[0]]) or
                                (len(S) >= 3 and gan_am(s.split()[k[0]], t.split()[k[0]]))) \
                    and (best is None or df[t] > df[best]):
                best = t
        return best
    kq = doc_kq()
    tu_dong = collections.defaultdict(set); xem = []
    ly_do = collections.Counter()
    for n, r in kq.items():
        for x in r["kq"]:
            if x.get("loai") != "loi": continue
            a = (x.get("a") or "").strip(); s = (x.get("sua") or "").strip().strip('"“”')
            b = (x.get("b") or "").strip()
            if not a or not s: ly_do["rong"] += 1; continue
            # bo tu dau cau dinh vao (Cằm Lâm Ninh San, Uống Thánh Niếp Đan ...)
            w = a.split()
            while len(w) > len(s.split()) and chuan(w[0]) not in HV and w[0] not in s.split():
                w = w[1:]
            a = " ".join(w)
            if a == s or a in BO or a in DA_CHOT or a.endswith(" " + s) or a.lower() == s.lower():
                ly_do["giong/bo_qua"] += 1; continue
            if a not in ta[n]:
                ly_do["a_khong_co_trong_chuong"] += 1; continue
            if df[a] > 5:
                ly_do["a_pho_bien_o_ta"] += 1; continue
            if not toan_hv(s):
                ly_do["sua_khong_HV"] += 1; xem.append(dict(n=n, a=a, sua=s, b=b, vi="sua_khong_HV")); continue
            w = a.split()
            if len(w) >= 3 and df[" ".join(w[1:])] >= 20 and s.split()[1:] == w[1:]:
                ly_do["tu_dau_cau"] += 1; continue
            d = nan(s)
            if d and d != a and khop(a, d):
                tu_dong[(a, d)].add(n); ly_do["tu_dong_theo_ta"] += 1
            elif d is None and b.lower() == s.lower() and dfm[s] >= 3 and khop(a, s):
                tu_dong[(a, s)].add(n); ly_do["tu_dong_theo_mtc"] += 1
            else:
                xem.append(dict(n=n, a=a, sua=s, b=b, nan=d, df_ta=df[s], df_mtc=dfm[s], vi="can_xem"))
                ly_do["can_xem"] += 1
    # chi giu cho ma chuong mtc tuong ung co dang dung; bo cap ma 'sai' nam trong 'dung'
    # (vd Gian Giới Chỉ -> Không Gian Giới Chỉ: thay theo chuoi se thanh "Không Không Gian ...")
    can_ = json.loads((D.MTC / "can.json").read_text())
    dx = []
    for (a, s), c in sorted(tu_dong.items()):
        if f" {a} " in f" {s} ":
            xem += [dict(n=n, a=a, sua=s, vi="sai_nam_trong_dung") for n in c]; continue
        co = [n for n in c if s.lower() in mtc[can_[str(n)][0]]["text"].lower()]
        xem += [dict(n=n, a=a, sua=s, vi="mtc_khong_co_dang_dung") for n in c if n not in co]
        if co:
            dx.append(dict(sai=a, dung=s, chuong=sorted(co)))
    (D.MTC / "de-xuat.json").write_text(json.dumps(dx, ensure_ascii=False, indent=0))
    (D.MTC / "can-xem.json").write_text(json.dumps(xem, ensure_ascii=False, indent=0))
    print(f"chuong co ket qua {len(kq)} | {dict(ly_do)} | cap tu dong {len(dx)}")

def ap():
    ghi = "doi chieu metruyenchu + LLM (ap_llm_mtc.py)"
    subprocess.run([sys.executable, str(D.HERE / "ap_theo_chuong_nhanh.py"), str(D.MTC / "de-xuat.json"), ghi], check=True)

if __name__ == "__main__":
    {"thong-ke": thong_ke, "ap": ap}[sys.argv[1]]()
