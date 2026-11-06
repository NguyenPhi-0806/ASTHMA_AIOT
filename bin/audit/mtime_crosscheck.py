"""Kiểm toán chéo thời gian thư mục: phát hiện file nguồn MỚI HƠN artifact đã sinh ra nó.

Nếu một script/nguồn được sửa SAU thời điểm JSON/CSV kết quả được ghi, thì kết quả
đó không còn là bằng chứng của code hiện tại. Đây là kiểm tra tự động thay cho
việc tin vào mtime của file kết quả.
"""
from __future__ import annotations

import json
import os
import time
from datetime import datetime

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# artifact -> (nguồn phụ thuộc trực tiếp, có thể nhiều)
PAIRS = [
    ("bin/replay_v9_metrics.json", ["bin/replay_v9_metrics.py", "trainV9/asthma_v9_f32.tflite", "trainV9/features.npz"]),
    ("bin/fpr_patient_ci.json", ["bin/fpr_patient_ci.py", "trainV9/asthma_v9_f32.tflite", "trainV9/features.npz"]),
    ("bin/firmware_equiv_metrics.json", ["bin/firmware_equiv_metrics.py", "trainV9/asthma_v9_f32.tflite"]),
    ("bin/audit_crosscheck.json", ["bin/audit_crosscheck.py", "audit_blind/answers.csv"]),
    ("docs/release/model_manifest.json", ["docs/release/make_manifest.py", "Train_last/esp32_headers/Asthma_Model.h"]),
    ("trainV9/asthma_v9_f32.tflite", ["tools/train_v9_clean.py"]),
    ("trainV9/features.npz", ["tools/train_v9_clean.py"]),
    ("Train_last/esp32_headers/Asthma_Model.h", ["trainV9/asthma_v9_f32.tflite"]),
    ("bin/replay_results_D20.csv", ["bin/replay_board.py"]),
    ("bin/replay_results_D5_vol15.csv", ["bin/replay_board.py"]),
    ("Final_Project_NCKH/Patient_Node/main/ai_dsp.h", ["tools/dsp_parity/golden_dump.c"]),
]


def ts(p):
    f = os.path.join(ROOT, p)
    return os.path.getmtime(f) if os.path.exists(f) else None


def main():
    rows = []
    stale = 0
    for art, deps in PAIRS:
        ta = ts(art)
        row = {"artifact": art, "artifact_mtime": datetime.fromtimestamp(ta).isoformat(timespec="seconds") if ta else None,
               "deps": []}
        worst = None
        for d in deps:
            td = ts(d)
            newer = (td is not None and ta is not None and td > ta)
            row["deps"].append({"path": d,
                                "mtime": datetime.fromtimestamp(td).isoformat(timespec="seconds") if td else None,
                                "newer_than_artifact": newer})
            if newer:
                worst = d
        row["stale"] = worst is not None
        row["stale_reason"] = f"{worst} modified after the artefact was produced" if worst else None
        stale += row["stale"]
        rows.append(row)
    out = {"checked": len(rows), "stale": stale, "rows": rows,
           "note": "stale=True nghia la artifact CO THE khong con tai lap duoc tu code hien tai; "
                   "phai chay lai truoc khi trich so."}
    dst = os.path.join(ROOT, "AUDIT_DELIVERABLES", "evidence", "mtime_crosscheck.json")
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    json.dump(out, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    for r in rows:
        print(("STALE " if r["stale"] else "ok    ") + r["artifact"] +
              ("" if not r["stale"] else "  <- " + r["stale_reason"]))
    print(f"\n{stale}/{len(rows)} artifacts stale")


if __name__ == "__main__":
    main()
