#!/usr/bin/env python3
"""So sanh p_wheeze CUNG 38 clip: mo hinh offline vs ket qua replay qua loa tren board.

Day la so sanh quyet dinh: neu offline cao ma board ~0 thi mat mat nam o kenh am/dinh dang,
khong phai o mo hinh.
"""
import csv
import glob
import json
import os
import sys

import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
sys.path.insert(0, ROOT)
import librosa  # noqa: E402
import dsp_utils as D  # noqa: E402
from ai_edge_litert.interpreter import Interpreter  # noqa: E402

it = Interpreter(model_path=os.path.join(ROOT, "trainV9/asthma_v9_f32.tflite"))
it.allocate_tensors()
inp = it.get_input_details()[0]
o1 = next(o for o in it.get_output_details() if o["shape"][-1] == 1)
A, B = 0.7010284662246704, 0.23787225782871246


def mel(y):
    y = librosa.util.fix_length(np.asarray(y, np.float32), size=80000)
    y = librosa.util.normalize(y)
    y = D.pre_emphasis(D.apply_bandpass_filter(y), D.PRE_COEF)
    s = librosa.feature.melspectrogram(y=y, sr=16000, n_fft=1024, hop_length=625, n_mels=64,
                                       fmin=100., fmax=2000., htk=False, norm='slaney')
    db = librosa.power_to_db(s, ref=np.max, top_db=80.)
    return ((db + 80) / 80).astype(np.float32)[None, ..., None]


def plat(p):
    p = min(max(p, 1e-6), 1 - 1e-6)
    return 1 / (1 + np.exp(-(A * np.log(p / (1 - p)) + B)))


out = {}
for f in ("bin/replay_results_D20.csv", "bin/replay_results_D5_vol15.csv"):
    rows = list(csv.DictReader(open(os.path.join(ROOT, f), encoding="utf-8")))
    pairs = []
    for r in rows:
        w = os.path.join(ROOT, "replay_clips", r["file"])
        if not os.path.exists(w):
            continue
        y, _ = librosa.load(w, sr=16000, mono=True)
        it.set_tensor(inp["index"], mel(y))
        it.invoke()
        po = plat(float(it.get_tensor(o1["index"]).ravel()[0]))
        pb = float(r["p_wheeze"]) if r["p_wheeze"] else float("nan")
        q = int(r["q"]) if r["q"] else -1
        pairs.append(dict(file=r["file"], offline_p=round(float(po), 4), board_p=pb, board_q=q,
                          pcm_peak=int(r["pcm_peak"]) if r["pcm_peak"] else None))
    off = np.array([p["offline_p"] for p in pairs])
    brd = np.array([p["board_p"] for p in pairs if p["board_q"] == 0])
    out[os.path.basename(f)] = {
        "n": len(pairs),
        "offline_ge_alert": int((off >= 0.34).sum()), "offline_ge_confirm": int((off >= 0.465).sum()),
        "offline_median": round(float(np.median(off)), 4),
        "board_median_q_ok": round(float(np.median(brd)), 4),
        "board_max_q_ok": round(float(brd.max()), 4),
        "n_board_ge_alert": int((brd >= 0.34).sum()),
        "median_offline_minus_board": round(float(np.median(off) - np.median(brd)), 4)}
    json_pairs = pairs
json.dump({"summary": out, "pairs": json_pairs},
          open(os.path.join(ROOT, "AUDIT_DELIVERABLES/evidence/offline_vs_board.json"), "w"), indent=1)
print(json.dumps(out, indent=1))
