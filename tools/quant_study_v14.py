#!/usr/bin/env python3
"""Khao sat luong tu hoa co he thong cho kien truc v14 (175.5 KB):
  1. FP32 (baseline chuan)
  2. PTQ INT8 (trong so INT8 + kich hoat INT8, hieu chuan bang 300 mau train phan tang)
  3. PTQ INT16x8 (trong so INT8 + kich hoat INT16 — toi uu cho pho am thanh)
  4. QAT INT8 (fine-tune nhan biet luong tu hoa STE fake-quant -> convert INT8 sach)

Danh gia truc tiep bang tf.lite.Interpreter THAT (khong mo phong Keras) tren:
  - 2.241 cua so ICBHI sach (23 benh nhan tach biet)
  - 69 mau board ESP32-S3 + 99 mau CoughVID
  - Do dung luong (.tflite bytes), danh sach TFLM ops, va thoi gian suy luan CPU.
"""
import gc
import json
import os
import sys
import time
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_noise_result/features_clean_icbhi.npz")
OUT = os.environ.get("OUT", "/content/retrain/quant_out")
SEED = 42

# 11 ops float + 2 ops quant/dequant da co san trong ai_tflm.cpp
ALLOWED_TFLM_OPS_Q = {
    "DEPTHWISE_CONV_2D", "CONV_2D", "MEAN", "FULLY_CONNECTED", "SOFTMAX",
    "MAX_POOL_2D", "RESHAPE", "RELU", "MUL", "ADD", "LOGISTIC",
    "QUANTIZE", "DEQUANTIZE",
}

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


def make_rep_dataset(Xf_tr, y_tr, per_class=100):
    """Tap dai dien phan tang 300 mau (100 Normal + 100 Cough + 100 Wheeze) CHI tu tap TRAIN."""
    rng = np.random.default_rng(SEED)
    chosen = []
    for cls in (0, 1, 2):
        pool = np.where(y_tr == cls)[0]
        if len(pool):
            take = min(per_class, len(pool))
            chosen.append(rng.choice(pool, take, replace=False))
    idx = np.concatenate(chosen)
    rng.shuffle(idx)
    samples = Xf_tr[idx].astype(np.float32)

    def rep_gen():
        for i in range(len(samples)):
            yield [samples[i:i + 1]]

    return rep_gen, len(samples)


def convert_variants(model, rep_gen, tag_prefix):
    """Chuyen Keras model sang FP32, PTQ INT8, PTQ INT16x8."""
    import tensorflow as tf
    out = {}

    if tag_prefix == "base":
        # 1) FP32
        c_fp = tf.lite.TFLiteConverter.from_keras_model(model)
        out["fp32"] = c_fp.convert()

        # 2) PTQ INT8 (trong so & kich hoat INT8; bien float32 de tuong thich 2 dau ra Platt)
        c_i8 = tf.lite.TFLiteConverter.from_keras_model(model)
        c_i8.optimizations = [tf.lite.Optimize.DEFAULT]
        c_i8.representative_dataset = rep_gen
        c_i8.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        c_i8.inference_input_type = tf.float32
        c_i8.inference_output_type = tf.float32
        out["ptq_int8"] = c_i8.convert()

        # 3) PTQ INT16x8 (trong so INT8 + kich hoat INT16)
        c_16 = tf.lite.TFLiteConverter.from_keras_model(model)
        c_16.optimizations = [tf.lite.Optimize.DEFAULT]
        c_16.representative_dataset = rep_gen
        c_16.target_spec.supported_ops = [
            tf.lite.OpsSet.EXPERIMENTAL_TFLITE_BUILTINS_ACTIVATIONS_INT16_WEIGHTS_INT8
        ]
        c_16.inference_input_type = tf.float32
        c_16.inference_output_type = tf.float32
        try:
            out["ptq_int16x8"] = c_16.convert()
            print("  [PTQ INT16x8] Pure INT16x8 conversion OK", flush=True)
        except Exception as exc:
            print(f"  [PTQ INT16x8] Pure failed ({exc}), retrying with TFLITE_BUILTINS fallback...", flush=True)
            c_16 = tf.lite.TFLiteConverter.from_keras_model(model)
            c_16.optimizations = [tf.lite.Optimize.DEFAULT]
            c_16.representative_dataset = rep_gen
            c_16.target_spec.supported_ops = [
                tf.lite.OpsSet.EXPERIMENTAL_TFLITE_BUILTINS_ACTIVATIONS_INT16_WEIGHTS_INT8,
                tf.lite.OpsSet.TFLITE_BUILTINS,
            ]
            c_16.inference_input_type = tf.float32
            c_16.inference_output_type = tf.float32
            out["ptq_int16x8"] = c_16.convert()
    else:
        # QAT INT8 -> convert cung duong INT8
        c_q = tf.lite.TFLiteConverter.from_keras_model(model)
        c_q.optimizations = [tf.lite.Optimize.DEFAULT]
        c_q.representative_dataset = rep_gen
        c_q.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
        c_q.inference_input_type = tf.float32
        c_q.inference_output_type = tf.float32
        out["qat_int8"] = c_q.convert()

    return out


