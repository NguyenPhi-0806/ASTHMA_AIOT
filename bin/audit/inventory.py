#!/usr/bin/env python3
"""Liet ke cac vat the chinh cua du an kem sha256 + kich thuoc + ghi chu su dung."""
import hashlib
import json
import os

ROOT = "/home/nht/Downloads/AI_Train"
ITEMS = [
    ("model", "trainV9/asthma_v9_f32.tflite", "model TFLite v9; nguon duy nhat cho firmware"),
    ("model_header", "Train_last/esp32_headers/Asthma_Model.h", "mang C nhung vao firmware (payload byte-identical voi .tflite)"),
    ("features", "trainV9/features.npz", "X float16 (11803,64,129) + y + split + source + patient"),
    ("probs", "AUDIT_DELIVERABLES/evidence/probs.npz", "xac suat tinh lai (pw, pc, P3) cho moi cua so"),
    ("config_build", "Train_last/esp32_headers/ai_config.h", "ai_config.h THUC SU duoc build (Platt 0.7010/0.2379, T 0.3400/0.4650)"),
    ("config_stale", "Final_Project_NCKH/AI_Model/ai_config.h", "BAN CU v8.3 (Platt 0.6587/-1.3435) — KHONG duoc build nhung de nham"),
    ("fw_dsp", "Final_Project_NCKH/Patient_Node/main/ai_dsp.h", "DSP tren thiet bi"),
    ("fw_decide", "Final_Project_NCKH/Patient_Node/main/ai_decision.h", "quyet dinh + debounce"),
    ("fw_vad", "Final_Project_NCKH/Patient_Node/main/ai_vad.h", "VAD + vote3"),
    ("fw_infer", "Final_Project_NCKH/Patient_Node/main/ai_infer.h", "ghep gate->DSP->TFLM->decide, cooldown"),
    ("fw_tflm", "Final_Project_NCKH/Patient_Node/main/ai_tflm.cpp", "chay TFLM + tron Platt voi softmax"),
    ("fw_app", "Final_Project_NCKH/Patient_Node/main/app_state.h", "state machine CHECK/MONITOR"),
    ("fw_main", "Final_Project_NCKH/Patient_Node/main/main.ino", "loop, serial command, banner"),
    ("platformio", "Final_Project_NCKH/Patient_Node/platformio.ini", "cau hinh build"),
    ("train_script", "tools/train_v9_clean.py", "script huan luyen v9 (tai lieu hoa pipeline + split)"),
    ("dsp_golden_c", "tools/dsp_parity/golden_dump.c", "ban C++ doc lap dung de sinh mel dau vao"),
    ("dsp_golden_bin", "tools/dsp_parity/golden_dump", "binary da build (byte-identical voi build lai)"),
    ("dsp_compare", "tools/dsp_parity/compare.py", "so sanh mel C++ tren board vs golden"),
    ("replay_metrics", "bin/replay_v9_metrics.py", "danh gia v9 tren features.npz (nguon cua 0.6771/0.5969/0.1646)"),
    ("replay_metrics_json", "bin/replay_v9_metrics.json", "ket qua danh gia"),
    ("fpr_ci", "bin/fpr_patient_ci.py", "CI theo cum phien ghi (da sua 06/11/2026)"),
    ("fw_equiv", "bin/firmware_equiv_metrics.py", "mo phong dung chuoi quyet dinh firmware"),
    ("fw_equiv_json", "bin/firmware_equiv_metrics.json", "ket qua mo phong firmware"),
    ("replay_board_script", "bin/replay_board.py", "dieu khien board + replay qua loa (da sua cooldown)"),
    ("replay_D20", "bin/replay_results_D20.csv", "76 dong? 38 dong replay qua loa, khoang cach 20 cm"),
    ("replay_D5", "bin/replay_results_D5_vol15.csv", "38 dong replay, 5 cm, volume 15"),
    ("audit_crosscheck", "bin/audit_crosscheck.py", "doi chieu nghe mu (hien tu choi vi chua nghe)"),
    ("manifest", "docs/release/model_manifest.json", "manifest mo hinh; replay_board so boot log voi file nay"),
    ("replay_manifest", "replay_clips/manifest.csv", "danh sach 40 clip replay"),
    ("audit_blind_answers", "audit_blind/answers.csv", "60 dong, TAT CA de trong"),
    ("audit_sets_p104", "audit_sets/p104/answers.csv", "36 cua so, ma doan n/w/c/u"),
    ("p104_key", "audit_sets/_dapan/order_p104.csv", "dap an that cua p104"),
    ("report_canonical_old", "REPORT_PACKAGE_ASTHMA_AI/02_SO_LIEU/BANG_SO_LIEU_CHUAN.md", "bang so lieu cu (co loi)"),
    ("report_v9_verify", "report_build/KET_QUA_KIEM_CHUNG_v9.md", "bao cao v9 (co so lieu khong tai lap)"),
]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


out = []
for kind, rel, note in ITEMS:
    p = os.path.join(ROOT, rel)
    if not os.path.exists(p):
        out.append(dict(kind=kind, path=rel, exists=False, bytes=0, sha256="", note=note))
        continue
    out.append(dict(kind=kind, path=rel, exists=True, bytes=os.path.getsize(p), sha256=sha(p), note=note))
json.dump(out, open(ROOT + "/AUDIT_DELIVERABLES/evidence/inventory.json", "w"), indent=1)
for r in out:
    print(f"{r['kind']:22s} {r['bytes']:>10d} {r['sha256'][:16]} {r['path']}")
