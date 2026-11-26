#!/usr/bin/env python3
"""Muc 1 + Muc 2 (Knowledge Distillation) tren 5-fold ICBHI sach + phan tang.

So sanh truc tiep voi v12_arch_final (5-fold AUC 0.7545 +/- 0.0836):
  - v13_m1: Muc 1 = v12_arch_final + Patient-balanced sampling (1/sqrt(n_pat))
            + Joint checkpoint (0.7*AUC + 0.3*bal_acc) + Focal BCE.
  - v13_kd: Muc 1 + Muc 2 = Teacher MobileNetV2 (pretrained ImageNet, input
            3 kenh [mel, delta_t, delta_f], train CHI tren tap train cua fold k)
            chung cat tri thuc (soft targets T=2.0, alpha=0.4) sang Student
            175.5 KB ESP32-S3 (0 op TFLM moi!).

Tu dong chon nhanh tot nhat va train 1 ban final 80/20 xuat .tflite.
"""
import json
import os
import sys
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_noise_result/features_clean_icbhi.npz")
OUT = os.environ.get("OUT", "/content/retrain/v13_out")
FOLDS = int(os.environ.get("FOLDS", "5"))
EPOCHS = int(os.environ.get("EPOCHS", "45"))
MIN_EPOCHS = int(os.environ.get("MIN_EPOCHS", "10"))
PATIENCE = int(os.environ.get("PATIENCE", "10"))
TEACHER_EPOCHS = int(os.environ.get("TEACHER_EPOCHS", "22"))
SEED = 42
CAP_NORMAL = 3000
BOARD_REPEAT = 2

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from train_kfold_patient import stratified_patient_folds  # noqa: E402
from train_v12_final import (  # noqa: E402
    build_v12_arch_final,
    inspect_tflite_ops,
    _plat_fit,
    _plat,
)


def make_3ch_features(X):
    """Tao 3 kenh [mel, delta_t, delta_f] cho Teacher MobileNetV2 (khong doi student!)."""
    Xf = X.astype(np.float32)
    dt = np.diff(Xf, axis=2, prepend=Xf[:, :, :1])
    df = np.diff(Xf, axis=1, prepend=Xf[:, :1, :])
    # Chuan hoa ve [-1, 1] cho MobileNetV2
    ch0 = Xf * 2.0 - 1.0
    ch1 = np.clip(dt * 4.0, -1.0, 1.0)
    ch2 = np.clip(df * 4.0, -1.0, 1.0)
    return np.stack([ch0, ch1, ch2], axis=-1)


def compute_patient_weights(idx, pat, src):
    """Can bang trong so theo benh nhan ICBHI: 1/sqrt(n_pat), trung binh = 1.0."""
    w = np.ones(len(idx), dtype=np.float32)
    ic_mask = src[idx] == "icbhi"
    if ic_mask.any():
        pats = pat[idx[ic_mask]]
        uniq, counts = np.unique(pats, return_counts=True)
        cnt_map = dict(zip(uniq, counts))
        raw = np.array([1.0 / np.sqrt(cnt_map[p]) for p in pats], dtype=np.float32)
        raw /= raw.mean()
        w[ic_mask] = raw
    return w


def build_teacher():
    """Teacher MobileNetV2 pretrained ImageNet (3 kenh -> 2 dau ra)."""
    import tensorflow as tf
    from tensorflow.keras import layers, models
    inp = layers.Input(shape=(64, 129, 3), name="mel3_input")
    # Resize len (96, 128) de MobileNetV2 hoat dong tot nhat
    x = layers.Resizing(96, 128)(inp)
    base = tf.keras.applications.MobileNetV2(
        input_shape=(96, 128, 3), include_top=False, weights="imagenet", pooling="avg"
    )
    # Fine-tune toan bo nhung giu BN on dinh
    base.trainable = True
    x = base(x)
    x = layers.Dropout(0.35)(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.25)(x)
    out_soft = layers.Dense(3, name="logits_softmax")(x)
    out_wz = layers.Dense(1, name="logits_wheeze")(x)
    return models.Model(inp, [out_soft, out_wz], name="Teacher_MobileNetV2")


