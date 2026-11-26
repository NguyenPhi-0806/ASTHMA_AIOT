#!/usr/bin/env python3
"""Tao notebook Colab cho k-fold v8.1 (nang cap v8, buoc tren duong den v9).

Chay: python3 make_colab_kfold_v81.py
Ra  : KFold_v81_Colab.ipynb (cung thu muc) + kfold_v81.py (ban script de doc o retrain_work)

Khac kfold_v8.py DUNG 2 thu, con lai giu nguyen protocol (de so sanh cong bang):
  1) Train dai hon: epochs 60 -> 100 (van checkpoint theo val wheeze-AUC,
     early-stop patience 15 -> 20, ReduceLROnPlateau patience 6 -> 8).
  2) Doi chinh sach chon nguong T tren val:
     - T_old : nhu v8 — recall>=0.90 roi lay spec lon nhat (de so sanh).
     - T_new : max F-beta (beta=1.5) voi rang buoc val recall>=0.85 VA
               val precision>=0.55; neu khong giao diem nao thi lay F-beta
               lon nhat (thoai truoc, de co so).
Moi fold ghi test metrics DUOI CA HAI nguong -> so sanh chinh sach khong
can train lai. Probs val + bang sweep cung luu lai de phan tich offline.

Khong doi: DSP/features, oversample, kien truc, seed, GroupKFold.

Ket qua: kfold_v81_summary.json, kfold_v81_fold{k}_probs.npz,
kfold_v81_fold{k}_sweep.npy — tu sao luu ve Drive.
"""
import base64
import json
import os

RETRAIN = "/home/nht/retrain_work/retrain"
OUT_NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "KFold_v81_Colab.ipynb")
DRIVE = "/content/drive/MyDrive/AI_Train/trainV8"

SCRIPT = '''"""K-FOLD v8.1 — GroupKFold 5 fold, protocol v8 + train dai hon + nguong moi.
Xem make_colab_kfold_v81.py (repo) cho dia chi thay doi chi tiet.
"""
import os, sys, json, time
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf
from sklearn.model_selection import GroupKFold
from sklearn.metrics import roc_auc_score, f1_score

OUT = os.environ.get("KFOLD_OUT", "/content/kfold")
FEAT = os.environ.get("KFOLD_FEATURES", os.path.join(OUT, "features_v8.npz"))
os.makedirs(OUT, exist_ok=True)
SEED = 42
N_FOLDS = 5
CAP_NORMAL = 3000
BETA = 1.5            # F-beta cho chinh sach T_new
REC_MIN = 0.85        # rang buoc val recall
PRE_MIN = 0.55        # rang buoc val precision
OLD_REC_MIN = 0.90    # chinh sach cu: recall>=0.90 -> max spec

d = np.load(FEAT, allow_pickle=True)
X, y, groups = d["X"], d["y"].astype(np.int64), d["groups"]
src = d["source"]
print("features:", FEAT, X.shape, flush=True)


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
    return models.Model(inp, [layers.Dense(3, activation="softmax", name="output_softmax")(x),
                              layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
                        name="Asthma_MT_v81")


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
    """Tra bang sweep (T, rec, prec, spec, fbeta) + 2 nguong T_old, T_new."""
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
               protocol="v8.1: nhu v8 (cap Normal=3000, oversample 1.3x/0.35x, SpecAugment, "
                        "checkpoint val wheeze-AUC) + epochs 100 + T_new=max F-beta "
                        "(beta=1.5, val rec>=0.85 & prec>=0.55); test do duoi ca T_old/T_new",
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
    tr = np.sort(tr)
    log("  train", np.bincount(y[tr], minlength=3), "val", np.bincount(y[va], minlength=3),
        "test", np.bincount(y[te], minlength=3))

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
    path = f"{OUT}/kfold_v81_fold{k}.keras"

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
    np.save(f"{OUT}/kfold_v81_fold{k}_sweep.npy", sw)
    T_old, T_new = float(best_old[0]), float(best_new[0])
    log(f"  val: T_old={T_old:.2f} rec={best_old[1]:.3f} spec={best_old[3]:.3f} | "
        f"T_new={T_new:.2f} rec={best_new[1]:.3f} prec={best_new[2]:.3f}")

    te_cls, te_wz = model.predict(X[te].astype(np.float32)[..., None], verbose=0)
    te_wz = te_wz[:, 0]
    soft = te_cls.argmax(1)
    yt = y[te]
    np.savez(f"{OUT}/kfold_v81_fold{k}_probs.npz", cls=te_cls, wz=te_wz, y=yt,
             source=src[te], groups=groups[te], val_cls=pv_cls, val_wz=pv_wz,
             val_y=yva_wz, T_old=T_old, T_new=T_new)

    def eval_at(T):
        yhat = np.where(te_wz >= T, 2, soft)
        return dict(acc=float((yhat == yt).mean()),
                    macro_f1=float(f1_score(yt, yhat, average="macro")),
                    wz_prec=float((yt[yhat == 2] == 2).mean()) if (yhat == 2).any() else None,
                    wz_rec=float((yhat[yt == 2] == 2).mean()) if (yt == 2).any() else None)

    m_old, m_new = eval_at(T_old), eval_at(T_new)
    fold = dict(
        fold=k, n_test=int(len(te)), n_test_groups=int(len(set(groups[te]))),
        n_train=int(len(tr)), n_val=int(len(va)), n_test_wheeze=int((yt == 2).sum()),
        val_wheeze_auc=val_auc, T_old=T_old, T_new=T_new,
        val_rec_old=float(best_old[1]), val_spec_old=float(best_old[3]),
        val_rec_new=float(best_new[1]), val_prec_new=float(best_new[2]),
        acc_old=m_old["acc"], macro_f1_old=m_old["macro_f1"],
        wz_prec_old=m_old["wz_prec"], wz_rec_old=m_old["wz_rec"],
        acc_new=m_new["acc"], macro_f1_new=m_new["macro_f1"],
        wz_prec_new=m_new["wz_prec"], wz_rec_new=m_new["wz_rec"],
        icbhi_acc_new=float((np.where(te_wz >= T_new, 2, soft)[src[te] == "icbhi"]
                             == yt[src[te] == "icbhi"]).mean()) if (src[te] == "icbhi").any() else None,
        minutes=round((time.time() - t0) / 60, 1))
    summary["folds"].append(fold)
    json.dump(summary, open(f"{OUT}/kfold_v81_summary.json", "w"), indent=1)
    log("  FOLD", k + 1, "done:", json.dumps(fold))

keys = [k for k, v in summary["folds"][0].items() if isinstance(v, float) and k != "T"]
summary["aggregate"] = {k: dict(
    mean=float(np.mean([f[k] for f in summary["folds"] if f[k] is not None])),
    sd=float(np.std([f[k] for f in summary["folds"] if f[k] is not None], ddof=1)),
    min=float(np.min([f[k] for f in summary["folds"] if f[k] is not None])),
    max=float(np.max([f[k] for f in summary["folds"] if f[k] is not None])))
    for k in keys if sum(f[k] is not None for f in summary["folds"]) >= 2}
summary["total_minutes"] = round((time.time() - t_all) / 60, 1)
json.dump(summary, open(f"{OUT}/kfold_v81_summary.json", "w"), indent=1)
log("\\n===== AGGREGATE (old = chinh sach v8, new = chinh sach F-beta)")
for k, v in summary["aggregate"].items():
    log(f"  {k:24s} {v['mean']:.4f} +- {v['sd']:.4f}  [{v['min']:.4f} - {v['max']:.4f}]")
log("total minutes", summary["total_minutes"])
'''

