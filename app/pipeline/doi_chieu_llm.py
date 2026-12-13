#!/usr/bin/env python3
"""Hoi LLM: ten la o ban ta (nguon-mtc/lech.json) ung voi ten nao trong ban metruyenchu.

Chay tren may co mang toi LLM (khong can thu vien ngoai):
  cd app/pipeline
  python3 doi_chieu_llm.py              # chay het, tiep tuc duoc neu dung giua chung
  python3 doi_chieu_llm.py --thu 5      # thu 5 chuong dau
Bien moi truong (tuy chon):
  LLM_BASE   mac dinh https://llm.datanest.vn/llama
  LLM_MODEL  mac dinh qwen4-35b-a3b
  LLM_SONG   so luong goi song song, mac dinh 2
  LLM_NHOM   so cum moi lan goi, mac dinh 3
Ket qua ghi dan vao nguon-mtc/llm-ket-qua.jsonl (moi dong 1 chuong).
"""
import collections, concurrent.futures as cf, json, os, re, ssl, sys, time, urllib.request, urllib.error
from pathlib import Path

import doi_chieu_mtc as D

BASE = os.environ.get("LLM_BASE", "https://llm.datanest.vn/llama").rstrip("/")
MODEL = os.environ.get("LLM_MODEL", "qwen4-35b-a3b")
SONG = int(os.environ.get("LLM_SONG", "2"))
NHOM = int(os.environ.get("LLM_NHOM", "3"))   # so cum moi lan goi
OUT = D.MTC / "llm-ket-qua.jsonl"

# may co proxy/chung chi rieng: nap them app/.ca-bundle.pem (giong thu-api.sh)
SSL = ssl.create_default_context()
_CA = D.HERE.parent / ".ca-bundle.pem"
if _CA.exists():
    SSL.load_verify_locations(cafile=str(_CA))
if sys.platform == "darwin":
    # chung chi trong Keychain (vd proxy cong ty) ma Chrome tin nhung Python khong biet
    import subprocess
    for kc in ["/Library/Keychains/System.keychain",
               "/System/Library/Keychains/SystemRootCertificates.keychain",
               os.path.expanduser("~/Library/Keychains/login.keychain-db")]:
        try:
            pem = subprocess.run(["security", "find-certificate", "-a", "-p", kc],
                                 capture_output=True, text=True, timeout=30).stdout
            if pem.strip():
                SSL.load_verify_locations(cadata=pem)
        except Exception:
            pass
if os.environ.get("LLM_INSECURE"):
    SSL.check_hostname = False
    SSL.verify_mode = ssl.CERT_NONE
LOI_LIEN = [0]

# tu dau cau hay bi viet hoa, khong phai mot phan cua ten
TU_DAU = set("""Lòng Thấy Con Đã Nếu Từ Đến Ở Trong Những Miệng Bẩm Lấy Tấm Đây Khi Ngay Cả Các Mọi Hai Ba Bốn Năm
Một Vị Này Kia Cho Với Và Là Có Không Thì Mà Nhưng Rồi Sau Trước Tại Theo Của Bởi Vì Do Để Ngươi Ta Hắn Nàng
Chỉ Còn Lại Đều Cũng Đúng Bên Phía Trên Dưới Giữa Ngoài Cùng Đối Khiến Dù Tuy Lúc Giờ Đó Nay Đúng Muốn Gọi Bảo
Nói Hỏi Đáp Đi Về Ra Vào Lên Xuống Qua Tới Nhìn Nghe Biết Nghĩ Làm Đánh Giết Chém Gặp Thả Mặc Chắc Hẳn Giống Như""".split())

def sach(a, df):
    w = a.split()
    while w and w[0] in TU_DAU:
        w = w[1:]
    if len(w) < 2:
        return None
    a2 = " ".join(w)
    return None if df.get(a2, 0) >= 20 else a2

def doan_chua(ps, x):
    for i, p in enumerate(ps):
        if x in p:
            return i
    return None

def cua_so_mtc(ps_ta, i, ps_m, ten_m):
    """Chon doan mtc khop nhat voi doan ta i (theo ten rieng chung)."""
    goc = set()
    for j in range(max(0, i - 1), min(len(ps_ta), i + 2)):
        goc |= D.ten(ps_ta[j])
    best, bj = -1, 0
    for j, s in enumerate(ten_m):
        v = len(goc & s)
        if v > best:
            best, bj = v, j
    lo, hi = max(0, bj - 1), min(len(ps_m), bj + 2)
    return "\n".join(ps_m[lo:hi])

PROMPT = """Bạn so sánh hai bản dịch tiếng Việt (Hán Việt) của cùng một đoạn tiểu thuyết tiên hiệp "Vạn Cổ Thần Đế".
BẢN A là bản cần soát lỗi, BẢN B là bản tham chiếu (dịch khác, có thể diễn đạt khác).
Với MỖI cụm từ được liệt kê (lấy từ BẢN A), tìm cụm tương ứng trong BẢN B và phân loại:
- "loi": cụm ở bản A là tên riêng/thuật ngữ bị dịch sai, sai chính tả, sai âm Hán Việt hoặc bị biến dạng (ví dụ "Tư Hành Khổng" thay vì "Tư Hành Không").
- "khac_cach_dich": hai bản chỉ khác cách dịch (dịch nghĩa vs Hán Việt, khác từ đồng nghĩa) nhưng bản A vẫn hợp lý.
- "dung": bản A đúng, bản B sai hoặc không có.
- "khong_ro": không tìm thấy chỗ tương ứng.
Chỉ trả về JSON, dạng: [{"a": "<cụm bản A>", "b": "<cụm tương ứng bản B hoặc rỗng>", "loai": "...", "sua": "<dạng đúng nên dùng trong bản A nếu loai=loi, viết hoa kiểu tên riêng Hán Việt>"}]

"""

