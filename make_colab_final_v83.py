#!/usr/bin/env python3
"""Tao notebook Colab: train model CUOI v8.3 (3 lop, co du lieu phong) -> header firmware.

Khac ban v8.1:
  * features = features_v8_indomain.npz  (base v8 3 lop + du lieu thu tai phong)
  * chon normal bang `choose_normals` cua kfold_v83_data -> giu du du lieu phong
    (ban v8.1 boc ngau nhien 3000 nen du lieu phong con ~1%)
  * KHOP CONTRACT FIRMWARE: out [1,3] softmax + [1,1] wheeze, khong doi ai_infer
  * kiem va fit nguong tren chinh clip thu bang mach (val), bao FPR thuc do

Chay: python3 make_colab_final_v83.py
Ra  : Train_Final_v83_Colab.ipynb
"""
import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_NB = os.path.join(HERE, "Train_Final_v83_Colab.ipynb")
DRIVE = "/content/drive/MyDrive/AI_Train/trainV8"

SCRIPT = '''"""Train model cuoi v8.3 (3 lop + du lieu phong) + Platt + nguong + export header."""
import os, sys, json, time
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import numpy as np
import tensorflow as tf
from sklearn.metrics import roc_auc_score
from sklearn.linear_model import LogisticRegression

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kfold_v83_data as KD

OUT = os.environ.get("KFOLD_OUT", "/content/kfold")
FEAT = os.environ["KFOLD_FEATURES"]
DRIVE = os.environ.get("V83_DRIVE", "/content/drive/MyDrive/AI_Train/trainV8")
os.makedirs(OUT, exist_ok=True)
SEED = 42
CAP = 3000
IND_REPEAT = float(os.environ.get("KFOLD_IND_REPEAT", "4"))
# "1" (mac dinh) = giu wheeze tron nhieu (bien the B)
# "0"           = bo wheeze tron nhieu, chi hoc normal/cough phong (bien the A)
KEEP_WZ = os.environ.get("KHOA_INROOM_WZ", "1") != "0"
TARGET_FPR = float(os.environ.get("TARGET_FPR", "0.02"))
# quy uoc ten file DUY NHAT: B -> "calibration_v83.json", A -> "calibration_v83_A.json"
TF = "" if KEEP_WZ else "_A"
SUFFIX = "B" if KEEP_WZ else "A"
HEADER_NAME = f"Asthma_Model_v83{TF}_f32.h"


def log(*a):
    print(*a, flush=True)


d = np.load(FEAT, allow_pickle=True)
X, y = d["X"], d["y"].astype(np.int64)
src = np.array([str(s) for s in d["source"]])
groups = np.array([str(g) for g in d["groups"]])
NCLS = int(y.max()) + 1
assert NCLS == 3, "can features 3 lop (khop contract firmware); base features_v8.npz"
is_ind = np.array([s.startswith("indomain") for s in src])
log("features:", FEAT, X.shape, "| nhan:", np.bincount(y, minlength=3).tolist())
log("in-domain: normal %d cua so, cough %d, wheeze nhieu %d"
    % (int((is_ind & (y == 0)).sum()), int((is_ind & (y == 1)).sum()),
       int((src == "indomain_wz").sum())))

# ---------- 1) val theo group (12.5%, seed 42 — cung convention kfold) --------
rng = np.random.default_rng(SEED)
gp = np.unique(groups)
vg = rng.choice(gp, max(1, int(round(0.125 * len(gp)))), replace=False)
va = np.where(np.isin(groups, vg))[0]
tr = np.where(~np.isin(groups, vg))[0]
assert not (set(groups[tr]) & set(groups[va]))

# `drop` = mau bi loai khoi train cua arm base. Bien the A giu wheeze tong hop
# o ca 2 arm, chi loai normal/cough phong -> do duoc tac dong rieng cua kien truc.
data = dict(y=y, src=src, is_ind=is_ind,
            drop=is_ind if KEEP_WZ else (is_ind & (src != "indomain_wz")))
keep, st = KD.choose_normals(tr, data, rng, cap=CAP, ind_repeat=IND_REPEAT)
tr_non0 = tr[y[tr] != 0]
tr = np.sort(np.concatenate([tr_non0, keep]))


def oversample_to(idx, cls, target):
    pool = idx[y[idx] == cls]
    if len(pool) >= target:
        return idx
    return np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])


tr = oversample_to(tr, 2, int(1.3 * CAP))
tr = oversample_to(tr, 1, int(0.35 * CAP))
tr = np.sort(tr)
if not KEEP_WZ:
    tr = tr[src[tr] != "indomain_wz"]
    log("KHONG dung wheeze tron nhieu (KHOA_INROOM_WZ=0) -> bien the A")
log("train", np.bincount(y[tr], minlength=3).tolist(), "| val", np.bincount(y[va], minlength=3).tolist())
log("normal in-domain trong train: %d cua so (%.1f%% lop normal), wheeze nhieu: %d"
    % (st["ind_norm_used"], 100.0 * st["ind_norm_used"] / max(len(keep), 1),
       int((src[tr] == "indomain_wz").sum())))


# ---------- 2) train (protocol v8: 100 epochs, checkpoint val wheeze-AUC) -----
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
                        name="Asthma_MT_v83_final")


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
path_keras = f"{OUT}/model_v83{TF}_final.keras"

ds_tr = (tf.data.Dataset.from_tensor_slices((Xtr, ytr)).shuffle(4096, seed=SEED)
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
            self.model.save(path_keras)
        else:
            self.wait += 1
            if self.wait >= self.patience:
                log("  early stop (wheeze-AUC)")
                self.model.stop_training = True


t0 = time.time()
cb = AUCBest()
model.fit(ds_tr, validation_data=tf.data.Dataset.from_tensor_slices(
    (Xva, (y[va], yva_wz.astype(np.float32)))).batch(256),
    epochs=100, callbacks=[cb], verbose=0)
log("train xong %.1f phut, best val wheeze-AUC=%.4f" % ((time.time() - t0) / 60, cb.best))
model = tf.keras.models.load_model(path_keras)

# ---------- 3) Platt tren val ------------------------------------------------
pv_cls, pv_wz = model.predict(Xva, verbose=0)
pv_wz = pv_wz[:, 0]
pos = yva_wz == 1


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
pcal = cal(pv_wz)
log("PLATT a=%.4f b=%.4f | VAL ECE %.3f -> %.3f" % (a_, b_, ece(pv_wz, yva_wz), ece(pcal, yva_wz)))
log("VAL wheeze-AUC %.4f" % roc_auc_score(yva_wz, pv_wz))

# ---------- 4) nguong: mo neo cu + fit tren clip thu bang mach -----------------
anchors = {}
for name, raw in (("T_ALERT", 0.40), ("T_CONFIRM", 0.70)):
    calT = float(cal(np.array([raw]))[0])
    anchors[name] = dict(raw=raw, calibrated=round(calT, 4),
                         val_recall=round(float((pcal[pos] >= calT).mean()), 4),
                         val_spec=round(float((pcal[~pos] < calT).mean()), 4))
    log("  %s: p_raw %.2f -> calib %.4f | val rec %.1f%% spec %.1f%%"
        % (name, raw, calT, 100 * anchors[name]["val_recall"], 100 * anchors[name]["val_spec"]))

src_va = src[va]
ind_norm = (src_va == "indomain") & (y[va] == 0)
ind_wz = (src_va == "indomain_wz") & (y[va] == 2)
inroom = dict(n_normal=int(ind_norm.sum()), n_wheeze=int(ind_wz.sum()))
if inroom["n_normal"] >= 8:
    Ts = np.round(np.arange(0.02, 0.96, 0.01), 2)
    fpr = np.array([float((pcal[ind_norm] >= t).mean()) for t in Ts])
    rec = np.array([float((pcal[ind_wz] >= t).mean()) if inroom["n_wheeze"] else np.nan for t in Ts])
    ok = np.where(fpr <= TARGET_FPR)[0]
    if len(ok):
        j = int(ok[0])                       # T nho nhat thoa FPR -> recall cao nhat
        inroom.update(fit_T=float(Ts[j]), target_fpr=TARGET_FPR,
                      achieved_fpr=round(float(fpr[j]), 4),
                      recall_at_fit=round(float(rec[j]), 4) if not np.isnan(rec[j]) else None)
        log("IN-ROOM fit: T=%.2f -> FPR %.1f%% (muc tieu %.0f%%), recall wheeze phong %.1f%% "
            "(n normal=%d, n wheeze=%d)"
            % (Ts[j], 100 * fpr[j], 100 * TARGET_FPR,
               100 * (rec[j] if not np.isnan(rec[j]) else -1),
               inroom["n_normal"], inroom["n_wheeze"]))
        if inroom["n_normal"] < 20:
            log("  [CANH BAO] chi %d cua so normal trong val -> T nay chua dang tin,"
                " nen giu mo neo 0.40 va kiem lai khi co buoi thu moi" % inroom["n_normal"])
    else:
        log("IN-ROOM: khong nguong nao dat FPR <= %.0f%%" % (100 * TARGET_FPR))
    inroom["fpr_at_T_ALERT"] = round(float((pcal[ind_norm] >= anchors["T_ALERT"]["calibrated"]).mean()), 4)
    inroom["recall_at_T_ALERT"] = round(float((pcal[ind_wz] >= anchors["T_ALERT"]["calibrated"]).mean()), 4) \\
        if inroom["n_wheeze"] else None
    log("IN-ROOM @T_ALERT: FPR %.1f%% (n=%d), recall wheeze %.1f%% (n=%d)"
        % (100 * inroom["fpr_at_T_ALERT"], inroom["n_normal"],
           100 * (inroom["recall_at_T_ALERT"] or 0), inroom["n_wheeze"]))
else:
    log("[CANH BAO] val chi co %d cua so normal phong -> khong fit nguong, giu mo neo 0.40/0.70"
        % inroom["n_normal"])
    inroom["skipped"] = True

# ---------- 5) export ---------------------------------------------------------
conv = tf.lite.TFLiteConverter.from_keras_model(model)
tfl = conv.convert()
open(f"{OUT}/asthma_v83{TF}_float32.tflite", "wb").write(tfl)
log("tflite:", len(tfl), "bytes")

it = tf.lite.Interpreter(model_content=tfl)
it.allocate_tensors()
ins = it.get_input_details()[0]
outs = it.get_output_details()
log("contract: in", ins["shape"], ins["dtype"], "| out:",
    [(list(o["shape"]), o["dtype"].__name__) for o in outs])
assert list(ins["shape"]) == [1, 64, 129, 1], "contract input khong khop firmware"
assert any(list(o["shape"]) == [1, 3] for o in outs), "thieu output softmax 3 lop"

hex_lines, buf = [], []
for i, by in enumerate(tfl):
    buf.append(f"0x{by:02x}")
    if (i + 1) % 12 == 0:
        hex_lines.append("    " + ", ".join(buf))
        buf = []
if buf:
    hex_lines.append("    " + ", ".join(buf))
header = ("#ifndef ASTHMA_MODEL_H\\n#define ASTHMA_MODEL_H\\n\\n"
          + f"// TinyML model: {len(tfl):,} bytes\\n"
          + "// v8.3: 3 lop + du lieu thu tai phong (INMP441), cung contract v8.1\\n"
          + f"// nguong raw T_ALERT 0.40 / T_CONFIRM 0.70 -> calib {anchors['T_ALERT']['calibrated']:.4f}"
            f" / {anchors['T_CONFIRM']['calibrated']:.4f}\\n"
          + f"const int model_data_len = {len(tfl)};\\n\\n"
          + "const unsigned char model_data[] __attribute__((aligned(4))) = {\\n"
          + ",\\n".join(hex_lines) + "\\n};\\n\\n#endif // ASTHMA_MODEL_H\\n")
open(f"{OUT}/{HEADER_NAME}", "w").write(header)

calib = dict(version="v8.3-final", date=time.strftime("%Y-%m-%d"), seed=SEED,
             protocol="3 lop (khop firmware), epochs 100, checkpoint val wheeze-AUC, "
                      "choose_normals uu tien du lieu phong, train tat ca tru 12.5% group val",
             features=os.path.basename(FEAT), n_windows=int(len(y)),
             ind_repeat=IND_REPEAT, keep_wz_noisy=KEEP_WZ, inroom_train=dict(
                 normal=int(st["ind_norm_used"]), wheeze_noisy=int((src[tr] == "indomain_wz").sum())),
             platt_a=a_, platt_b=b_,
             ece_val_before=round(ece(pv_wz, yva_wz), 4),
             ece_val_after=round(ece(pcal, yva_wz), 4),
             anchors=anchors, inroom_val=inroom,
             val_wheeze_auc=round(float(roc_auc_score(yva_wz, pv_wz)), 4),
             n_train=int(len(tr)), n_val=int(len(va)))
json.dump(calib, open(f"{OUT}/calibration_v83{TF}.json", "w"), indent=1)
np.savez(f"{OUT}/val_v83{TF}_probs.npz", cls=pv_cls, wz=pv_wz, y=y[va], src=src_va, groups=groups[va])
log("xong: model + tflite + %s + calibration_v83%s.json" % (HEADER_NAME, TF))
'''

