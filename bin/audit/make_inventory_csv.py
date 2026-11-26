import csv, json
inv = json.load(open("/home/nht/Downloads/AI_Train/AUDIT_DELIVERABLES/evidence/inventory.json"))
rows = [["kind", "path", "bytes", "sha256", "status_in_audit", "evidence_note"]]
VER = {
 "model": "VERIFIED", "model_header": "VERIFIED", "features": "VERIFIED (noi dung), PARTIAL (khong tai tao duoc)",
 "probs": "NEW (tinh lai)", "config_build": "VERIFIED", "config_stale": "P1 (ban sao cu con ton tai)",
 "fw_dsp": "HOST_TESTED", "fw_decide": "HOST_TESTED", "fw_vad": "HOST_TESTED", "fw_infer": "HOST_TESTED (logic), BLOCKED (tren board)",
 "fw_tflm": "STATIC_VERIFIED + HOST_TESTED (mo phong)", "fw_app": "STATIC_VERIFIED", "fw_main": "STATIC_VERIFIED",
 "platformio": "STATIC_VERIFIED", "train_script": "STATIC_VERIFIED (khong chay duoc: thieu TF)",
 "dsp_golden_c": "VERIFIED (build lai byte-identical)", "dsp_golden_bin": "VERIFIED", "dsp_compare": "VERIFIED",
 "replay_metrics": "VERIFIED (rerun khop)", "replay_metrics_json": "VERIFIED",
 "fpr_ci": "P0 da sua", "fw_equiv": "NEW", "fw_equiv_json": "NEW",
 "replay_board_script": "P1 da sua (cooldown)", "replay_D20": "VERIFIED (du lieu that tu board)", "replay_D5": "VERIFIED",
 "audit_crosscheck": "P0 da sua (tu choi khi thieu du lieu)", "manifest": "VERIFIED",
 "replay_manifest": "VERIFIED", "audit_blind_answers": "BLOCKED (60/60 trong)",
 "audit_sets_p104": "BLOCKED (ma doan sai nhan)", "p104_key": "VERIFIED",
 "report_canonical_old": "CONTRADICTED o nhieu muc", "report_v9_verify": "CONTRADICTED (0/37 cua so, nguong cu)",
}
for r in inv:
    rows.append([r["kind"], r["path"], r["bytes"], r["sha256"], VER.get(r["kind"], ""), r["note"]])
with open("/home/nht/Downloads/AI_Train/AUDIT_DELIVERABLES/audit/inventory.csv", "w", newline="", encoding="utf-8") as f:
    csv.writer(f).writerows(rows)
print("rows", len(rows) - 1)
