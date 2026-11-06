#!/usr/bin/env python3
"""Tao notebook Colab: train model CUOI theo protocol v8.1 + Platt + export header.

Chay: python3 make_colab_final_v81.py
Ra  : Train_Final_v81_Colab.ipynb

Khac kfold: khong con test fold — train tren TOAN BO data trinh 12.5% group val
(dung de chon nguong + fit Platt). San pham xuat ve Drive:
  Asthma_Model_v81_f32.h   — header de thay trong firmware (model_data[])
  asthma_v81_float32.tflite — ban float32 (contract giong v8: in [1,64,129,1] f32,
                              out [1,3] softmax + [1,1] wheeze)
  model_v81_final.keras    — ban train
  calibration_v81.json     — a,b Platt + cac nguong da hieu chinh + ECE
  val_v81_probs.npz        — probs val (de kiem tra lai offline)
"""
import base64
import json
import os

RETRAIN = "/home/nht/retrain_work/retrain"
OUT_NB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Train_Final_v81_Colab.ipynb")
DRIVE = "/content/drive/MyDrive/AI_Train/trainV8"

SCRIPT = '''"""Train model cuoi v8.1 + Platt + nguong + export header float32."""
import os, json, time
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf

OUT = os.environ.get("KFOLD_OUT", "/content/kfold")
FEAT = os.environ.get("KFOLD_FEATURES", os.path.join(OUT, "features_v8.npz"))
DRIVE = os.environ.get("V81_DRIVE", "/content/drive/MyDrive/AI_Train/trainV8")
os.makedirs(OUT, exist_ok=True)
os.makedirs(DRIVE, exist_ok=True)
SEED = 42
CAP_NORMAL = 3000
BETA, REC_MIN, PRE_MIN, OLD_REC_MIN = 1.5, 0.85, 0.55, 0.90


def log(*a):
    print(*a, flush=True)


d = np.load(FEAT, allow_pickle=True)
X, y, groups = d["X"], d["y"].astype(np.int64), d["groups"]
log("features:", X.shape, "| nhan:", np.bincount(y, minlength=3))

# ---------- 1) chia val theo group (12.5%, seed 42 — cung convention kfold) ----
rng = np.random.default_rng(SEED)
gp = np.unique(groups)
vg = rng.choice(gp, max(1, int(round(0.125 * len(gp)))), replace=False)
va = np.where(np.isin(groups, vg))[0]
tr = np.where(~np.isin(groups, vg))[0]
assert not (set(groups[tr]) & set(groups[va]))
log("train", np.bincount(y[tr], minlength=3), "| val", np.bincount(y[va], minlength=3))


def oversample_to(idx, cls, target):
    pool = idx[y[idx] == cls]
    if len(pool) >= target:
        return idx
    return np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])


keep = rng.choice(tr[y[tr] == 0], min(CAP_NORMAL, (y[tr] == 0).sum()), replace=False)
tr = np.sort(np.concatenate([tr[y[tr] != 0], keep]))
tr = oversample_to(tr, 2, int(1.3 * CAP_NORMAL))
tr = oversample_to(tr, 1, int(0.35 * CAP_NORMAL))
tr = np.sort(tr)
log("train sau cap/oversample:", np.bincount(y[tr], minlength=3))

# ---------- 2) train (protocol v8.1: 100 epochs, checkpoint val wheeze-AUC) ----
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
                        name="Asthma_MT_v81_final")


def aug(x, ys):
    for _ in range(2):
        f = tf.random.uniform([], 0, 6, dtype=tf.int32)
        f0 = tf.random.uniform([], 0, 64 - f, dtype=tf.int32)
        x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
        t = tf.random.uniform([], 0, 10, dtype=tf.int32)
        t0 = tf.random.uniform([], 0, 129 - t, dtype=tf.int32)
        x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
    return x, ys


tf.keras.backend.clear_session()
tf.random.set_seed(SEED)
np.random.seed(SEED)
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
path_keras = f"{OUT}/model_v81_final.keras"

ds_tr = (tf.data.Dataset.from_tensor_slices((Xtr, ytr)).shuffle(4096, seed=SEED)
         .map(aug, num_parallel_calls=4).batch(64).prefetch(2))

from sklearn.metrics import roc_auc_score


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
            self.model.save(path_keras)
        else:
            self.wait += 1
            if self.wait >= self.patience:
                log("  early stop (wheeze-AUC)")
                self.model.stop_training = True


t0 = time.time()
model.fit(ds_tr, validation_data=tf.data.Dataset.from_tensor_slices(
    (Xva, (y[va], yva_wz.astype(np.float32)))).batch(256),
    epochs=100, callbacks=[(auc_cb := AUCBest())], verbose=0)
log("train xong %.1f phut, best val wheeze-AUC=%.4f" % ((time.time() - t0) / 60, auc_cb.best))
model = tf.keras.models.load_model(path_keras)

# ---------- 3) chon nguong tren val (2 chinh sach nhu kfold v8.1) -------------
pv_cls, pv_wz = model.predict(Xva, verbose=0)
pv_wz = pv_wz[:, 0]
pos = yva_wz == 1
rows = []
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
T_old, T_new = float(best_old[0]), float(best_new[0])
log(f"VAL raw: T_old={T_old:.2f} rec={best_old[1]:.3f} spec={best_old[3]:.3f} | "
    f"T_new={T_new:.2f} rec={best_new[1]:.3f} prec={best_new[2]:.3f}")

# ---------- 4) Platt scaling tren val -----------------------------------------
from sklearn.linear_model import LogisticRegression


def logit(p, eps=1e-6):
    p = np.clip(p, eps, 1 - eps)
    return np.log(p / (1 - p))


def ece(p, yb, bins=10):
    idx = np.clip((p * bins).astype(int), 0, bins - 1)
    return float(sum((idx == b).mean() * abs(p[idx == b].mean() - yb[idx == b].mean())
                     for b in range(bins) if (idx == b).any()))


lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
lr.fit(logit(pv_wz).reshape(-1, 1), yva_wz)
a_, b_ = float(lr.coef_[0][0]), float(lr.intercept_[0])
cal = lambda p: 1 / (1 + np.exp(-(a_ * logit(p) + b_)))
log("PLATT a=%.4f b=%.4f | VAL ECE %.3f -> %.3f" % (a_, b_, ece(pv_wz, yva_wz), ece(cal(pv_wz), yva_wz)))

pcal = cal(pv_wz)
anchors = {}
for name, raw in (("T_ALERT", 0.40), ("T_CONFIRM", 0.70), ("T_OLD", T_old), ("T_NEW", T_new)):
    calT = float(cal(np.array([raw]))[0])
    rec = float((pcal[pos] >= calT).mean())
    spec = float((pcal[~pos] < calT).mean())
    anchors[name] = dict(raw=raw, calibrated=round(calT, 4), val_recall=round(rec, 4),
                         val_spec=round(spec, 4))
    log(f"  {name}: p_raw {raw:.2f} -> calib {calT:.4f} | val rec {rec:.1%} spec {spec:.1%}")

# ---------- 5) export float32 tflite + header ---------------------------------
conv = tf.lite.TFLiteConverter.from_keras_model(model)
tfl = conv.convert()
open(f"{OUT}/asthma_v81_float32.tflite", "wb").write(tfl)
log("tflite:", len(tfl), "bytes")

# contract check
it = tf.lite.Interpreter(model_content=tfl)
it.allocate_tensors()
ins = it.get_input_details()[0]
outs = it.get_output_details()
log("contract: in", ins["shape"], ins["dtype"], "| out:", [(o["shape"], o["dtype"].__name__) for o in outs])
assert list(ins["shape"]) == [1, 64, 129, 1] and ins["dtype"] == np.float32

hex_lines, buf = [], []
for i, by in enumerate(tfl):
    buf.append(f"0x{by:02x}")
    if (i + 1) % 12 == 0:
        hex_lines.append("    " + ", ".join(buf))
        buf = []
if buf:
    hex_lines.append("    " + ", ".join(buf))
header = (f"#ifndef ASTHMA_MODEL_H\\n#define ASTHMA_MODEL_H\\n\\n"
          f"// Kich thuoc mo hinh TinyML: {len(tfl):,} bytes\\n"
          f"// Model v8.1 (protocol kfold 2026-10-31): epochs 100, nguong raw ALERT {T_new:.2f} / CONFIRM 0.70\\n"
          f"const int model_data_len = {len(tfl)};\\n\\n"
          f"const unsigned char model_data[] __attribute__((aligned(4))) = {{\\n"
          + ",\\n".join(hex_lines) + "\\n};\\n\\n#endif // ASTHMA_MODEL_H\\n")
open(f"{OUT}/Asthma_Model_v81_f32.h", "w").write(header)

calib = dict(version="v8.1-final", date="2026-10-31", seed=SEED,
             protocol="epochs 100, checkpoint val wheeze-AUC, train tat ca tru 12.5% group val",
             platt_a=a_, platt_b=b_, ece_val_before=round(ece(pv_wz, yva_wz), 4),
             ece_val_after=round(ece(cal(pv_wz), yva_wz), 4),
             thresholds_raw=dict(T_OLD=T_old, T_NEW=T_new),
             anchors=anchors,
             val_wheeze_auc=round(float(roc_auc_score(yva_wz, pv_wz)), 4),
             n_train=int(len(tr)), n_val=int(len(va)))
json.dump(calib, open(f"{OUT}/calibration_v81.json", "w"), indent=1)
np.savez(f"{OUT}/val_v81_probs.npz", cls=pv_cls, wz=pv_wz, y=y[va], groups=groups[va])
log("xong: model + tflite + header + calibration_v81.json")
'''