DRIVER = '''# Chay trong subprocess: log realtime, khong mat ket qua neu cell bi ngat.
import base64, os, subprocess, sys
from pathlib import Path

OUT = os.environ["KFOLD_OUT"]
os.makedirs(OUT, exist_ok=True)
for name, blob in (("kfold_v83_data.py", DATA_B64), ("train_final_v83.py", SCRIPT_B64)):
    Path(OUT, name).write_bytes(base64.b64decode(blob))
env = dict(os.environ)
env["PYTHONUNBUFFERED"] = "1"
proc = subprocess.Popen([sys.executable, "-u", f"{OUT}/train_final_v83.py"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                        text=True, env=env, cwd=OUT)
for line in proc.stdout:
    print(line, end="", flush=True)
print("exit", proc.wait())'''

HEADER_MD = """# Train model **cuối v8.3** — 3 lớp + dữ liệu phòng → header firmware

**Vì sao 3 lớp:** firmware đang dùng contract `out [1,3] + [1,1]`. v8.2/v8.3 thử 4 lớp
(`other_abnormal`) nhưng mục 8 của báo cáo cho thấy lớp 3 là "bãi chứa": 80% cửa sổ bị gọi
`other` thực ra là Normal, normal recall tụt còn 44%. Nên bản triển khai giữ **3 lớp** và
giữ nguyên `ai_infer` — không phải sửa firmware.

**Khác bản v8.1:**
- `features_v8_indomain.npz` (base 3 lớp + 70 clip normal + 163 clip cough thu bằng mạch)
- `choose_normals` của `kfold_v83_data`: giữ đủ cửa sổ phòng rồi mới lấp bằng base
  (bản v8.1 bốc ngẫu nhiên 3000 nên dữ liệu phòng chỉ còn ~1%)
- **Kiểm và fit ngưỡng trên chính clip thu bằng mạch** (tập val), báo FPR thực đo

**Chuẩn bị:** `features_v8_indomain.npz` (~175 MB) ở Drive `MyDrive/AI_Train/trainV8/`.
Runtime T4. Run all (~6 phút).

**Ra** (bien the A, hau to `A`): `Asthma_Model_v83A_f32.h`, `asthma_v83A_float32.tflite`,
`calibration_v83_A.json`, `model_v83A_final.keras`, `val_v83_A_probs.npz` — tự sao lưu về Drive.
"""


