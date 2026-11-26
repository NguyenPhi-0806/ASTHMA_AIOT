#!/usr/bin/env bash
# ============================================================
#  Ablation v11: retrain y hệt v9 nhung BO SPRSound
#  (V11_DROP_SPR=1 -> script khong thu thap mau SPRsound)
#  Cach dung:  bash retrain_v11_colab.sh
#  (Chay trong terminal cua BAN, vi token Colab nam trong
#   keyring cua he thong ma phien cua toi khong doc duoc.)
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-trainv11}"
TARBALL="/home/nht/Downloads/AI_Train/retrain_v11.tar.gz"
OUTDIR="/home/nht/Downloads/AI_Train/colab_result_v11"
GPU="${GPU-T4}"

if [[ "${REUSE_SESSION:-1}" == 1 ]]; then
    echo "=== 1. Dung phien Colab dang co: ${SESSION} ==="
    colab status -s "$SESSION"
else
    echo "=== 1. Tao phien Colab moi: ${SESSION} ==="
    gpu_args=()
    [[ -z "$GPU" ]] || gpu_args=(--gpu "$GPU")
    colab new -s "$SESSION" "${gpu_args[@]}"
fi

echo "=== 2. Upload tung phan 8 MB, co kiem tra va tiep tuc khi chay lai ==="
python3 "$ROOT/bin/colab_chunk_upload.py" "$TARBALL" --session "$SESSION"

echo "=== 3. Cai thu vien (TensorFlow ~500MB) ==="
colab install -s "$SESSION" tensorflow librosa scikit-learn

echo "=== 3b. Upload script v11 (patch rng-compensation, tarball cu) ==="
colab upload -s "$SESSION" "$ROOT/tools/train_v9_clean.py" /content/train_v9_clean_v11.py

echo "=== 4. Giai nen + huan luyen v11 (bo SPRsound) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain
rm -rf /content/retrain/*
tar xzf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain
cp /content/train_v9_clean_v11.py tools/train_v9_clean.py
export V10_ICBHI=/content/retrain/.colab_local/Asthma_AI_Workspace/Processed_Dataset
export V10_BOARD=/content/retrain/ASTHMA_AIOT/tools/wav_receiver/dataset
export V10_SPRSOUND=/content/retrain/sprsound/Classification
export V10_COUGHVID=/content/retrain/cough
export V10_OUT=/content/retrain/trainV11
export V11_DROP_SPR=1
export V10_TAG=v11
python tools/train_v9_clean.py --epochs 40 --patience 8
EOF

echo "=== 5. Tai ket qua ve may ==="
mkdir -p "$OUTDIR"
colab download -s "$SESSION" /content/retrain/trainV11/v11_metrics.json "$OUTDIR/v11_metrics.json"
colab download -s "$SESSION" /content/retrain/trainV11/asthma_v11_f32.tflite "$OUTDIR/asthma_v11_f32.tflite"
colab download -s "$SESSION" /content/retrain/trainV11/features.npz "$OUTDIR/features.npz"

echo "=== 6. Tat phien (do ton compute) ==="
colab stop -s "$SESSION"

echo "=== XONG. Ket qua nam trong: $OUTDIR ==="
ls -lh "$OUTDIR"
