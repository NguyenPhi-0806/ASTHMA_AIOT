#!/usr/bin/env python3
"""Tao notebook Colab cho k-fold v8 tu kfold_v8.py (mot nguon su that).

Chay: python3 make_colab_kfold_nb.py
Ra : /home/nht/Downloads/AI_Train/KFold_v8_Colab.ipynb

Notebook: mount Drive -> tim features_v8.npz -> chay kfold_v8.py (subprocess, log
stream) -> ki tu dong sao luu kfold_v8_summary.json + probs ve Drive neu mat ket noi.
"""
import json
import re

SRC = "/home/nht/retrain_work/retrain/kfold_v8.py"
OUT = "/home/nht/Downloads/AI_Train/KFold_v8_Colab.ipynb"
DRIVE = "/content/drive/MyDrive/AI_Train/trainV8"

code = open(SRC, encoding="utf8").read()

# --- header: OUT + duong dan feature thay bang bien moi truong -------------
code = code.replace(
    'OUT = "/home/nht/retrain_work/retrain"',
    'OUT = os.environ.get("KFOLD_OUT", "/content/kfold")      # Colab: /content/kfold\n'
    'FEAT = os.environ.get("KFOLD_FEATURES", os.path.join(OUT, "features_v8.npz"))\n'
    'os.makedirs(OUT, exist_ok=True)', 1)
code = code.replace('d = np.load(f"{OUT}/features_v8.npz", allow_pickle=True)',
                    'd = np.load(FEAT, allow_pickle=True)\nprint("features:", FEAT, d["X"].shape, flush=True)', 1)
assert 'FEAT = os.environ' in code and 'np.load(FEAT' in code

# --- chia thanh cell: moi dinh nghia top-level la 1 cell (log ro rang) -----
lines = code.split("\n")
cuts = []
for i, ln in enumerate(lines):
    if re.match(r"^(def |class |summary = |t_all = |for k, |keys = |summary\[\"total_minutes\"\])", ln):
        cuts.append(i)
cells = []
prev = 0
for c in cuts:
    if c > prev:
        cells.append("\n".join(lines[prev:c]).strip("\n"))
    prev = c
cells.append("\n".join(lines[prev:]).strip("\n"))
cells = [c for c in cells if c]

STAMP = "import shutil; shutil.copy(f'{OUT}/kfold_v8_summary.json', f'{DRIVE}/kfold_v8_summary.json'); " \
        "import glob; [shutil.copy(f, DRIVE) for f in glob.glob(f'{OUT}/kfold_v8_fold*_probs.npz')]; " \
        "print('backed up to', DRIVE)"

nb_cells = [
    ("markdown", """# K-Fold 5 lần — model v8 (Asthma AI TinyML)

**Mục đích:** kiểm tra con số `88.5% / AUC 0.969` có lặp lại khi chia dữ liệu theo cách khác không.
lần chia duy nhất trong báo cáo không có phân bố; 5-fold cho mean ± sd qua 5 lần chia độc lập theo **bệnh nhân/file**.

**Không train lại DSP:** script dùng feature đã tính sẵn (`features_v8.npz`, ~161 MB, shape `(12928, 64, 129)`).
Không cần ICBHI/Coswara/SPRSound ở Colab.

**Cần trước khi chạy:**
1. Upload `features_v8.npz` (bản sao ở `AI_Train/trainV8/features_v8.npz` trên máy) lên Google Drive, thư mục `MyDrive/AI_Train/trainV8/` (nếu để chỗ khác, notebook tự quét cả Drive).
2. Runtime → Change runtime type → **T4 GPU** (nhanh hơn ~10 lần so với CPU local). GPU là tùy chọn.
3. Run all (`Ctrl + F9`). Ước tính 15–30 phút cho 5 fold trên T4.

**Kết quả:** `kfold_v8_summary.json` (mean ± sd, min/max từng chỉ số) + `kfold_v8_fold{k}_probs.npz`,
tự sao lưu về Drive nếu còn kết nối.

> Lưu ý trung thực: nếu các fold cho ~70% thay vì 88.5%, đó là **kết luận đúng** — phải báo cáo, không được chọn split cho đẹp."""),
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
]

# Chi dua code lai 1 lan duoi dang script (tranh 2 nguon su that lech nhau).
nb_cells.append(("markdown", "## Script k-fold (sinh tu kfold_v8.py, chay 5 fold)\n\n"
                 "Cell ben duoi chay script trong subprocess: log ra realtime, mỗi fold xong tự sao lưu "
                 "`kfold_v8_summary.json` về Drive, mất kết nối vẫn còn kết quả các fold trước."))

nb_cells.append(("markdown", "### Chạy toàn bộ (subprocess, log realtime, tự sao lưu về Drive)"))
driver = f'''# Chay kfold trong subprocess de log ra ngay va khong mat ket qua neu cell bi ngat.
import os, sys, json, base64, subprocess, shutil
from pathlib import Path

OUT = os.environ["KFOLD_OUT"]
os.makedirs(OUT, exist_ok=True)
Path(f"{{OUT}}/kfold_v8_colab.py").write_text(base64.b64decode(SCRIPT_B64).decode("utf8"), encoding="utf8")

env = dict(os.environ)
env["PYTHONUNBUFFERED"] = "1"
proc = subprocess.Popen([sys.executable, "-u", f"{{OUT}}/kfold_v8_colab.py"],
                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)
for line in proc.stdout:
    print(line, end="", flush=True)
    # moi khi fold nao xong thi sao luu ngay
    if '"fold"' in line and "done:" in line and os.path.exists(f"{{OUT}}/kfold_v8_summary.json"):
        try:
            shutil.copy(f"{{OUT}}/kfold_v8_summary.json", f"{{DRIVE}}/kfold_v8_summary.json")
        except Exception as e:
            print("[backup loi]", e)
print("exit", proc.wait())'''
nb_cells.append(("code", "SCRIPT_B64 = " + repr(__import__("base64").b64encode("\n".join(cells).encode()).decode()) + "\n" + driver))
nb_cells.append(("code", "import json\ns=json.load(open(f'{OUT}/kfold_v8_summary.json'))\nprint('folds xong:', len(s['folds']))\nfor k,v in s.get('aggregate',{}).items():\n    print(f\"  {k:26s} {v['mean']:.4f} ± {v['sd']:.4f}  [{v['min']:.4f} – {v['max']:.4f}]\")"))
nb_cells.append(("code", STAMP))

md = {"cell_type": "markdown", "metadata": {}, "source": [l + "\n" for l in __import__("textwrap").wrap("", 1)]}
def mk(kind, src):
    if kind == "markdown":
        lines = src.split("\n")
        return {"cell_type": "markdown", "metadata": {},
                "source": [l + ("\n" if i < len(lines) - 1 else "") for i, l in enumerate(lines)]}
    lines = src.split("\n")
    return {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
            "source": [l + ("\n" if i < len(lines) - 1 else "") for i, l in enumerate(lines)]}

nb = {"cells": [mk(k, s) for k, s in nb_cells],
      "metadata": {"accelerator": "GPU", "colab": {"provenance": []},
                   "kernelspec": {"display_name": "Python 3", "name": "python3"},
                   "language_info": {"name": "python"}},
      "nbformat": 4, "nbformat_minor": 0}
json.dump(nb, open(OUT, "w", encoding="utf8"), ensure_ascii=False, indent=1)
print("OK", OUT, "cells:", len(nb["cells"]))
