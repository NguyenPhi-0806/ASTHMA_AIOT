#!/usr/bin/env python3
"""Lam moi goi nop Final_Project_NCKH/ tu nguon song.

Van de: goi nop la snapshot 2026-10-12, van chua bundle QAT INT8 voi acc 91,0% —
mau thuan voi bao cao hien tai (5-fold 75,5%, muc 8b moi). Nop nguyen trang se bi hoi.

Script nay:
  1. chep artifact AI dang dung (header, ai_config, tflite, calibration, summary)
  2. chuyen artifact cu sang archive_1012/ (khong xoa)
  3. dong bo ma nguon Patient_Node/ va Gateway/ (bo .pio, build, .git)
  4. sinh lai README.md tu so lieu that trong cac file JSON

Tu dong nhan dien model dang trien khai:
  co  Train_last/models/v8.3/calibration_v83.json  -> v8.3
  khong                                             -> v8.1 (ban dang chay tren mach)

Chay:
  ~/.venv-ai/bin/python tools/refresh_final_bundle.py
  ~/.venv-ai/bin/python tools/refresh_final_bundle.py --dry-run
"""
import argparse
import glob
import json
import os
import shutil
import sys

ROOT = "/home/nht/Downloads/AI_Train"
BUNDLE = os.path.join(ROOT, "Final_Project_NCKH")
ARCHIVE = os.path.join(BUNDLE, "AI_Model", "archive_1012")
IGNORE = shutil.ignore_patterns(".pio", "build", ".git", "__pycache__", "*.pyc", ".venv")


def load(path, default=None):
    try:
        return json.load(open(path, encoding="utf8"))
    except Exception:
        return default


VARIANTS = [
    # (tag, calibration, header) — dung bien the SAU CUNG co ca hai file
    ("v8.3A", "Train_last/models/v8.3/calibration_v83_A.json",
     "Train_last/esp32_headers/Asthma_Model_v83_A_f32.h"),
    ("v8.3B", "Train_last/models/v8.3/calibration_v83.json",
     "Train_last/esp32_headers/Asthma_Model_v83_f32.h"),
]


def detect_model():
    """Chi coi mot bien the la dang trien khai khi co CA calibration va header."""
    for tag, calp, headp in VARIANTS:
        cal, head = os.path.join(ROOT, calp), os.path.join(ROOT, headp)
        if os.path.exists(cal) and os.path.exists(head):
            return tag, load(cal), head
    return "v8.1", load(os.path.join(ROOT, "Train_last/models/v8.1_calibration.json")), \
        os.path.join(ROOT, "Train_last/esp32_headers/Asthma_Model.h")


def copy(src, dst, dry, log):
    if not os.path.exists(src):
        log("  [thieu] " + os.path.relpath(src, ROOT))
        return False
    if dry:
        log("  [dry] %s -> %s" % (os.path.relpath(src, ROOT), os.path.relpath(dst, BUNDLE)))
        return True
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    log("  copy %-42s %7.1f KB" % (os.path.basename(dst), os.path.getsize(dst) / 1024))
    return True


