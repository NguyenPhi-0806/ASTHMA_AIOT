"""K-FOLD v8.3 — so sanh paired base v8.2 vs +in-domain, tren cung fold dong bang.

Khac v8.2:
  1. fold doc tu `folds_v82.json` (dung lai dung phep chia cua lan chay v8.2)
     -> 2 arm co cung tap test, so sanh duoc theo cap.
  2. `choose_normals`: giu het cua so normal thu tai phong roi moi lap day bang
     normal base, thay vi boc ngau nhien 3000 tu pool (lam in-domain con ~1%).
  3. Nhan them `tag` vao file ket qua: kfold_v83_<tag>_*.

Chay tren Colab (do notebook KFold_v83_Colab.ipynb goi):
  KFOLD_TAG=ind KFOLD_FEATURES=... KFOLD_FOLDS_JSON=... python kfold_v83_train.py
"""
import json
import os
import sys
import time

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf
from sklearn.metrics import f1_score, roc_auc_score

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfold_v83_data as KD

OUT = os.environ.get("KFOLD_OUT", "/content/kfold")
TAG = os.environ.get("KFOLD_TAG", "base")
NAME = os.environ.get("KFOLD_NAME", "kfold_v83")   # tien to file ket qua
ARM = os.environ.get("KFOLD_ARM", TAG)          # base | ind
INCLUDE_IND = (ARM == "ind")
FEAT = os.environ["KFOLD_FEATURES"]
FOLDS = os.environ["KFOLD_FOLDS_JSON"]
IND_REPEAT = float(os.environ.get("KFOLD_IND_REPEAT", "4")) if INCLUDE_IND else 0.0
SEED = 42
N_FOLDS = None          # suy ra tu folds json (5 fold thuong, 2+ fold theo buoi)
CAP_NORMAL = 3000
BETA = 1.5
REC_MIN = 0.85
PRE_MIN = 0.55
OLD_REC_MIN = 0.90


def log(*a):
    print(*a, flush=True)


D = KD.load_arm(FEAT, FOLDS)
X, y, src, groups = D["X"], D["y"], D["src"], D["groups"]
NCLS = int(y.max()) + 1
assert NCLS in (3, 4), "features phai co 3 hoac 4 lop, dang thay %d" % NCLS
N_FOLDS = int(D["fold"].max()) + 1
log("[%s] arm=%s include_ind=%s keep_wz_noisy=%s | %s %s | nhan %s | ind_repeat %.1f"
    % (TAG, ARM, INCLUDE_IND, KD.KEEP_WZ_NOISY, FEAT, X.shape,
       np.bincount(y, minlength=4).tolist(), IND_REPEAT))
log("[%s] fold: %s | group: %d" % (TAG, np.bincount(D["fold"], minlength=N_FOLDS).tolist(), len(groups)))


