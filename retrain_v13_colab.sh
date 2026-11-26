#!/usr/bin/env bash
# ============================================================
#  Muc 1 (v13_m1) + Muc 2 (v13_kd: MobileNetV2 Teacher -> 175KB Student)
#  tren dung 5-fold ICBHI sach + phan tang.
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-v13exp}"
BUNDLE="${BUNDLE:-$ROOT/colab_v13_result/v13_bundle.tar}"
OUTDIR="${OUTDIR:-$ROOT/colab_v13_result}"
GPU="${GPU:-T4}"

mkdir -p "$OUTDIR"

echo "=== 0. Dong goi bundle nhe (~139 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    tools/train_kfold_patient.py \
    tools/train_v12_final.py \
    tools/train_v13_m1_kd.py \
    colab_noise_result/features_clean_icbhi.npz
ls -lh "$BUNDLE"

if colab status 2>&1 | grep -q "$SESSION"; then
    echo "=== 1. Dung phien co: $SESSION ==="
else
    echo "=== 1. Tao phien moi: $SESSION ==="
    colab new -s "$SESSION" --gpu "$GPU"
fi

if [[ "${SKIP_UPLOAD:-0}" != 1 ]]; then
    echo "=== 2. Upload bundle (~9 phan) ==="
    python3 "$ROOT/bin/colab_chunk_upload.py" "$BUNDLE" --session "$SESSION"
fi

echo "=== 3. Cai thu vien ==="
colab install -s "$SESSION" tensorflow scikit-learn

echo "=== 4. Chay v13_m1 + v13_kd (5-fold + ban final) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain
rm -rf /content/retrain/*
tar xf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain

BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
OUT=/content/retrain/v13_out \
FOLDS=5 EPOCHS=45 MIN_EPOCHS=10 PATIENCE=10 TEACHER_EPOCHS=22 \
python /content/retrain/tools/train_v13_m1_kd.py
EOF

echo "=== 5. Tai ket qua ve may ==="
colab download -s "$SESSION" "/content/retrain/v13_out/v13_cv_summary.json" "$OUTDIR/v13_cv_summary.json"
colab download -s "$SESSION" "/content/retrain/v13_out/v13_final_metrics.json" "$OUTDIR/v13_final_metrics.json"
colab download -s "$SESSION" "/content/retrain/v13_out/asthma_v13_final_f32.tflite" "$OUTDIR/asthma_v13_final_f32.tflite"

echo "=== 6. Don dep ==="
rm -f "$BUNDLE"
colab stop -s "$SESSION" || true
ls -lh "$OUTDIR"
