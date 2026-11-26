#!/usr/bin/env bash
# ============================================================
#  A/B DSP C4 (no pre-emphasis, 40 Mel, FFT 2048) vs F0 (v13_kd: pre=0.97, 64 Mel, FFT 1024)
#  Trich C4 features local (~85 MB) -> upload 6 phan -> chay 5-fold doc lap tren Colab T4.
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-c4ab}"
OUTDIR="${OUTDIR:-$ROOT/colab_c4_result}"
BUNDLE="$OUTDIR/c4_bundle.tar"
GPU="${GPU:-T4}"

mkdir -p "$OUTDIR"

if [[ ! -f "$OUTDIR/features_c4_40mel.npz" ]]; then
    echo "=== 0. Trich dac trung DSP C4 (40 Mel, FFT 2048, no pre-emphasis) cuc bo ==="
    /home/nht/.venv-ai/bin/python3 "$ROOT/tools/build_c4_features.py"
fi

echo "=== 1. Dong goi bundle nhe (~85 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    tools/train_kfold_patient.py \
    tools/train_v12_final.py \
    tools/train_v13_m1_kd.py \
    tools/train_c4_ab.py \
    colab_c4_result/features_c4_40mel.npz
ls -lh "$BUNDLE"

if colab status 2>&1 | grep -q "$SESSION"; then
    echo "=== 2. Dung phien co: $SESSION ==="
else
    echo "=== 2. Tao phien moi: $SESSION ==="
    colab new -s "$SESSION" --gpu "$GPU"
fi

echo "=== 3. Upload bundle (~6 phan) ==="
python3 "$ROOT/bin/colab_chunk_upload.py" "$BUNDLE" --session "$SESSION"

echo "=== 4. Cai thu vien ==="
colab install -s "$SESSION" tensorflow scikit-learn

echo "=== 5. Chay 5-fold DSP C4 (moi fold 1 tien trinh rieng, 0 OOM) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain /content/retrain/c4_out
tar xf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain
export BASE=/content/retrain/colab_c4_result/features_c4_40mel.npz
export OUT=/content/retrain/c4_out

for k in 0 1 2 3 4; do
    echo "=== C4 FOLD $k ==="
    python -u tools/train_c4_ab.py --fold "$k"
done
EOF

echo "=== 6. Tai ket qua ve may ==="
for k in 0 1 2 3 4; do
    colab download -s "$SESSION" "/content/retrain/c4_out/fold${k}.json" "$OUTDIR/fold${k}.json"
done
colab download -s "$SESSION" "/content/retrain/c4_out/asthma_c4_fold0_f32.tflite" "$OUTDIR/asthma_c4_fold0_f32.tflite"

rm -f "$BUNDLE"
colab stop -s "$SESSION" || true
ls -lh "$OUTDIR"