def eval_tflite(tfl_bytes, Xf, y, sp, src, platt_fp32=None, name="model"):
    """Danh gia TRUC TIEP bang tf.lite.Interpreter (tat XNNPACK delegate de dem dung op TFLM)."""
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

    def predict_mask(mask):
        Xm = Xf[mask].astype(np.float32)
        p3 = np.zeros((len(Xm), 3), dtype=np.float32)
        pw = np.zeros(len(Xm), dtype=np.float32)
        t0 = time.perf_counter()
        for i in range(len(Xm)):
            it.set_tensor(in_det["index"], Xm[i:i + 1])
            it.invoke()
            p3[i] = it.get_tensor(idx_soft)[0]
            pw[i] = it.get_tensor(idx_wz)[0, 0]
        dt_ms = 1000.0 * (time.perf_counter() - t0) / max(len(Xm), 1)
        return p3, pw, dt_ms

    m_va = (sp == "val") & (src == "icbhi")
    m_te = (sp == "test") & (src == "icbhi")
    m_bd = (sp == "test") & (src == "board")
    m_cv = (sp == "test") & (src == "coughvid")

    # Fit Platt rieng tren val cua chinh ban tflite (va luu)
    p3_va, pw_va, _ = predict_mask(m_va)
    a_p, b_p = _plat_fit(pw_va, (y[m_va] == 2).astype(int))
    if platt_fp32 is not None:
        a_use, b_use = platt_fp32
    else:
        a_use, b_use = a_p, b_p

    p3_te, pw_te_raw, ms_per_sample = predict_mask(m_te)
    pw_te = _plat(a_use, b_use, pw_te_raw)
    pw_te_self = _plat(a_p, b_p, pw_te_raw)
    yt = y[m_te]

    def score_ic(pw_cal):
        res = {}
        for t in (0.1665, 0.3132):
            pred = pw_cal >= t
            tp = int((pred & (yt == 2)).sum())
            fp = int((pred & (yt != 2)).sum())
            fn = int((~pred & (yt == 2)).sum())
            res[f"recall_T{t}"] = round(tp / max(tp + fn, 1), 4)
            res[f"precision_T{t}"] = round(tp / max(tp + fp, 1), 4)
        return res

    # Board & CoughVID
    p3_bd, pw_bd_raw, _ = predict_mask(m_bd)
    yb = y[m_bd]
    pw_bd = _plat(a_use, b_use, pw_bd_raw)

    p3_cv, pw_cv_raw, _ = predict_mask(m_cv)
    yc = y[m_cv]

    out = {
        "name": name,
        "bytes": len(tfl_bytes),
        "kb": round(len(tfl_bytes) / 1024.0, 1),
        "cpu_ms_per_sample": round(ms_per_sample, 2),
        "ops": ops,
        "unsupported_tflm_ops": unsupported,
        "platt_self": [a_p, b_p],
        "test_icbhi": {
            "n": int(m_te.sum()),
            "wheeze_auc": round(float(roc_auc_score((yt == 2).astype(int), pw_te_raw)), 4),
            "normal_recall": round(float((p3_te[yt == 0].argmax(1) == 0).mean()), 4),
            "wheeze_recall": round(float((p3_te[yt == 2].argmax(1) == 2).mean()), 4),
            **score_ic(pw_te),
            "head_mismatch": int(((pw_te >= 0.3132) ^ (p3_te.argmax(1) == 2)).sum()),
        },
        "test_icbhi_self_platt": {
            **score_ic(pw_te_self),
            "head_mismatch": int(((pw_te_self >= 0.3132) ^ (p3_te.argmax(1) == 2)).sum()),
        },
        "test_board": {
            "n": int(m_bd.sum()),
            "normal_recall": round(float((p3_bd[yb == 0].argmax(1) == 0).mean()), 4),
            "cough_recall": round(float((p3_bd[yb == 1].argmax(1) == 1).mean()), 4),
            "n_flag_T0.1665": int((pw_bd >= 0.1665).sum()),
            "n_flag_T0.3132": int((pw_bd >= 0.3132).sum()),
        },
        "test_coughvid": {
            "n": int(m_cv.sum()),
            "cough_recall": round(float((p3_cv[yc == 1].argmax(1) == 1).mean()), 4),
        },
    }
    print(
        f"  [{name:11s}] {out['kb']:5.1f} KB | {out['cpu_ms_per_sample']:5.2f} ms | "
        f"AUC={out['test_icbhi']['wheeze_auc']:.4f} | NormR={out['test_icbhi']['normal_recall']:.4f} | "
        f"Prec31={out['test_icbhi']['precision_T0.3132']:.4f} | BdCough={out['test_board']['cough_recall']:.4f} | "
        f"unsup={unsupported}",
        flush=True,
    )
    return out


