#!/usr/bin/env python3
"""Test TU DONG cho notebook train cuoi (Train_Final_v83_Colab.ipynb).

Muc dich: khong con "sua xong roi chay tren Colab moi biet loi". Script nay:
  1. moi cell compile duoc
  2. SCRIPT_B64 / DATA_B64 giai ma duoc, AST hop le, DATA == tools/kfold_v83_data.py
  3. CHAY THAT phan chon du lieu cua script sinh ra (khong can TensorFlow)
     va kiem train set dung thiet ke A/B (wheeze tong hop co mat hay khong)
  4. kiem quy uoc ten file (A: *_v83_A_*, B: *_v83_*) khop giua script va cac cell
  5. chay cell ket qua + cell sao luu tren file gia, xac nhan khong loi ten

Chay: ~/.venv-ai/bin/python tools/test_train_final_v83.py
Exit != 0 neu co loi.
"""
import ast
import base64
import glob
import json
import os
import shutil
import sys
import tempfile
import types

import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
NB = os.path.join(ROOT, "Train_Final_v83_Colab.ipynb")
DATA_MOD = os.path.join(ROOT, "tools/kfold_v83_data.py")
FEAT3 = os.path.join(ROOT, "trainV8/features_v8_indomain.npz")

FAILS = []


def check(cond, msg):
    print(("  OK   " if cond else "  FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main():
    nb = json.load(open(NB))

    print("[1] compile moi cell")
    for i, c in enumerate(nb["cells"]):
        if c["cell_type"] != "code":
            continue
        src = "\n".join(l for l in "".join(c["source"]).split("\n")
                        if not l.lstrip().startswith("!"))
        try:
            compile(src, f"cell{i}", "exec")
            check(True, f"cell {i} compile")
        except SyntaxError as e:
            check(False, f"cell {i} compile: {e}")

    print("\n[2] script nhung")
    src = "".join(nb["cells"][4]["source"])
    ns = {}
    tmp = tempfile.mkdtemp(prefix="tfv83_")
    os.environ["KFOLD_OUT"] = tmp
    try:
        exec(compile(src, "run_cell", "exec"), ns)
    except SystemExit:
        pass
    sc = base64.b64decode(ns["SCRIPT_B64"]).decode()
    ds = base64.b64decode(ns["DATA_B64"]).decode()
    for name, code in (("SCRIPT", sc), ("DATA", ds)):
        try:
            ast.parse(code)
            check(True, name + " parse")
        except SyntaxError as e:
            check(False, name + " parse: " + str(e))
    check(ds == open(DATA_MOD, encoding="utf8").read(), "DATA_B64 == tools/kfold_v83_data.py")

    # tach phan chon du lieu (truoc khi import tensorflow)
    cut = sc.index("# ---------- 2) train")
    data_only = os.path.join(tmp, "data_only.py")
    open(data_only, "w").write(sc[:cut])

    print("\n[3] chay that phan chon du lieu (khong can TF)")
    for variant in ("A", "B"):
        keep = variant == "B"
        env = dict(KHOA_INROOM_WZ="1" if keep else "0",
                   KFOLD_FEATURES=FEAT3, KFOLD_OUT=tmp)
        run = run_data(data_only, env, tmp)
        if run is None:
            check(False, f"bien the {variant}: chay that that bai")
            continue
        tr, y, src_arr = run
        n_wz = int((src_arr[tr] == "indomain_wz").sum())
        n_norm = int(((src_arr[tr] == "indomain") & (y[tr] == 0)).sum())
        dist = np.bincount(y[tr], minlength=3).tolist()
        if keep:
            check(n_wz > 0, f"B: co wheeze tong hop trong train ({n_wz})")
            check(n_norm > 0, f"B: co normal phong trong train ({n_norm})")
        else:
            check(n_wz == 0, f"A: KHONG co wheeze tong hop ({n_wz})")
            check(n_norm > 0, f"A: co normal phong trong train ({n_norm})")
        check(dist[0] == dist[1] == dist[2] or min(dist) > 0, f"{variant}: dist {dist}")

    print("\n[4] quy uoc ten file")
    for keep, expect in ((False, ("calibration_v83_A.json", "Asthma_Model_v83_A_f32.h")),
                         (True, ("calibration_v83.json", "Asthma_Model_v83_f32.h"))):
        tf = "" if keep else "_A"
        check(f'f"{{OUT}}/calibration_v83{{TF}}.json"' in sc, f"SCRIPT dung TF cho calibration ({tf or 'B'})")
        check("HEADER_NAME = f\"Asthma_Model_v83{TF}_f32.h\"" in sc, "SCRIPT dung TF cho header")

    print("\n[5] cell ket qua + sao luu tren file gia (bien the A)")
    out = tempfile.mkdtemp(prefix="tfv83_cells_")
    drv = os.path.join(out, "drive")
    json.dump(dict(version="v8.3-final", keep_wz_noisy=False, features="x",
                   val_wheeze_auc=0.9, ece_val_before=0.1, ece_val_after=0.02,
                   anchors={"T_ALERT": dict(raw=0.4, calibrated=0.1665,
                                            val_recall=0.9, val_spec=0.7)},
                   inroom_val={"n_normal": 28}),
              open(os.path.join(out, "calibration_v83_A.json"), "w"))
    open(os.path.join(out, "Asthma_Model_v83_A_f32.h"), "w").write("x")
    open(os.path.join(out, "asthma_v83_A_float32.tflite"), "wb").write(b"x" * 64)
    # notebook dung global OUT/DRIVE (cell 2 dat), nen phai nap dung hai ten do
    for idx in (6, 7):
        code = "".join(nb["cells"][idx]["source"])
        os.environ["KFOLD_VARIANT"] = "A"
        try:
            exec(compile(code, f"cell{idx}", "exec"),
                 {"OUT": out, "DRIVE": drv, "os": os, "json": json,
                  "glob": glob, "shutil": shutil})
            check(True, f"cell {idx} chay duoc")
        except Exception as e:
            check(False, f"cell {idx} loi: {type(e).__name__}: {e}")
    got = sorted(os.path.basename(f) for f in glob.glob(drv + "/*"))
    check(any("v83_A" in g for g in got), "sao luu dung ten A: %s" % got)

    shutil.rmtree(tmp, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
    print("\n%d loi" % len(FAILS))
    return 1 if FAILS else 0


def run_data(data_only, env, tmp):
    """Chay data_only.py trong tien trinh rieng voi stub tensorflow/sklearn."""
    os.environ.update(env)
    sys.path.insert(0, tmp)
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    tf = types.ModuleType("tensorflow")
    tf.keras = types.SimpleNamespace()
    sk = types.ModuleType("sklearn")
    skm = types.ModuleType("sklearn.metrics")
    skm.roc_auc_score = lambda *a, **k: 0.0
    skm.f1_score = lambda *a, **k: 0.0
    skl = types.ModuleType("sklearn.linear_model")
    skl.LogisticRegression = object
    sk.metrics, sk.linear_model = skm, skl
    saved = {k: sys.modules.get(k) for k in
             ("tensorflow", "sklearn", "sklearn.metrics", "sklearn.linear_model")}
    sys.modules.update({"tensorflow": tf, "sklearn": sk,
                        "sklearn.metrics": skm, "sklearn.linear_model": skl})
    g = {"__name__": "__main__", "__file__": data_only}
    try:
        exec(compile(open(data_only).read(), data_only, "exec"), g)
        return g["tr"], g["y"], g["src"]
    except Exception as e:
        print("    loi khi chay:", type(e).__name__, e)
        return None
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


if __name__ == "__main__":
    sys.exit(main())
