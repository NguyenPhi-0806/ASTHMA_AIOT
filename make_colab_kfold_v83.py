#!/usr/bin/env python3
"""Tao notebook Colab cho v8.3: so sanh paired base v8.2 vs +in-domain.

Ca 2 arm dung CHUNG mot file `features_v83_indomain.npz` va chung mot fold:
  arm base : bo toan bo cua so in-domain khoi tap train, van cham diem tren chung
  arm ind  : hoc du lieu thu tai phong (normal duoc uu tien giu + nhan ban)
=> tap test giong het nhau, chi khac o viec co hoc in-domain hay khong.

Notebook nhung san 3 file thuc thi (base64) + folds json, nen Colab chi can
upload 1 file .npz.

Chay: python3 make_colab_kfold_v83.py
Ra : KFold_v83_Colab.ipynb
"""
import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_NB = os.path.join(HERE, "KFold_v83_Colab.ipynb")
DRIVE = "/content/drive/MyDrive/AI_Train/trainV8"
FILES = ["tools/kfold_v83_data.py", "tools/kfold_v83_train.py", "tools/eval_v83_paired.py",
         "tools/pick_threshold.py"]


def b64(path):
    with open(os.path.join(HERE, path), "rb") as f:
        return base64.b64encode(f.read()).decode()


HEADER = """# K-Fold v8.3 — **paired**: base v8.2 vs +in-domain (dữ liệu thu tại phòng)

**Vì sao không chạy thẳng notebook v8.2 với file mới:** sẽ ra kết quả không dùng được:

1. `GroupKFold` chia lại khi thêm 109 group mới → **79% cửa sổ base đổi fold**, không so sánh được với v8.2.
   (Bản sklearn trên Colab khác bản local: cùng một file vẫn ra phép chia khác. Nên fold ở đây **đọc lại
   từ chính `kfold_v82_fold*_probs.npz`**, không tính lại.)
2. `CAP_NORMAL` + oversample bốc ngẫu nhiên 3000 normal từ pool → 92 cửa sổ thu tại phòng chỉ còn **~1%**
   lớp normal, gần như không thể ảnh hưởng tới tỉ lệ false positive.
3. Cell tìm file của notebook v8.2 luôn trỏ về `features_v82.npz` (đè biến môi trường) → chạy nhầm file.

**v8.3 sửa cả 3 và chạy 2 arm trên cùng một file:**

| arm | tập train | tập test |
|---|---|---|
| `base` | chỉ dữ liệu base (bỏ hết cửa sổ in-domain) | base **+** in-domain |
| `ind` | base + normal/cough thu tại phòng (normal được ưu tiên giữ và nhân bản) | base **+** in-domain |

Hai arm chấm điểm trên **đúng cùng một tập test** → so sánh được theo cặp.

---

**Chuẩn bị**

1. Upload lên Drive `MyDrive/AI_Train/trainV8/`:
   - `features_v83_indomain.npz` (~187 MB) — base v8.2 + 254 cửa sổ normal/cough thu tại phòng
     + 1012 wheeze ICBHI trộn nhiễu phòng
2. Runtime → **T4 GPU**.
3. Run all. Ước tính **~40 phút** (2 arm × ~17 phút).

**Ra:** `kfold_v83_{base,ind}_*` (probs, sweep, summary) + `eval_v83_results.md`.
"""

PREP = '''!nvidia-smi -L 2>/dev/null || echo "khong co GPU, chay CPU (cham hon nhieu)"
import tensorflow as tf
print("TF", tf.__version__, "| GPU:", tf.config.list_physical_devices("GPU"))

from google.colab import drive
drive.mount("/content/drive")

DRIVE = %r
import os
print("Drive:", DRIVE, "| ton tai:", os.path.isdir(DRIVE))
''' % DRIVE

FIND = '''# Tim file features — bao loi ro rang, khong tu roi ve file khac
import os, glob

NAME = "features_v83_indomain.npz"
FEAT = os.path.join(DRIVE, NAME)
if not os.path.exists(FEAT):
    hits = glob.glob("/content/drive/MyDrive/**/" + NAME, recursive=True)
    assert hits, "Khong thay %s — upload len %s" % (NAME, DRIVE)
    FEAT = sorted(hits)[0]
print("%-72s %.0f MB" % (FEAT, os.path.getsize(FEAT) / 1e6))

OUT = "/content/kfold"
os.makedirs(OUT, exist_ok=True)
print("OUT =", OUT)'''