def qat_finetune_ste(base_model, Xf, y, sp, src, pat, soft_p3, soft_pw, epochs=10):
    """Fine-tune QAT INT8 tuong thich Keras 3 bang STE Fake-Quantization (per-tensor weight + input noise).
    Sau khi fine-tune xong, trong so nam gon trong dai luong tu hoa INT8 ma KHONG chen op la vao graph."""
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    tr, va = sp == "train", sp == "val"
    rng = np.random.default_rng(SEED + 77)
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

    qat_model = build_v12_arch_final(l2=1e-4)
    qat_model.set_weights(base_model.get_weights())

    opt = tf.keras.optimizers.Adam(learning_rate=1.2e-4)
    cce = tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.03, reduction="none")

    def focal_bce(y_true, y_pred):
        y_pred = tf.clip_by_value(y_pred, 1e-6, 1.0 - 1e-6)
        bce = -(y_true * tf.math.log(y_pred) + (1.0 - y_true) * tf.math.log(1.0 - y_pred))
        pt = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
        return tf.pow(1.0 - pt, 1.5) * bce

    # STE fake-quantize tren input & kernel weights trong moi step fine-tune
    kernel_vars = [v for v in qat_model.trainable_variables if "kernel" in v.name]

    @tf.function
    def qat_step(xb, yob, ywb, wb):
        # Fake-quant input ve 8-bit [0, 1]
        xq = tf.quantization.fake_quant_with_min_max_args(xb, min=0.0, max=1.0, num_bits=8)
        # Luu ban goc, ap fake-quant 8-bit cho kernel (per-tensor symmetric) trong forward
        orig_vals = [tf.identity(v) for v in kernel_vars]
        for v in kernel_vars:
            mx = tf.maximum(tf.reduce_max(tf.abs(v)), 1e-5)
            v.assign(tf.quantization.fake_quant_with_min_max_vars(v, -mx, mx, num_bits=8, narrow_range=True))
        with tf.GradientTape() as tape:
            p3, pw = qat_model(xq, training=True)
            l_soft = tf.reduce_mean(cce(yob, p3) * wb)
            l_wz = tf.reduce_mean(focal_bce(ywb, pw[:, 0]) * wb)
            reg_loss = tf.add_n(qat_model.losses) if qat_model.losses else 0.0
            loss = l_soft + 1.5 * l_wz + reg_loss
        grads = tape.gradient(loss, qat_model.trainable_variables)
        # Khoi phuc gia tri float truoc khi cap nhat gradient (chuan STE!)
        with tf.control_dependencies([g for g in grads if g is not None]):
            restore_ops = [v.assign(ov) for v, ov in zip(kernel_vars, orig_vals)]
        with tf.control_dependencies(restore_ops):
            opt.apply_gradients(zip(grads, qat_model.trainable_variables))
        return loss

    ds = tf.data.Dataset.from_tensor_slices((Xf[idx], (y_oh, y_wz), (sw, sw)))
    ds = (ds.shuffle(4096, seed=SEED + 77)
          .map(_spec_aug_jitter_w, num_parallel_calls=tf.data.AUTOTUNE)
          .batch(64)
          .map(lambda xb, ysb, wsb: _mixup_batch_w(xb, ysb, wsb, alpha=0.20), num_parallel_calls=tf.data.AUTOTUNE)
          .prefetch(tf.data.AUTOTUNE))

    m_va_ic = va & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    best_score, best_w = -1.0, [w.copy() for w in qat_model.get_weights()]

    for ep in range(epochs):
        for xb, (yob, ywb), (wb, _) in ds:
            qat_step(xb, yob, ywb, wb)
        p3, pw = qat_model.predict(Xf[m_va_ic], verbose=0)
        auc = roc_auc_score(yva_wz, pw[:, 0])
        pred3 = p3.argmax(1)
        bal = 0.5 * (float((pred3[y[m_va_ic] == 0] == 0).mean()) + float((pred3[y[m_va_ic] == 2] == 2).mean()))
        score = 0.70 * auc + 0.30 * bal
        print(f"  [QAT ep {ep+1:2d}/{epochs}] val_auc={auc:.4f} bal={bal:.4f} score={score:.4f}", flush=True)
        if score > best_score:
            best_score = score
            best_w = [w.copy() for w in qat_model.get_weights()]
    qat_model.set_weights(best_w)
    return qat_model


