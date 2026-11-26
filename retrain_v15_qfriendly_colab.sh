#!/usr/bin/env bash
# ============================================================
#  v15_qfriendly INT8: BN-folded + ReLU6 + Per-Channel Weight & Activation QAT
#  Chay tren Colab T4 voi du lieu day du ICBHI + 5.000 HF_Lung_V1 + MobileNetV2 KD.
#
#  Che do:
#    MODE=f0_and_final (mac dinh): chay unseen test fold 0 + final 80/20
#    MODE=folds_1_4              : chay tiep fold 1..4 + aggregate (dung lai session/cache)
#    KEEP_SESSION=1              : giu phien Colab song sau khi xong de chay tiep
# ============================================================
set -euo pipefail
export PATH="$HOME/.local/bin:$PATH"
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

SESSION="${SESSION:-v15qf}"
OUTDIR="${OUTDIR:-$ROOT/colab_v15_result}"
BUNDLE="$OUTDIR/v15_qf_bundle.tar"
GPU="${GPU:-T4}"
MODE="${MODE:-f0_and_final}"
KEEP_SESSION="${KEEP_SESSION:-1}"

mkdir -p "$OUTDIR"

if [[ "$MODE" == "f0_and_final" ]]; then
    echo "=== 0. Dong goi bundle (~139 MB) ==="
    tar cf "$BUNDLE" -C "$ROOT" \
        dsp_utils.py \
        tools/train_kfold_patient.py \
        tools/train_v12_final.py \
        tools/train_v13_m1_kd.py \
        tools/train_v14_hflung.py \
        tools/train_v15_qfriendly_int8.py \
        colab_noise_result/features_clean_icbhi.npz
    ls -lh "$BUNDLE"
fi

if colab status 2>&1 | grep -q "$SESSION"; then
    echo "=== 1. Dung phien co: $SESSION ==="
else
    echo "=== 1. Tao phien moi: $SESSION ==="
    colab new -s "$SESSION" --gpu "$GPU"
fi

if [[ "$MODE" == "f0_and_final" && "${SKIP_UPLOAD:-0}" != 1 ]]; then
    echo "=== 2. Upload bundle (~9 phan) ==="
    python3 "$ROOT/bin/colab_chunk_upload.py" "$BUNDLE" --session "$SESSION"
fi

if [[ "$MODE" == "f0_and_final" && "${SKIP_INSTALL:-0}" != 1 ]]; then
    echo "=== 3. Cai thu vien ==="
    colab install -s "$SESSION" tensorflow librosa scikit-learn
fi

if [[ "$MODE" == "f0_and_final" ]]; then
    echo "=== 4. Tai HF_Lung_V1 + chay v15_qfriendly (Unseen Fold 0 + Final 80/20) ==="
    colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
mkdir -p /content/retrain /content/hflung_zips /content/hflung /content/retrain/v15_qf_out
tar xf /content/retrain.tar.gz -C /content/retrain

if [[ ! -f /content/retrain/v15_qf_out/hflung_features.npz ]]; then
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
fi

cd /content/retrain
BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
HFLUNG_DIR=/content/hflung \
OUT=/content/retrain/v15_qf_out \
MAX_HF_PER_CLASS=2500 \
python -u /content/retrain/tools/train_v15_qfriendly_int8.py --mode f0_and_final
EOF

    echo "=== 5. Tai ket qua Fold 0 + Final ve may ==="
    colab download -s "$SESSION" "/content/retrain/v15_qf_out/fold0_v15.json" "$OUTDIR/fold0_v15.json"
    colab download -s "$SESSION" "/content/retrain/v15_qf_out/v15_final_metrics.json" "$OUTDIR/v15_final_metrics.json"
    colab download -s "$SESSION" "/content/retrain/v15_qf_out/asthma_v15_qf_fp32.tflite" "$OUTDIR/asthma_v15_qf_fp32.tflite"
    colab download -s "$SESSION" "/content/retrain/v15_qf_out/asthma_v15_qf_ptq_int8.tflite" "$OUTDIR/asthma_v15_qf_ptq_int8.tflite"
    colab download -s "$SESSION" "/content/retrain/v15_qf_out/asthma_v15_qf_qat_int8.tflite" "$OUTDIR/asthma_v15_qf_qat_int8.tflite"
    rm -f "$BUNDLE"
elif [[ "$MODE" == "folds_1_4" ]]; then
    echo "=== 4b. Chay tiep Fold 1..4 + Aggregate tren session $SESSION ==="
    colab exec -s "$SESSION" --timeout 0 <<'EOF'
%%bash
set -euo pipefail
cd /content/retrain
for k in 1 2 3 4; do
    BASE=/content/retrain/colab_noise_result/features_clean_icbhi.npz \
    HFLUNG_DIR=/content/hflung \
    OUT=/content/retrain/v15_qf_out \
    MAX_HF_PER_CLASS=2500 \
    python -u /content/retrain/tools/train_v15_qfriendly_int8.py --mode fold --fold "$k"
done
OUT=/content/retrain/v15_qf_out \
python -u /content/retrain/tools/train_v15_qfriendly_int8.py --mode aggregate
EOF
    echo "=== 5b. Tai ket qua 5-fold CV ve may ==="
    for k in 1 2 3 4; do
        colab download -s "$SESSION" "/content/retrain/v15_qf_out/fold${k}_v15.json" "$OUTDIR/fold${k}_v15.json"
    done
    colab download -s "$SESSION" "/content/retrain/v15_qf_out/v15_cv_summary.json" "$OUTDIR/v15_cv_summary.json"
fi

if [[ "$KEEP_SESSION" != "1" ]]; then
    echo "=== 6. Dung session Colab ==="
    colab stop -s "$SESSION" || true
fi
ls -lh "$OUTDIR"