def train_teacher_and_soft_targets(X3, y, sp, src, pat, seed_offset, tag):
    """Train Teacher CHI tren tap train cua fold -> tra ve soft targets (T=2.0) + AUC."""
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
        idx = np.concatenate([idx] + [rng.choice(bord, len(bord), replace=True)
                                      for _ in range(BOARD_REPEAT - 1)])
    rng.shuffle(idx)
    sw = compute_patient_weights(idx, pat, src)

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + 500 + seed_offset)

    teacher = build_teacher()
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
            f = tf.random.uniform([], 0, 7, dtype=tf.int32)
            f0 = tf.random.uniform([], 0, 64 - f + 1, dtype=tf.int32)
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
        nm_r = float((pred3[y[m_va_ic] == 0] == 0).mean())
        wz_r = float((pred3[y[m_va_ic] == 2] == 2).mean())
        score = 0.7 * auc + 0.3 * (0.5 * (nm_r + wz_r))
        if ep + 1 >= 5 and (score > best_score + 0.002 or best_w is None):
            best_score, wait = score, 0
            best_w = [w.copy() for w in teacher.get_weights()]
        elif ep + 1 >= 5:
            wait += 1
        if wait >= 6:
            break
    teacher.set_weights(best_w)

    # Evaluate teacher on test_icbhi if present
    te_auc = None
    m_te_ic = te & (src == "icbhi")
    if m_te_ic.any():
        _, lw_te = teacher.predict(X3[m_te_ic], verbose=0)
        pw_te = 1.0 / (1.0 + np.exp(-lw_te[:, 0]))
        te_auc = round(float(roc_auc_score((y[m_te_ic] == 2).astype(int), pw_te)), 4)

    # Precompute soft targets (temperature T=2.0) ONLY for training samples
    T = 2.0
    tr_indices = np.where(tr)[0]
    l3_tr, lw_tr = teacher.predict(X3[tr_indices], batch_size=128, verbose=0)
    # Softmax(logits / T)
    z3 = l3_tr / T
    z3 -= z3.max(axis=1, keepdims=True)
    p3_soft = np.exp(z3) / np.exp(z3).sum(axis=1, keepdims=True)
    pw_soft = 1.0 / (1.0 + np.exp(-(lw_tr[:, 0] / T)))

    soft_p3_full = np.zeros((len(y), 3), dtype=np.float32)
    soft_pw_full = np.zeros(len(y), dtype=np.float32)
    soft_p3_full[tr_indices] = p3_soft.astype(np.float32)
    soft_pw_full[tr_indices] = pw_soft.astype(np.float32)

    print(f"  [Teacher {tag}] val_score={best_score:.4f}, test_icbhi_auc={te_auc}", flush=True)
    return soft_p3_full, soft_pw_full, te_auc


def _spec_aug_jitter_w(x, ys, ws):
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
    return x, ys, ws


def _mixup_batch_w(x, ys, ws, alpha=0.25):
    import tensorflow as tf
    y_oh, y_wz = ys
    w1, w2 = ws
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
    w1_m = lam * w1 + (1.0 - lam) * tf.gather(w1, perm)
    w2_m = lam * w2 + (1.0 - lam) * tf.gather(w2, perm)
    return x_m, (y_oh_m, y_wz_m), (w1_m, w2_m)


