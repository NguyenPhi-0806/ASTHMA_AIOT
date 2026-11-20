#!/usr/bin/env python3
"""v12_arch_final: Sua 2 loi nho cua v12_arch va chot ban san sang nap ESP32-S3.

1. Thay Reshape trong SE block & Dual Pool bang:
   - SE: GlobalAveragePooling2D(keepdims=True) + Conv2D(1x1) + Conv2D(1x1) + Multiply
   - Dual Pool: MaxPooling2D((4, 8)) -> GlobalAveragePooling2D() (squeeze 1x1 bang MEAN)
   => 100% chi dung 11 TFLM ops da co san trong ai_tflm.cpp (0 op moi!).
2. Them MIN_EPOCHS=10 truoc khi chon checkpoint / early stop de head cough
   luon hoi tu on dinh tren moi fold (khong con loi fold 0 cough=0.0).
3. Chay kiem chung 5-fold sach + phan tang, dong thoi xuat ban final
   (asthma_v12_final_f32.tflite + v12_final_metrics.json).
"""
import json
import os
import sys
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_noise_result/features_clean_icbhi.npz")
OUT = os.environ.get("OUT", "/content/retrain/v12_final_out")
FOLDS = int(os.environ.get("FOLDS", "5"))
EPOCHS = int(os.environ.get("EPOCHS", "45"))
MIN_EPOCHS = int(os.environ.get("MIN_EPOCHS", "10"))
PATIENCE = int(os.environ.get("PATIENCE", "10"))
SEED = 42
CAP_NORMAL = 3000
BOARD_REPEAT = 2

ALLOWED_TFLM_OPS = {
    "DEPTHWISE_CONV_2D", "CONV_2D", "MEAN", "FULLY_CONNECTED", "SOFTMAX",
    "MAX_POOL_2D", "RESHAPE", "RELU", "MUL", "ADD", "LOGISTIC",
}

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_kfold_patient import stratified_patient_folds  # noqa: E402


def _plat_fit(p, lab):
    from sklearn.linear_model import LogisticRegression
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
    lr.fit(z.reshape(-1, 1), lab)
    return float(lr.coef_[0][0]), float(lr.intercept_[0])


def _plat(a, b, p):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    return 1.0 / (1.0 + np.exp(-(a * z + b)))