def main():
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    os.makedirs(OUT, exist_ok=True)
    d = np.load(BASE, allow_pickle=True)
    X, y, sp0, src, pat = d["X"], d["y"].astype(np.int64), d["split"], d["source"], d["patient"]
    if "is_noisy" in d.files:
        keep = ~((src == "icbhi") & d["is_noisy"].astype(bool))
        X, y, sp0, src, pat = X[keep], y[keep], sp0[keep], src[keep], pat[keep]

    ic = src == "icbhi"
    folds, _ = stratified_patient_folds(pat[ic], y[ic], 5)
    # Dung fold 0 lam test (23 bn / 2241 mau), fold 1 lam val (24 bn / 2238 mau), fold 2+3+4 lam train
    sp = sp0.copy()
    sp[ic] = "train"
    sp[ic & np.isin(pat, list(set(folds[0])))] = "test"
    sp[ic & np.isin(pat, list(set(folds[1])))] = "val"

    print("=== 1. Train Teacher MobileNetV2 (train-only) ===", flush=True)
    X3 = make_3ch_features(X)
    soft_p3, soft_pw, t_auc = train_teacher_and_soft_targets(X3, y, sp, src, pat, 0, "quant_f0")
    del X3
    gc.collect()

    print("=== 2. Train FP32 Student (kien truc v14 175.5 KB) ===", flush=True)
    Xf = X.astype(np.float32)[..., None]
    tr, va = sp == "train", sp == "val"
    rng = np.random.default_rng(SEED)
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
    tf.keras.utils.set_random_seed(SEED)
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
    ds = (ds.shuffle(4096, seed=SEED)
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

    rep_gen, n_rep = make_rep_dataset(Xf[tr], y[tr], per_class=100)
    print(f"=== 3. Convert FP32, PTQ INT8, PTQ INT16x8 (rep={n_rep} mau train) ===", flush=True)
    tfls = convert_variants(model, rep_gen, "base")

    print("=== 4. Fine-tune QAT INT8 (STE fake-quant 10 epoch) ===", flush=True)
    qat_model = qat_finetune_ste(model, Xf, y, sp, src, pat, soft_p3, soft_pw, epochs=10)
    tfls.update(convert_variants(qat_model, rep_gen, "qat"))

    print("=== 5. Danh gia truc tiep ca 4 ban bang tf.lite.Interpreter ===", flush=True)
    results = {"teacher_auc_fold0": t_auc, "n_rep_calib": n_rep, "variants": {}}
    fp_platt = None
    fp_auc = None
    for name in ("fp32", "ptq_int8", "ptq_int16x8", "qat_int8"):
        b = tfls[name]
        open(os.path.join(OUT, f"asthma_v14_{name}.tflite"), "wb").write(b)
        res = eval_tflite(b, Xf, y, sp, src, platt_fp32=fp_platt, name=name)
        if name == "fp32":
            fp_platt = res["platt_self"]
            fp_auc = res["test_icbhi"]["wheeze_auc"]
            res["delta_auc_vs_fp32"] = 0.0
        else:
            res["delta_auc_vs_fp32"] = round(res["test_icbhi"]["wheeze_auc"] - fp_auc, 4)
        results["variants"][name] = res

    json.dump(results, open(os.path.join(OUT, "quant_study_summary.json"), "w"), indent=1)
    print("\n=== DONE QUANTIZATION STUDY ===", flush=True)


if __name__ == "__main__":
    main()
