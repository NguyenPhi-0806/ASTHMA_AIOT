#!/usr/bin/env python3
"""Kiem tra DOC LAP DSP firmware so voi pipeline huan luyen THAT (librosa/dsp_utils).

Khac voi tools/dsp_parity/compare.py: compare.py tinh lai bang cong thuc C++ tuong duong
(co nguy co TAUTOLOGY). Script nay dung dung ham huan luyen trong dsp_utils.py + librosa
de tao mel tu WAV goc, roi so voi output s6_mel_db.f32 cua golden_dump.

Cach chay:
  /home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/dsp_independent_check.py \
      [--clips 8]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
sys.path.insert(0, ROOT)
SR, NS = 16000, 80000


def train_pipeline(y):
    import librosa
    import dsp_utils as D
    y = librosa.util.fix_length(np.asarray(y, np.float32), size=NS)
    y = librosa.util.normalize(y)
    y = D.pre_emphasis(D.apply_bandpass_filter(y), D.PRE_COEF)
    s = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=1024, hop_length=625, n_mels=64,
                                       fmin=100., fmax=2000., htk=False, norm='slaney')
    return librosa.power_to_db(s, ref=np.max, top_db=80.)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--clips", type=int, default=40)
    a = ap.parse_args()
    import librosa
    wavs = sorted(f for f in os.listdir(os.path.join(ROOT, "replay_clips")) if f.endswith(".wav"))[:a.clips]
    res = []
    with tempfile.TemporaryDirectory() as td:
        for w in wavs:
            out = os.path.join(td, "o")
            os.makedirs(out, exist_ok=True)
            subprocess.run([os.path.join(ROOT, "tools/dsp_parity/golden_dump"),
                            os.path.join(ROOT, "replay_clips", w), out],
                           check=True, capture_output=True)
            c = np.fromfile(os.path.join(out, "s6_mel_db.f32"), dtype="<f4").reshape(64, 129)
            y, _ = librosa.load(os.path.join(ROOT, "replay_clips", w), sr=SR, mono=True)
            t = train_pipeline(y)
            d = np.abs(t - c)
            live_t = int(np.argmax(t.max(0) > -79.5))
            live_f = int(np.argmax(c.max(0) > -79.5))
            res.append(dict(file=w, mean_abs_db=round(float(d.mean()), 6), max_abs_db=round(float(d.max()), 4),
                            corr=round(float(np.corrcoef(t.ravel(), c.ravel())[0, 1]), 6),
                            first_live_frame_train=live_t, first_live_frame_fw=live_f,
                            frames_silent_train=int((t.max(0) <= -79.9).sum()),
                            frames_silent_fw=int((c.max(0) <= -79.9).sum())))
    means = [r["mean_abs_db"] for r in res]
    maxs = [r["max_abs_db"] for r in res]
    summary = {"n_clips": len(res),
               "mean_abs_db_range": [min(means), max(means)],
               "max_abs_db_range": [min(maxs), max(maxs)],
               "corr_min": min(r["corr"] for r in res),
               "first_live_frame_train_set": sorted({r["first_live_frame_train"] for r in res}),
               "first_live_frame_fw_set": sorted({r["first_live_frame_fw"] for r in res}),
               "frames_silent_train_set": sorted({r["frames_silent_train"] for r in res}),
               "frames_silent_fw_set": sorted({r["frames_silent_fw"] for r in res}),
               "criterion": "mean|d| < 0.01 dB va max|d| < 0.5 dB cho moi clip",
               "pass": all(m < 0.01 for m in means) and all(m < 0.5 for m in maxs)}
    json.dump({"summary": summary, "per_clip": res},
              open(os.path.join(ROOT, "AUDIT_DELIVERABLES/evidence/dsp_independent_check.json"), "w"), indent=1)
    print(json.dumps(summary, indent=1))
    return 0 if summary["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