def train_student(Xf, y, sp, src, pat, seed_offset, label_tag,
                  soft_p3=None, soft_pw=None, kd_alpha=0.40, export_tflite_path=None):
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
    sw = compute_patient_weights(idx, pat, src)

    y_oh = np.eye(3, dtype=np.float32)[y[idx]]
    y_wz = (y[idx] == 2).astype(np.float32)

    if soft_p3 is not None and soft_pw is not None:
        # Blend hard + teacher soft targets (KD)
        y_oh = (1.0 - kd_alpha) * y_oh + kd_alpha * soft_p3[idx]
        y_wz = (1.0 - kd_alpha) * y_wz + kd_alpha * soft_pw[idx]

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + seed_offset)

    model = build_v12_arch_final(l2=1e-4)
    steps = max(1, (len(idx) + 63) // 64)
    lr = tf.keras.optimizers.schedules.CosineDecay(8e-4, EPOCHS * steps, alpha=0.02)

    # Focal BCE cho dau wheeze (tuong thich soft targets)
    def focal_bce(y_true, y_pred):
        y_pred = tf.clip_by_value(y_pred, 1e-6, 1.0 - 1e-6)
        bce = -(y_true * tf.math.log(y_pred) + (1.0 - y_true) * tf.math.log(1.0 - y_pred))
        pt = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
        return tf.pow(1.0 - pt, 1.5) * bce

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=lr),
        loss={
            "output_softmax": tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.03),
            "output_wheeze": focal_bce,
        },
        loss_weights={"output_softmax": 1.0, "output_wheeze": 1.5},
    )

    ds = tf.data.Dataset.from_tensor_slices((Xf[idx], (y_oh, y_wz), (sw, sw)))
    ds = (
        ds.shuffle(4096, seed=SEED + seed_offset)
        .map(_spec_aug_jitter_w, num_parallel_calls=tf.data.AUTOTUNE)
        .batch(64)
        .map(lambda xb, ysb, wsb: _mixup_batch_w(xb, ysb, wsb, alpha=0.25), num_parallel_calls=tf.data.AUTOTUNE)
        .prefetch(tf.data.AUTOTUNE)
    )

    m_va_ic = va & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    best_score, wait, best_w, best_ep = -1.0, 0, None, 0
    for ep in range(EPOCHS):
        model.fit(ds, epochs=1, verbose=0)
        p3, pw_arr = model.predict(Xf[m_va_ic], verbose=0)
        auc = roc_auc_score(yva_wz, pw_arr[:, 0])
        pred3 = p3.argmax(1)
        nm_r = float((pred3[y[m_va_ic] == 0] == 0).mean())
        wz_r = float((pred3[y[m_va_ic] == 2] == 2).mean())
        bal_acc = 0.5 * (nm_r + wz_r)
        # Joint checkpoint: giu ca AUC lan can bang 2 lop cua dau softmax
        score = 0.70 * auc + 0.30 * bal_acc
        if ep + 1 < MIN_EPOCHS:
            continue
        if score > best_score + 0.002 or best_w is None:
            best_score, wait, best_ep = score, 0, ep + 1
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        if (ep + 1) % 5 == 0 or wait == 0:
            print(f"  [{label_tag}] ep {ep+1:2d}: auc={auc:.4f} bal={bal_acc:.4f} score={score:.4f} (best {best_score:.4f} @ep{best_ep})", flush=True)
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
            "bytes": len(tfl), "ops": ops,
            "unsupported_tflm_ops": unsupported,
            "in_shape": in_shape, "out_shapes": out_shapes,
        }
        print(f"  [{label_tag}] TFLite={len(tfl)} bytes, unsupported={unsupported}", flush=True)
        if unsupported:
            raise RuntimeError(f"Unsupported TFLM ops: {unsupported}")

    return metrics, tfl_info


