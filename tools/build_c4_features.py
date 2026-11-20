#!/usr/bin/env python3
"""Trich dac trung DSP C4 (no pre-emphasis, 40 Mel, FFT 2048, hop 625, 100-2000 Hz)
tu audio goc ICBHI + board + CoughVID de A/B truc tiep voi F0 (pre=0.97, 64 Mel, FFT 1024).

Giu NGUYEN:
  - 118 benh nhan ICBHI (11.196 cua so sach 1x, V11_NOISE_ICBHI=0, V11_DROP_SPR=1)
  - Board (607 mau) + CoughVID (770 mau) voi cung split goc
  - Shape output: (12573, 40, 129) float16 trong [0, 1]
"""
import os
import sys
import time
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

os.environ["V11_DROP_SPR"] = "1"
os.environ["V11_NOISE_ICBHI"] = "0"
os.environ["V10_OUT"] = os.path.join(ROOT, "colab_c4_result")

import librosa  # noqa: E402
import dsp_utils as D  # noqa: E402
import train_v9_clean as T  # noqa: E402

C4_N_MELS = 40
C4_N_FFT = 2048
C4_HOP = D.HOP_LENGTH  # 625 -> 129 frames


def mel_c4(y):
    """DSP C4: Butterworth 100-2000 Hz bac 5, KHONG pre-emphasis, FFT 2048, 40 Mel."""
    y = librosa.util.fix_length(y.astype(np.float32), size=D.TOTAL_SAMPLES)
    m = float(np.max(np.abs(y)))
    if m > 1e-8:
        y = y / m
    y = D.apply_bandpass_filter(y)
    # C4: BO pre_emphasis!
    s = librosa.feature.melspectrogram(
        y=y, sr=D.SAMPLE_RATE, n_fft=C4_N_FFT, hop_length=C4_HOP,
        n_mels=C4_N_MELS, fmin=D.LOW_CUT, fmax=D.HIGH_CUT,
        htk=False, norm="slaney",
    )
    db = librosa.power_to_db(s, ref=np.max, top_db=D.TOP_DB)
    return ((db + D.TOP_DB) / D.TOP_DB).astype(np.float16)


def main():
    os.makedirs(T.OUT, exist_ok=True)
    # Monkey-patch ham mel() cua train_v9_clean thanh mel_c4 va chay dung build() goc
    T.mel = mel_c4
    t0 = time.time()
    X, Y, SPLIT, SRC, PAT = T.build(None)
    # Doi ten sang features_c4_40mel.npz de khoi trung voi features.npz goc
    src_npz = os.path.join(T.OUT, "features.npz")
    dst_npz = os.path.join(T.OUT, "features_c4_40mel.npz")
    os.replace(src_npz, dst_npz)
    sz = os.path.getsize(dst_npz) / 1e6
    print(f"=== C4 READY: {dst_npz} ({sz:.1f} MB) shape={X.shape} in {time.time()-t0:.1f}s ===", flush=True)


if __name__ == "__main__":
    main()
