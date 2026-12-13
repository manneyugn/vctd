#!/usr/bin/env python3
"""Tim di ban cua ten rieng pho bien: cum khop ten chuan o moi am tiet tru DUNG 1 am tiet
(khong phan biet hoa thuong), it gap, trong khi ten chuan gap nhieu.
  python3 di_ban.py   -> nguon-mtc/di-ban.json [{chuan, bien, chuong, mtc_co_chuan}]"""
import collections, json, re, time
import doi_chieu_mtc as D
TOK = re.compile(r"[^\W\d_]+")

def main():
    t0 = time.time()
    ns, ta = D.nap_ta()
    mtc = D.nap_mtc(); can_ = json.loads((D.MTC / "can.json").read_text())
    df = collections.Counter()
    for n in ns: df.update(D.ten(ta[n]))
    chuan = [t for t, c in df.items() if c >= 30 and 3 <= len(t.split()) <= 6]
    pat = []   # (ten, j, S)
    for c in chuan:
        S = c.lower().split()
        for j in range(len(S)):
            pat.append((c, j, S))
    # chi muc: token neo (am tiet dau khong phai wildcard) -> mau
    neo = collections.defaultdict(list)
    for k, (c, j, S) in enumerate(pat):
        a = 0 if j != 0 else 1
        neo[S[a]].append((k, a))
    tim = collections.defaultdict(lambda: collections.defaultdict(set))
    for n in ns:
        ms = list(TOK.finditer(ta[n])); w = [m.group(0).lower() for m in ms]
        # chi xet cum lien tiep cung dong: bo qua (don gian) vi ten khong vat dong
        L = len(w)
        for i, x in enumerate(w):
            for k, a in neo.get(x, ()):
                c, j, S = pat[k]
                st = i - a
                if st < 0 or st + len(S) > L: continue
                ok = True
                for q, s in enumerate(S):
                    if q != j and w[st + q] != s: ok = False; break
                if not ok or w[st + j] == S[j]: continue
                seg = ta[n][ms[st].start():ms[st + len(S) - 1].end()]
                if "\n" in seg or len(seg.split()) != len(S): continue
                tim[(c, j)][seg].add(n)
    out = []
    for (c, j), d in tim.items():
        for bien, ch in d.items():
            if len(ch) > 3 or df.get(bien, 0) >= 5 or df.get(bien.title(), 0) >= 5: continue
            mc = [n for n in ch if str(n) in can_ and c.lower() in mtc[can_[str(n)][0]]["text"].lower()]
            out.append(dict(chuan=c, bien=bien, chuong=sorted(ch), mtc_co_chuan=sorted(mc)))
    out.sort(key=lambda x: (x["chuan"], x["bien"]))
    (D.MTC / "di-ban.json").write_text(json.dumps(out, ensure_ascii=False, indent=0))
    print(len(chuan), "ten chuan |", len(out), "di ban |", sum(1 for x in out if x["mtc_co_chuan"]), "co trong mtc |", round(time.time() - t0), "s")

if __name__ == "__main__":
    main()
