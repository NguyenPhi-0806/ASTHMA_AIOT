#!/usr/bin/env bash
# ============================================================
#  Khao sat luong tu hoa he thong: FP32 vs PTQ INT8 vs PTQ INT16x8 vs QAT INT8
#  Chay tren Colab T4 (~10 phut), danh gia bang tf.lite.Interpreter THAT.
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-quantv14}"
OUTDIR="${OUTDIR:-$ROOT/colab_quant_result}"
BUNDLE="$OUTDIR/quant_bundle.tar"
GPU="${GPU:-T4}"

mkdir -p "$OUTDIR"

echo "=== 0. Dong goi bundle (~139 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    tools/train_kfold_patient.py \
    tools/train_v12_final.py \
    tools/train_v13_m1_kd.py \
    tools/quant_study_v14.py \
    colab_noise_result/features_clean_icbhi.npz
ls -lh "$BUNDLE"

if colab status 2>&1 | grep -q "$SESSION"; then
    echo "=== 1. Dung phien co: $SESSION ==="
else
    echo "=== 1. Tao phien moi: $SESSION ==="
    colab new -s "$SESSION" --gpu "$GPU"
fi

echo "=== 2. Upload bundle (~9 phan) ==="
python3 "$ROOT/bin/colab_chunk_upload.py" "$BUNDLE" --session "$SESSION"

echo "=== 3. Cai thu vien ==="
colab install -s "$SESSION" tensorflow scikit-learn

echo "=== 4. Chay khao sat luong tu hoa (FP32 / PTQ INT8 / PTQ INT16x8 / QAT INT8) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain /content/retrain/quant_out
tar xf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain
BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
OUT=/content/retrain/quant_out \
python -u /content/retrain/tools/quant_study_v14.py
EOF

echo "=== 5. Tai ket qua ve may ==="
colab download -s "$SESSION" "/content/retrain/quant_out/quant_study_summary.json" "$OUTDIR/quant_study_summary.json"
for v in fp32 ptq_int8 ptq_int16x8 qat_int8; do
    colab download -s "$SESSION" "/content/retrain/quant_out/asthma_v14_${v}.tflite" "$OUTDIR/asthma_v14_${v}.tflite"
done

rm -f "$BUNDLE"
colab stop -s "$SESSION" || true
ls -lh "$OUTDIR"