# Ghi ban script ra retrain_work de doc/dung local cung mot nguon su that.
os.makedirs(RETRAIN, exist_ok=True)
src_path = os.path.join(RETRAIN, "kfold_v81.py")
with open(src_path, "w", encoding="utf8") as f:
    f.write(SCRIPT)

DRIVER = '''# Chay kfold v8.1 trong subprocess: log realtime, khong mat ket qua neu cell bi ngat.
import os, sys, base64, subprocess, shutil
from pathlib import Path

OUT = os.environ["KFOLD_OUT"]
os.makedirs(OUT, exist_ok=True)
Path(f"{OUT}/kfold_v81_colab.py").write_text(base64.b64decode(SCRIPT_B64).decode("utf8"), encoding="utf8")

env = dict(os.environ)
env["PYTHONUNBUFFERED"] = "1"
proc = subprocess.Popen([sys.executable, "-u", f"{OUT}/kfold_v81_colab.py"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
for line in proc.stdout:
    print(line, end="", flush=True)
    if '"fold"' in line and "done:" in line and os.path.exists(f"{OUT}/kfold_v81_summary.json"):
        try:
            shutil.copy(f"{OUT}/kfold_v81_summary.json", f"{DRIVE}/kfold_v81_summary.json")
        except Exception as e:
            print("[backup loi]", e)
print("exit", proc.wait())'''

