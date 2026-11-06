#!/usr/bin/env python3
"""Tao notebook Colab cho k-fold v8.2 (hard negative other_abnormal + model 4 lop).

Chay: python3 make_colab_kfold_v82.py
Ra  : KFold_v82_Colab.ipynb + kfold_v82.py (ban script o retrain_work)

Khac v8.1:
  1) features_v82.npz (them 936 cua so label 3 = crackle/rhonchi/stridor tu
     SPRSound event annotation; cac nhan 0/1/2 giu nguyen tu features_v8).
  2) Softmax 4 lop (Normal/Cough/Wheeze/OtherAbnormal); wheeze head giu nguyen
     (label 3 la negative cua head wheeze).
  3) Oversample them class 3 den 0.5*CAP_NORMAL.
  4) Metric them other_recall; du T_old/T_new nhu v8.1.
Cac thay doi con lai (seed, GroupKFold, epochs 100, SpecAugment, chinh sach
nguong) giu nguyen de so sanh thang hang voi v8.1.
"""
import base64
import json
import os

RETRAIN = "/home/nht/retrain_work/retrain"
OUT_NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "KFold_v82_Colab.ipynb")
DRIVE = "/content/drive/MyDrive/AI_Train/trainV8"

SCRIPT = '''"""K-FOLD v8.2 — 4 lop + other_abnormal hard negative. Xem make_colab_kfold_v82.py."""
import os, sys, json, time
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, f1_score

OUT = os.environ.get("KFOLD_OUT", "/content/kfold")
FEAT = os.environ.get("KFOLD_FEATURES", os.path.join(OUT, "features_v82.npz"))
os.makedirs(OUT, exist_ok=True)
SEED = 42
N_FOLDS = 5
CAP_NORMAL = 3000
BETA = 1.5
REC_MIN = 0.85
PRE_MIN = 0.55
OLD_REC_MIN = 0.90

d = np.load(FEAT, allow_pickle=True)
X, y, groups = d["X"], d["y"].astype(np.int64), d["groups"]
src = d["source"]
NCLS = int(y.max()) + 1
print("features:", FEAT, X.shape, "| nhan:", np.bincount(y, minlength=4), flush=True)
assert NCLS == 4, "can features_v82.npz (co nhan 3 = other_abnormal)"


def log(*a):
    print(*a, flush=True)


def oversample_to(idx, rng, cls, target):
    pool = idx[y[idx] == cls]
    if len(pool) >= target:
        return idx
    return np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])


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


summary = dict(seed=SEED, n_folds=N_FOLDS, split="GroupKFold (group = benh nhan/file)",
               protocol="v8.2: 4 lop (other_abnormal=crackle/rhonchi/stridor SPRSound, "
                        "936 cua so), oversample cls3 0.5x cap, epochs 100, T nhu v8.1",
               folds=[])
t_all = time.time()

for k, (tr_pool, te) in enumerate(GroupKFold(n_splits=N_FOLDS).split(X, y, groups)):
    t0 = time.time()
    log(f"\\n===== FOLD {k + 1}/{N_FOLDS}  (train-pool {len(tr_pool)}, test {len(te)} groups {len(set(groups[te]))})")
    tf.keras.backend.clear_session()
    tf.random.set_seed(SEED + k)
    np.random.seed(SEED + k)
    rng = np.random.RandomState(SEED + k)

    gp = np.unique(groups[tr_pool])
    vg = rng.choice(gp, max(1, int(round(0.125 * len(gp)))), replace=False)
    va = tr_pool[np.isin(groups[tr_pool], vg)]
    tr = tr_pool[~np.isin(groups[tr_pool], vg)]
    assert not (set(groups[tr]) & set(groups[va])) and not (set(groups[tr]) & set(groups[te])) \\
        and not (set(groups[va]) & set(groups[te]))

    keep = rng.choice(tr[y[tr] == 0], min(CAP_NORMAL, (y[tr] == 0).sum()), replace=False)
    tr = np.sort(np.concatenate([tr[y[tr] != 0], keep]))
    tr = oversample_to(tr, rng, 2, int(1.3 * CAP_NORMAL))
    tr = oversample_to(tr, rng, 1, int(0.35 * CAP_NORMAL))
    tr = oversample_to(tr, rng, 3, int(0.5 * CAP_NORMAL))
    tr = np.sort(tr)
    log("  train", np.bincount(y[tr], minlength=4), "val", np.bincount(y[va], minlength=4),
        "test", np.bincount(y[te], minlength=4))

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
    path = f"{OUT}/kfold_v82_fold{k}.keras"

    ds_tr = (tf.data.Dataset.from_tensor_slices((Xtr, ytr)).shuffle(4096, seed=SEED + k)
             .map(aug, num_parallel_calls=4).batch(64).prefetch(2))

    class AUCBest(tf.keras.callbacks.Callback):
        def __init__(self, patience=20):
            super().__init__()
            self.best, self.wait = -1.0, 0
            self.patience = patience

        def on_epoch_end(self, epoch, logs=None):
            auc = roc_auc_score(yva_wz, self.model.predict(Xva, verbose=0)[1][:, 0])
            log(f"  epoch {epoch + 1}: val_wheeze_auc={auc:.4f} (best {self.best:.4f})")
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
    np.save(f"{OUT}/kfold_v82_fold{k}_sweep.npy", sw)
    T_old, T_new = float(best_old[0]), float(best_new[0])
    log(f"  val: T_old={T_old:.2f} rec={best_old[1]:.3f} spec={best_old[3]:.3f} | "
        f"T_new={T_new:.2f} rec={best_new[1]:.3f} prec={best_new[2]:.3f}")

    te_cls, te_wz = model.predict(X[te].astype(np.float32)[..., None], verbose=0)
    te_wz = te_wz[:, 0]
    soft = te_cls.argmax(1)
    yt = y[te]
    np.savez(f"{OUT}/kfold_v82_fold{k}_probs.npz", cls=te_cls, wz=te_wz, y=yt,
             source=src[te], groups=groups[te], val_cls=pv_cls, val_wz=pv_wz,
             val_y=yva_wz, T_old=T_old, T_new=T_new)

    def eval_at(T):
        yhat = np.where(te_wz >= T, 2, soft)
        yt2 = yt == 2
        yh2 = yhat == 2
        tp = float((yh2 & yt2).sum())
        return dict(acc=float((yhat == yt).mean()),
                    macro_f1=float(f1_score(yt, yhat, average="macro", labels=list(range(NCLS)))),
                    wz_prec=float((yt[yh2] == 2).mean()) if yh2.any() else None,
                    wz_rec=float((yhat[yt2] == 2).mean()) if yt2.any() else None,
                    other_rec=float((yhat[yt == 3] == 3).mean()) if (yt == 3).any() else None,
                    normal_rec=float((yhat[yt == 0] == 0).mean()) if (yt == 0).any() else None)

    m_old, m_new = eval_at(T_old), eval_at(T_new)
    fold = dict(
        fold=k, n_test=int(len(te)), n_test_groups=int(len(set(groups[te]))),
        n_train=int(len(tr)), n_val=int(len(va)), n_test_wheeze=int((yt == 2).sum()),
        n_test_other=int((yt == 3).sum()),
        val_wheeze_auc=val_auc, T_old=T_old, T_new=T_new,
        acc_old=m_old["acc"], macro_f1_old=m_old["macro_f1"],
        wz_prec_old=m_old["wz_prec"], wz_rec_old=m_old["wz_rec"],
        acc_new=m_new["acc"], macro_f1_new=m_new["macro_f1"],
        wz_prec_new=m_new["wz_prec"], wz_rec_new=m_new["wz_rec"],
        other_rec_new=m_new["other_rec"], normal_rec_new=m_new["normal_rec"],
        icbhi_acc_new=float((np.where(te_wz >= T_new, 2, soft)[src[te] == "icbhi"]
                             == yt[src[te] == "icbhi"]).mean()) if (src[te] == "icbhi").any() else None,
        minutes=round((time.time() - t0) / 60, 1))
    summary["folds"].append(fold)
    json.dump(summary, open(f"{OUT}/kfold_v82_summary.json", "w"), indent=1)
    log("  FOLD", k + 1, "done:", json.dumps(fold))

keys = [k for k, v in summary["folds"][0].items() if isinstance(v, float) and k != "T"]
summary["aggregate"] = {k: dict(
    mean=float(np.mean([f[k] for f in summary["folds"] if f[k] is not None])),
    sd=float(np.std([f[k] for f in summary["folds"] if f[k] is not None], ddof=1)),
    min=float(np.min([f[k] for f in summary["folds"] if f[k] is not None])),
    max=float(np.max([f[k] for f in summary["folds"] if f[k] is not None])))
    for k in keys if sum(f[k] is not None for f in summary["folds"]) >= 2}
summary["total_minutes"] = round((time.time() - t_all) / 60, 1)
json.dump(summary, open(f"{OUT}/kfold_v82_summary.json", "w"), indent=1)
log("\\n===== AGGREGATE v8.2")
for k, v in summary["aggregate"].items():
    log(f"  {k:24s} {v['mean']:.4f} +- {v['sd']:.4f}  [{v['min']:.4f} - {v['max']:.4f}]")
log("total minutes", summary["total_minutes"])
'''

