#!/usr/bin/env python3
"""Kiem thu logic cua cac script audit (khong can board, khong can model).

Chay: /home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_audit_scripts.py
"""
import importlib.util
import json
import pathlib
import sys

ROOT = pathlib.Path("/home/nht/Downloads/AI_Train")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


FAILS = []


def check(cond, msg):
    if cond:
        print("  PASS", msg)
    else:
        print("  FAIL", msg)
        FAILS.append(msg)


print("[1] audit_crosscheck tu choi khi chua du cau tra loi")
src = (ROOT / "bin/audit_crosscheck.py").read_text()
check("MIN_N" in src and "refused" in src, "guard ton tai trong ma nguon")
res = json.loads((ROOT / "bin/audit_crosscheck.json").read_text())
check(res.get("refused") is True, f"json hien tai = refused (n_listened={res.get('n_listened')})")

print("[2] replay_board co cho het cooldown sau moi canh bao")
rb = (ROOT / "bin/replay_board.py").read_text()
check("COOLDOWN_SEC" in rb, "co bang COOLDOWN_SEC")
check("time.sleep(cd_s)" in rb, "co nghi cd_s")

print("[3] mo phong cooldown cho thay loi cu lam mat canh bao")
sim = json.loads((ROOT / "AUDIT_DELIVERABLES/evidence/cooldown_sim.json").read_text())
check(sim["before_fix"]["suppressed_by_cooldown"] == 30, "truoc sua: 30/38 clip bi nuot")
check(sim["after_fix"]["suppressed_by_cooldown"] == 0, "sau sua: 0 bi nuot")

print("[4] fpr_patient_ci.js dung ti le num/den (khong phai phan so duong tinh)")
fpr = load("fprci", ROOT / "bin/fpr_patient_ci.py")
check(hasattr(fpr, "ratio_cluster_boot"), "co ratio_cluster_boot")
check("acc = (pos + neg)" not in (ROOT / "bin/fpr_patient_ci.py").read_text(),
      "khong con cong thuc cu acc=(pos+neg)")

print("[5] metrics_registry: 30 dong, status hop le, so chinh khop file nguon")
import csv
rows = list(csv.DictReader(open(ROOT / "AUDIT_DELIVERABLES/audit/metrics_registry.csv", encoding="utf-8")))
check(len(rows) == 30, f"30 dong (thuc te {len(rows)})")
ok_status = {"VERIFIED", "PARTIAL", "UNVERIFIED", "CONTRADICTED", "NEW", "NOT MEASURED"}
check(all(r["status"] in ok_status for r in rows), "status hop le")
m = {r["metric_id"]: r for r in rows}
check(abs(float(m["M03"]["point_estimate"]) - 0.6771) < 1e-4, "M03 = 0.6771")

print()
if FAILS:
    print(f"THAT BAI {len(FAILS)}:")
    for f in FAILS:
        print("  -", f)
    sys.exit(1)
print("TAT CA PASS")
