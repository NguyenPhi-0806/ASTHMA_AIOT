#!/usr/bin/env bash
# ============================================================
#  v14_hflung: Tai HF_Lung_V1 truc tiep tren Colab T4 + gop vao train
#  Cham diem tren DUNG 5-fold ICBHI sach + phan tang (so voi v13_kd = 0.7723).
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-v14hf}"
BUNDLE="${BUNDLE:-$ROOT/colab_v14_result/v14_bundle.tar}"
OUTDIR="${OUTDIR:-$ROOT/colab_v14_result}"
GPU="${GPU:-T4}"

mkdir -p "$OUTDIR"

echo "=== 0. Dong goi bundle nhe (~139 MB) ==="
tar cf "$BUNDLE" -C "$ROOT" \
    dsp_utils.py \
    tools/train_kfold_patient.py \
    tools/train_v12_final.py \
    tools/train_v13_m1_kd.py \
    tools/train_v14_hflung.py \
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
colab install -s "$SESSION" tensorflow librosa scikit-learn

echo "=== 4. Tai HF_Lung_V1 truc tiep tren Colab + chay 5-fold + xuat final ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain /content/hflung_zips /content/hflung
tar xf /content/retrain.tar.gz -C /content/retrain

if ! command -v 7z >/dev/null 2>&1; then
    apt-get update -qq && apt-get install -y -qq p7zip-full >/dev/null
fi

# Tai nhanh HF_Lung_V1 (train 10 phan + test 3 phan) tu GitLab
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
ls -lh /content/hflung_zips

echo "Extracting HF_Lung_V1..."
7z x -y -o/content/hflung train.7z.001 >/dev/null
7z x -y -o/content/hflung test.7z.001 >/dev/null
rm -rf /content/hflung_zips

cd /content/retrain
BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
HFLUNG_DIR=/content/hflung \
OUT=/content/retrain/v14_out \
MAX_HF_PER_CLASS=2500 FOLDS=5 \
python -u /content/retrain/tools/train_v14_hflung.py
EOF

echo "=== 5. Tai ket qua ve may ==="
colab download -s "$SESSION" "/content/retrain/v14_out/v14_cv_summary.json" "$OUTDIR/v14_cv_summary.json"
colab download -s "$SESSION" "/content/retrain/v14_out/v14_final_metrics.json" "$OUTDIR/v14_final_metrics.json"
colab download -s "$SESSION" "/content/retrain/v14_out/asthma_v14_hflung_f32.tflite" "$OUTDIR/asthma_v14_hflung_f32.tflite"

echo "=== 6. Don dep ==="
rm -f "$BUNDLE"
colab stop -s "$SESSION" || true
ls -lh "$OUTDIR"
