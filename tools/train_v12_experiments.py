#!/usr/bin/env python3
"""Huong 2: Cai thien thuat toan tren 5-fold ICBHI sach + phan tang.

So sanh truc tiep voi baseline 5-fold sach (AUC 0.6932 +/- 0.0781):
  - exp1 (v12_reg):  Giu nguyen kien truc DS-CNN, nang cap cong thuc train
                     (Mixup + gain jitter + L2 weight decay + Cosine LR).
  - exp2 (v12_arch): Kien truc toi uu cho wheeze (kernel 3x5 doc truc thoi gian
                     + Squeeze-and-Excitation + Residual + Dual Avg+Max Pool),
                     100% chi dung 11 TFLM ops da co san trong ai_tflm.cpp!

Chay tren Colab:
    BASE=/content/retrain/features_clean_icbhi.npz OUT=/content/retrain/v12_out \
    python tools/train_v12_experiments.py
"""
import json
import os
import sys
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/features_clean_icbhi.npz")
OUT = os.environ.get("OUT", "/content/retrain/v12_out")
FOLDS = int(os.environ.get("FOLDS", "5"))
EPOCHS = int(os.environ.get("EPOCHS", "45"))
PATIENCE = int(os.environ.get("PATIENCE", "10"))
SEED = 42
CAP_NORMAL = 3000
BOARD_REPEAT = 2

# 11 ops da dang ky san trong ASTHMA_AIOT/firmware/main/ai_tflm.cpp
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


