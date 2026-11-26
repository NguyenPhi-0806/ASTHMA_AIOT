#!/usr/bin/env python3
"""Xuat ban CHINH THUC v14_hflung PTQ INT8 (va PTQ INT16x8) tu du lieu day du:
  - ICBHI sach 1x + 5.000 cua so nguoi lon HF_Lung_V1 + board + CoughVID
  - MobileNetV2 KD Teacher -> Student 175.5 KB FP32 -> PTQ INT8 (82.6 KB)
  - Hieu chuan luong tu hoa bang 400 mau TRAIN phan tang (0% ro ri Val/Test)
  - Danh gia truc tiep bang tf.lite.Interpreter THAT + fit lai Platt rieng cho tung ban.
"""
import gc
import json
import os
import sys
import time
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_noise_result/features_clean_icbhi.npz")
HFLUNG_DIR = os.environ.get("HFLUNG_DIR", "/content/hflung")
OUT = os.environ.get("OUT", "/content/retrain/v14_int8_out")
MAX_HF_PER_CLASS = int(os.environ.get("MAX_HF_PER_CLASS", "2500"))
SEED = 42

ALLOWED_TFLM_OPS_Q = {
    "DEPTHWISE_CONV_2D", "CONV_2D", "MEAN", "FULLY_CONNECTED", "SOFTMAX",
    "MAX_POOL_2D", "RESHAPE", "RELU", "MUL", "ADD", "LOGISTIC",
    "QUANTIZE", "DEQUANTIZE",
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from train_kfold_patient import stratified_patient_folds  # noqa: E402
from train_v12_final import build_v12_arch_final, _plat_fit, _plat  # noqa: E402
from train_v13_m1_kd import (  # noqa: E402
    compute_patient_weights,
    make_3ch_features,
    train_teacher_and_soft_targets,
    _spec_aug_jitter_w,
    _mixup_batch_w,
)
from train_v14_hflung import extract_hflung_features  # noqa: E402


def make_rep_dataset(Xf, y, sp, src):
    """400 mau TRAIN phan tang phu du mien ICBHI + HF_Lung + Board + CoughVID (0% ro ri Val/Test)."""
    rng = np.random.default_rng(SEED + 100)
    tr = sp == "train"
    buckets = [
        (tr & (y == 0) & (src == "icbhi"), 100),
        (tr & (y == 0) & (src == "hflung"), 60),
        (tr & (y == 0) & (src == "board"), 40),
        (tr & (y == 1), 100),
        (tr & (y == 2) & (src == "icbhi"), 60),
        (tr & (y == 2) & (src == "hflung"), 40),
    ]
    chosen = []
    for mask, take in buckets:
        pool = np.where(mask)[0]
        if len(pool):
            chosen.append(rng.choice(pool, min(take, len(pool)), replace=False))
    idx = np.concatenate(chosen)
    rng.shuffle(idx)
    samples = Xf[idx].astype(np.float32)

    def rep_gen():
        for i in range(len(samples)):
            yield [samples[i:i + 1]]

    return rep_gen, len(samples)


def eval_tflite(tfl_bytes, Xf, y, sp, src, name):
    """Danh gia truc tiep bang tf.lite.Interpreter (tat delegate) + fit Platt rieng tren val_icbhi."""
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    it = tf.lite.Interpreter(
        model_content=tfl_bytes,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
    )
    it.allocate_tensors()
    ops = sorted({d["op_name"] for d in it._get_ops_details()})
    unsupported = [op for op in ops if op not in ALLOWED_TFLM_OPS_Q]

    in_det = it.get_input_details()[0]
    outs = it.get_output_details()
    idx_soft = next(o["index"] for o in outs if o["shape"][-1] == 3)
    idx_wz = next(o["index"] for o in outs if o["shape"][-1] == 1)

    def pred(mask):
        Xm = Xf[mask].astype(np.float32)
        p3 = np.zeros((len(Xm), 3), dtype=np.float32)
        pw = np.zeros(len(Xm), dtype=np.float32)
        for i in range(len(Xm)):
            it.set_tensor(in_det["index"], Xm[i:i + 1])
            it.invoke()
            p3[i] = it.get_tensor(idx_soft)[0]
            pw[i] = it.get_tensor(idx_wz)[0, 0]
        return p3, pw

    m_va = (sp == "val") & (src == "icbhi")
    m_bd = (sp == "test") & (src == "board")
    m_cv = (sp == "test") & (src == "coughvid")

    p3_va, pw_va_raw = pred(m_va)
    yv = y[m_va]
    a_p, b_p = _plat_fit(pw_va_raw, (yv == 2).astype(int))
    pw_va = _plat(a_p, b_p, pw_va_raw)

    val_scores = {}
    for t in (0.1665, 0.3132):
        pr = pw_va >= t
        tp = int((pr & (yv == 2)).sum())
        fp = int((pr & (yv != 2)).sum())
        fn = int((~pr & (yv == 2)).sum())
        val_scores[f"recall_T{t}"] = round(tp / max(tp + fn, 1), 4)
        val_scores[f"precision_T{t}"] = round(tp / max(tp + fp, 1), 4)

    p3_bd, pw_bd_raw = pred(m_bd)
    yb = y[m_bd]
    pw_bd = _plat(a_p, b_p, pw_bd_raw)

    p3_cv, _ = pred(m_cv)
    yc = y[m_cv]

    out = {
        "name": name,
        "bytes": len(tfl_bytes),
        "kb": round(len(tfl_bytes) / 1024.0, 1),
        "ops": ops,
        "unsupported_tflm_ops": unsupported,
        "platt": [round(a_p, 6), round(b_p, 6)],
        "val_icbhi": {
            "n": int(m_va.sum()),
            "wheeze_auc": round(float(roc_auc_score((yv == 2).astype(int), pw_va_raw)), 4),
            "normal_recall": round(float((p3_va[yv == 0].argmax(1) == 0).mean()), 4),
            "wheeze_recall": round(float((p3_va[yv == 2].argmax(1) == 2).mean()), 4),
            **val_scores,
            "head_mismatch": int(((pw_va >= 0.3132) ^ (p3_va.argmax(1) == 2)).sum()),
        },
        "test_board": {
            "n": int(m_bd.sum()),
            "normal_recall": round(float((p3_bd[yb == 0].argmax(1) == 0).mean()), 4),
            "cough_recall": round(float((p3_bd[yb == 1].argmax(1) == 1).mean()), 4),
            "n_flag_T0.1665": int((pw_bd >= 0.1665).sum()),
            "n_flag_T0.3132": int((pw_bd >= 0.3132).sum()),
            "head_mismatch": int(((pw_bd >= 0.3132) ^ (p3_bd.argmax(1) == 2)).sum()),
        },
        "test_coughvid": {
            "n": int(m_cv.sum()),
            "cough_recall": round(float((p3_cv[yc == 1].argmax(1) == 1).mean()), 4),
        },
    }
    print(
        f"  [{name:11s}] {out['kb']:5.1f} KB | val_AUC={out['val_icbhi']['wheeze_auc']:.4f} | "
        f"NormR={out['val_icbhi']['normal_recall']:.4f} | Prec31={out['val_icbhi']['precision_T0.3132']:.4f} | "
        f"BdCough={out['test_board']['cough_recall']:.4f} BdFlag31={out['test_board']['n_flag_T0.3132']} | "
        f"Platt=({a_p:.4f},{b_p:.4f}) | unsup={unsupported}",
        flush=True,
    )
    return out


def main():
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    os.makedirs(OUT, exist_ok=True)
    d = np.load(BASE, allow_pickle=True)
    X0, y0, sp0, src0, pat0 = (
        d["X"], d["y"].astype(np.int64), d["split"], d["source"], d["patient"]
    )
    if "is_noisy" in d.files:
        keep = ~((src0 == "icbhi") & d["is_noisy"].astype(bool))
        X0, y0, sp0, src0, pat0 = X0[keep], y0[keep], sp0[keep], src0[keep], pat0[keep]

    hf_cache = os.path.join(OUT, "hflung_features.npz")
    if os.path.exists(hf_cache):
        z = np.load(hf_cache, allow_pickle=True)
        Xh, yh, path_h = z["X"], z["y"].astype(np.int64), z["patient"]
    else:
        Xh, yh, path_h = extract_hflung_features(HFLUNG_DIR, MAX_HF_PER_CLASS)
        np.savez_compressed(hf_cache, X=Xh, y=yh, patient=path_h)

    X = np.concatenate([X0, Xh], axis=0)
    y = np.concatenate([y0, yh], axis=0)
    sp_base = np.concatenate([sp0, np.full(len(yh), "train", dtype=object)], axis=0)
    src = np.concatenate([src0, np.full(len(yh), "hflung", dtype=object)], axis=0)
    pat = np.concatenate([pat0, path_h], axis=0)
    del X0, Xh
    gc.collect()

    ic = src == "icbhi"
    folds, _ = stratified_patient_folds(pat[ic], y[ic], 5)
    sp = sp_base.copy()
    sp[ic] = "train"
    sp[ic & np.isin(pat, list(set(folds[0])))] = "val"
    print(f"Total={len(y)} (ICBHI={int(ic.sum())}, HFLung={int((src=='hflung').sum())})", flush=True)

    print("=== 1. Train Teacher MobileNetV2 (v14_hflung final 80/20) ===", flush=True)
    X3 = make_3ch_features(X)
    soft_p3, soft_pw, _ = train_teacher_and_soft_targets(X3, y, sp, src, pat, 100, "hf_final_q")
    del X3
    gc.collect()

    print("=== 2. Train Student v14_hflung (175.5 KB FP32) ===", flush=True)
    Xf = X.astype(np.float32)[..., None]
    tr, va = sp == "train", sp == "val"
    rng = np.random.default_rng(SEED + 100)
    idx = np.where(tr)[0]
    for cls, target in ((2, 3900), (1, 1050)):
        pool = idx[y[idx] == cls]
        if 0 < len(pool) < target:
            idx = np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])
    bord = idx[src[idx] == "board"]
    if len(bord):
        idx = np.concatenate([idx, rng.choice(bord, len(bord), replace=True)])
    rng.shuffle(idx)
    sw = compute_patient_weights(idx, pat, src)

    y_oh = 0.60 * np.eye(3, dtype=np.float32)[y[idx]] + 0.40 * soft_p3[idx]
    y_wz = 0.60 * (y[idx] == 2).astype(np.float32) + 0.40 * soft_pw[idx]

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + 100)
    model = build_v12_arch_final(l2=1e-4)
    steps = max(1, (len(idx) + 63) // 64)
    lr = tf.keras.optimizers.schedules.CosineDecay(8e-4, 45 * steps, alpha=0.02)

    def focal_bce(y_true, y_pred):
        y_pred = tf.clip_by_value(y_pred, 1e-6, 1.0 - 1e-6)
        bce = -(y_true * tf.math.log(y_pred) + (1.0 - y_true) * tf.math.log(1.0 - y_pred))
        pt = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
        return tf.pow(1.0 - pt, 1.5) * bce

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=lr),
        loss={"output_softmax": tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.03),
              "output_wheeze": focal_bce},
        loss_weights={"output_softmax": 1.0, "output_wheeze": 1.5},
    )
    ds = tf.data.Dataset.from_tensor_slices((Xf[idx], (y_oh, y_wz), (sw, sw)))
    ds = (ds.shuffle(4096, seed=SEED + 100)
          .map(_spec_aug_jitter_w, num_parallel_calls=tf.data.AUTOTUNE)
          .batch(64)
          .map(lambda xb, ysb, wsb: _mixup_batch_w(xb, ysb, wsb, alpha=0.25), num_parallel_calls=tf.data.AUTOTUNE)
          .prefetch(tf.data.AUTOTUNE))

    m_va_ic = va & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    best_score, wait, best_w = -1.0, 0, None
    for ep in range(45):
        model.fit(ds, epochs=1, verbose=0)
        p3, pw = model.predict(Xf[m_va_ic], verbose=0)
        auc = roc_auc_score(yva_wz, pw[:, 0])
        pred3 = p3.argmax(1)
        bal = 0.5 * (float((pred3[y[m_va_ic] == 0] == 0).mean()) + float((pred3[y[m_va_ic] == 2] == 2).mean()))
        score = 0.70 * auc + 0.30 * bal
        if ep + 1 < 10:
            continue
        if score > best_score + 0.002 or best_w is None:
            best_score, wait = score, 0
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        if wait >= 10:
            break
    model.set_weights(best_w)

    rep_gen, n_rep = make_rep_dataset(Xf, y, sp, src)
    print(f"=== 3. Convert FP32, PTQ INT8, PTQ INT16x8 (rep={n_rep} mau train) ===", flush=True)

    c_fp = tf.lite.TFLiteConverter.from_keras_model(model)
    b_fp32 = c_fp.convert()

    c_i8 = tf.lite.TFLiteConverter.from_keras_model(model)
    c_i8.optimizations = [tf.lite.Optimize.DEFAULT]
    c_i8.representative_dataset = rep_gen
    c_i8.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    c_i8.inference_input_type = tf.float32
    c_i8.inference_output_type = tf.float32
    b_int8 = c_i8.convert()

    c_16 = tf.lite.TFLiteConverter.from_keras_model(model)
    c_16.optimizations = [tf.lite.Optimize.DEFAULT]
    c_16.representative_dataset = rep_gen
    c_16.target_spec.supported_ops = [
        tf.lite.OpsSet.EXPERIMENTAL_TFLITE_BUILTINS_ACTIVATIONS_INT16_WEIGHTS_INT8
    ]
    c_16.inference_input_type = tf.float32
    c_16.inference_output_type = tf.float32
    b_16x8 = c_16.convert()

    print("=== 4. Verify bang tf.lite.Interpreter THAT ===", flush=True)
    artifacts = {
        "fp32": ("asthma_v14_hflung_fp32_check.tflite", b_fp32),
        "ptq_int8": ("asthma_v14_hflung_ptq_int8.tflite", b_int8),
        "ptq_int16x8": ("asthma_v14_hflung_ptq_int16x8.tflite", b_16x8),
    }
    summary = {"n_rep_calib": n_rep, "hf_lung_samples": int((src == "hflung").sum()), "variants": {}}
    fp_auc = None
    for tag, (fname, blob) in artifacts.items():
        open(os.path.join(OUT, fname), "wb").write(blob)
        res = eval_tflite(blob, Xf, y, sp, src, tag)
        if tag == "fp32":
            fp_auc = res["val_icbhi"]["wheeze_auc"]
            res["delta_val_auc_vs_fp32"] = 0.0
        else:
            res["delta_val_auc_vs_fp32"] = round(res["val_icbhi"]["wheeze_auc"] - fp_auc, 4)
        summary["variants"][tag] = res

    json.dump(summary, open(os.path.join(OUT, "v14_hflung_int8_metrics.json"), "w"), indent=1)
    print("DONE_V14_HFLUNG_INT8", flush=True)


if __name__ == "__main__":
    main()
