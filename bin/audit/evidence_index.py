#!/usr/bin/env python3
"""Sinh AUDIT_DELIVERABLES/audit/evidence_index.csv tu TAT CA file trong evidence/.

Moi dong: tep bang chung, noi dung, cach tao, dung o dau, so byte, sha256.
'used_in' suy ra tu viec grep ten file trong audit/*.md (khong tu bia).
"""
import csv
import hashlib
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
D = os.path.join(ROOT, "AUDIT_DELIVERABLES")
CONTENT = {
    "probs.npz": "xac suat cho 11803 cua so (pw, pc, P3, y, split, source, patient)",
    "fpr_by_recording.json": "FPR/recall + FP theo ho so, leave-one-out",
    "fpr_by_recording_raw.json": "nhom theo ho so nhieu (raw)",
    "ci_by_recording.json": "doi chieu hai dai luong pw vs pc",
    "after_fpr_fix.json": "ket qua fpr_patient_ci.py sau khi sua",
    "baselines.json": "AUROC baseline B0/B2/B3",
    "head_correlation.json": "tuong quan sigmoid vs softmax-wheeze",
    "replay_board_summary.json": "tong hop 2 CSV replay (D20, D5_vol15)",
    "cooldown_sim.json": "mo phong anh huong cooldown len replay",
    "mtime_crosscheck.json": "artifact cu hon script",
    "host_logic_before.log": "log 8 test logic firmware (host)",
    "host_logic_after.log": "log 8 test logic firmware (host, sau sua)",
    "dsp_parity_result.json": "parity DSP 40 clip (compare.py)",
    "dsp_parity_run.log": "log run_all.sh",
    "dsp_independent_check.json": "DSP doc lap bang dsp_utils+librosa",
    "offline_vs_board.json": "so sanh p offline vs board cung 38 clip",
    "inband_energy.json": "ti le nang luong 100-2000 Hz trong clip",
    "threshold_fit.json": "nguong sinh tu val theo quy tac trong ai_config.h",
    "calib2_check.json": "kiem bo hieu chuan tai nghe calib2 (6 wav, dapan, tan so troi)",
    "model_identity.json": "header payload == tflite, hash, crc32",
    "inventory.json": "sha256 cua 34 artifact",
    "metrics_registry_before_update.csv": "ban metrics_registry.csv truoc khi cap nhat M10/M16/M21/M22/M25/M30",
    "firmware_working_tree.diff": "diff chua commit cua firmware",
    "test_controls.log": "log test doi chung am",
    "fpr_patient_ci.py": "BAN CU cua fpr_patient_ci.py (truoc sua)",
    "replay_v9_metrics.json": "JSON goc cua goi bao cao (de diff)",
    "replay_board.py": "BAN CU replay_board.py (chua cho cooldown)",
    "fpr_by_recording_raw.json": "bin/audit/fpr_by_recording.py",
    "fpr_patient_ci.json": "BAN CU JSON (CI sai phuong phap)",
    "replay_v9_metrics.json": "JSON goc cua goi bao cao (de diff)",
    "replay_board.py": "BAN CU replay_board.py (chua cho cooldown)",
    "fpr_by_recording_raw.json": "bin/audit/fpr_by_recording.py",
}
HOW = {
    "before_fix/fpr_patient_ci.json": "bin/fpr_patient_ci.py (ban cu, truoc khi sua) - da luu ban sao",
    "before_fix/fpr_patient_ci.py": "tep goc cua du an truoc khi sua (sao luu)",
    "before_fix/replay_board.py": "tep goc cua du an truoc khi sua (sao luu)",
    "before_fix/replay_v9_metrics.json": "JSON trong REPORT_PACKAGE_ASTHMA_AI/02_SO_LIEU (sao luu de diff)",
    "fpr_by_recording_raw.json": "bin/audit/fpr_by_recording.py",
    "probs.npz": "bin/audit/probs.py",
    "fpr_by_recording.json": "bin/audit/fpr_by_recording.py",
    "ci_by_recording.json": "bin/audit/fpr_by_recording.py",
    "after_fpr_fix.json": "bin/fpr_patient_ci.py",
    "baselines.json": "bin/audit/baselines.py",
    "head_correlation.json": "bin/audit/head_correlation.py",
    "replay_board_summary.json": "bin/audit/replay_board_summary.py",
    "cooldown_sim.json": "bin/audit/cooldown_sim.py",
    "mtime_crosscheck.json": "bin/audit/mtime_crosscheck.py",
    "host_logic_before.log": "gcc host_logic_test.c (truoc sua)",
    "host_logic_after.log": "gcc host_logic_test.c (sau sua)",
    "dsp_parity_result.json": "bash tools/dsp_parity/run_all.sh replay_clips",
    "dsp_parity_run.log": "bash tools/dsp_parity/run_all.sh replay_clips",
    "dsp_independent_check.json": "tests/dsp_independent_check.py",
    "offline_vs_board.json": "bin/audit/offline_vs_board.py",
    "inband_energy.json": "bin/audit/inband_energy.py",
    "threshold_fit.json": "bin/fit_thresholds.py",
    "model_identity.json": "bin/audit/model_header.py",
    "inventory.json": "bin/audit/inventory.py",
    "metrics_registry_before_update.csv": "backup thu cong truoc khi cap nhat",
    "firmware_working_tree.diff": "git diff",
    "test_controls.log": "tests/test_controls.py",
}
docs = "\n".join(open(os.path.join(D, "audit", f), encoding="utf-8", errors="ignore").read()
                 for f in os.listdir(os.path.join(D, "audit")) if f.endswith(".md"))