def aggregate(rows):
    keys = (
        "wheeze_auc", "wheeze_recall", "normal_recall",
        "recall_T0.1665", "precision_T0.1665", "recall_T0.3132", "precision_T0.3132",
        "head_mismatch", "board_normal_recall", "board_cough_recall",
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


def to_row(k, m):
    ti, tb = m["test_icbhi"], m["test_board"]
    return {
        "fold": k, "best_epoch": m["best_epoch"], "n_test_sample": ti["n"],
        "wheeze_auc": ti["wheeze_auc"],
        "wheeze_recall": ti["wheeze_recall"],
        "normal_recall": ti["normal_recall"],
        "recall_T0.1665": ti["recall_T0.1665"],
        "precision_T0.1665": ti["precision_T0.1665"],
        "recall_T0.3132": ti["recall_T0.3132"],
        "precision_T0.3132": ti["precision_T0.3132"],
        "head_mismatch": ti["head_mismatch"],
        "board_normal_recall": tb["normal_recall"],
        "board_cough_recall": tb["cough_recall"],
        "board_false_wz_T0.1665": tb["n_flag_T0.1665"],
        "platt": m["platt"],
    }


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
    X3 = make_3ch_features(X)
    ic = src == "icbhi"
    folds, stats = stratified_patient_folds(pat[ic], y[ic], FOLDS)
    print(f"Loaded {len(y)} samples ({int(ic.sum())} clean ICBHI), {len(stats)} patients", flush=True)

    rows_m1, rows_kd, teacher_aucs = [], [], []
    for k in range(FOLDS):
        test_p = set(folds[k])
        val_p = set(folds[(k + 1) % FOLDS])
        sp = sp0.copy()
        sp[ic] = "train"
        sp[ic & np.isin(pat, list(test_p))] = "test"
        sp[ic & np.isin(pat, list(val_p))] = "val"

        print(f"\n========== FOLD {k} ==========", flush=True)
        # 1) Muc 1 (no KD)
        m1, _ = train_student(Xf, y, sp, src, pat, k, f"v13_m1 f{k}")
        r1 = to_row(k, m1)
        rows_m1.append(r1)
        print(f"  [v13_m1 f{k}] {json.dumps(r1)}", flush=True)

        # 2) Muc 2: Teacher on train-only -> KD Student
        soft_p3, soft_pw, t_auc = train_teacher_and_soft_targets(X3, y, sp, src, pat, k, f"f{k}")
        teacher_aucs.append(t_auc)
        mkd, _ = train_student(
            Xf, y, sp, src, pat, k, f"v13_kd f{k}",
            soft_p3=soft_p3, soft_pw=soft_pw, kd_alpha=0.40,
        )
        rkd = to_row(k, mkd)
        rkd["teacher_auc"] = t_auc
        rows_kd.append(rkd)
        print(f"  [v13_kd f{k}] {json.dumps(rkd)}", flush=True)

    agg_m1 = aggregate(rows_m1)
    agg_kd = aggregate(rows_kd)
    t_arr = np.array(teacher_aucs, float)
    teacher_agg = {
        "mean": round(float(t_arr.mean()), 4),
        "std": round(float(t_arr.std(ddof=1)), 4),
        "per_fold": teacher_aucs,
    }

    summary = {
        "v13_m1": {"per_fold": rows_m1, "aggregate": agg_m1},
        "teacher_mobilenetv2": teacher_agg,
        "v13_kd": {"per_fold": rows_kd, "aggregate": agg_kd},
    }
    with open(os.path.join(OUT, "v13_cv_summary.json"), "w") as f:
        json.dump(summary, f, indent=1)

    print(f"\n>>> v13_m1 5-FOLD AUC: {agg_m1['wheeze_auc']}", flush=True)
    print(f">>> Teacher 5-FOLD AUC: {teacher_agg}", flush=True)
    print(f">>> v13_kd 5-FOLD AUC: {agg_kd['wheeze_auc']}", flush=True)

    # Pick winning recipe between v13_m1 and v13_kd for final 80/20 deployment export
    winner = "v13_kd" if agg_kd["wheeze_auc"]["mean"] >= agg_m1["wheeze_auc"]["mean"] else "v13_m1"
    print(f"\n================ FINAL DEPLOYMENT ({winner}, 80/20 ICBHI) ================", flush=True)
    sp_final = sp0.copy()
    sp_final[ic] = "train"
    sp_final[ic & np.isin(pat, list(set(folds[0])))] = "val"

    soft_p3_f, soft_pw_f = None, None
    if winner == "v13_kd":
        soft_p3_f, soft_pw_f, _ = train_teacher_and_soft_targets(X3, y, sp_final, src, pat, 100, "final")

    final_tfl = os.path.join(OUT, "asthma_v13_final_f32.tflite")
    final_m, final_tfl_info = train_student(
        Xf, y, sp_final, src, pat, 100, f"{winner}_deploy",
        soft_p3=soft_p3_f, soft_pw=soft_pw_f, kd_alpha=0.40,
        export_tflite_path=final_tfl,
    )
    final_m["winner"] = winner
    final_m["tflite"] = final_tfl_info
    final_m["cv_summary"] = {
        "v13_m1_auc": agg_m1["wheeze_auc"],
        "teacher_auc": teacher_agg,
        "v13_kd_auc": agg_kd["wheeze_auc"],
    }
    with open(os.path.join(OUT, "v13_final_metrics.json"), "w") as f:
        json.dump(final_m, f, indent=1)
    print("\n=== DONE V13 M1 + KD ===", flush=True)


if __name__ == "__main__":
    main()
