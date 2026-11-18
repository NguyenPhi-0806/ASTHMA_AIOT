#!/usr/bin/env bash
# ============================================================
#  Huấn luyện lại v9 trên Google Colab (GPU T4) — chạy 1 lệnh
#  Cách dùng:  bash retrain_colab.sh
#  (Chạy trong terminal của BẠN, vì token Colab nằm trong
#   keyring của hệ thống mà phiên của tôi không đọc được.)
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-train}"
TARBALL="/home/nht/Downloads/AI_Train/retrain.tar.gz"
OUTDIR="/home/nht/Downloads/AI_Train/colab_result"

# Cho phép chạy lại mà không cần sửa script
GPU="${GPU-T4}"

if [[ "${REUSE_SESSION:-1}" == 1 ]]; then
    echo "=== 1. Dùng phiên Colab đang có: ${SESSION} ==="
    colab status -s "$SESSION"
else
    echo "=== 1. Tạo phiên Colab mới: ${SESSION} ==="
    gpu_args=()
    [[ -z "$GPU" ]] || gpu_args=(--gpu "$GPU")
    colab new -s "$SESSION" "${gpu_args[@]}"
fi

echo "=== 2. Upload từng phần 8 MB, có kiểm tra và tiếp tục khi chạy lại ==="
python3 "$ROOT/bin/colab_chunk_upload.py" "$TARBALL" --session "$SESSION"

echo "=== 3. Cài thư viện (TensorFlow ~500MB) ==="
colab install -s "$SESSION" tensorflow librosa scikit-learn

echo "=== 4. Giải nén + huấn luyện (in tiến trình từng epoch) ==="
colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain
tar xzf /content/retrain.tar.gz -C /content/retrain
cd /content/retrain
export V10_SPRSOUND=/content/retrain/sprsound/Classification
export V10_COUGHVID=/content/retrain/cough
export V10_OUT=/content/retrain/trainV10
python tools/train_v9_clean.py --epochs 40 --patience 8
EOF

echo "=== 5. Tải kết quả về máy ==="
mkdir -p "$OUTDIR"
colab download -s "$SESSION" /content/retrain/trainV10/v10_metrics.json "$OUTDIR/v10_metrics.json"
colab download -s "$SESSION" /content/retrain/trainV10/asthma_v10_f32.tflite "$OUTDIR/asthma_v10_f32.tflite"
colab download -s "$SESSION" /content/retrain/trainV10/features.npz "$OUTDIR/features.npz"

echo "=== 6. Tắt phiên (đỡ tốn compute) ==="
colab stop -s "$SESSION"

echo "=== XONG. Kết quả nằm trong: $OUTDIR ==="
ls -lh "$OUTDIR"
