#!/usr/bin/env python3
"""A/B DSP C4 (no pre-emphasis, 40 Mel, FFT 2048) vs F0 (pre=0.97, 64 Mel, FFT 1024)
tren DUNG 5-fold ICBHI sach + phan tang voi cung cong thuc v13_kd (MobileNetV2 KD -> Student).

Chay tung fold bang --fold k de giai phong 100% RAM sau moi fold.
"""
import argparse
import gc
import json
import os
import sys
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_c4_result/features_c4_40mel.npz")
OUT = os.environ.get("OUT", "/content/retrain/c4_out")
FOLDS = 5
EPOCHS = 45
MIN_EPOCHS = 10
PATIENCE = 10
TEACHER_EPOCHS = 22
SEED = 42
CAP_NORMAL = 3000
BOARD_REPEAT = 2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_kfold_patient import stratified_patient_folds  # noqa: E402
from train_v12_final import _se_block_tflm, inspect_tflite_ops, _plat_fit, _plat  # noqa: E402
from train_v13_m1_kd import compute_patient_weights, make_3ch_features  # noqa: E402


def build_student_c4(n_mels=40, l2=1e-4):
    """Cung kien truc v12_arch_final (3x5 + SE + Res + DualPool), input (40, 129, 1).
    Sau 4 MaxPool2D(2): (40, 129) -> (2, 8, 96) => DualPool dung MaxPool2D((2, 8)) -> GAP.
    100% 0 op TFLM moi!
    """
    from tensorflow.keras import layers, models, regularizers
    reg = regularizers.l2(l2) if l2 > 0 else None
    inp = layers.Input(shape=(n_mels, 129, 1), name="mel_input")

    x = layers.SeparableConv2D(16, (3, 5), padding="same", activation="relu",
                               depthwise_regularizer=reg, pointwise_regularizer=reg)(inp)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D(2)(x)

    x = layers.SeparableConv2D(32, (3, 5), padding="same", activation="relu",
                               depthwise_regularizer=reg, pointwise_regularizer=reg)(x)
    x = layers.BatchNormalization()(x)
    x = layers.MaxPooling2D(2)(x)

    sc = layers.Conv2D(64, 1, padding="same", kernel_regularizer=reg)(x)
    sc = layers.BatchNormalization()(sc)
    y = layers.SeparableConv2D(64, (3, 5), padding="same", activation="relu",
                               depthwise_regularizer=reg, pointwise_regularizer=reg)(x)
    y = layers.BatchNormalization()(y)
    y = _se_block_tflm(y, 64, ratio=4, reg=reg)
    x = layers.Add()([sc, y])
    x = layers.ReLU()(x)
    x = layers.MaxPooling2D(2)(x)

    sc = layers.Conv2D(96, 1, padding="same", kernel_regularizer=reg)(x)
    sc = layers.BatchNormalization()(sc)
    y = layers.SeparableConv2D(96, (3, 5), padding="same", activation="relu",
                               depthwise_regularizer=reg, pointwise_regularizer=reg)(x)
    y = layers.BatchNormalization()(y)
    y = _se_block_tflm(y, 96, ratio=4, reg=reg)
    x = layers.Add()([sc, y])
    x = layers.ReLU()(x)
    x = layers.MaxPooling2D(2)(x)  # (2, 8, 96) cho n_mels=40

    x = layers.SpatialDropout2D(0.20)(x)
    p_h = n_mels // 16  # 40 // 16 = 2
    p_avg = layers.GlobalAveragePooling2D()(x)
    p_max = layers.MaxPooling2D(pool_size=(p_h, 8))(x)
    p_max = layers.GlobalAveragePooling2D()(p_max)
    x = layers.Add()([p_avg, p_max])

    x = layers.Dense(128, activation="relu", kernel_regularizer=reg)(x)
    x = layers.Dropout(0.30)(x)
    return models.Model(
        inp,
        [layers.Dense(3, activation="softmax", name="output_softmax")(x),
         layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
        name="Asthma_C4_40mel",
    )


def build_teacher_c4(n_mels=40):
    import tensorflow as tf
    from tensorflow.keras import layers, models
    inp = layers.Input(shape=(n_mels, 129, 3), name="mel3_input")
    x = layers.Resizing(96, 128)(inp)
    base = tf.keras.applications.MobileNetV2(
        input_shape=(96, 128, 3), include_top=False, weights="imagenet", pooling="avg"
    )
    base.trainable = True
    x = base(x)
    x = layers.Dropout(0.35)(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.25)(x)
    return models.Model(inp, [layers.Dense(3, name="logits_softmax")(x),
                              layers.Dense(1, name="logits_wheeze")(x)], name="Teacher_C4")


def train_teacher_c4(X3, y, sp, src, pat, seed_offset, n_mels):
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    tr, va, te = sp == "train", sp == "val", sp == "test"
    rng = np.random.default_rng(SEED + 500 + seed_offset)
    idx = np.where(tr)[0]
    for cls, target in ((2, int(1.3 * CAP_NORMAL)), (1, int(0.35 * CAP_NORMAL))):
        pool = idx[y[idx] == cls]
        if 0 < len(pool) < target:
            idx = np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])
    bord = idx[src[idx] == "board"]
    if len(bord):
        idx = np.concatenate([idx] + [rng.choice(bord, len(bord), replace=True) for _ in range(BOARD_REPEAT - 1)])
    rng.shuffle(idx)
    sw = compute_patient_weights(idx, pat, src)

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + 500 + seed_offset)

    teacher = build_teacher_c4(n_mels)
    steps = max(1, (len(idx) + 63) // 64)
    lr = tf.keras.optimizers.schedules.CosineDecay(3e-4, TEACHER_EPOCHS * steps, alpha=0.02)
    teacher.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=lr),
        loss={
            "logits_softmax": tf.keras.losses.CategoricalCrossentropy(from_logits=True, label_smoothing=0.05),
            "logits_wheeze": tf.keras.losses.BinaryCrossentropy(from_logits=True, label_smoothing=0.05),
        },
        loss_weights={"logits_softmax": 1.0, "logits_wheeze": 1.0},
    )

    y_oh = np.eye(3, dtype=np.float32)[y[idx]]
    y_wz = (y[idx] == 2).astype(np.float32)

    def aug3(x, ys, w):
        scale = tf.random.uniform([], 0.92, 1.08)
        x = tf.clip_by_value(x * scale, -1.0, 1.0)
        for _ in range(2):
            f = tf.random.uniform([], 0, 5, dtype=tf.int32)
            f0 = tf.random.uniform([], 0, n_mels - f + 1, dtype=tf.int32)
            x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
            t = tf.random.uniform([], 0, 11, dtype=tf.int32)
            t0 = tf.random.uniform([], 0, 129 - t + 1, dtype=tf.int32)
            x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
        return x, ys, w

    ds = tf.data.Dataset.from_tensor_slices((X3[idx], (y_oh, y_wz), (sw, sw)))
    ds = ds.shuffle(4096, seed=SEED + seed_offset).map(aug3, num_parallel_calls=tf.data.AUTOTUNE).batch(64).prefetch(tf.data.AUTOTUNE)

    m_va_ic = va & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    best_score, best_w, wait = -1.0, None, 0
    for ep in range(TEACHER_EPOCHS):
        teacher.fit(ds, epochs=1, verbose=0)
        l3, lw = teacher.predict(X3[m_va_ic], verbose=0)
        pw = 1.0 / (1.0 + np.exp(-lw[:, 0]))
        auc = roc_auc_score(yva_wz, pw)
        pred3 = l3.argmax(1)
        bal = 0.5 * (float((pred3[y[m_va_ic] == 0] == 0).mean()) + float((pred3[y[m_va_ic] == 2] == 2).mean()))
        score = 0.7 * auc + 0.3 * bal
        if ep + 1 >= 5 and (score > best_score + 0.002 or best_w is None):
            best_score, wait = score, 0
            best_w = [w.copy() for w in teacher.get_weights()]
        elif ep + 1 >= 5:
            wait += 1
        if wait >= 6:
            break
    teacher.set_weights(best_w)

    te_auc = None
    m_te_ic = te & (src == "icbhi")
    if m_te_ic.any():
        _, lw_te = teacher.predict(X3[m_te_ic], verbose=0)
        te_auc = round(float(roc_auc_score((y[m_te_ic] == 2).astype(int), 1.0 / (1.0 + np.exp(-lw_te[:, 0])))), 4)

    T = 2.0
    tr_indices = np.where(tr)[0]
    l3_tr, lw_tr = teacher.predict(X3[tr_indices], batch_size=128, verbose=0)
    z3 = l3_tr / T
    z3 -= z3.max(axis=1, keepdims=True)
    p3_soft = np.exp(z3) / np.exp(z3).sum(axis=1, keepdims=True)
    pw_soft = 1.0 / (1.0 + np.exp(-(lw_tr[:, 0] / T)))

    soft_p3 = np.zeros((len(y), 3), dtype=np.float32)
    soft_pw = np.zeros(len(y), dtype=np.float32)
    soft_p3[tr_indices] = p3_soft.astype(np.float32)
    soft_pw[tr_indices] = pw_soft.astype(np.float32)
    print(f"  [Teacher C4 f{seed_offset}] val_score={best_score:.4f}, test_auc={te_auc}", flush=True)
    return soft_p3, soft_pw, te_auc


