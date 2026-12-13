#!/usr/bin/env python3
"""Xac minh lai bang LLM cac cap sai->dung con nghi ngo (nguon-mtc/can-xem.json, nhom can_xem va
mtc_khong_co_dang_dung). Moi cap: doan ban ta, doan sau khi thay, doan metruyenchu tuong ung,
va co danh dau neu dang dung khop ten trong wiki (theo am Han Viet cua chu Han).
  python3 xac_minh_llm.py [--thu N]
Ket qua: nguon-mtc/xac-minh.jsonl {"n","a","sua","wiki","kq":{"dung":bool,"ly_do":...}}
"""
import collections, concurrent.futures as cf, json, re, sys, time
import doi_chieu_mtc as D
import doi_chieu_llm as L

OUT = D.MTC / "xac-minh.jsonl"
NHOM = 5
HD = D.HERE / "hieu-dinh"

def chuan(w):
    import unicodedata
    w = unicodedata.normalize("NFD", w.lower())
    return unicodedata.normalize("NFC", "".join(c for c in w if c not in "\u0323\u0300\u0301\u0303\u0309"))

def wiki_khop():
    hv = json.load(open(HD / "han-viet.json", encoding="utf-8"))
    wiki = re.findall(r"[\u4e00-\u9fff]+", open(HD / "wiki-ten.txt", encoding="utf-8").read())
    doc = {c: {chuan(r) for r in v} for c, v in hv.items()}
    def f(s):
        S = [chuan(w) for w in s.split()]
        return [w for w in wiki if len(w) == len(S) and all(S[i] in doc.get(c, ()) for i, c in enumerate(w))]
    return f

PROMPT = """Kiểm tra sửa tên riêng trong bản dịch truyện tiên hiệp "Vạn Cổ Thần Đế".
Với mỗi mục: BẢN TA là câu hiện tại, ĐỀ XUẤT là câu sau khi thay "<sai>" bằng "<đúng>", THAM KHẢO là đoạn tương ứng trong một bản dịch khác (có thể lệch vị trí, có thể cũng sai).
Trả lời "dung": true CHỈ KHI chắc chắn "<sai>" là cách viết sai/biến dạng của cùng nhân vật/địa danh/vật phẩm "<đúng>" trong ngữ cảnh này, và câu sau khi sửa đúng nghĩa.
Nếu "<sai>" là từ thường, là tên khác, hoặc không chắc -> false.
Chỉ trả về JSON: [{"so": <số mục>, "dung": true/false, "ly_do": "<ngắn>"}]

"""

def chuan_bi():
    ns, ta = D.nap_ta()
    mtc = D.nap_mtc()
    can_ = json.loads((D.MTC / "can.json").read_text())
    wk = wiki_khop()
    xs = [x for x in json.loads((D.MTC / "can-xem.json").read_text())
          if x["vi"] in ("can_xem", "mtc_khong_co_dang_dung")]
    theo = collections.defaultdict(list); da = set()
    for x in xs:
        key = (x["n"], x["a"], x["sua"])
        if key in da or x["a"] not in ta[x["n"]] or len(x["sua"].split()) < 1:
            continue
        da.add(key)
        theo[x["n"]].append(x)
    viec = []
    for n, items in sorted(theo.items()):
        ps = ta[n].split("\n")
        ps_m = [p for p in mtc[can_[str(n)][0]]["text"].split("\n") if p.strip()] if str(n) in can_ else []
        ten_m = [D.ten(p) for p in ps_m]
        muc = []
        for x in items:
            i = next(i for i, p in enumerate(ps) if x["a"] in p)
            muc.append({"a": x["a"], "sua": x["sua"], "wiki": wk(x["sua"]), "wiki_sai": wk(x["a"]),
                        "A": ps[i], "B": L.cua_so_mtc(ps, i, ps_m, ten_m) if ps_m else ""})
        viec.append({"n": n, "muc": muc})
    return viec

def lam(v):
    out = []
    for k in range(0, len(v["muc"]), NHOM):
        nhom = v["muc"][k:k + NHOM]
        txt = PROMPT
        for j, m in enumerate(nhom, 1):
            txt += (f"### Mục {j}: \"{m['a']}\" -> \"{m['sua']}\""
                    + (f" (\"{m['sua']}\" có trong wiki: {''.join(m['wiki'][:1])})" if m["wiki"] else "") + "\n"
                    f"BẢN TA: {m['A']}\nĐỀ XUẤT: {m['A'].replace(m['a'], m['sua'])}\nTHAM KHẢO:\n{m['B']}\n\n")
        try:
            kq = {r.get("so"): r for r in L.tach_json(L.goi([{"role": "user", "content": txt}])) if isinstance(r, dict)}
        except Exception as e:
            kq = {"_loi": str(e)[:200]}
        for j, m in enumerate(nhom, 1):
            out.append({"n": v["n"], "a": m["a"], "sua": m["sua"], "wiki": m["wiki"], "wiki_sai": m["wiki_sai"],
                        "kq": kq.get(j) or kq.get(str(j)) or ({"loi": kq["_loi"]} if "_loi" in kq else {})})
    return out

def main():
    viec = chuan_bi()
    xong = set()
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            try:
                r = json.loads(line)
                if "dung" in r["kq"]:
                    xong.add((r["n"], r["a"], r["sua"]))
            except Exception:
                pass
    for v in viec:
        v["muc"] = [m for m in v["muc"] if (v["n"], m["a"], m["sua"]) not in xong]
    viec = [v for v in viec if v["muc"]]
    if "--thu" in sys.argv:
        viec = viec[:int(sys.argv[sys.argv.index("--thu") + 1])]
    print(f"{len(viec)} chuong, {sum(len(v['muc']) for v in viec)} cap can xac minh, song song {L.SONG}", flush=True)
    t0 = time.time(); k = 0
    with open(OUT, "a", encoding="utf-8") as f, cf.ThreadPoolExecutor(L.SONG) as ex:
        for rs in ex.map(lam, viec):
            for r in rs:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            f.flush(); k += 1
            if k % 20 == 0 or k == len(viec):
                dt = time.time() - t0
                print(f"  {k}/{len(viec)} chuong  {dt/60:.1f} phut, con ~{dt/k*(len(viec)-k)/60:.0f} phut", flush=True)

if __name__ == "__main__":
    main()