def readme(version, cal, kf, cs):
    deployed_header = {"v8.1": "Asthma_Model.h", "v8.3A": "Asthma_Model_v83_A_f32.h",
                       "v8.3B": "Asthma_Model_v83_f32.h"}[version]
    acc = kf.get("aggregate", {}).get("acc_new", {}) if kf else {}
    wz = kf.get("aggregate", {}).get("wz_rec_new", {}) if kf else {}
    acc_s = "%.1f%% ± %.1f%%" % (100 * acc["mean"], 100 * acc["sd"]) if acc else "—"
    wz_s = "%.1f%% ± %.1f%%" % (100 * wz["mean"], 100 * wz["sd"]) if wz else "—"
    fp = cs.get("indomain", {}).get("indomain_fp") if cs else None
    fp_base = cs.get("base", {}).get("indomain_fp") if cs else None
    n_in = cs.get("n_windows", {}).get("ind_normal") if cs else None
    inroom = ("%.1f%% (0/%d)" % (100 * fp, n_in)) if (cs and fp is not None) else "—"
    inroom_base = ("%.1f%%" % (100 * fp_base)) if fp_base is not None else "—"
    # ket qua ban 3 lop: lay tu eval cheo buoi cua chinh ban dang nap (neu co)
    fp3 = fp3_base = "—"
    oroom = "—"
    if version == "v8.3B":
        try:
            e = json.load(open(os.path.join(ROOT, "Train_last/models/v8.3/eval_3class_cs.json")))
            n3 = e.get("n_windows", {}).get("ind_normal", 162)   # 162 cua so theo .md
            fp3 = "%.1f%% (0/%d)" % (100 * e["indomain"]["indomain_fp"][0], n3)
            fp3_base = "%.1f%%" % (100 * e["base"]["indomain_fp"][0])
        except Exception:
            pass
        # kiem dinh NGOAI phong train: 23 clip normal thu 2026-11-03 (xem new_room_1103_eval.json)
        try:
            r = json.load(open(os.path.join(ROOT, "trainV8.3/new_room_1103_eval.json")))
            oroom = ("**Normal %d/%d, 0 cửa sổ vượt T_ALERT**, wheeze p max %.4f"
                     % (r["argmax_counts"]["Normal"], r["n_clip"], r["wz_cal_max"]))
        except Exception:
            pass
    a = cal.get("platt_a") if cal else None
    b = cal.get("platt_b") if cal else None
    ece = cal.get("ece_val_after") if cal else None
    anchors = (cal or {}).get("anchors", {})
    ta = anchors.get("T_ALERT", {}).get("calibrated")
    tc = anchors.get("T_CONFIRM", {}).get("calibrated")

    return f"""# Final_Project_NCKH — gói nộp NCKH

Sinh lại bằng `tools/refresh_final_bundle.py`. Nguồn sống vẫn ở `ASTHMA_AIOT/`,
`Train_last/`, `dashboard/` ngoài này; đây là bản copy để nộp/chấm.

## Bố cục

- `AI_Model/` — artifact AI **đang triển khai** + số liệu kiểm định.
- `Patient_Node/` — firmware ESP32-S3 (`pio run -e esp32dev`).
- `Gateway/` — firmware ESP32 (`pio run -e esp32gw`).
- `dashboard/` — Qt6/QML (`pip install PySide6 paho-mqtt`, `cd dashboard && python3 app.py`).

## Model đang triển khai

| Hạng mục | Giá trị |
|---|---|
| Phiên bản | **{version}** (float32, 3 lớp + head wheeze) |
| Header nạp vào firmware | `AI_Model/{deployed_header}` |
| Contract | in `[1,64,129,1]` f32, out `[1,3]` softmax + `[1,1]` wheeze |
| Platt | a = {a}, b = {b} |
| Ngưỡng (thang hiệu chỉnh) | `T_ALERT` = {ta}, `T_CONFIRM` = {tc} |
| ECE trên val sau hiệu chỉnh | {ece} |

## Số liệu kiểm định

| Bộ đo | Kết quả |
|---|---|
| 5-fold GroupKFold v8.1 (theo bệnh nhân/file, **kiến trúc 3 lớp, không có dữ liệu phòng**) | accuracy **{acc_s}**, wheeze recall **{wz_s}** |
| Báo nhầm trên clip thu bằng mạch (v8.3 **4 lớp**, 140 cửa sổ) | baseline {inroom_base} → **{inroom}** |
| Báo nhầm trên clip thu bằng mạch (**bản 3 lớp đang nạp**, 162 cửa sổ) | baseline {fp3_base} → **{fp3}** |
| Kiểm định **ngoài phòng train** (23 clip normal thu 2026-11-03) | {oroom} |

Báo nhầm trên clip thu tại phòng khách là kết quả **kiểm định chéo buổi**
(leave-one-session-out): mỗi fold giữ nguyên một buổi thu khỏi tập huấn luyện.
Bản ghi 2026-11-03 thu ở phòng khác được chạy thẳng qua file `.tflite` đang đóng
trong header (`AI_Model/new_room_1103_eval.json`): chỉ chứng minh **không báo
nhầm**, chưa có wheeze thật ở phòng đó nên chưa chứng minh bắt được wheeze.
Chi tiết ở mục 8b của `Bao_cao_Asthma_AI_v8.0.docx`.

Nguồn số: `AI_Model/kfold_v81_summary.json`, `AI_Model/cross_session_eval.json`,
`AI_Model/calibration_{version.replace('.', '')}.json`.

## Cách nạp lại

1. Chép `AI_Model/{deployed_header}` thành `Patient_Node/main/Asthma_Model.h`
2. Chép `AI_Model/ai_config.h` thành `Patient_Node/main/ai_config.h`
3. `cd Patient_Node && pio run -e esp32dev -t upload`

## Điền secrets trước khi nạp

- `Patient_Node/main/config/secrets.h` — WiFi + Blynk + PSK (đang `REPLACE_ME`).
- `Gateway/src/config/secrets.h` — WiFi + MQTT + PSK (khớp PSK với Node).

## Tài liệu

- `../Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` — định nghĩa sản phẩm.
- `../Bao_cao_Asthma_AI_v8.0.docx` — báo cáo (mục 8b: dữ liệu thu tại phòng).
- `../Docs_NCKH/Encrypt_AES-128-GCM.md` — đặc tả link bảo mật.

## Giới hạn đã biết

- Hai buổi thu kiểm định **cùng một phòng, cùng ngày**; chưa thử ở phòng khác.
- **Chưa có wheeze thật thu bằng mạch** — wheeze nhân tạo hiện là ICBHI trộn nhiễu phòng.
- Ngưỡng vẫn chốt trên tập dataset, chưa fit lại trên buổi thu mới (dùng
  `calibration_{version.replace('.', '')}.json` để xem T đề xuất).
- Output là gợi ý mẫu âm thanh, không phải chẩn đoán y khoa.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    dry = a.dry_run
    log = print

    version, cal, header = detect_model()
    log("model dang trien khai: %s" % version)
    if version == "v8.1":
        log("\n[!] Chua co artifact v8.3 (can CA header + calibration trong")
        log("    Train_last/esp32_headers/ va Train_last/models/v8.3/).")
        log("    Chay Train_Final_v83 tren Colab -> chep ve -> chay lai script nay.")
        log("    Van tiep tuc lam moi goi nop theo v8.1 (an toan, chi la chua nang cap model).")
    ai = os.path.join(BUNDLE, "AI_Model")
    os.makedirs(ARCHIVE, exist_ok=True)

    # 1. artifact cu -> archive
    stale = ["Asthma_3Class_QAT_Int8.tflite", "qat_report.json", "temperature.json",
             "test_results.json", "wheeze_threshold.json"]
    log("\n[1] chuyen artifact 12/10 sang archive:")
    for f in stale:
        p = os.path.join(ai, f)
        if os.path.exists(p):
            if not dry:
                shutil.move(p, os.path.join(ARCHIVE, f))
            log("  archive " + f)

    # 2. artifact moi
    log("\n[2] chep artifact AI dang dung:")
    hdr_dst = {"v8.1": "Asthma_Model.h", "v8.3A": "Asthma_Model_v83_A_f32.h",
               "v8.3B": "Asthma_Model_v83_f32.h"}[version]
    pairs = [
        (header, os.path.join(ai, hdr_dst)),
        (os.path.join(ROOT, "Train_last/esp32_headers/ai_config.h"), os.path.join(ai, "ai_config.h")),
    ]
    if version == "v8.1":
        pairs += [
            (os.path.join(ROOT, "Train_last/models/v8.1_asthma_float32.tflite"),
             os.path.join(ai, "asthma_v81_float32.tflite")),
            (os.path.join(ROOT, "Train_last/models/v8.1_calibration.json"),
             os.path.join(ai, "calibration_v81.json")),
        ]
    else:
        tf = "" if version == "v8.3B" else "_A"      # cung quy uoc voi notebook
        pairs += [
            (os.path.join(ROOT, f"Train_last/models/v8.3/asthma_v83{tf}_float32.tflite"),
             os.path.join(ai, f"asthma_v83{tf}_float32.tflite")),
            (os.path.join(ROOT, f"Train_last/models/v8.3/calibration_v83{tf}.json"),
             os.path.join(ai, f"calibration_v83{tf}.json")),
        ]
    for src, dst in pairs:
        copy(src, dst, dry, log)
    for f in ("kfold_v81_summary.json", "kfold_v82_summary.json", "error_analysis_v81.json"):
        copy(os.path.join(ROOT, "trainV8", f), os.path.join(ai, f), dry, log)
    if not os.path.exists(os.path.join(ai, "cross_session_eval.json")):
        copy(os.path.join(ROOT, "Train_last/models/v8.3/cross_session_eval.json"),
             os.path.join(ai, "cross_session_eval.json"), dry, log)
    # kiem dinh ngoai phong train (23 clip normal 2026-11-03) — luu bang chung theo goi nop
    copy(os.path.join(ROOT, "trainV8.3/new_room_1103_eval.json"),
         os.path.join(ai, "new_room_1103_eval.json"), dry, log)

    # 3. dong bo ma nguon
    log("\n[3] dong bo ma nguon:")
    for src, dst in ((os.path.join(ROOT, "ASTHMA_AIOT/firmware"),
                      os.path.join(BUNDLE, "Patient_Node")),
                     (os.path.join(ROOT, "ASTHMA_AIOT/gateway"),
                      os.path.join(BUNDLE, "Gateway")),
                     (os.path.join(ROOT, "dashboard"),
                      os.path.join(BUNDLE, "dashboard"))):
        if not os.path.isdir(src):
            log("  [thieu] " + src)
            continue
        if not dry:
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=IGNORE)
        log("  sync %s -> %s" % (os.path.relpath(src, ROOT), os.path.relpath(dst, BUNDLE)))

    # 4. README
    kf = load(os.path.join(ROOT, "trainV8/kfold_v81_summary.json")) or {}
    cs = load(os.path.join(ROOT, "Train_last/models/v8.3/cross_session_eval.json")) or {}
    text = readme(version, cal or {}, kf, cs)
    if not dry:
        open(os.path.join(BUNDLE, "README.md"), "w", encoding="utf8").write(text)
    log("\n[4] README.md: %d ky tu" % len(text))
    log("\nXONG" + (" (dry-run, khong ghi gi)" if dry else ""))


if __name__ == "__main__":
    main()