def train_student_c4(Xf, y, sp, src, pat, seed_offset, n_mels, soft_p3, soft_pw, export_tfl=None):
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
        idx = np.concatenate([idx] + [rng.choice(bord, len(bord), replace=True) for _ in range(BOARD_REPEAT - 1)])
    rng.shuffle(idx)
    sw = compute_patient_weights(idx, pat, src)

    y_oh = 0.60 * np.eye(3, dtype=np.float32)[y[idx]] + 0.40 * soft_p3[idx]
    y_wz = 0.60 * (y[idx] == 2).astype(np.float32) + 0.40 * soft_pw[idx]

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + seed_offset)

    model = build_student_c4(n_mels, l2=1e-4)
    steps = max(1, (len(idx) + 63) // 64)
    lr = tf.keras.optimizers.schedules.CosineDecay(8e-4, EPOCHS * steps, alpha=0.02)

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

    def aug_w(x, ys, ws):
        scale = tf.random.uniform([], 0.92, 1.08)
        shift = tf.random.uniform([], -0.04, 0.04)
        x = tf.clip_by_value(x * scale + shift, 0.0, 1.0)
        for _ in range(2):
            f = tf.random.uniform([], 0, 5, dtype=tf.int32)
            f0 = tf.random.uniform([], 0, n_mels - f + 1, dtype=tf.int32)
            x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
            t = tf.random.uniform([], 0, 11, dtype=tf.int32)
            t0 = tf.random.uniform([], 0, 129 - t + 1, dtype=tf.int32)
            x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
        return x, ys, ws

    def mixup_w(x, ys, ws):
        y_o, y_w = ys
        w1, w2 = ws
        bs = tf.shape(x)[0]
        g1 = tf.random.gamma([bs], 0.25)
        g2 = tf.random.gamma([bs], 0.25)
        lam = g1 / (g1 + g2 + 1e-7)
        perm = tf.random.shuffle(tf.range(bs))
        return (
            tf.reshape(lam, [bs, 1, 1, 1]) * x + (1.0 - tf.reshape(lam, [bs, 1, 1, 1])) * tf.gather(x, perm),
            (tf.reshape(lam, [bs, 1]) * y_o + (1.0 - tf.reshape(lam, [bs, 1])) * tf.gather(y_o, perm),
             lam * y_w + (1.0 - lam) * tf.gather(y_w, perm)),
            (lam * w1 + (1.0 - lam) * tf.gather(w1, perm),
             lam * w2 + (1.0 - lam) * tf.gather(w2, perm)),
        )

    ds = tf.data.Dataset.from_tensor_slices((Xf[idx], (y_oh, y_wz), (sw, sw)))
    ds = (ds.shuffle(4096, seed=SEED + seed_offset)
          .map(aug_w, num_parallel_calls=tf.data.AUTOTUNE)
          .batch(64)
          .map(mixup_w, num_parallel_calls=tf.data.AUTOTUNE)
          .prefetch(tf.data.AUTOTUNE))

    m_va_ic = va & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    best_score, wait, best_w, best_ep = -1.0, 0, None, 0
    for ep in range(EPOCHS):
        model.fit(ds, epochs=1, verbose=0)
        p3, pw_arr = model.predict(Xf[m_va_ic], verbose=0)
        auc = roc_auc_score(yva_wz, pw_arr[:, 0])
        pred3 = p3.argmax(1)
        bal = 0.5 * (float((pred3[y[m_va_ic] == 0] == 0).mean()) + float((pred3[y[m_va_ic] == 2] == 2).mean()))
        score = 0.70 * auc + 0.30 * bal
        if ep + 1 < MIN_EPOCHS:
            continue
        if score > best_score + 0.002 or best_w is None:
            best_score, wait, best_ep = score, 0, ep + 1
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        if wait >= PATIENCE:
            break
    model.set_weights(best_w)

    pv = model.predict(Xf[m_va_ic], verbose=0)
    a_platt, b_platt = _plat_fit(pv[1][:, 0], yva_wz)

    def eval_m(mask):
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
        res["head_mismatch"] = int(((pw >= 0.3132) ^ (p[0].argmax(1) == 2)).sum())
        return res

    ti = eval_m(te & (src == "icbhi"))
    tb = eval_m(te & (src == "board"))
    row = {
        "fold": seed_offset, "best_epoch": best_ep, "n_test_sample": ti["n"],
        "wheeze_auc": ti["wheeze_auc"], "wheeze_recall": ti["wheeze_recall"],
        "normal_recall": ti["normal_recall"],
        "recall_T0.1665": ti["recall_T0.1665"], "precision_T0.1665": ti["precision_T0.1665"],
        "recall_T0.3132": ti["recall_T0.3132"], "precision_T0.3132": ti["precision_T0.3132"],
        "head_mismatch": ti["head_mismatch"],
        "board_normal_recall": tb["normal_recall"], "board_cough_recall": tb["cough_recall"],
        "board_false_wz_T0.1665": tb["n_flag_T0.1665"], "platt": [a_platt, b_platt],
    }
    if export_tfl:
        tfl = tf.lite.TFLiteConverter.from_keras_model(model).convert()
        open(export_tfl, "wb").write(tfl)
        ops, unsupported, in_s, out_s = inspect_tflite_ops(tfl)
        row["tflite"] = {"bytes": len(tfl), "ops": ops, "unsupported_tflm_ops": unsupported, "in_shape": in_s, "out_shapes": out_s}
        print(f"  [C4 TFLite] {len(tfl)} bytes, unsupported={unsupported}, in={in_s}", flush=True)
    return row


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", type=int, required=True)
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)

    d = np.load(BASE, allow_pickle=True)
    X, y, sp0, src, pat = d["X"], d["y"].astype(np.int64), d["split"], d["source"], d["patient"]
    if "is_noisy" in d.files:
        keep = ~((src == "icbhi") & d["is_noisy"].astype(bool))
        X, y, sp0, src, pat = X[keep], y[keep], sp0[keep], src[keep], pat[keep]
    n_mels = int(X.shape[1])

    ic = src == "icbhi"
    folds, _ = stratified_patient_folds(pat[ic], y[ic], FOLDS)
    k = args.fold
    sp = sp0.copy()
    sp[ic] = "train"
    sp[ic & np.isin(pat, list(set(folds[k])))] = "test"
    sp[ic & np.isin(pat, list(set(folds[(k + 1) % FOLDS])))] = "val"

    X3 = make_3ch_features(X)
    soft_p3, soft_pw, t_auc = train_teacher_c4(X3, y, sp, src, pat, k, n_mels)
    del X3
    gc.collect()

    Xf = X.astype(np.float32)[..., None]
    tfl_p = os.path.join(OUT, "asthma_c4_fold0_f32.tflite") if k == 0 else None
    row = train_student_c4(Xf, y, sp, src, pat, k, n_mels, soft_p3, soft_pw, export_tfl=tfl_p)
    row["teacher_auc"] = t_auc
    out_f = os.path.join(OUT, f"fold{k}.json")
    json.dump(row, open(out_f, "w"), indent=1)
    print(f"SAVED C4 FOLD {k}: auc={row['wheeze_auc']} teacher={t_auc} normal={row['normal_recall']} prec31={row['precision_T0.3132']}", flush=True)


if __name__ == "__main__":
    main()