os.makedirs(RETRAIN, exist_ok=True)
src_path = os.path.join(RETRAIN, "kfold_v82.py")
with open(src_path, "w", encoding="utf8") as f:
    f.write(SCRIPT)

DRIVER = '''# Chay kfold v8.2 trong subprocess: log realtime, khong mat ket qua neu cell bi ngat.
import os, sys, base64, subprocess, shutil
from pathlib import Path

OUT = os.environ["KFOLD_OUT"]
os.makedirs(OUT, exist_ok=True)
Path(f"{OUT}/kfold_v82_colab.py").write_text(base64.b64decode(SCRIPT_B64).decode("utf8"), encoding="utf8")

env = dict(os.environ)
env["PYTHONUNBUFFERED"] = "1"
proc = subprocess.Popen([sys.executable, "-u", f"{OUT}/kfold_v82_colab.py"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
for line in proc.stdout:
    print(line, end="", flush=True)
    if '"fold"' in line and "done:" in line and os.path.exists(f"{OUT}/kfold_v82_summary.json"):
        try:
            shutil.copy(f"{OUT}/kfold_v82_summary.json", f"{DRIVE}/kfold_v82_summary.json")
        except Exception as e:
            print("[backup loi]", e)
print("exit", proc.wait())'''

HEADER_MD = """# K-Fold 5 lần — **v8.2** (hard negative other_abnormal, model 4 lớp)

**Khác v8.1:**
1. **Dữ liệu mới `features_v82.npz`**: thêm **936 cửa sổ nhãn 3 = other_abnormal**
   (Fine/Coarse Crackle, Rhonchi, Stridor — cắt đúng chỗ sự kiện từ annotation
   SPRSound, ≥0.3 s, không chạm wheeze). Các nhãn 0/1/2 giữ nguyên từ features_v8.
2. **Softmax 4 lớp** (Normal / Cough / Wheeze / OtherAbnormal); wheeze head nhị phân
   giữ nguyên — nhãn 3 là negative của head wheeze (tức crackle/rhonchi dạy model
   "bất thường nhưng KHÔNG phải wheeze").
3. Oversample thêm class 3 lên 0.5×cap. Còn lại (seed, GroupKFold, epochs 100,
   T_old/T_new) giữ nguyên như v8.1 để so sánh thẳng hàng.

**Chuẩn bị:**
1. Upload **`features_v82.npz`** (~173 MB, bản sao ở `AI_Train/trainV8/features_v82.npz`
   trên máy) lên Drive `MyDrive/AI_Train/trainV8/` (notebook tự quét nếu để chỗ khác).
2. Runtime → **T4 GPU**. Ước tính 15–25 phút.
3. Run all. Kết quả `kfold_v82_summary.json` + probs + sweep tự sao lưu về Drive."""

