#!/usr/bin/env python3
"""Tao notebook Colab cho v8.3 / danh gia cheo buoi.

Ca 2 arm dung CHUNG mot file features va chung mot fold:
  arm base : bo toan bo cua so in-domain khoi tap train, van cham diem tren chung
  arm ind  : hoc du lieu thu tai phong (normal duoc uu tien giu + nhan ban)
=> tap test giong het nhau, chi khac o viec co hoc in-domain hay khong.

Notebook nhung san 4 file thuc thi (base64) + folds json, nen Colab chi can
upload 1 file .npz.

Mac dinh (chia fold theo file):
  python3 make_colab_kfold_v83.py

Cheo buoi (chia fold theo buoi thu, xem tools/make_session_folds.py):
  python3 make_colab_kfold_v83.py \\
      --folds trainV8/folds_session.json \\
      --nb-out KSession_Colab.ipynb --name kfold_cs \\
      --note "Danh gia cheo buoi: moi fold giu lai NGUYEN mot buoi thu."
"""
import argparse
import base64
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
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

**Ra:** `@@NAME@@_{base,ind}_*` (probs, sweep, summary) + `@@NAME@@_eval.md`.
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

NAME = "@@FEATNAME@@"
FEAT = os.path.join(DRIVE, NAME)
if not os.path.exists(FEAT):
    hits = glob.glob("/content/drive/MyDrive/**/" + NAME, recursive=True)
    assert hits, "Khong thay %s — upload len %s" % (NAME, DRIVE)
    FEAT = sorted(hits)[0]
print("%-72s %.0f MB" % (FEAT, os.path.getsize(FEAT) / 1e6))

OUT = "/content/kfold"
os.makedirs(OUT, exist_ok=True)
print("OUT =", OUT)'''

RUN = '''# Nhung san 4 script + folds json (da test o local) roi chay tuan tu 2 arm
import base64, glob, json, os, shutil, subprocess, sys
from pathlib import Path

FILES = json.loads(__FILES__)
for name, blob in FILES.items():
    Path(OUT, name).write_bytes(base64.b64decode(blob))
    print("ghi", name, Path(OUT, name).stat().st_size, "bytes")

FOLDS_JSON = str(Path(OUT, "@@FOLDSFILE@@"))
Path(FOLDS_JSON).write_bytes(base64.b64decode(__FOLDS__))
fm = json.load(open(FOLDS_JSON))
nfold = max(fm.values()) + 1
print("folds:", len(fm), "group | so fold:", nfold,
      "|", {k: sum(1 for v in fm.values() if v == k) for k in range(nfold)})

SESS_JSON = __SESSIONS__
SESS = json.loads(SESS_JSON) if SESS_JSON else {}
if SESS:
    for k in sorted(SESS, key=int):
        v = SESS[k]
        print("  fold %s = buoi %s (%d clip, trong do %d clip normal)"
              % (k, v["session"], v["all"], v["normal"]))

# Muc do nhan ban normal thu tai phong. 1 = khong nhan ban (~2% lop normal),
# 4 = ~8%, 8 = ~16%. Tang thi co power hon nhung de overfit phong hon.
IND_REPEAT = 4

# KHOA_INROOM_WZ=1 (mac dinh): arm base bo HET du lieu phong, ke ca wheeze tron
#   nhieu -> base la v8.2 sach.
# KHOA_INROOM_WZ=0: chi bo normal/cough phong, GIU wheeze tron nhieu o ca 2 arm
#   -> do xem recall ICBHI sup la do kien truc 3 lop hay do wheeze tong hop.
os.environ["KHOA_INROOM_WZ"] = "@@KWZ@@"
print("KHOA_INROOM_WZ =", os.environ["KHOA_INROOM_WZ"])

ARMS = [("base", 0), ("ind", IND_REPEAT)]
for tag, rep in ARMS:
    print("\\n" + "=" * 78)
    print("ARM", tag, "| ind_repeat =", rep)
    print("=" * 78, flush=True)
    env = dict(os.environ)
    env.update(KFOLD_OUT=OUT, KFOLD_TAG=tag, KFOLD_ARM=tag, KFOLD_NAME="@@NAME@@",
               KFOLD_FEATURES=FEAT, KFOLD_FOLDS_JSON=FOLDS_JSON,
               KFOLD_IND_REPEAT=str(rep), PYTHONUNBUFFERED="1", TF_CPP_MIN_LOG_LEVEL="2")
    proc = subprocess.Popen([sys.executable, "-u", str(Path(OUT, "kfold_v83_train.py"))],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, env=env, cwd=OUT)
    for line in proc.stdout:
        print(line, end="", flush=True)
    print("exit", proc.wait())
    # sao luu ngay sau moi arm de khong mat ket qua neu cell bi ngat
    for f in glob.glob("%s/@@NAME@@_%s_*" % (OUT, tag)):
        try:
            shutil.copy(f, DRIVE)
        except Exception as e:
            print("[backup loi]", f, e)