def mk(kind, src):
    lines = src.split("\n")
    return {"cell_type": kind, "metadata": {},
            "source": [l + ("\n" if i < len(lines) - 1 else "") for i, l in enumerate(lines)]}


def code(src):
    c = mk("code", src)
    c.update(execution_count=None, outputs=[])
    return c


def main():
    data_src = open(os.path.join(HERE, "tools/kfold_v83_data.py"), encoding="utf8").read()
    cells = [
        mk("markdown", HEADER_MD),
        code("""!nvidia-smi -L 2>/dev/null || echo "khong co GPU, chay CPU (cham hon)"
import tensorflow as tf
print("TF", tf.__version__, "| GPU:", tf.config.list_physical_devices("GPU"))

from google.colab import drive
drive.mount("/content/drive")

""" + f"DRIVE = {DRIVE!r}\n" + """import os
os.environ["V83_DRIVE"] = DRIVE
print("Drive:", DRIVE, "| ton tai:", os.path.isdir(DRIVE))"""),
        code("""# Tim features_v8_indomain.npz tren Drive
import os, glob
NAME = "features_v8_indomain.npz"
CAND = os.path.join(DRIVE, NAME)
if not os.path.exists(CAND):
    hits = glob.glob("/content/drive/MyDrive/**/" + NAME, recursive=True)
    assert hits, "Khong thay %s tren Drive" % NAME
    CAND = sorted(hits)[0]
print("dung:", CAND, "| %.0f MB" % (os.path.getsize(CAND) / 1e6))
os.environ["KFOLD_FEATURES"] = CAND
os.environ["KFOLD_OUT"] = "/content/kfold"
os.environ["KHOA_INROOM_WZ"] = "0"     # bien the A: khong hoc wheeze tron nhieu
os.environ["KFOLD_VARIANT"] = "A"
os.makedirs("/content/kfold", exist_ok=True)"""),
        mk("markdown", "## Train + Platt + ngưỡng + xuất header"),
        code("SCRIPT_B64 = " + repr(base64.b64encode(SCRIPT.encode()).decode()) + "\n"
             + "DATA_B64 = " + repr(base64.b64encode(data_src.encode()).decode()) + "\n" + DRIVER),
        mk("markdown", "## Kết quả"),
        code("""import glob, json, os
SUFFIX = "A" if os.environ.get("KFOLD_VARIANT", "B") == "A" else "B"
TF = "" if SUFFIX == "B" else "_A"
p = f"{OUT}/calibration_v83{TF}.json"
assert os.path.exists(p), ("khong thay %s — cell train da chay xong chua? co: %s"
                           % (p, sorted(os.path.basename(f) for f in glob.glob(f"{OUT}/*"))))
c = json.load(open(p))
print("version:", c["version"], "| keep_wz_noisy:", c.get("keep_wz_noisy"), "| features:", c["features"])
print("val wheeze-AUC:", c["val_wheeze_auc"], "| ECE:", c["ece_val_before"], "->", c["ece_val_after"])
for name, v in c["anchors"].items():
    print("  %s: p_raw %.2f -> calib %.4f (val rec %.1f%%, spec %.1f%%)"
          % (name, v["raw"], v["calibrated"], 100 * v["val_recall"], 100 * v["val_spec"]))
print("in-room val:", json.dumps(c["inroom_val"], ensure_ascii=False))
for f in sorted(glob.glob(f"{OUT}/*v83{TF}*")):
    print(" ", os.path.basename(f), os.path.getsize(f), "bytes")"""),
        code("""# Sao luu san pham ve Drive (ten file doi theo bien the A/B)
import glob, os, shutil
SUFFIX = "A" if os.environ.get("KFOLD_VARIANT", "B") == "A" else "B"
TF = "" if SUFFIX == "B" else "_A"
files = (glob.glob(f"{OUT}/model_v83{TF}_final.keras")
         + glob.glob(f"{OUT}/asthma_v83{TF}_float32.tflite")
         + glob.glob(f"{OUT}/*v83{TF}*_f32.h")
         + glob.glob(f"{OUT}/calibration_v83{TF}.json")
         + glob.glob(f"{OUT}/val_v83{TF}_probs.npz"))
assert files, "khong thay san pham trong %s" % OUT
os.makedirs(DRIVE, exist_ok=True)
print("Drive:", DRIVE, "| ton tai:", os.path.isdir(DRIVE))
for f in files:
    shutil.copy(f, DRIVE)
    print("backup", os.path.basename(f))
print("xong —", DRIVE)"""),
    ]
    nb = {"cells": cells,
          "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                       "kernelspec": {"display_name": "Python 3", "name": "python3"},
                       "language_info": {"name": "python"}},
          "nbformat": 4, "nbformat_minor": 0}
    with open(OUT_NB, "w", encoding="utf8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print("OK", OUT_NB, "| cells:", len(nb["cells"]))


if __name__ == "__main__":
    main()