DRIVER = '''# Chay trong subprocess: log realtime, khong mat ket qua neu cell bi ngat.
import os, sys, base64, subprocess
from pathlib import Path

OUT = os.environ["KFOLD_OUT"]
os.makedirs(OUT, exist_ok=True)
Path(f"{OUT}/train_final_v81.py").write_text(base64.b64decode(SCRIPT_B64).decode("utf8"), encoding="utf8")
env = dict(os.environ)
env["PYTHONUNBUFFERED"] = "1"
proc = subprocess.Popen([sys.executable, "-u", f"{OUT}/train_final_v81.py"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
for line in proc.stdout:
    print(line, end="", flush=True)
print("exit", proc.wait())'''

HEADER_MD = """# Train model **cuối v8.1** + Platt + ngưỡng + xuất header firmware

**Mục đích:** sau khi kfold xác nhận v8.1 (acc 75.5% ± 6.5, P/R wheeze 37.5/85.6),
bản này train **model cuối cùng** để triển khai:
- Train trên **toàn bộ dữ liệu** (trừ 12.5% group làm val để chọn ngưỡng + fit Platt)
- Protocol v8.1 nguyên vẹn: cùng kiến trúc, seed 42, cap Normal 3000, oversample
  1.3×/0.35×, SpecAugment, epochs 100, checkpoint theo val wheeze-AUC
- Fit **Platt scaling** trên val (như v8), ECE trước/sau
- Quy đổi ngưỡng sang thang đã hiệu chỉnh: `T_ALERT` ⇔ p_raw 0.40, `T_CONFIRM` ⇔ p_raw 0.70
  (giữ nguyên mỏ neo của firmware v8 để không đổi logic quyết định)
- Xuất **`Asthma_Model_v81_f32.h`** (cùng contract v8: in `[1,64,129,1]` f32,
  out `[1,3]` + `[1,1]`) + `calibration_v81.json` + tflite — tất cả tự sao lưu về Drive

**Chuẩn bị:** `features_v8.npz` đã ở Drive `MyDrive/AI_Train/trainV8/` (như các lần
trước, **không phải** features_v82). Runtime → T4 GPU. Run all (~5 phút)."""

