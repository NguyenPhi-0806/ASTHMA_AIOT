#!/usr/bin/env python3
"""Calibrate nguong wheeze tren tap VAL, danh gia mot lan tren TEST.

Chay tren Colab (can TensorFlow). Khong train lai.
    FEAT=/content/calib/features.npz \
    MODEL=/content/calib/asthma_v11same_f32.tflite \
    METRICS=/content/calib/v11same_metrics.json \
    TARGET_PRECISION=0.35 python calibrate_threshold.py
"""
import json
import os

import numpy as np
import tensorflow as tf

FEAT = os.environ.get("FEAT", "/content/calib/features.npz")
MODEL = os.environ.get("MODEL", "/content/calib/asthma_v11same_f32.tflite")
METRICS = os.environ.get("METRICS", "/content/calib/v11same_metrics.json")
TARGET_PRECISION = float(os.environ.get("TARGET_PRECISION", "0.35"))
OUT = os.environ.get("OUT", "/content/calib/calibration.json")


def plat(a, b, p):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    return 1.0 / (1.0 + np.exp(-(a * z + b)))


def main():
    z = np.load(FEAT, allow_pickle=True)
    X = z["X"].astype(np.float32)[..., None]
    y, sp, src, pat = z["y"], z["split"], z["source"], z["patient"]
    metrics = json.load(open(METRICS))
    a, b = metrics["platt"]
    print(f"platt a={a:.4f} b={b:.4f}  samples={len(y)}", flush=True)

    it = tf.lite.Interpreter(model_path=MODEL)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    outs = it.get_output_details()
    print("in", inp["shape"], "out", [o["shape"] for o in outs], flush=True)

    soft = np.zeros((len(y), 3), np.float32)
    sig = np.zeros(len(y), np.float32)
    batch = 256
    for i in range(0, len(y), batch):
        chunk = X[i:i + batch]
        it.resize_tensor_input(inp["index"], list(chunk.shape))
        it.allocate_tensors()
        it.set_tensor(inp["index"], chunk)
        it.invoke()
        vals = [it.get_tensor(o["index"]) for o in outs]
        for v in vals:
            if v.shape[-1] == 3:
                soft[i:i + len(chunk)] = v.reshape(len(chunk), 3)
            else:
                sig[i:i + len(chunk)] = v.reshape(-1)
        if i % (batch * 8) == 0:
            print(f"  inferred {i + len(chunk)}/{len(y)}", flush=True)
    pw = plat(a, b, sig)

    def stats(mask, t):
        yt = y[mask]
        pred = pw[mask] >= t
        tp = int((pred & (yt == 2)).sum())
        fp = int((pred & (yt != 2)).sum())
        fn = int((~pred & (yt == 2)).sum())
        return {"recall": round(tp / max(tp + fn, 1), 4),
                "precision": round(tp / max(tp + fp, 1), 4),
                "n_flag": tp + fp, "tp": tp, "fp": fp}

    val = (sp == "val") & (src == "icbhi")
    test = (sp == "test") & (src == "icbhi")
    sweep = []
    for t in np.arange(0.05, 0.951, 0.005):
        s = stats(val, float(t))
        sweep.append({"t": round(float(t), 4), **s})
    feasible = [s for s in sweep if s["precision"] >= TARGET_PRECISION and s["recall"] > 0]
    chosen = max(feasible, key=lambda s: s["recall"]) if feasible else max(sweep, key=lambda s: s["recall"])
    print(f"\nVAL target precision>={TARGET_PRECISION}: chon T={chosen['t']} "
          f"recall={chosen['recall']} precision={chosen['precision']}", flush=True)

    report = {
        "platt": [a, b],
        "target_precision": TARGET_PRECISION,
        "chosen_threshold": chosen["t"],
        "val_at_chosen": chosen,
        "test_at_chosen": stats(test, chosen["t"]),
        "test_at_old": {f"T{t}": stats(test, t) for t in (0.1665, 0.3132)},
        "val_sweep": sweep,
    }

    # Board: softmax confusion + ten file normal bi bao nham
    bt = (sp == "test") & (src == "board")
    pred_cls = soft[bt].argmax(1)
    yt = y[bt]
    conf = {f"{int(a_)}->{int(b_)}": int(((yt == a_) & (pred_cls == b_)).sum())
            for a_ in (0, 1, 2) for b_ in (0, 1, 2) if ((yt == a_) & (pred_cls == b_)).sum()}
    bad = [{"patient": str(p), "true": int(t_), "pred": int(c_), "p_wheeze": round(float(w), 4)}
           for p, t_, c_, w in zip(pat[bt], yt, pred_cls, pw[bt]) if t_ != c_]
    report["board_test_confusion"] = conf
    report["board_test_errors"] = bad
    print("\nBOARD TEST confusion:", conf, flush=True)
    print("BOARD TEST errors:", json.dumps(bad, ensure_ascii=False), flush=True)

    # Per-patient wheeze recall tren test ICBHI
    per = {}
    for p in sorted(set(pat[test])):
        m = test & (pat == p)
        yt = y[m]
        wz = yt == 2
        if wz.sum():
            per[str(p)] = {"n_wheeze": int(wz.sum()),
                           "recall_at_chosen": round(float((pw[m][wz] >= chosen["t"]).mean()), 3)}
    report["test_patient_wheeze_recall"] = per
    worst = sorted(per.items(), key=lambda kv: kv[1]["recall_at_chosen"])[:8]
    print("\nWorst patients:", worst, flush=True)

    json.dump(report, open(OUT, "w"), indent=1)
    print(f"\nSaved {OUT}", flush=True)


if __name__ == "__main__":
    main()
