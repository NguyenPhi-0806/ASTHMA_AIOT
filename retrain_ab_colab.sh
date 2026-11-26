#!/usr/bin/env bash
# ============================================================
#  A/B cùng-split: giữ nguyên mọi thứ, chỉ đổi V11_DROP_SPR.
#  Dùng CHUNG 1 tarball (co ca SPRsound) de dam bao cung du lieu.
#    arm keep: V11_DROP_SPR=0  -> v9same   (co SPRsound)
#    arm drop: V11_DROP_SPR=1  -> v11same  (bo SPRsound)
#  Cach dung: bash retrain_ab_colab.sh
#  (Chay trong terminal cua BAN: token Colab nam trong keyring.)
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-trainab}"
TARBALL="${TARBALL:-/home/nht/.hermes/cache/scratch/retrain_ab.tar.gz}"
OUTDIR="${OUTDIR:-$ROOT/colab_ab_result}"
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

echo "=== 4. Train 2 arm lien tiep (cung 1 lan giai nen) ==="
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

for arm in keep drop; do
  if [[ "$arm" == keep ]]; then
    export V10_TAG=v9same V11_DROP_SPR=0 V10_OUT=/content/retrain/trainV9same
  else
    export V10_TAG=v11same V11_DROP_SPR=1 V10_OUT=/content/retrain/trainV11same
  fi
  echo "=== ARM $arm: TAG=$V10_TAG DROP_SPR=$V11_DROP_SPR ==="
  python tools/train_v9_clean.py --epochs 40 --patience 8
done

echo "=== KIEM TRA CUNG SPLIT ==="
python - <<'PY'
import numpy as np, hashlib
for tag, d in (("v9same", "trainV9same"), ("v11same", "trainV11same")):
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
for pair in "v9same:trainV9same" "v11same:trainV11same"; do
    tag="${pair%%:*}" ; dir="${pair##*:}"
    colab download -s "$SESSION" "/content/retrain/$dir/${tag}_metrics.json" "$OUTDIR/${tag}_metrics.json"
    colab download -s "$SESSION" "/content/retrain/$dir/asthma_${tag}_f32.tflite" "$OUTDIR/asthma_${tag}_f32.tflite"
done

echo "=== XONG. $OUTDIR ==="
ls -lh "$OUTDIR"
