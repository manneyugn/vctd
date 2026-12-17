#!/usr/bin/env python3
"""Tom tat cac chuong chua co tom tat (vd ngoai truyen 4212+) va GOP vao summaries.json.gz,
khong ghi de cac tom tat da hieu dinh ten (summarize.py ghi de toan bo tu checkpoint).
  python3 pipeline/tom_tat_them.py            # moi chuong chua co tom tat
  python3 pipeline/tom_tat_them.py 4212 4215  # chi cac chuong nay
Bien moi truong: LLM_BASE (mac dinh https://llm.datanest.vn/llama), LLM_MODEL (qwen4-35b-a3b)."""
import collections, gzip, json, sys, urllib.request
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import doi_chieu_llm as L          # dung chung SSL (keychain macOS, .ca-bundle.pem)
import summarize as S
import hieu_dinh as H

urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=L.SSL)))
f = S.DATA / "summaries.json.gz"
s = json.load(gzip.open(f, "rt", encoding="utf-8"))
chon = {int(x) for x in sys.argv[1:]}
viec = [(n, t, x) for n, t, x in S.iter_chapters() if (n in chon if chon else str(n) not in s)]
print(f"can tom tat: {[n for n, _, _ in viec]}  · {L.BASE} · {L.MODEL}")
rules, tc = H.nap_bang_sua(), H.nap_theo_chuong()
for n, t, x in viec:
    tom = S.summarize_one(L.BASE, L.MODEL, {}, x)
    d = collections.Counter()
    tom = H.ap_theo_chuong(H.ap_bang_sua(tom, rules, d), n, tc, d)
    s[str(n)] = tom
    with S.CKPT.open("a", encoding="utf-8") as ck:
        ck.write(json.dumps({"n": n, "s": tom}, ensure_ascii=False) + "\n")
    json.dump(s, gzip.open(f, "wt", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"  c.{n} {t}: {tom[:120]}…", flush=True)
print("xong. Chay tiep: SEO_BASE_URL=https://vctd.vercel.app python3 pipeline/build_public.py")