CELLS = [
    ("markdown", HEADER_MD),
    ("code", """!nvidia-smi -L 2>/dev/null || echo "khong co GPU, chay CPU (cham hon)"
import tensorflow as tf
print("TF", tf.__version__, "| GPU:", tf.config.list_physical_devices("GPU"))

from google.colab import drive
drive.mount("/content/drive")

""" + f"DRIVE = {DRIVE!r}\n" + """import os
print("Drive:", DRIVE, "| ton tai:" if os.path.isdir(DRIVE) else "Drive: khong thay thu muc")
"""),
    ("code", """# Tim features_v82.npz tren Drive
import os, glob
CAND = os.path.join(DRIVE, "features_v82.npz")
if not os.path.exists(CAND):
    hits = glob.glob("/content/drive/MyDrive/**/features_v82.npz", recursive=True)
    assert hits, "Khong tim thay features_v82.npz — hay upload file len MyDrive/AI_Train/trainV8/"
    CAND = hits[0]
print("dung:", CAND, "| %.0f MB" % (os.path.getsize(CAND) / 1e6))
os.environ["KFOLD_FEATURES"] = CAND
os.environ["KFOLD_OUT"] = "/content/kfold"
os.makedirs("/content/kfold", exist_ok=True)"""),
    ("markdown", "## Chạy 5 fold v8.2 (subprocess, log realtime, tự sao lưu về Drive)"),
    ("code", "SCRIPT_B64 = " + repr(base64.b64encode(SCRIPT.encode()).decode()) + "\n" + DRIVER),
    ("code", """# Tong hop v8.2
import json
s = json.load(open(f"{OUT}/kfold_v82_summary.json"))
print("folds xong:", len(s["folds"]), "| total", s.get("total_minutes"), "phut")
for k, v in s.get("aggregate", {}).items():
    print(f"  {k:24s} {v['mean']:.4f} +/- {v['sd']:.4f}  [{v['min']:.4f} - {v['max']:.4f}]")"""),
    ("code", """# So sanh thang hang: v8.1 vs v8.2 (duoi T_new, ca hai cung protocol)
import json, os
new = json.load(open(f"{OUT}/kfold_v82_summary.json")).get("aggregate", {})
old_p = f"{DRIVE}/kfold_v81_summary.json"
old = json.load(open(old_p)).get("aggregate", {}) if os.path.exists(old_p) else {}
cols = [("acc_new", "acc"), ("macro_f1_new", "macro_f1"),
        ("wz_prec_new", "wz_prec"), ("wz_rec_new", "wz_rec"),
        ("val_wheeze_auc", "val_wz_auc"), ("icbhi_acc_new", "icbhi_acc")]
print(f"{'metric':10s} {'v8.1':>18s} {'v8.2':>18s}")
for k, name in cols:
    def fmt(a, k):
        return f"{a[k]['mean']:.4f}±{a[k]['sd']:.4f}" if k in a else "-"
    print(f"{name:10s} {fmt(old, k):>18s} {fmt(new, k):>18s}")
print("other_recall (moi, chi v8.2):", "%.4f±%.4f" % (new["other_rec_new"]["mean"], new["other_rec_new"]["sd"]) if "other_rec_new" in new else "-")
if not old:
    print("(khong thay kfold_v81_summary.json tren Drive — bo cot v8.1)")"""),
    ("code", f"""# Sao luu ket qua ve Drive
import shutil, glob
shutil.copy(f"{{OUT}}/kfold_v82_summary.json", f"{DRIVE}/kfold_v82_summary.json")
[shutil.copy(f, DRIVE) for f in glob.glob(f"{{OUT}}/kfold_v82_fold*_probs.npz")]
[shutil.copy(f, DRIVE) for f in glob.glob(f"{{OUT}}/kfold_v82_fold*_sweep.npy")]
print("backed up to", DRIVE)"""),
]


def mk(kind, src):
    lines = src.split("\n")
    src_list = [l + ("\n" if i < len(lines) - 1 else "") for i, l in enumerate(lines)]
    if kind == "markdown":
        return {"cell_type": "markdown", "metadata": {}, "source": src_list}
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": src_list}


nb = {"cells": [mk(k, s) for k, s in CELLS],
      "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
with open(OUT_NB, "w", encoding="utf8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("OK", OUT_NB, "cells:", len(nb["cells"]))
print("script:", src_path, len(SCRIPT.splitlines()), "dongs")