def build():
    from tensorflow.keras import layers, models
    inp = layers.Input(shape=(64, 129, 1), name="mel_input")
    x = inp
    for f in (16, 32, 64, 96):
        x = layers.SeparableConv2D(f, 3, padding="same", activation="relu")(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D(2)(x)
    x = layers.SpatialDropout2D(0.15)(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.25)(x)
    return models.Model(inp, [layers.Dense(4, activation="softmax", name="output_softmax")(x),
                              layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
                        name="Asthma_MT_v82")


def aug(x, ys):
    for _ in range(2):
        f = tf.random.uniform([], 0, 6, dtype=tf.int32)
        f0 = tf.random.uniform([], 0, 64 - f, dtype=tf.int32)
        x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
        t = tf.random.uniform([], 0, 10, dtype=tf.int32)
        t0 = tf.random.uniform([], 0, 129 - t, dtype=tf.int32)
        x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
    return x, ys


def sweep_val(pv_wz, yva_wz):
    rows = []
    pos = yva_wz == 1
    for T in np.arange(0.05, 0.91, 0.01):
        tp = float(((pv_wz >= T) & pos).sum())
        fp = float(((pv_wz >= T) & ~pos).sum())
        fn = float(((pv_wz < T) & pos).sum())
        rec = tp / max(tp + fn, 1e-9)
        prec = tp / max(tp + fp, 1e-9)
        spec = float(((pv_wz < T) & ~pos).mean())
        fb = (1 + BETA ** 2) * prec * rec / max(BETA ** 2 * prec + rec, 1e-9)
        rows.append((T, rec, prec, spec, fb))
    sw = np.array(rows)
    ok_old = sw[sw[:, 1] >= OLD_REC_MIN]
    best_old = max(ok_old, key=lambda r: r[3]) if len(ok_old) else max(sw, key=lambda r: r[4])
    ok_new = sw[(sw[:, 1] >= REC_MIN) & (sw[:, 2] >= PRE_MIN)]
    best_new = max(ok_new, key=lambda r: r[4]) if len(ok_new) else max(sw, key=lambda r: r[4])
    return sw, best_old, best_new


summary = dict(seed=SEED, n_folds=N_FOLDS, tag=TAG, arm=ARM, name=NAME, include_ind=INCLUDE_IND,
               keep_wz_noisy=bool(KD.KEEP_WZ_NOISY),
               features=FEAT, folds=FOLDS,
               protocol="v8.3: fold dong bang + uu tien normal in-domain (ind_repeat=%.1f), "
                        "con lai giu nguyen v8.2" % IND_REPEAT,
               ind_repeat=IND_REPEAT, folds_done=[])
t_all = time.time()

for k in range(N_FOLDS):
    t0 = time.time()
    tr, va, te, st = KD.build_train_set(D, k, cap=CAP_NORMAL, ind_repeat=IND_REPEAT,
                                        seed=SEED, include_ind=INCLUDE_IND)
    log("\n===== FOLD %d/%d [%s] train %d val %d test %d"
        % (k + 1, N_FOLDS, TAG, len(tr), len(va), len(te)))
    log("  train dist %s | test %d | in-domain: normal %d (%.1f%%, +%d ban nhieu), cough %d "
        "| ind_wz %d (%.0f%% of wheeze)"
        % (st["dist"], len(te), st["ind_normal"], 100.0 * st["ind_normal"] / 3000,
           st["ind_noisy_normal"], st["ind_cough"], st["ind_wz_wheeze"],
           100.0 * st["ind_wz_wheeze"] / max(st["dist"][2], 1)))

    tf.keras.backend.clear_session()
    tf.random.set_seed(SEED + k)
    np.random.seed(SEED + k)

    model = build()
    model.compile(optimizer=tf.keras.optimizers.Adam(5e-4),
                  loss={"output_softmax": tf.keras.losses.SparseCategoricalCrossentropy(),
                        "output_wheeze": tf.keras.losses.BinaryCrossentropy()},
                  loss_weights={"output_softmax": 1.0, "output_wheeze": 2.0},
                  metrics={"output_softmax": "accuracy", "output_wheeze": "accuracy"})

    Xtr = X[tr].astype(np.float32)[..., None]
    ytr = (y[tr], (y[tr] == 2).astype(np.float32))
    Xva = X[va].astype(np.float32)[..., None]
    yva_wz = (y[va] == 2).astype(int)
    path = f"{OUT}/{NAME}_{TAG}_fold{k}.keras"

    ds_tr = (tf.data.Dataset.from_tensor_slices((Xtr, ytr)).shuffle(4096, seed=SEED + k)
             .map(aug, num_parallel_calls=4).batch(64).prefetch(2))

    class AUCBest(tf.keras.callbacks.Callback):
        def __init__(self, patience=20):
            super().__init__()
            self.best, self.wait = -1.0, 0
            self.patience = patience

        def on_epoch_end(self, epoch, logs=None):
            auc = roc_auc_score(yva_wz, self.model.predict(Xva, verbose=0)[1][:, 0])
            log("  epoch %d: val_wheeze_auc=%.4f (best %.4f)" % (epoch + 1, auc, self.best))
            if auc > self.best + 0.002:
                self.best, self.wait = auc, 0
                self.model.save(path)
            else:
                self.wait += 1
                if self.wait >= self.patience:
                    log("  early stop (wheeze-AUC)")
                    self.model.stop_training = True

    cb = [AUCBest(),
          tf.keras.callbacks.ReduceLROnPlateau(factor=0.5, patience=8, min_lr=1e-5, monitor="val_loss")]
    model.fit(ds_tr, validation_data=tf.data.Dataset.from_tensor_slices(
        (Xva, (y[va], yva_wz.astype(np.float32)))).batch(256),
        epochs=100, callbacks=cb, verbose=0)

    model = tf.keras.models.load_model(path)
    pv_cls, pv_wz = model.predict(Xva, verbose=0)
    pv_wz = pv_wz[:, 0]
    val_auc = float(roc_auc_score(yva_wz, pv_wz))
    sw, best_old, best_new = sweep_val(pv_wz, yva_wz)
    np.save(f"{OUT}/{NAME}_{TAG}_fold{k}_sweep.npy", sw)
    T_old, T_new = float(best_old[0]), float(best_new[0])
    log("  val: T_old=%.2f rec=%.3f spec=%.3f | T_new=%.2f rec=%.3f prec=%.3f"
        % (T_old, best_old[1], best_old[3], T_new, best_new[1], best_new[2]))

    te_cls, te_wz = model.predict(X[te].astype(np.float32)[..., None], verbose=0)
    te_wz = te_wz[:, 0]
    soft = te_cls.argmax(1)
    yt = y[te]
    np.savez(f"{OUT}/{NAME}_{TAG}_fold{k}_probs.npz",
             cls=te_cls, wz=te_wz, y=yt, source=src[te], groups=groups[te],
             val_cls=pv_cls, val_wz=pv_wz, val_y=yva_wz, T_old=T_old, T_new=T_new)

    def eval_at(T):
        yhat = np.where(te_wz >= T, 2, soft)
        yt2 = yt == 2
        yh2 = yhat == 2
        return dict(acc=float((yhat == yt).mean()),
                    macro_f1=float(f1_score(yt, yhat, average="macro", labels=list(range(NCLS)))),
                    wz_prec=float((yt[yh2] == 2).mean()) if yh2.any() else None,
                    wz_rec=float((yhat[yt2] == 2).mean()) if yt2.any() else None,
                    other_rec=float((yhat[yt == 3] == 3).mean()) if (yt == 3).any() else None,
                    normal_rec=float((yhat[yt == 0] == 0).mean()) if (yt == 0).any() else None)

    m_old, m_new = eval_at(T_old), eval_at(T_new)
    fold = dict(fold=k, n_test=int(len(te)), n_train=int(len(tr)), n_val=int(len(va)),
                n_test_wheeze=int((yt == 2).sum()), n_test_other=int((yt == 3).sum()),
                ind_norm_train=int(st["ind_normal"]), ind_cough_train=int(st["ind_cough"]),
                ind_noisy_norm_train=int(st["ind_noisy_normal"]),
                ind_wz_train=int(st["ind_wz_wheeze"]),
                val_wheeze_auc=val_auc, T_old=T_old, T_new=T_new,
                acc_old=m_old["acc"], macro_f1_old=m_old["macro_f1"],
                wz_prec_old=m_old["wz_prec"], wz_rec_old=m_old["wz_rec"],
                acc_new=m_new["acc"], macro_f1_new=m_new["macro_f1"],
                wz_prec_new=m_new["wz_prec"], wz_rec_new=m_new["wz_rec"],
                other_rec_new=m_new["other_rec"], normal_rec_new=m_new["normal_rec"],
                minutes=round((time.time() - t0) / 60, 1))
    summary["folds_done"].append(fold)
    json.dump(summary, open(f"{OUT}/{NAME}_{TAG}_summary.json", "w"), indent=1)
    log("  FOLD %d [%s] done: %s" % (k + 1, TAG, json.dumps(fold)))

keys = [k for k, v in summary["folds_done"][0].items() if isinstance(v, float) and k != "T"]
summary["aggregate"] = {k: dict(
    mean=float(np.mean([f[k] for f in summary["folds_done"] if f[k] is not None])),
    sd=float(np.std([f[k] for f in summary["folds_done"] if f[k] is not None], ddof=1)),
    min=float(np.min([f[k] for f in summary["folds_done"] if f[k] is not None])),
    max=float(np.max([f[k] for f in summary["folds_done"] if f[k] is not None])))
    for k in keys if sum(f[k] is not None for f in summary["folds_done"]) >= 2}
summary["total_minutes"] = round((time.time() - t_all) / 60, 1)
json.dump(summary, open(f"{OUT}/{NAME}_{TAG}_summary.json", "w"), indent=1)
log("\n===== AGGREGATE %s" % TAG)
for k, v in summary["aggregate"].items():
    log("  %-24s %.4f +- %.4f  [%.4f - %.4f]" % (k, v["mean"], v["sd"], v["min"], v["max"]))
log("total minutes %.1f" % summary["total_minutes"])