HEADER_MD = """# K-Fold 5 lần — **v8.1** (nâng cấp v8, bước trên đường đến v9)

**Khác v8.0 đúng 2 điều, còn lại giữ nguyên protocol** (cùng features, cùng seed 42,
cùng GroupKFold, cùng oversample) nên so sánh được công bằng:

| | v8.0 | v8.1 |
|---|---|---|
| Epochs | 60 (early stop patience 15) | **100** (patience 20) |
| Chọn ngưỡng T trên val | recall≥0.90 → max spec | **thêm T_new = max F-beta(β=1.5)** với val recall≥0.85 **và** precision≥0.55 |

Mỗi fold đo test **dưới cả hai ngưỡng** (T_old / T_new) → thấy ngay chính sách ngưỡng
mới tăng precision wheeze bao nhiêu mà không cần train lại. Probs val + bảng sweep
cũng được lưu để phân tích offline sau.

**Chuẩn bị (giống lần trước):**
1. Upload `features_v8.npz` (bản sao ở `AI_Train/trainV8/features_v8.npz` trên máy)
   lên Google Drive, thư mục `MyDrive/AI_Train/trainV8/` (notebook tự quét nếu để chỗ khác).
2. Runtime → Change runtime type → **T4 GPU**. Ước tính 20–40 phút cho 5 fold.
3. Run all (`Ctrl + F9`). Kết quả `kfold_v81_summary.json` tự sao lưu về Drive mỗi khi
   một fold xong — mất kết nối không mất fold đã chạy.

> Kết quả cũ của v8.0 (`kfold_v8_summary.json`) nếu có trên Drive sẽ được dùng để
> in bảng so sánh thẳng hàng ở cell cuối."""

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
    ("code", """# Tim features_v8.npz tren Drive (tu dong quet neu khong o AI_Train/trainV8/)
import os, glob
CAND = os.path.join(DRIVE, "features_v8.npz")
if not os.path.exists(CAND):
    hits = glob.glob("/content/drive/MyDrive/**/features_v8.npz", recursive=True)
    assert hits, "Khong tim thay features_v8.npz tren Drive — hay upload file len MyDrive/AI_Train/trainV8/"
    CAND = hits[0]
print("dung:", CAND, "| %.0f MB" % (os.path.getsize(CAND) / 1e6))
os.environ["KFOLD_FEATURES"] = CAND
os.environ["KFOLD_OUT"] = "/content/kfold"
os.makedirs("/content/kfold", exist_ok=True)"""),
    ("markdown", "## Chạy 5 fold v8.1 (subprocess, log realtime, tự sao lưu về Drive)"),
    ("code", "SCRIPT_B64 = " + repr(base64.b64encode(SCRIPT.encode()).decode()) + "\n" + DRIVER),
    ("code", """# Tong hop v8.1: chi so duoi hai chinh sach nguong
import json
s = json.load(open(f"{OUT}/kfold_v81_summary.json"))
print("folds xong:", len(s["folds"]), "| total", s.get("total_minutes"), "phut")
for k, v in s.get("aggregate", {}).items():
    print(f"  {k:24s} {v['mean']:.4f} +/- {v['sd']:.4f}  [{v['min']:.4f} - {v['max']:.4f}]")"""),
    ("code", """# So sanh thang hang: v8.0 (chinh sach cu) vs v8.1 (duoi T_old va T_new)
import json, os
new = json.load(open(f"{OUT}/kfold_v81_summary.json")).get("aggregate", {})
old_p = f"{DRIVE}/kfold_v8_summary.json"
old = json.load(open(old_p)).get("aggregate", {}) if os.path.exists(old_p) else {}
cols = [("test_acc", "acc", "acc_old", "acc_new"),
        ("test_macro_f1", "macro_f1", "macro_f1_old", "macro_f1_new"),
        ("test_wheeze_precision", "wz_prec", "wz_prec_old", "wz_prec_new"),
        ("test_wheeze_recall", "wz_rec", "wz_rec_old", "wz_rec_new"),
        ("test_wheeze_auc", "wz_auc", "val_wheeze_auc", "val_wheeze_auc")]
print(f"{'metric':10s} {'v8.0':>18s} {'v8.1 T_old':>18s} {'v8.1 T_new':>18s}")
for agg_old, name, k_old, k_new in cols:
    def fmt(a, k):
        return f"{a[k]['mean']:.4f}±{a[k]['sd']:.4f}" if k in a else "-"
    print(f"{name:10s} {fmt(old, agg_old):>18s} {fmt(new, k_old):>18s} {fmt(new, k_new):>18s}")
if not old:
    print("(khong thay kfold_v8_summary.json tren Drive — bo cot v8.0)")"""),
    ("code", f"""# Sao luu ket qua ve Drive
import shutil, glob
shutil.copy(f"{{OUT}}/kfold_v81_summary.json", f"{DRIVE}/kfold_v81_summary.json")
[shutil.copy(f, DRIVE) for f in glob.glob(f"{{OUT}}/kfold_v81_fold*_probs.npz")]
[shutil.copy(f, DRIVE) for f in glob.glob(f"{{OUT}}/kfold_v81_fold*_sweep.npy")]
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