print("\\nxong 2 arm")'''

EVAL = '''# Danh gia paired: doc probs cua 2 arm, ap T_new tung fold, bao Wilson 95%
import subprocess, sys
from pathlib import Path
r = subprocess.run([sys.executable, str(Path(OUT, "eval_v83_paired.py")),
                    "--base", "%s/@@NAME@@_base" % OUT,
                    "--indomain", "%s/@@NAME@@_ind" % OUT,
                    "--out", "%s/@@NAME@@_eval" % OUT],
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
                        "--probs", "%s/@@NAME@@_ind" % OUT, "--target-fpr", str(tgt)],
                       text=True, capture_output=True)
    print(r.stdout[-4000:])
    if r.returncode:
        print(r.stderr[-2000:])
'''

BACKUP = '''# Sao luu toan bo ket qua ve Drive
import glob, os, shutil
n = 0
for pat in ("@@NAME@@_*.json", "@@NAME@@_*_probs.npz", "@@NAME@@_*_sweep.npy",
            "@@NAME@@_eval.*"):
    for f in glob.glob("%s/" % OUT + pat):
        shutil.copy(f, DRIVE); n += 1
print("da sao luu", n, "file ->", DRIVE)
for f in sorted(glob.glob(DRIVE + "/@@NAME@@_eval.*")):
    print(" ", os.path.basename(f))'''


def mk(kind, src):
    lines = src.split("\n")
    return {"cell_type": kind, "metadata": {},
            "source": [l + ("\n" if i < len(lines) - 1 else "") for i, l in enumerate(lines)]}


def code(src):
    c = mk("code", src)
    c.update(execution_count=None, outputs=[])
    return c


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--folds", default="trainV8/folds_v82.json")
    ap.add_argument("--features", default="features_v83_indomain.npz")
    ap.add_argument("--nb-out", default="KFold_v83_Colab.ipynb")
    ap.add_argument("--name", default="kfold_v83", help="tien to file ket qua tren Colab")
    ap.add_argument("--note", default="", help="ghi chu chen ngay duoi tieu de")
    ap.add_argument("--keep-wz-noisy", default="1",
                    help="1 = base bo het du lieu phong (mac dinh); "
                         "0 = giu wheeze tron nhieu o ca 2 arm (do tac dong kien truc)")
    ap.add_argument("--sessions", default="",
                    help="json tu make_session_folds.py --sessions-out, de in fold nao la buoi nao")
    a = ap.parse_args()

    files_b64 = {os.path.basename(p): b64(p) for p in FILES}
    folds_path = os.path.join(HERE, a.folds)
    folds_b64 = base64.b64encode(open(folds_path, "rb").read()).decode()
    folds_file = os.path.basename(a.folds)

    def sub(s):
        return (s.replace("@@NAME@@", a.name)
                 .replace("@@FEATNAME@@", a.features)
                 .replace("@@FOLDSFILE@@", folds_file)
                 .replace("@@KWZ@@", a.keep_wz_noisy))

    sess_json = "null"
    if a.sessions:
        sess_path = os.path.join(HERE, a.sessions)
        sess_json = repr(open(sess_path, encoding="utf8").read())
    run_src = (sub(RUN).replace("__FILES__", repr(json.dumps(files_b64)))
                        .replace("__FOLDS__", repr(folds_b64))
                        .replace("__SESSIONS__", sess_json))
    header = sub(HEADER)
    if a.note:
        header += "\n> **" + a.note + "**\n"

    nb = {"cells": [
        mk("markdown", header),
        code(PREP),
        code(sub(FIND)),
        mk("markdown", "## Chạy 2 arm (base → ind), cùng fold và cùng tập test, log realtime"),
        code(run_src),
        mk("markdown", "## Đánh giá paired"),
        code(sub(EVAL)),
        mk("markdown", "## (Tuỳ chọn) Chọn ngưỡng theo ngân sách false-positive"),
        code(sub(THRESH)),
        code(sub(BACKUP)),
    ], "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                    "kernelspec": {"display_name": "Python 3", "name": "python3"},
                    "language_info": {"name": "python"}},
        "nbformat": 4, "nbformat_minor": 0}
    out = os.path.join(HERE, a.nb_out)
    with open(out, "w", encoding="utf8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print("OK", out, "| cells:", len(nb["cells"]), "| name:", a.name,
          "| folds:", a.folds, "| nhung:", ", ".join(files_b64))


if __name__ == "__main__":
    main()