def goi(msgs):
    body = json.dumps({"model": MODEL, "messages": msgs, "temperature": 0, "max_tokens": 4000,
                       "chat_template_kwargs": {"enable_thinking": False}}).encode()
    for t in range(5):
        try:
            req = urllib.request.Request(BASE + "/v1/chat/completions", data=body,
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=300, context=SSL) as r:
                LOI_LIEN[0] = 0
                return json.loads(r.read())["choices"][0]["message"]["content"]
        except Exception as e:
            LOI_LIEN[0] += 1
            if LOI_LIEN[0] >= 30:
                print("Loi lien tuc 30 lan, dung lai:", e, flush=True)
                os._exit(1)
            if t == 4 or "CERTIFICATE" in str(e):
                raise
            time.sleep(3 * (t + 1))

def tach_json(s):
    """Lay moi mang/doi tuong JSON trong cau tra loi (model doi khi tra nhieu mang hoac kem chu)."""
    s = re.sub(r"<think>.*?</think>", "", s, flags=re.S)
    s = re.sub(r"```(?:json)?", "", s)
    dec, out, i = json.JSONDecoder(), [], 0
    while True:
        j = min([x for x in (s.find("[", i), s.find("{", i)) if x >= 0], default=-1)
        if j < 0:
            break
        try:
            v, e = dec.raw_decode(s, j)
        except ValueError:
            i = j + 1
            continue
        if isinstance(v, dict) and "a" in v:
            out.append(v)
        elif isinstance(v, list):
            out += [x for x in v if isinstance(x, dict)]
        i = e
    if not out and s.strip():
        raise ValueError("khong doc duoc JSON: " + s[:200])
    return out

def chuan_bi():
    ns, ta = D.nap_ta()
    mtc = D.nap_mtc()
    lech = json.loads((D.MTC / "lech.json").read_text())
    df = collections.Counter()
    for n in ns:
        df.update(D.ten(ta[n]))
    viec = []
    for o in lech:
        n, k = o["n"], o["k"]
        ps_ta = ta[n].split("\n")
        ps_m = [p for p in mtc[k]["text"].split("\n") if p.strip()]
        ten_m = [D.ten(p) for p in ps_m]
        muc = []
        for a in o["a"]:
            a2 = sach(a, df)
            if not a2 or any(a2 == x["a"] for x in muc):
                continue
            i = doan_chua(ps_ta, a2)
            if i is None:
                continue
            muc.append({"a": a2, "A": "\n".join(ps_ta[max(0, i - 1):i + 2]),
                        "B": cua_so_mtc(ps_ta, i, ps_m, ten_m)})
        if muc:
            viec.append({"n": n, "k": k, "muc": muc})
    return viec

def lam(v):
    out = []
    for i in range(0, len(v["muc"]), NHOM):
        nhom = v["muc"][i:i + NHOM]
        txt = PROMPT
        for j, m in enumerate(nhom, 1):
            txt += f"### Cụm {j}: \"{m['a']}\"\nBẢN A:\n{m['A']}\nBẢN B:\n{m['B']}\n\n"
        try:
            out += tach_json(goi([{"role": "user", "content": txt}]))
        except Exception as e:
            out.append({"a": "|".join(m["a"] for m in nhom), "loai": "LOI_GOI", "err": str(e)[:200]})
    return {"n": v["n"], "k": v["k"], "kq": out}

def main():
    viec = chuan_bi()
    xong = set()
    if OUT.exists():
        for line in OUT.read_text().splitlines():
            try:
                r = json.loads(line)
                if not any(x.get("loai") == "LOI_GOI" for x in r["kq"]):
                    xong.add(r["n"])
            except Exception:
                pass
    viec = [v for v in viec if v["n"] not in xong]
    if "--thu" in sys.argv:
        viec = viec[:int(sys.argv[sys.argv.index("--thu") + 1])]
    tong = sum(len(v["muc"]) for v in viec)
    print(f"{len(viec)} chuong, {tong} cum, model {MODEL} @ {BASE}, song song {SONG}", flush=True)
    t0 = time.time(); xong_n = 0
    with open(OUT, "a", encoding="utf-8") as f, cf.ThreadPoolExecutor(SONG) as ex:
        for r in ex.map(lam, viec):
            f.write(json.dumps(r, ensure_ascii=False) + "\n"); f.flush()
            xong_n += 1
            if xong_n % 20 == 0 or xong_n == len(viec):
                dt = time.time() - t0
                print(f"  {xong_n}/{len(viec)} chuong  {dt/60:.1f} phut, con ~{dt/xong_n*(len(viec)-xong_n)/60:.0f} phut", flush=True)

if __name__ == "__main__":
    main()