CELLS = [
    ("markdown", HEADER_MD),
    ("code", """!nvidia-smi -L 2>/dev/null || echo "khong co GPU, chay CPU (cham hon)"
import tensorflow as tf
print("TF", tf.__version__, "| GPU:", tf.config.list_physical_devices("GPU"))

from google.colab import drive
drive.mount("/content/drive")

""" + f"DRIVE = {DRIVE!r}\n" + """import os
os.environ["V81_DRIVE"] = DRIVE
print("Drive:", DRIVE, "| ton tai:" if os.path.isdir(DRIVE) else "Drive: khong thay thu muc")
"""),
    ("code", """# Tim features_v8.npz tren Drive
import os, glob
CAND = os.path.join(DRIVE, "features_v8.npz")
if not os.path.exists(CAND):
    hits = glob.glob("/content/drive/MyDrive/**/features_v8.npz", recursive=True)
    assert hits, "Khong tim thay features_v8.npz tren Drive"
    CAND = hits[0]
print("dung:", CAND, "| %.0f MB" % (os.path.getsize(CAND) / 1e6))
os.environ["KFOLD_FEATURES"] = CAND
os.environ["KFOLD_OUT"] = "/content/kfold"
os.makedirs("/content/kfold", exist_ok=True)"""),
    ("markdown", "## Train + Platt + xuất header (subprocess, log realtime)"),
    ("code", "SCRIPT_B64 = " + repr(base64.b64encode(SCRIPT.encode()).decode()) + "\n" + DRIVER),
    ("code", """# Xem ket qua calibration + kiem tra header
import json, os
c = json.load(open(f"{OUT}/calibration_v81.json"))
print("val wheeze-AUC:", c["val_wheeze_auc"], "| ECE:", c["ece_val_before"], "->", c["ece_val_after"])
for name, v in c["anchors"].items():
    print(f"  {name}: p_raw {v['raw']:.2f} -> calib {v['calibrated']:.4f} (val rec {v['val_recall']:.1%}, spec {v['val_spec']:.1%})")
print("tflite:", os.path.getsize(f"{OUT}/asthma_v81_float32.tflite"), "bytes | header:", os.path.getsize(f"{OUT}/Asthma_Model_v81_f32.h"), "bytes")"""),
    ("code", f"""# Sao luu tat ca san pham ve Drive
import shutil
for f in ("model_v81_final.keras", "asthma_v81_float32.tflite", "Asthma_Model_v81_f32.h",
          "calibration_v81.json", "val_v81_probs.npz"):
    shutil.copy(f"{{OUT}}/{{f}}", f"{DRIVE}/{{f}}")
    print("backup", f)
print("xong —", DRIVE)"""),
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
