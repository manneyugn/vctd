#!/usr/bin/env python3
"""Dich lai cac doan con o dang van convert (phien am tho) bang LLM.

Chon doan:  ca chuong neu diem convert >= 15 (nhieu "đích", "đạo: \"" ...),
            nguoc lai chi cac doan co dau hieu convert (đích / đạo: " / ki / tằng).
Moi lan goi gui ~8 doan + doan tuong ung ban metruyenchu (tham khao) + bang ten rieng da chot.
  python3 dich_lai_llm.py            # chay het (tiep tuc duoc)
  python3 dich_lai_llm.py --thu 2    # thu 2 chuong
Ket qua: nguon-mtc/dich-ket-qua.jsonl  {"n":..., "doan": {"idx": "ban dich"}}
"""
import collections, concurrent.futures as cf, json, os, re, sys, time
import doi_chieu_mtc as D
import doi_chieu_llm as L

OUT = D.MTC / "dich-ket-qua.jsonl"
NGUONG_CA = float(os.environ.get("DICH_NGUONG_CA", "15"))
NHOM_DOAN = int(os.environ.get("DICH_NHOM", "8"))
DAU = [re.compile(r"(?<!mục )(?<!Mục )\bđích\b(?! (?:thân|xác|thực|tôn|truyền|đáng|danh|thị|đến))"), re.compile(r"\bđạo: ?[\"“]"), re.compile(r"\bki\b"), re.compile(r"\btằng\b")]

def diem(t):
    w = max(1, len(t.split()))
    return (len(DAU[0].findall(t)) * 3 + len(DAU[1].findall(t)) * 3) / w * 1000

PROMPT = """Bạn là biên tập viên truyện tiên hiệp "Vạn Cổ Thần Đế". Các đoạn dưới đây (BẢN GỐC) còn ở dạng văn convert Hán Việt thô: trật tự từ kiểu tiếng Trung, dùng "đích", "đạo:", "ki", "tằng", tên riêng viết thường...
Hãy viết lại từng đoạn thành tiếng Việt tự nhiên, trôi chảy, ĐÚNG NGHĨA, không thêm bớt ý.
Quy tắc:
- Giữ nguyên tên riêng, cảnh giới, công pháp, bảo vật dạng Hán Việt và viết hoa đúng; nếu tên có trong BẢNG TÊN thì dùng đúng như bảng.
- Đoạn nào đã tự nhiên thì giữ gần như nguyên văn.
- Giữ lời thoại trong ngoặc kép, giữ từ tượng thanh ("Ầm ầm!").
- Xưng hô kiểu truyện tiên hiệp (ta, ngươi, hắn, nàng...).
- BẢN THAM KHẢO là bản dịch khác của cùng đoạn, chỉ để hiểu nghĩa, có thể lệch vị trí; không chép tên theo bản tham khảo nếu khác BẢNG TÊN.
Chỉ trả về JSON object: {"<số đoạn>": "<đoạn đã viết lại>", ...} đủ mọi đoạn.

"""

def chuan_bi():
    ns, ta = D.nap_ta()
    mtc = D.nap_mtc()
    can_ = json.loads((D.MTC / "can.json").read_text())
    df = collections.Counter()
    for n in ns:
        df.update(D.ten(ta[n]))
    pho = {t for t, c in df.items() if c >= 20}
    viec = []
    for n in ns:
        t = ta[n]
        ps = t.split("\n")
        if diem(t) >= NGUONG_CA:
            chon = [i for i, p in enumerate(ps) if p.strip()]
        else:
            chon = [i for i, p in enumerate(ps) if any(r.search(p) for r in DAU)]
        if not chon:
            continue
        ps_m = []
        if str(n) in can_:
            ps_m = [p for p in mtc[can_[str(n)][0]]["text"].split("\n") if p.strip()]
        ten_m = [D.ten(p) for p in ps_m]
        tl = t.lower()
        bang = sorted(x for x in pho if x.lower() in tl)
        viec.append({"n": n, "ps": ps, "chon": chon, "ps_m": ps_m, "ten_m": ten_m, "bang": bang})
    return viec

def cua_so(ps, nhom, ps_m, ten_m):
    if not ps_m:
        return ""
    goc = set()
    for i in nhom:
        goc |= D.ten(ps[i]) | {x for x in D.ten(ps[i].title())}
    sc = [len(goc & s) for s in ten_m]
    if not any(sc):
        return ""
    # cua so lien tuc quanh doan khop nhat, dai bang nhom + 2
    bj = max(range(len(sc)), key=lambda j: sc[j])
    lo = max(0, bj - len(nhom) // 2 - 1)
    return "\n".join(ps_m[lo:lo + len(nhom) + 3])

def lam(v):
    ps, out = v["ps"], {}
    chon = v["chon"]
    for k in range(0, len(chon), NHOM_DOAN):
        nhom = chon[k:k + NHOM_DOAN]
        txt = PROMPT
        if v["bang"]:
            txt += "BẢNG TÊN: " + ", ".join(v["bang"][:150]) + "\n\n"
        ref = cua_so(ps, nhom, v["ps_m"], v["ten_m"])
        if ref:
            txt += "BẢN THAM KHẢO:\n" + ref + "\n\n"
        txt += "BẢN GỐC:\n" + "\n".join(f"[{i}] {ps[i]}" for i in nhom)
        try:
            s = L.goi([{"role": "user", "content": txt}])
            s = re.sub(r"<think>.*?</think>", "", s, flags=re.S)
            m = re.search(r"\{.*\}", s, re.S)
            j = json.loads(m.group(0)) if m else {}
            for i in nhom:
                d = j.get(str(i)) or j.get(f"[{i}]")
                if isinstance(d, str) and d.strip():
                    out[str(i)] = d.strip()
        except Exception as e:
            out.setdefault("_loi", []).append(f"{nhom[0]}: {str(e)[:150]}")
    return {"n": v["n"], "so_doan": len(ps), "goc": {str(i): ps[i] for i in chon}, "doan": out}

def main():
    viec = chuan_bi()
    xong = set()
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            try:
                r = json.loads(line)
                if not r["doan"].get("_loi"):
                    xong.add(r["n"])
            except Exception:
                pass
    viec = [v for v in viec if v["n"] not in xong]
    if "--thu" in sys.argv:
        viec = viec[:int(sys.argv[sys.argv.index("--thu") + 1])]
    tong = sum(len(v["chon"]) for v in viec)
    print(f"{len(viec)} chuong, {tong} doan can dich lai, model {L.MODEL}, song song {L.SONG}", flush=True)
    t0 = time.time(); k = 0
    with open(OUT, "a", encoding="utf-8") as f, cf.ThreadPoolExecutor(L.SONG) as ex:
        for r in ex.map(lam, viec):
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
            k += 1
            if k % 5 == 0 or k == len(viec):
                dt = time.time() - t0
                print(f"  {k}/{len(viec)} chuong  {dt/60:.1f} phut, con ~{dt/k*(len(viec)-k)/60:.0f} phut", flush=True)

if __name__ == "__main__":
    main()
