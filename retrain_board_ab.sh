#!/usr/bin/env bash
# ============================================================
#  A/B BOARD_REPEAT: cung tarball, cung split, cung bo SPRsound.
#  Chi khac V10_BOARD_REPEAT (2 vs 8) de do tac dong cua trong so board.
#    arm br2: V10_BOARD_REPEAT=2 -> br2same (trung v11same, dung lam sanity)
#    arm br8: V10_BOARD_REPEAT=8 -> br8same
#  Cach dung: bash retrain_board_ab.sh
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-boardab}"
TARBALL="${TARBALL:-/home/nht/.hermes/cache/scratch/retrain_ab.tar.gz}"
OUTDIR="${OUTDIR:-$ROOT/colab_board_result}"
GPU="${GPU:-T4}"

if colab status -s "$SESSION" >/dev/null 2>&1; then
    echo "=== 1. Dung phien co: $SESSION ==="
else
    echo "=== 1. Tao phien moi: $SESSION ==="
    colab new -s "$SESSION" --gpu "$GPU"
fi

if [[ "${SKIP_UPLOAD:-0}" != 1 ]]; then
    echo "=== 2. Upload tarball chung ==="
    python3 "$ROOT/bin/colab_chunk_upload.py" "$TARBALL" --session "$SESSION"
fi

echo "=== 3. Cai thu vien + upload script ==="
colab install -s "$SESSION" tensorflow librosa scikit-learn
colab upload -s "$SESSION" "$ROOT/tools/train_v9_clean.py" /content/train_v9_clean_ab.py

echo "=== 4. Train 2 arm lien tiep ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain
rm -rf /content/retrain/*
tar xzf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain
cp /content/train_v9_clean_ab.py tools/train_v9_clean.py
export V10_ICBHI=/content/retrain/.colab_local/Asthma_AI_Workspace/Processed_Dataset
export V10_BOARD=/content/retrain/ASTHMA_AIOT/tools/wav_receiver/dataset
export V10_SPRSOUND=/content/retrain/sprsound/Classification
export V10_COUGHVID=/content/retrain/cough
export V11_DROP_SPR=1

for arm in br2 br8; do
  if [[ "$arm" == br2 ]]; then
    export V10_TAG=br2same V10_BOARD_REPEAT=2 V10_OUT=/content/retrain/trainBr2same
  else
    export V10_TAG=br8same V10_BOARD_REPEAT=8 V10_OUT=/content/retrain/trainBr8same
  fi
  echo "=== ARM $arm: TAG=$V10_TAG BOARD_REPEAT=$V10_BOARD_REPEAT ==="
  python tools/train_v9_clean.py --epochs 40 --patience 8
done

echo "=== KIEM TRA CUNG SPLIT ==="
python - <<'PY'
import numpy as np, hashlib
for tag, d in (("br2same", "trainBr2same"), ("br8same", "trainBr8same")):
    z = np.load(f"/content/retrain/{d}/features.npz", allow_pickle=True)
    sp, src, pat = z["split"], z["source"], z["patient"]
    m = (sp == "test") & (src == "icbhi")
    ids = sorted({str(p) for p in pat[m]})
    h = hashlib.sha256("|".join(ids).encode()).hexdigest()[:16]
    print(f"SPLIT_HASH {tag} {h} n_patient={len(ids)} n_sample={m.sum()}")
PY
EOF

echo "=== 5. Tai ket qua ve may ==="
mkdir -p "$OUTDIR"
for pair in "br2same:trainBr2same" "br8same:trainBr8same"; do
    tag="${pair%%:*}" ; dir="${pair##*:}"
    colab download -s "$SESSION" "/content/retrain/$dir/${tag}_metrics.json" "$OUTDIR/${tag}_metrics.json"
    colab download -s "$SESSION" "/content/retrain/$dir/asthma_${tag}_f32.tflite" "$OUTDIR/asthma_${tag}_f32.tflite"
done

echo "=== XONG. $OUTDIR ==="
ls -lh "$OUTDIR"
