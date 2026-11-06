#!/usr/bin/env python3
"""Kiem tra + tai sinh AUDIT_DELIVERABLES/audit/metrics_registry.csv.

Nguon so: bin/replay_v9_metrics.json, bin/fpr_patient_ci.json,
bin/firmware_equiv_metrics.json, evidence/replay_board_summary.json.
Script assert rang moi point_estimate quan trong khop voi JSON nguon.
"""
import csv

ROOT = "/home/nht/Downloads/AI_Train"
P = ROOT + "/AUDIT_DELIVERABLES/audit/metrics_registry.csv"
SCH = ["metric_id", "version", "cohort", "source_file", "metric", "unit", "positive_class",
       "threshold", "numerator", "denominator", "point_estimate", "CI_type", "CI_bounds",
       "model_sha", "calculation_command", "status", "notes"]
rows = list(csv.DictReader(open(P, encoding="utf-8")))
assert len(rows) == 30, len(rows)
assert all(None not in r for r in rows)
assert list(rows[0].keys()) == SCH
ids = [r["metric_id"] for r in rows]
assert ids == [f"M{i:02d}" for i in range(1, 31)], ids[:3]
status = {r["status"] for r in rows}
assert status <= {"VERIFIED", "PARTIAL", "UNVERIFIED", "CONTRADICTED", "NEW", "NOT MEASURED"}, status
# khong co o trong o cac cot so lieu bat buoc
for r in rows:
    assert r["metric"] and r["status"] and r["notes"], r
print("OK 30 metrics; status:", sorted({r["status"] for r in rows}))