def _se_block_tflm(x, channels, ratio=4, reg=None):
    """SE block 100% khong dung Reshape (chi MEAN, CONV_2D, RELU, LOGISTIC, MUL)."""
    from tensorflow.keras import layers
    s = layers.GlobalAveragePooling2D(keepdims=True)(x)
    s = layers.Conv2D(max(channels // ratio, 8), 1, activation="relu", kernel_regularizer=reg)(s)
    s = layers.Conv2D(channels, 1, activation="sigmoid", kernel_regularizer=reg)(s)
    return layers.Multiply()([x, s])


def build_v12_arch_final(l2=1e-4):
    """DS-CNN v12_arch_final: 100% tuong thich 11 TFLM ops trong ai_tflm.cpp."""
    from tensorflow.keras import layers, models, regularizers
    reg = regularizers.l2(l2) if l2 > 0 else None
    inp = layers.Input(shape=(64, 129, 1), name="mel_input")

    # Stage 1: (64, 129) -> (32, 64)
    x = layers.SeparableConv2D(
        16, (3, 5), padding="same", activation="relu",
        depthwise_regularizer=reg, pointwise_regularizer=reg,
    )(inp)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D(2)(x)

    # Stage 2: (32, 64) -> (16, 32)
    x = layers.SeparableConv2D(
        32, (3, 5), padding="same", activation="relu",
        depthwise_regularizer=reg, pointwise_regularizer=reg,
    )(x)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D(2)(x)

    # Stage 3 (Res + SE): (16, 32) -> (8, 16)
    sc = layers.Conv2D(64, 1, padding="same", kernel_regularizer=reg)(x)
    sc = layers.BatchNormalization()(sc)
    y = layers.SeparableConv2D(
        64, (3, 5), padding="same", activation="relu",
        depthwise_regularizer=reg, pointwise_regularizer=reg,
    )(x)
    y = layers.BatchNormalization()(y)
    y = _se_block_tflm(y, 64, ratio=4, reg=reg)
    x = layers.Add()([sc, y])
    x = layers.ReLU()(x)
    x = layers.MaxPooling2D(2)(x)

    # Stage 4 (Res + SE): (8, 16) -> (4, 8)
    sc = layers.Conv2D(96, 1, padding="same", kernel_regularizer=reg)(x)
    sc = layers.BatchNormalization()(sc)
    y = layers.SeparableConv2D(
        96, (3, 5), padding="same", activation="relu",
        depthwise_regularizer=reg, pointwise_regularizer=reg,
    )(x)
    y = layers.BatchNormalization()(y)
    y = _se_block_tflm(y, 96, ratio=4, reg=reg)
    x = layers.Add()([sc, y])
    x = layers.ReLU()(x)
    x = layers.MaxPooling2D(2)(x)  # (4, 8, 96)

    x = layers.SpatialDropout2D(0.20)(x)

    # Dual pooling khong dung Reshape: MaxPool2D(4,8) -> GAP de squeeze (1,1,96)->(96,)
    p_avg = layers.GlobalAveragePooling2D()(x)
    p_max = layers.MaxPooling2D(pool_size=(4, 8))(x)
    p_max = layers.GlobalAveragePooling2D()(p_max)
    x = layers.Add()([p_avg, p_max])

    x = layers.Dense(128, activation="relu", kernel_regularizer=reg)(x)
    x = layers.Dropout(0.30)(x)
    return models.Model(
        inp,
        [layers.Dense(3, activation="softmax", name="output_softmax")(x),
         layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
        name="Asthma_v12_arch_final",
    )


def _spec_aug_and_jitter(x, y_oh, y_wz):
    import tensorflow as tf
    scale = tf.random.uniform([], 0.92, 1.08)
    shift = tf.random.uniform([], -0.04, 0.04)
    x = tf.clip_by_value(x * scale + shift, 0.0, 1.0)
    for _ in range(2):
        f = tf.random.uniform([], 0, 7, dtype=tf.int32)
        f0 = tf.random.uniform([], 0, 64 - f + 1, dtype=tf.int32)
        x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
        t = tf.random.uniform([], 0, 11, dtype=tf.int32)
        t0 = tf.random.uniform([], 0, 129 - t + 1, dtype=tf.int32)
        x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
    return x, (y_oh, y_wz)


def _mixup_batch(x, ys, alpha=0.25):
    import tensorflow as tf
    y_oh, y_wz = ys
    bs = tf.shape(x)[0]
    g1 = tf.random.gamma([bs], alpha)
    g2 = tf.random.gamma([bs], alpha)
    lam = g1 / (g1 + g2 + 1e-7)
    lam_x = tf.reshape(lam, [bs, 1, 1, 1])
    lam_y = tf.reshape(lam, [bs, 1])

    perm = tf.random.shuffle(tf.range(bs))
    x_m = lam_x * x + (1.0 - lam_x) * tf.gather(x, perm)
    y_oh_m = lam_y * y_oh + (1.0 - lam_y) * tf.gather(y_oh, perm)
    y_wz_m = lam * y_wz + (1.0 - lam) * tf.gather(y_wz, perm)
    return x_m, (y_oh_m, y_wz_m)


def inspect_tflite_ops(tfl_bytes):
    """Kiem tra ops that trong flatbuffer (tat XNNPACK delegate de khong co 'DELEGATE')."""
    import tensorflow as tf
    it = tf.lite.Interpreter(
        model_content=tfl_bytes,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
    )
    it.allocate_tensors()
    ops = sorted({d["op_name"] for d in it._get_ops_details()})
    unsupported = [op for op in ops if op not in ALLOWED_TFLM_OPS]
    in_shape = [int(v) for v in it.get_input_details()[0]["shape"]]
    out_shapes = [[int(v) for v in o["shape"]] for o in it.get_output_details()]
    return ops, unsupported, in_shape, out_shapes


def train_one(Xf, y, sp, src, seed_offset, label_tag, export_tflite_path=None):
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    tr, va, te = sp == "train", sp == "val", sp == "test"
    rng = np.random.default_rng(SEED + seed_offset)
    idx = np.where(tr)[0]
    for cls, target in ((2, int(1.3 * CAP_NORMAL)), (1, int(0.35 * CAP_NORMAL))):
        pool = idx[y[idx] == cls]
        if 0 < len(pool) < target:
            idx = np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])
    bord = idx[src[idx] == "board"]
    if len(bord):
        idx = np.concatenate([idx] + [rng.choice(bord, len(bord), replace=True)
                                      for _ in range(BOARD_REPEAT - 1)])
    rng.shuffle(idx)

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + seed_offset)

    model = build_v12_arch_final(l2=1e-4)
    steps_per_epoch = max(1, (len(idx) + 63) // 64)
    lr_sched = tf.keras.optimizers.schedules.CosineDecay(
        initial_learning_rate=8e-4,
        decay_steps=EPOCHS * steps_per_epoch,
        alpha=0.02,
    )
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=lr_sched),
        loss={
            "output_softmax": tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.05),
            "output_wheeze": tf.keras.losses.BinaryCrossentropy(label_smoothing=0.05),
        },
        loss_weights={"output_softmax": 1.0, "output_wheeze": 1.0},
    )

    y_oh = np.eye(3, dtype=np.float32)[y[idx]]
    y_wz = (y[idx] == 2).astype(np.float32)

    ds = tf.data.Dataset.from_tensor_slices((Xf[idx], y_oh, y_wz))
    ds = (
        ds.shuffle(4096, seed=SEED + seed_offset)
        .map(_spec_aug_and_jitter, num_parallel_calls=tf.data.AUTOTUNE)
        .batch(64)
        .map(lambda xb, ysb: _mixup_batch(xb, ysb, alpha=0.25), num_parallel_calls=tf.data.AUTOTUNE)
        .prefetch(tf.data.AUTOTUNE)
    )

    best_auc, wait, best_w, best_ep = -1.0, 0, None, 0
    m_va_ic = va & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    for ep in range(EPOCHS):
        model.fit(ds, epochs=1, verbose=0)
        pv = model.predict(Xf[m_va_ic], verbose=0)[1][:, 0]
        auc = roc_auc_score(yva_wz, pv)
        if ep + 1 < MIN_EPOCHS:
            if (ep + 1) % 5 == 0:
                print(f"  [{label_tag}] ep {ep+1:2d} (warmup): val_auc={auc:.4f}", flush=True)
            continue
        if auc > best_auc + 0.002 or best_w is None:
            best_auc, wait, best_ep = auc, 0, ep + 1
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        if (ep + 1) % 5 == 0 or wait == 0:
            print(f"  [{label_tag}] ep {ep+1:2d}: val_auc={auc:.4f} (best {best_auc:.4f} @ep{best_ep})", flush=True)
        if wait >= PATIENCE:
            print(f"  [{label_tag}] early stop at ep {ep+1} (best @ep{best_ep})", flush=True)
            break
    model.set_weights(best_w)

    pv = model.predict(Xf[m_va_ic], verbose=0)
    a_platt, b_platt = _plat_fit(pv[1][:, 0], yva_wz)

    def eval_mask(mask):
        p = model.predict(Xf[mask], verbose=0)
        pw_raw = p[1][:, 0]
        pw = _plat(a_platt, b_platt, pw_raw)
        yt = y[mask]
        res = {"n": int(mask.sum())}
        if (yt == 2).sum() and (yt != 2).sum():
            res["wheeze_auc"] = round(float(roc_auc_score((yt == 2).astype(int), pw_raw)), 4)
        for t in (0.1665, 0.3132):
            pred = pw >= t
            tp = int((pred & (yt == 2)).sum())
            fp = int((pred & (yt != 2)).sum())
            fn = int((~pred & (yt == 2)).sum())
            res[f"recall_T{t}"] = round(tp / max(tp + fn, 1), 4)
            res[f"precision_T{t}"] = round(tp / max(tp + fp, 1), 4)
            res[f"n_flag_T{t}"] = tp + fp
        for cls, nm in ((0, "normal"), (1, "cough"), (2, "wheeze")):
            mc = yt == cls
            if mc.sum():
                res[f"{nm}_recall"] = round(float((p[0][mc].argmax(1) == cls).mean()), 4)
        flag_sig = pw >= 0.3132
        flag_soft = p[0].argmax(1) == 2
        res["head_mismatch"] = int((flag_sig ^ flag_soft).sum())
        return res

    metrics = {
        "best_epoch": best_ep,
        "platt": [a_platt, b_platt],
        "val_icbhi": eval_mask(m_va_ic),
    }
    if (te & (src == "icbhi")).any():
        metrics["test_icbhi"] = eval_mask(te & (src == "icbhi"))
    if (te & (src == "board")).any():
        metrics["test_board"] = eval_mask(te & (src == "board"))
    if (te & (src == "coughvid")).any():
        metrics["test_coughvid"] = eval_mask(te & (src == "coughvid"))

    tfl_info = None
    if export_tflite_path:
        conv = tf.lite.TFLiteConverter.from_keras_model(model)
        tfl = conv.convert()
        with open(export_tflite_path, "wb") as f:
            f.write(tfl)
        ops, unsupported, in_shape, out_shapes = inspect_tflite_ops(tfl)
        tfl_info = {
            "bytes": len(tfl),
            "ops": ops,
            "unsupported_tflm_ops": unsupported,
            "in_shape": in_shape,
            "out_shapes": out_shapes,
        }
        print(f"  [{label_tag}] TFLite={len(tfl)} bytes, ops={ops}, unsupported={unsupported}", flush=True)
        if unsupported:
            raise RuntimeError(f"Unsupported TFLM ops found: {unsupported}")

    return metrics, tfl_info


