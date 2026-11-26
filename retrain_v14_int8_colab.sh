#!/usr/bin/env bash
# ============================================================
#  Xuat ban CHINH THUC v14_hflung PTQ INT8 (82.6 KB) + PTQ INT16x8 (94.3 KB)
#  tu day du du lieu ICBHI + 5.000 HF_Lung_V1 + MobileNetV2 KD.
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-v14int8}"
OUTDIR="${OUTDIR:-$ROOT/colab_v14_result}"
BUNDLE="$OUTDIR/v14_int8_bundle.tar"
GPU="${GPU:-T4}"

mkdir -p "$OUTDIR"

echo "=== 0. Dong goi bundle (~139 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    dsp_utils.py \
    tools/train_kfold_patient.py \
    tools/train_v12_final.py \
    tools/train_v13_m1_kd.py \
    tools/train_v14_hflung.py \
    tools/export_v14_hflung_int8.py \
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

if [[ "${SKIP_INSTALL:-0}" != 1 ]]; then
    echo "=== 3. Cai thu vien ==="
    colab install -s "$SESSION" tensorflow librosa scikit-learn
fi

echo "=== 4. Tai HF_Lung_V1 + train v14_hflung final + xuat PTQ INT8 & INT16x8 ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain /content/hflung_zips /content/hflung /content/retrain/v14_int8_out
tar xf /content/retrain.tar.gz -C /content/retrain

if ! command -v 7z >/dev/null 2>&1; then
    apt-get update -qq && apt-get install -y -qq p7zip-full >/dev/null
fi

BASE_URL="https://gitlab.com/techsupportHF/HF_Lung_V1/-/raw/master"
cd /content/hflung_zips
echo "Downloading HF_Lung_V1 archives from GitLab..."
for i in 001 002 003 004 005 006 007 008 009 010; do
    if [[ ! -f "train.7z.$i" ]]; then
        curl -sSL --retry 3 -o "train.7z.$i" "$BASE_URL/train.7z.$i" &
    fi
done
wait
for i in 001 002 003; do
    if [[ ! -f "test.7z.$i" ]]; then
        curl -sSL --retry 3 -o "test.7z.$i" "$BASE_URL/test.7z.$i" &
    fi
done
wait

echo "Extracting HF_Lung_V1..."
7z x -y -o/content/hflung train.7z.001 >/dev/null
7z x -y -o/content/hflung test.7z.001 >/dev/null
rm -rf /content/hflung_zips

cd /content/retrain
BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
HFLUNG_DIR=/content/hflung \
OUT=/content/retrain/v14_int8_out \
MAX_HF_PER_CLASS=2500 \
python -u /content/retrain/tools/export_v14_hflung_int8.py
EOF

echo "=== 5. Tai ket qua ve may ==="
colab download -s "$SESSION" "/content/retrain/v14_int8_out/v14_hflung_int8_metrics.json" "$OUTDIR/v14_hflung_int8_metrics.json"
colab download -s "$SESSION" "/content/retrain/v14_int8_out/asthma_v14_hflung_ptq_int8.tflite" "$OUTDIR/asthma_v14_hflung_ptq_int8.tflite"
colab download -s "$SESSION" "/content/retrain/v14_int8_out/asthma_v14_hflung_ptq_int16x8.tflite" "$OUTDIR/asthma_v14_hflung_ptq_int16x8.tflite"

echo "=== 6. Don dep ==="
rm -f "$BUNDLE"
colab stop -s "$SESSION" || true
ls -lh "$OUTDIR/asthma_v14_hflung_ptq_"* "$OUTDIR/v14_hflung_int8_metrics.json"
