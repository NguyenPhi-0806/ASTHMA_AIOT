#!/usr/bin/env bash
# ============================================================
#  Buoc 1: A/B V11_NOISE_ICBHI=0 (noise0) tren cung split 795886c19817c241
#          so sanh truc tiep voi baseline noise1 (v11same / br2same: AUC 0.6461)
#  Buoc 2: K-fold 5 fold phan tang theo benh nhan, chi cua so sach 1x
#          (11.196 cua so ICBHI sach, 0 nhieu trong val/test, ~27.1% wheeze/fold)
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-noisekf2}"
BUNDLE="${BUNDLE:-$ROOT/colab_noise_result/clean_bundle.tar}"
OUT_AB="${OUT_AB:-$ROOT/colab_noise_result}"
OUT_KF="${OUT_KF:-$ROOT/colab_kfold_clean_result}"
GPU="${GPU:-T4}"

echo "=== 0. Dong goi bundle nhe (~146 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    dsp_utils.py \
    tools/sprsound_balance.py \
    tools/train_v9_clean.py \
    tools/train_kfold_patient.py \
    colab_noise_result/features_clean_icbhi.npz
ls -lh "$BUNDLE"

if colab status 2>&1 | grep -q "$SESSION"; then
    echo "=== 1. Dung phien co: $SESSION ==="
else
    echo "=== 1. Tao phien moi: $SESSION ==="
    colab new -s "$SESSION" --gpu "$GPU"
fi

if [[ "${SKIP_UPLOAD:-0}" != 1 ]]; then
    echo "=== 2. Upload bundle (~10 phan) ==="
    python3 "$ROOT/bin/colab_chunk_upload.py" "$BUNDLE" --session "$SESSION"
fi

echo "=== 3. Cai thu vien ==="
colab install -s "$SESSION" tensorflow librosa scikit-learn

echo "=== 4. Buoc 1 (noise0) + Buoc 2 (K-fold sach phan tang) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain/trainNoise0
rm -rf /content/retrain/trainNoise0/*
tar xf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain
cp colab_noise_result/features_clean_icbhi.npz /content/retrain/trainNoise0/features.npz

echo "=== KIEM TRA SPLIT HASH ==="
python - <<'PY'
import numpy as np, hashlib
z = np.load("/content/retrain/trainNoise0/features.npz", allow_pickle=True)
sp, src, pat = z["split"], z["source"], z["patient"]
m = (sp == "test") & (src == "icbhi")
ids = sorted({str(p) for p in pat[m]})
h = hashlib.sha256("|".join(ids).encode()).hexdigest()[:16]
print(f"SPLIT_HASH noise0 {h} n_patient={len(ids)} n_test={m.sum()} total_icbhi={int((src=='icbhi').sum())} noisy={int(z['is_noisy'].sum())}")
PY

echo "=== BUOC 1: TRAIN noise0 (V11_NOISE_ICBHI=0, V11_DROP_SPR=1, BOARD_REPEAT=2) ==="
export V11_DROP_SPR=1
export V10_BOARD_REPEAT=2
export V11_NOISE_ICBHI=0
export V10_TAG=noise0
export V10_OUT=/content/retrain/trainNoise0
python tools/train_v9_clean.py --epochs 40 --patience 8

echo "=== BUOC 2: K-FOLD 5 FOLD SACH + PHAN TANG ==="
BASE=/content/retrain/trainNoise0/features.npz \
CODE=/content/retrain/tools \
FOLDS=5 EPOCHS=40 PATIENCE=8 \
python /content/retrain/tools/train_kfold_patient.py
EOF

echo "=== 5. Tai ket qua ve may ==="
mkdir -p "$OUT_AB" "$OUT_KF"
colab download -s "$SESSION" "/content/retrain/trainNoise0/noise0_metrics.json" "$OUT_AB/noise0_metrics.json"
colab download -s "$SESSION" "/content/retrain/trainNoise0/asthma_noise0_f32.tflite" "$OUT_AB/asthma_noise0_f32.tflite"
colab download -s "$SESSION" "/content/retrain/tools/kfold_summary.json" "$OUT_KF/kfold_summary.json"
for k in 0 1 2 3 4; do
    colab download -s "$SESSION" "/content/retrain/tools/out_fold${k}/fold${k}_metrics.json" "$OUT_KF/fold${k}_metrics.json"
done

echo "=== XONG ==="
ls -lh "$OUT_AB" "$OUT_KF"
