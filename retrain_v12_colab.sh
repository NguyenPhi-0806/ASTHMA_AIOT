#!/usr/bin/env bash
# ============================================================
#  Huong 2: Chay 2 thi nghiem v12_reg va v12_arch tren 5-fold ICBHI sach + phan tang
#  Dung lai features_clean_icbhi.npz (~139 MB) -> upload nhanh, so sanh truc tiep
#  voi baseline 5-fold sach (AUC 0.6932 +/- 0.0781).
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-v12exp}"
BUNDLE="${BUNDLE:-$ROOT/colab_v12_result/v12_bundle.tar}"
OUTDIR="${OUTDIR:-$ROOT/colab_v12_result}"
GPU="${GPU:-T4}"

mkdir -p "$OUTDIR"

echo "=== 0. Dong goi bundle nhe (~139 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    tools/train_kfold_patient.py \
    tools/train_v12_experiments.py \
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

echo "=== 4. Chay v12_reg + v12_arch (5-fold sach phan tang) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain
rm -rf /content/retrain/*
tar xf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain

BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
OUT=/content/retrain/v12_out \
FOLDS=5 EPOCHS=45 PATIENCE=10 \
python /content/retrain/tools/train_v12_experiments.py
EOF

echo "=== 5. Tai ket qua ve may ==="
colab download -s "$SESSION" "/content/retrain/v12_out/v12_all_summary.json" "$OUTDIR/v12_all_summary.json"
colab download -s "$SESSION" "/content/retrain/v12_out/v12_reg_summary.json" "$OUTDIR/v12_reg_summary.json"
colab download -s "$SESSION" "/content/retrain/v12_out/v12_arch_summary.json" "$OUTDIR/v12_arch_summary.json"
colab download -s "$SESSION" "/content/retrain/v12_out/asthma_v12_reg_fold0_f32.tflite" "$OUTDIR/asthma_v12_reg_fold0_f32.tflite"
colab download -s "$SESSION" "/content/retrain/v12_out/asthma_v12_arch_fold0_f32.tflite" "$OUTDIR/asthma_v12_arch_fold0_f32.tflite"

echo "=== 6. Don dep ==="
rm -f "$BUNDLE"
colab stop -s "$SESSION" || true
ls -lh "$OUTDIR"