RUN = '''# Nhung san 3 script + folds json (da test o local) roi chay tuan tu 2 arm
import base64, glob, json, os, shutil, subprocess, sys
from pathlib import Path

FILES = json.loads(__FILES__)
for name, blob in FILES.items():
    Path(OUT, name).write_bytes(base64.b64decode(blob))
    print("ghi", name, Path(OUT, name).stat().st_size, "bytes")

FOLDS_JSON = str(Path(OUT, "folds_v82.json"))
Path(FOLDS_JSON).write_bytes(base64.b64decode(__FOLDS__))
fm = json.load(open(FOLDS_JSON))
print("folds:", len(fm), "group |", {k: sum(1 for v in fm.values() if v == k) for k in range(5)})

# Muc do nhan ban normal thu tai phong. 1 = khong nhan ban (~2% lop normal),
# 4 = ~8%, 8 = ~16%. Tang thi co power hon nhung de overfit phong hon.
IND_REPEAT = 4

ARMS = [("base", 0), ("ind", IND_REPEAT)]
for tag, rep in ARMS:
    print("\\n" + "=" * 78)
    print("ARM", tag, "| ind_repeat =", rep)
    print("=" * 78, flush=True)
    env = dict(os.environ)
    env.update(KFOLD_OUT=OUT, KFOLD_TAG=tag, KFOLD_ARM=tag,
               KFOLD_FEATURES=FEAT, KFOLD_FOLDS_JSON=FOLDS_JSON,
               KFOLD_IND_REPEAT=str(rep), PYTHONUNBUFFERED="1", TF_CPP_MIN_LOG_LEVEL="2")
    proc = subprocess.Popen([sys.executable, "-u", str(Path(OUT, "kfold_v83_train.py"))],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, env=env, cwd=OUT)
    for line in proc.stdout:
        print(line, end="", flush=True)
    print("exit", proc.wait())
    # sao luu ngay sau moi arm de khong mat ket qua neu cell bi ngat
    for f in glob.glob("%s/kfold_v83_%s_*" % (OUT, tag)):
        try:
            shutil.copy(f, DRIVE)
        except Exception as e:
            print("[backup loi]", f, e)
print("\\nxong 2 arm")'''

EVAL = '''# Danh gia paired: doc probs cua 2 arm, ap T_new tung fold, bao Wilson 95%
import subprocess, sys
from pathlib import Path
r = subprocess.run([sys.executable, str(Path(OUT, "eval_v83_paired.py")),
                    "--base", "%s/kfold_v83_base" % OUT,
                    "--indomain", "%s/kfold_v83_ind" % OUT,
                    "--out", "%s/eval_v83_results" % OUT],
                   text=True, capture_output=True)
print(r.stdout)
if r.returncode:
    print(r.stderr[-4000:])
print("exit", r.returncode)'''

THRESH = '''# (tuy chon) Chon nguong theo ngan sach false-positive, thay cho F-beta luc train
import subprocess, sys
from pathlib import Path
for tgt in (0.05, 0.10):
    print("\\n" + "=" * 70)
    print("Ngan sach FPR = %.0f%%" % (100 * tgt))
    r = subprocess.run([sys.executable, str(Path(OUT, "pick_threshold.py")),
                        "--probs", "%s/kfold_v83_ind" % OUT, "--target-fpr", str(tgt)],
                       text=True, capture_output=True)
    print(r.stdout[-4000:])
    if r.returncode:
        print(r.stderr[-2000:]) 
'''

BACKUP = '''# Sao luu toan bo ket qua ve Drive
import glob, os, shutil
n = 0
for pat in ("kfold_v83_*.json", "kfold_v83_*_probs.npz", "kfold_v83_*_sweep.npy",
            "eval_v83_results.*"):
    for f in glob.glob("%s/" % OUT + pat):
        shutil.copy(f, DRIVE); n += 1
print("da sao luu", n, "file ->", DRIVE)
for f in sorted(glob.glob(DRIVE + "/eval_v83_results.*")):
    print(" ", os.path.basename(f))'''


def mk(kind, src):
    lines = src.split("\n")
    return {"cell_type": kind, "metadata": {},
            "source": [l + ("\n" if i < len(lines) - 1 else "") for i, l in enumerate(lines)]}


def code(src):
    c = mk("code", src)
    c.update(execution_count=None, outputs=[])
    return c


files_b64 = {os.path.basename(p): b64(p) for p in FILES}
folds_b64 = base64.b64encode(open(os.path.join(HERE, "trainV8/folds_v82.json"), "rb").read()).decode()
run_src = (RUN.replace("__FILES__", repr(json.dumps(files_b64)))
              .replace("__FOLDS__", repr(folds_b64)))

nb = {"cells": [
    mk("markdown", HEADER),
    code(PREP),
    code(FIND),
    mk("markdown", "## Chạy 2 arm (base → ind), cùng fold và cùng tập test, log realtime"),
    code(run_src),
    mk("markdown", "## Đánh giá paired"),
    code(EVAL),
    mk("markdown", "## (Tuỳ chọn) Chọn ngưỡng theo ngân sách false-positive"),
    code(THRESH),
    code(BACKUP),
], "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                "kernelspec": {"display_name": "Python 3", "name": "python3"},
                "language_info": {"name": "python"}},
    "nbformat": 4, "nbformat_minor": 0}
with open(OUT_NB, "w", encoding="utf8") as f:
    json.dump(nb, f, ensure_ascii=False, indent=1)
print("OK", OUT_NB, "| cells:", len(nb["cells"]), "| nhung:", ", ".join(files_b64))
