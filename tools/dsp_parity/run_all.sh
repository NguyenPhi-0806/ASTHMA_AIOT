#!/bin/bash
# Chay parity DSP tren toan bo clip trong mot thu muc, in bang tong hop.
# Tang T1..T4: sai khac max tuyet doi (bien do signal).
# Tang T6:    sai khac mean / max (dB).
# Tieu chi (doi chieu Python <-> C++): T6 mean < 0.5 dB VA T6 max < 2 dB.
#
# Goi duoc tu BAT KY thu muc nao:  bash tools/dsp_parity/run_all.sh replay_clips
# (Sua 06/11/2026: truoc day goi ./golden_dump tuong doi nen chi chay duoc khi
#  dung trong tools/dsp_parity/, goi tu goc repo thi bao GOLDEN_FAIL sai.)

set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${PY:-/home/nht/.venv-ai/bin/python}"

dir="${1:-$HERE/../../replay_clips}"
maxc="${2:-999}"

# Duong dan tuyet doi de khong phu thuoc thu muc lam viec.
[ -d "$dir" ] || { echo "Khong co thu muc clip: $dir"; exit 2; }
dir="$(cd "$dir" && pwd)"

# Tu build golden_dump neu chua co.
if [ ! -x "$HERE/golden_dump" ]; then
  echo "Chua co golden_dump — dang build..."
  gcc -O2 -std=c11 \
      -I "$HERE/../../Final_Project_NCKH/Patient_Node/main" \
      -I "$HERE/../../Train_last/esp32_headers" \
      "$HERE/golden_dump.c" -o "$HERE/golden_dump" -lm || {
    echo "Build that bai"; exit 2; }
fi

printf "%-30s %11s %11s %10s %10s %6s\n" clip T3_maxabs T4_maxabs T6_meandB T6_maxdB pass
npass=0; nfail=0; nerr=0
for w in $(ls "$dir"/*.wav | head -n "$maxc"); do
  tmp=$(mktemp -d)
  if ! "$HERE/golden_dump" "$w" "$tmp" >/dev/null 2>&1; then
    printf "%-30s GOLDEN_FAIL\n" "$(basename "$w" .wav)"
    nerr=$((nerr+1)); rm -rf "$tmp"; continue
  fi
  out=$("$PY" "$HERE/compare.py" "$w" "$tmp" 2>/dev/null)
  rm -rf "$tmp"
  t3=$(printf "%s\n" "$out" | awk '$1=="T3"{print $5}')
  t4=$(printf "%s\n" "$out" | awk '$1=="T4"{print $5}')
  t6m=$(printf "%s\n" "$out" | awk '$1=="T6"{print $4}')
  t6x=$(printf "%s\n" "$out" | awk '$1=="T6"{print $5}')
  if [ -z "$t6m" ]; then
    printf "%-30s COMPARE_FAIL\n" "$(basename "$w" .wav | cut -c1-30)"
    nerr=$((nerr+1)); continue
  fi
  pass=$(awk -v a="$t6m" -v b="$t6x" 'BEGIN{print (a<0.5 && b<2.0)?"PASS":"FAIL"}')
  [ "$pass" = "PASS" ] && npass=$((npass+1)) || nfail=$((nfail+1))
  printf "%-30s %11s %11s %10s %10s %6s\n" \
         "$(basename "$w" .wav | cut -c1-30)" "$t3" "$t4" "$t6m" "$t6x" "$pass"
done

echo "──────────────────────────────────────────────────"
echo "PASS $npass | FAIL $nfail | LOI $nerr"
[ "$nfail" -eq 0 ] && [ "$nerr" -eq 0 ]
