#!/usr/bin/env bash
# Tat tien trinh doi_chieu_llm.py cu (neu co) roi chay lai o che do nen.
#   bash chay-llm.sh           # chay toan bo
#   bash chay-llm.sh --thu 3   # chay thu 3 chuong (o che do thuong, xem loi truc tiep)
# Bien moi truong: LLM_SONG, LLM_NHOM, LLM_MODEL, LLM_BASE, LLM_INSECURE=1
cd "$(dirname "$0")" || exit 1
cu=$(pgrep -f "python3 doi_chieu_llm.py")
if [ -n "$cu" ]; then
  echo "Tat tien trinh cu: $cu"
  kill $cu; sleep 2
fi
if [ "${1:-}" = "--thu" ]; then
  exec python3 doi_chieu_llm.py "$@"
fi
nohup caffeinate -i python3 doi_chieu_llm.py > nguon-mtc/llm.log 2>&1 &
echo "Da chay nen, PID $! . Theo doi: tail -f $(pwd)/nguon-mtc/llm.log"
sleep 5; cat nguon-mtc/llm.log