def build_baseline_dscnn(l2=1e-4):
    """Kien truc DS-CNN goc (104 KB) + L2 regularization."""
    from tensorflow.keras import layers, models, regularizers
    reg = regularizers.l2(l2) if l2 > 0 else None
    inp = layers.Input(shape=(64, 129, 1), name="mel_input")
    x = inp
    for f in (16, 32, 64, 96):
        x = layers.SeparableConv2D(
            f, 3, padding="same", activation="relu",
            depthwise_regularizer=reg, pointwise_regularizer=reg,
        )(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D(2)(x)
    x = layers.SpatialDropout2D(0.15)(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(128, activation="relu", kernel_regularizer=reg)(x)
    x = layers.Dropout(0.30)(x)
    return models.Model(
        inp,
        [layers.Dense(3, activation="softmax", name="output_softmax")(x),
         layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
        name="Asthma_v12_reg",
    )


def _se_block(x, channels, ratio=4, reg=None):
    """Squeeze-and-Excitation: chi dung Mean, Dense, Relu, Sigmoid, Reshape, Mul."""
    from tensorflow.keras import layers
    s = layers.GlobalAveragePooling2D()(x)
    s = layers.Dense(max(channels // ratio, 8), activation="relu", kernel_regularizer=reg)(s)
    s = layers.Dense(channels, activation="sigmoid", kernel_regularizer=reg)(s)
    s = layers.Reshape((1, 1, channels))(s)
    return layers.Multiply()([x, s])


def build_wheeze_arch(l2=1e-4):
    """DS-CNN toi uu cho wheeze (100% tuong thich 11 TFLM ops trong ai_tflm.cpp):
    - Kernel (3, 5) bat vach ngang keo dai theo thoi gian cua wheeze
    - SE channel attention o tang 3 & 4
    - Residual skip o tang 3 & 4
    - Dual pooling (GlobalAveragePooling2D + MaxPool2D(4,8) -> Add) de wheeze ngan
      0.5-1s khong bi pha loang boi 4s tho binh thuong.
    """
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
    y = _se_block(y, 64, ratio=4, reg=reg)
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
    y = _se_block(y, 96, ratio=4, reg=reg)
    x = layers.Add()([sc, y])
    x = layers.ReLU()(x)
    x = layers.MaxPooling2D(2)(x)  # shape: (4, 8, 96)

    x = layers.SpatialDropout2D(0.20)(x)

    # Dual pooling: AVG + MAX (chi dung Mean, MaxPool2D, Reshape, Add)
    p_avg = layers.GlobalAveragePooling2D()(x)
    p_max = layers.MaxPooling2D(pool_size=(4, 8))(x)
    p_max = layers.Reshape((96,))(p_max)
    x = layers.Add()([p_avg, p_max])

    x = layers.Dense(128, activation="relu", kernel_regularizer=reg)(x)
    x = layers.Dropout(0.30)(x)
    return models.Model(
        inp,
        [layers.Dense(3, activation="softmax", name="output_softmax")(x),
         layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
        name="Asthma_v12_arch",
    )


def _spec_aug_and_jitter(x, y_oh, y_wz):
    """SpecAugment + gain/offset jitter mo phong lech gain mic."""
    import tensorflow as tf
    # Gain + offset jitter nhe tren mel chuan hoa [0, 1]
    scale = tf.random.uniform([], 0.92, 1.08)
    shift = tf.random.uniform([], -0.04, 0.04)
    x = tf.clip_by_value(x * scale + shift, 0.0, 1.0)
    # SpecAugment
    for _ in range(2):
        f = tf.random.uniform([], 0, 7, dtype=tf.int32)
        f0 = tf.random.uniform([], 0, 64 - f + 1, dtype=tf.int32)
        x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
        t = tf.random.uniform([], 0, 11, dtype=tf.int32)
        t0 = tf.random.uniform([], 0, 129 - t + 1, dtype=tf.int32)
        x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
    return x, (y_oh, y_wz)


def _mixup_batch(x, ys, alpha=0.25):
    """Mixup cap batch giup tong quat hoa giua cac benh nhan."""
    import tensorflow as tf
    y_oh, y_wz = ys
    bs = tf.shape(x)[0]
    # Beta(alpha, alpha) xap xi bang Gamma(alpha, 1)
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
    """Kiem tra tat ca ops trong .tflite co nam trong 11 ops cua ai_tflm.cpp khong."""
    import tensorflow as tf
    it = tf.lite.Interpreter(model_content=tfl_bytes)
    it.allocate_tensors()
    ops = sorted({d["op_name"] for d in it._get_ops_details()})
    unsupported = [op for op in ops if op not in ALLOWED_TFLM_OPS]
    return ops, unsupported


def run_fold(Xf, y, sp, src, model_fn, exp_name, fold_k):
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    tr, va, te = sp == "train", sp == "val", sp == "test"
    rng = np.random.default_rng(SEED + fold_k)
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
    tf.keras.utils.set_random_seed(SEED + fold_k)

    model = model_fn()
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
        ds.shuffle(4096, seed=SEED + fold_k)
        .map(_spec_aug_and_jitter, num_parallel_calls=tf.data.AUTOTUNE)
        .batch(64)
        .map(lambda xb, ysb: _mixup_batch(xb, ysb, alpha=0.25), num_parallel_calls=tf.data.AUTOTUNE)
        .prefetch(tf.data.AUTOTUNE)
    )

    best_auc, wait, best_w = -1.0, 0, None
    yva_wz = (y[va] == 2).astype(int)
    for ep in range(EPOCHS):
        model.fit(ds, epochs=1, verbose=0)
        pv = model.predict(Xf[va], verbose=0)[1][:, 0]
        auc = roc_auc_score(yva_wz, pv)
        if auc > best_auc + 0.002:
            best_auc, wait = auc, 0
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        if (ep + 1) % 5 == 0 or wait == 0:
            print(f"  [{exp_name} f{fold_k}] ep {ep+1:2d}: val_auc={auc:.4f} (best {best_auc:.4f})", flush=True)
        if wait >= PATIENCE:
            print(f"  [{exp_name} f{fold_k}] early stop at ep {ep+1}", flush=True)
            break
    model.set_weights(best_w)

    pv = model.predict(Xf[va], verbose=0)
    a_platt, b_platt = _plat_fit(pv[1][:, 0], yva_wz)

    m_te_ic = te & (src == "icbhi")
    p = model.predict(Xf[m_te_ic], verbose=0)
    pw_raw = p[1][:, 0]
    pw = _plat(a_platt, b_platt, pw_raw)
    yt = y[m_te_ic]

    row = {
        "fold": fold_k,
        "n_test_sample": int(m_te_ic.sum()),
        "n_test_wheeze": int((yt == 2).sum()),
        "wheeze_auc": round(float(roc_auc_score((yt == 2).astype(int), pw_raw)), 4),
        "wheeze_recall": round(float((p[0][yt == 2].argmax(1) == 2).mean()), 4),
        "normal_recall": round(float((p[0][yt == 0].argmax(1) == 0).mean()), 4),
        "platt": [a_platt, b_platt],
    }
    for t in (0.1665, 0.3132):
        pred = pw >= t
        tp = int((pred & (yt == 2)).sum())
        fp = int((pred & (yt != 2)).sum())
        fn = int((~pred & (yt == 2)).sum())
        row[f"recall_T{t}"] = round(tp / max(tp + fn, 1), 4)
        row[f"precision_T{t}"] = round(tp / max(tp + fp, 1), 4)

    # Test board
    m_te_b = te & (src == "board")
    pb = model.predict(Xf[m_te_b], verbose=0)
    yb = y[m_te_b]
    pwb = _plat(a_platt, b_platt, pb[1][:, 0])
    row["board_normal_recall"] = round(float((pb[0][yb == 0].argmax(1) == 0).mean()), 4)
    row["board_cough_recall"] = round(float((pb[0][yb == 1].argmax(1) == 1).mean()), 4)
    row["board_false_wz_T0.1665"] = int((pwb >= 0.1665).sum())

    # Export fold 0 tflite to check size & TFLM op compatibility
    tfl_info = None
    if fold_k == 0:
        conv = tf.lite.TFLiteConverter.from_keras_model(model)
        tfl = conv.convert()
        tfl_path = os.path.join(OUT, f"asthma_{exp_name}_fold0_f32.tflite")
        with open(tfl_path, "wb") as f:
            f.write(tfl)
        ops, unsupported = inspect_tflite_ops(tfl)
        tfl_info = {"bytes": len(tfl), "ops": ops, "unsupported_tflm_ops": unsupported}
        print(f"  [{exp_name}] TFLite={len(tfl)} bytes, unsupported_ops={unsupported}", flush=True)

    print(f"  [{exp_name} f{fold_k}] TEST {json.dumps(row)}", flush=True)
    return row, tfl_info


def aggregate(rows):
    keys = (
        "wheeze_auc", "wheeze_recall", "normal_recall",
        "recall_T0.1665", "precision_T0.1665", "precision_T0.3132",
        "board_normal_recall", "board_cough_recall",
    )
    out = {}
    for k in keys:
        v = np.array([r[k] for r in rows], float)
        out[k] = {
            "mean": round(float(v.mean()), 4),
            "std": round(float(v.std(ddof=1)), 4),
            "min": round(float(v.min()), 4),
            "max": round(float(v.max()), 4),
        }
    return out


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

    experiments = [
        ("v12_reg", lambda: build_baseline_dscnn(l2=1e-4)),
        ("v12_arch", lambda: build_wheeze_arch(l2=1e-4)),
    ]

    all_results = {}
    for exp_name, model_fn in experiments:
        print(f"\n================ {exp_name} ================", flush=True)
        rows = []
        tfl_info = None
        for k in range(FOLDS):
            test_p = set(folds[k])
            val_p = set(folds[(k + 1) % FOLDS])
            sp = sp0.copy()
            sp[ic] = "train"
            sp[ic & np.isin(pat, list(test_p))] = "test"
            sp[ic & np.isin(pat, list(val_p))] = "val"
            row, ti = run_fold(Xf, y, sp, src, model_fn, exp_name, k)
            rows.append(row)
            if ti is not None:
                tfl_info = ti
        res = {
            "experiment": exp_name,
            "folds": FOLDS,
            "tflite": tfl_info,
            "per_fold": rows,
            "aggregate": aggregate(rows),
        }
        all_results[exp_name] = res
        with open(os.path.join(OUT, f"{exp_name}_summary.json"), "w") as f:
            json.dump(res, f, indent=1)
        print(f"\n>>> {exp_name} AGGREGATE: {json.dumps(res['aggregate'], indent=1)}", flush=True)

    with open(os.path.join(OUT, "v12_all_summary.json"), "w") as f:
        json.dump(all_results, f, indent=1)
    print("\n=== DONE ALL V12 EXPERIMENTS ===", flush=True)


if __name__ == "__main__":
    main()