rows = []
for d, _, fs in os.walk(os.path.join(D, "evidence")):
    for f in sorted(fs):
        p = os.path.join(d, f)
        rel = os.path.relpath(p, ROOT)
        b = open(p, "rb").read()
        base = os.path.basename(p)
        used = "duoc trich trong audit/*.md" if (base in docs or rel in docs) else \
            "chi co trong index, chua duoc trich trong audit/*.md"
        key = os.path.relpath(p, os.path.join(D, "evidence")).replace(os.sep, "/")
        rows.append({"evidence_file": rel, "content": CONTENT.get(f, CONTENT.get(key, "xem ten tep")),
                     "how_generated": HOW.get(key, HOW.get(f, "khong ro (tep sinh tu truoc)")),
                     "used_in": used, "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()[:16]})
# Bang chung nam trong bin/ (JSON do script sinh ra, duoc trich trong report/)
BIN_EVIDENCE = {
    "bin/replay_v9_metrics.json": ("diem/AUROC/recall/precision/FPR tren val+test+board; ban chay lai khop goi bao cao tung chu so",
                                   "bin/replay_v9_metrics.py"),
    "bin/fpr_patient_ci.json": ("KTC cum ho so cho FPR/recall SAU khi sua phuong phap (ban truoc sua: evidence/before_fix/)",
                                "bin/fpr_patient_ci.py"),
    "bin/firmware_equiv_metrics.json": ("mo phong dung chuoi firmware (Platt + tron softmax + ai_decide) tren features.npz",
                                        "bin/firmware_equiv_metrics.py"),
}
_known = {r["evidence_file"] for r in rows}
for rel, (key, how) in BIN_EVIDENCE.items():
    if rel in _known:
        continue
    path = os.path.join(ROOT, rel)
    if not os.path.exists(path):
        continue
    b = open(path, "rb").read()
    rows.append({"evidence_file": rel, "content": key,
                 "how_generated": how,
                 "used_in": "report/PHU_LUC_BANG_CHUNG.md; report/BAO_CAO_NCKH_CHINH.md",
                 "bytes": len(b), "sha256": hashlib.sha256(b).hexdigest()[:16]})
rows.sort(key=lambda r: r["evidence_file"])
with open(os.path.join(D, "audit/evidence_index.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=["evidence_file", "content", "how_generated", "used_in", "bytes", "sha256"])
    w.writeheader()
    w.writerows(rows)
print("done", len(rows))
