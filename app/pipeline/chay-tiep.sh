#!/usr/bin/env bash
# Chay noi tiep o che do nen: (1) xac minh cap ten nghi ngo, (2) dich lai doan van convert.
#   bash chay-tiep.sh          # log: nguon-mtc/tiep.log
cd "$(dirname "$0")" || exit 1
cu=$(pgrep -f "python3 (xac_minh_llm|dich_lai_llm|doi_chieu_llm).py")
[ -n "$cu" ] && { echo "Tat tien trinh cu: $cu"; kill $cu; sleep 2; }
nohup caffeinate -i bash -c 'python3 xac_minh_llm.py && python3 dich_lai_llm.py' > nguon-mtc/tiep.log 2>&1 &
echo "Da chay nen, PID $! . Theo doi: tail -f $(pwd)/nguon-mtc/tiep.log"
sleep 8; cat nguon-mtc/tiep.log
