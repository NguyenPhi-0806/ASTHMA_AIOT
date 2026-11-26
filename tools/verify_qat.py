#!/usr/bin/env python3
"""Ship gate for QAT INT8. Exit 0 = shippable."""
import glob
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from test_ai_model import predict_tflite_int8  # reuses dequant+temperature+argmax path

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QAT = os.path.join(ROOT, "Train_last", "models", "Asthma_3Class_QAT_Int8.tflite")
BASE = os.path.join(ROOT, "Train_last", "models", "test_results.json")
AUDIT = os.path.join(ROOT, "Train_last", "audit_wavs_patient110")


def assert_int8_io(tflite_path):
    """Fail-fast on mislabeled files: a float32 artifact must never pass the gate."""
    import numpy as np
    import tensorflow as tf
    interp = tf.lite.Interpreter(model_path=tflite_path)
    interp.allocate_tensors()
    in_dt = interp.get_input_details()[0]["dtype"]
    out_dt = interp.get_output_details()[0]["dtype"]
    assert in_dt == np.int8 and out_dt == np.int8, \
        f"not full-INT8 I/O: in={in_dt} out={out_dt} for {tflite_path}"


def report_ok(rep, base_acc):
    """Pure gate on qat_report.json content. Returns (ok, message)."""
    if "synthetic" in str(rep.get("data_source", "")).lower() or rep.get("using_synthetic"):
        return False, "synthetic QAT rejected"
    try:
        qat_acc = float(rep["test_accuracy"])
        wr = float(rep["wheeze_recall"])
    except (KeyError, TypeError, ValueError):
        return False, "qat_report missing test_accuracy/wheeze_recall"
    delta = base_acc - qat_acc
    if delta > 0.03:
        return False, f"delta {delta:+.3f} exceeds 0.03"
    if wr < 0.55:
        return False, f"wheeze_recall {wr:.3f} below 0.55"
    return True, f"delta {delta:+.3f} wheeze_recall {wr:.3f}"


def main():
    with open(BASE) as f:
        d = json.load(f)
    rep = d.get("classification_report", d)
    base_acc = float(rep.get("accuracy", d.get("test_accuracy")))
    ok = True
    # 1. size sanity: INT8 must be smaller than float32 header bundle (647KB)
    sz = os.path.getsize(QAT)
    print(f"QAT size: {sz:,} bytes")
    ok &= sz < 647_000
    # 1b. fail-fast on mislabeled non-INT8 files (a float32 artifact fits the size bound)
    try:
        assert_int8_io(QAT)
    except AssertionError as e:
        print(f"NO-SHIP: {e}")
        return 1
    # 2. smoke: every audit wav runs without crash, returns 0/1/2
    wavs = sorted(glob.glob(os.path.join(AUDIT, "*.wav")))
    assert wavs, "no audit wavs"
    for w in wavs[:8]:
        idx, conf, _ = predict_tflite_int8(QAT, w)
        print(f"{os.path.basename(w)} -> {idx} ({conf:.1f}%)")
        ok &= idx in (0, 1, 2)
    # 3. accuracy gate lives in qat_report.json (written by Colab eval on frozen test)
    with open(os.path.join(ROOT, "Train_last", "models", "qat_report.json")) as f:
        rep_q = json.load(f)
    gate_ok, gate_msg = report_ok(rep_q, base_acc)
    print(f"base={base_acc:.3f} {gate_msg}")
    ok &= gate_ok
    print("SHIP" if ok else "NO-SHIP")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