def main():
    os.makedirs(OUT, exist_ok=True)
    d = np.load(BASE, allow_pickle=True)
    X, y, sp0, src, pat = d["X"], d["y"].astype(np.int64), d["split"], d["source"], d["patient"]
    if "is_noisy" in d.files:
        drop = (src == "icbhi") & d["is_noisy"].astype(bool)
        if drop.any():
            keep = ~drop
            X, y, sp0, src, pat = X[keep], y[keep], sp0[keep], src[keep], pat[keep]

    Xf = X.astype(np.float32)[..., None]
    ic = src == "icbhi"
    folds, stats = stratified_patient_folds(pat[ic], y[ic], FOLDS)
    print(f"Loaded {len(y)} samples ({int(ic.sum())} clean ICBHI), {len(stats)} patients -> {FOLDS} stratified folds", flush=True)

    # Part A: 5-fold verification
    rows = []
    tfl_info = None
    for k in range(FOLDS):
        test_p = set(folds[k])
        val_p = set(folds[(k + 1) % FOLDS])
        sp = sp0.copy()
        sp[ic] = "train"
        sp[ic & np.isin(pat, list(test_p))] = "test"
        sp[ic & np.isin(pat, list(val_p))] = "val"
        exp_path = os.path.join(OUT, "asthma_v12_arch_final_fold0_f32.tflite") if k == 0 else None
        m, ti = train_one(Xf, y, sp, src, k, f"v12_final f{k}", export_tflite_path=exp_path)
        if ti is not None:
            tfl_info = ti
        ti_m = m["test_icbhi"]
        tb_m = m["test_board"]
        row = {
            "fold": k,
            "best_epoch": m["best_epoch"],
            "n_test_sample": ti_m["n"],
            "wheeze_auc": ti_m["wheeze_auc"],
            "wheeze_recall": ti_m["wheeze_recall"],
            "normal_recall": ti_m["normal_recall"],
            "recall_T0.1665": ti_m["recall_T0.1665"],
            "precision_T0.1665": ti_m["precision_T0.1665"],
            "recall_T0.3132": ti_m["recall_T0.3132"],
            "precision_T0.3132": ti_m["precision_T0.3132"],
            "head_mismatch": ti_m["head_mismatch"],
            "board_normal_recall": tb_m["normal_recall"],
            "board_cough_recall": tb_m["cough_recall"],
            "board_false_wz_T0.1665": tb_m["n_flag_T0.1665"],
            "platt": m["platt"],
        }
        rows.append(row)
        print(f"  [FOLD {k}] {json.dumps(row)}", flush=True)

    keys = (
        "wheeze_auc", "wheeze_recall", "normal_recall",
        "recall_T0.1665", "precision_T0.1665", "recall_T0.3132", "precision_T0.3132",
        "board_normal_recall", "board_cough_recall",
    )
    agg = {}
    for k in keys:
        v = np.array([r[k] for r in rows], float)
        agg[k] = {
            "mean": round(float(v.mean()), 4),
            "std": round(float(v.std(ddof=1)), 4),
            "min": round(float(v.min()), 4),
            "max": round(float(v.max()), 4),
        }

    cv_summary = {
        "experiment": "v12_arch_final",
        "folds": FOLDS,
        "min_epochs": MIN_EPOCHS,
        "tflite": tfl_info,
        "per_fold": rows,
        "aggregate": agg,
    }
    with open(os.path.join(OUT, "v12_final_cv_summary.json"), "w") as f:
        json.dump(cv_summary, f, indent=1)
    print(f"\n>>> 5-FOLD AGGREGATE:\n{json.dumps(agg, indent=1)}", flush=True)

    # Part B: Train 1 Final Deployment Candidate (80% ICBHI train / 20% stratified val for Platt)
    print("\n================ FINAL DEPLOYMENT CANDIDATE (80/20 ICBHI) ================", flush=True)
    sp_final = sp0.copy()
    val_p_final = set(folds[0])  # 23 bn, 2241 mau, 27.0% wheeze
    sp_final[ic] = "train"
    sp_final[ic & np.isin(pat, list(val_p_final))] = "val"
    final_tfl = os.path.join(OUT, "asthma_v12_final_f32.tflite")
    final_m, final_tfl_info = train_one(
        Xf, y, sp_final, src, seed_offset=100, label_tag="v12_deploy",
        export_tflite_path=final_tfl,
    )
    final_m["tflite"] = final_tfl_info
    final_m["cv_5fold_aggregate"] = agg
    with open(os.path.join(OUT, "v12_final_metrics.json"), "w") as f:
        json.dump(final_m, f, indent=1)
    print(f"\n>>> FINAL MODEL METRICS:\n{json.dumps(final_m, indent=1)}", flush=True)
    print("\n=== DONE V12 FINAL ===", flush=True)


if __name__ == "__main__":
    main()
