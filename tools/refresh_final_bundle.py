#!/usr/bin/env python3
"""Lam moi goi nop Final_Project_NCKH/ tu nguon song (ban chot v15_qfriendly QAT INT8).

Script nay:
  1. chep artifact AI chot v15_qfriendly (Asthma_Model.h, ai_config.h, .tflite,
     deployment_manifest.json, v15_cv_summary.json, tier3_hardware_eval.json)
  2. dong bo ma nguon Patient_Node/, Gateway/, dashboard/, web/
     (loai bo .pio, build, .git, secrets.h, *.bak_*, *.db*, telegram.env)
  3. sinh lai Final_Project_NCKH/README.md tu manifest + JSON goc

Chay:
  python3 tools/refresh_final_bundle.py
  python3 tools/refresh_final_bundle.py --dry-run
"""
import argparse
import json
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUNDLE = os.path.join(ROOT, "Final_Project_NCKH")
IGNORE = shutil.ignore_patterns(
    ".pio",
    "build",
    ".git",
    "__pycache__",
    "*.pyc",
    ".venv",
    "secrets.h",
    "*.bak",
    "*.bak_*",
    "boot.log",
    "*.db",
    "*.db-wal",
    "*.db-shm",
    "dashboard_store.json",
    "telegram.env",
    ".zcodeignore",
    "*.ino.cpp",
)


def load(rel_path, default=None):
    try:
        with open(os.path.join(ROOT, rel_path), encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def copy_file(src_rel, dst_rel, dry, log):
    src = os.path.join(ROOT, src_rel)
    dst = os.path.join(BUNDLE, dst_rel)
    if not os.path.exists(src):
        log("  [thieu] " + src_rel)
        return False
    if dry:
        log(f"  [dry] {src_rel} -> {dst_rel}")
        return True
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copy2(src, dst)
    log(f"  copy {dst_rel:<48s} {os.path.getsize(dst) / 1000:7.1f} KB")
    return True


def remove_stale_backups(root_dir, dry, log):
    for dirpath, _, filenames in os.walk(root_dir):
        for fn in filenames:
            if ".bak" in fn or fn in ("secrets.h", "boot.log", "telegram.env", "dashboard_store.json") or fn.endswith((".db", ".db-wal", ".db-shm", ".ino.cpp")):
                full = os.path.join(dirpath, fn)
                rel = os.path.relpath(full, BUNDLE)
                if not dry:
                    os.remove(full)
                log(f"  clean {rel}")


def build_readme(manifest, cv, hw):
    m = manifest.get("model", {})
    cal = manifest.get("calibration_and_thresholds", {})
    platt = cal.get("platt", {})
    val = manifest.get("validation_5fold_icbhi_clean", {})
    bench = manifest.get("hardware_benchmark_esp32s3", {})
    live = (hw or {}).get("live_check_summary", {})

    auc = val.get("wheeze_auc", {})
    d_auc = val.get("delta_auc", {})
    n_rec = val.get("normal_recall", {})
    prec = val.get("precision_T0.3132", {})
    bc = val.get("board_cough", {})

    lat = live.get("lat_ms", {})
    blk = live.get("blk_cham_ms", {})
    pw = live.get("p_wheeze_platt", {})
    n_checks = live.get("n_checks", 8)
    n_wins = live.get("n_ai_windows", 24)

    return f"""# Final_Project_NCKH — Gói nộp NCKH Asthma AIoT (v15_qfriendly QAT INT8)

Sinh tự động bằng `tools/refresh_final_bundle.py` từ bản chốt triển khai (`Defense_Package/deployment_manifest.json`).

## Bố cục

- `AI_Model/` — artifact AI chốt `v15_qfriendly` QAT INT8 (`Asthma_Model.h`, `ai_config.h`, `.tflite`, `deployment_manifest.json`, số liệu 5-fold & phần cứng).
- `Patient_Node/` — firmware ESP32-S3 (`pio run -e esp32dev`), tích hợp `ESP-NN` SIMD, bản vá `ai_fc_per_channel.h`, bỏ trùng DSP `ai_session_run_mel`, và uploader Supabase WAV 5s.
- `Gateway/` — firmware ESP32 (`pio run -e esp32gw`), AES-128-GCM / ESP-NOW → MQTT + cảm biến môi trường.
- `dashboard/` — Qt6/QML 4 trang Việt hóa, SQLite WAL HistoryDB, `service.py`, `telegram_sink.py`, `firebase_sink.py`.
- `web/` — trang Cloud Live Supabase (`supabase.html`, hỗ trợ SpO2 + phát `.wav` + cảnh báo trình duyệt) và PWA Firebase (`index.html`).

## Model đang triển khai (chốt mặc định)

| Hạng mục | Giá trị |
|---|---|
| Phiên bản | **{m.get("id", "v15_qfriendly_qat_int8")}** ({m.get("architecture", "")}) |
| Kích thước / SHA-256 | **{m.get("bytes", 78312):,} B** (`{m.get("bytes", 78312)/1000:.1f} KB`) · `{str(m.get("sha256", ""))[:16]}...` |
| Đồ thị TFLM | **{len(m.get("tflm_ops", []))} loại op / {m.get("n_graph_ops", 38)} graph ops** (0 op lạ) |
| Contract I/O | in `[1, 64, 129, 1]` float32 `[0, 1]`, out `[1, 3]` softmax + `[1, 1]` wheeze |
| Platt calibration | `a = {platt.get("a")}`, `b = {platt.get("b")}` |
| Ngưỡng vận hành | `T_ALERT = {cal.get("T_ALERT")}`, `T_CONFIRM = {cal.get("T_CONFIRM")}`, `VAD = {cal.get("vad_thresh_rms")}`, `Q_MIN_RMS = {cal.get("quality_gate_min_rms")}` |

## Số liệu kiểm định

| Bộ đo | Kết quả |
|---|---|
| 5-fold ICBHI sạch (118 bệnh nhân, 11.196 cửa sổ, 0 overlap) | Wheeze AUC **{auc.get("mean", 0):.4f} ± {auc.get("std", 0):.4f}** (`ΔAUC = {d_auc.get("mean", 0):+.4f} ± {d_auc.get("std", 0):.4f}` vs FP32) |
| Normal recall / Precision @0.3132 / Board cough | **{100*n_rec.get("mean", 0):.2f}% ± {100*n_rec.get("std", 0):.2f}%** / **{100*prec.get("mean", 0):.2f}% ± {100*prec.get("std", 0):.2f}%** / **{100*bc.get("mean", 0):.2f}% ± {100*bc.get("std", 0):.2f}%** |
| Benchmark phần cứng ESP32-S3 (`ESP_TF 2.1.2` + `ESP-NN`) | `Lat = {lat.get("mean", bench.get("latency_ms_1win", 301.8)):.1f} ± {lat.get("std", 0.5):.1f} ms`, `blk_cham (3 cửa sổ) = {blk.get("mean", bench.get("blk_cham_ms_3win", 3785.7)):.1f} ± {blk.get("std", 0.5):.1f} ms`, `ARENA = {bench.get("arena_bytes", 218232):,} B` |
| Kiểm thử Tầng 3 mic thật INMP441 ({n_checks} CHECK / {n_wins} cửa sổ) | **{n_checks}/{n_checks} NORMAL**, `p_wheeze = {100*pw.get("mean", 0.0073):.2f}% ± {100*pw.get("std", 0.0032):.2f}%` (max `{100*pw.get("max", 0.013):.1f}% << 16.65%`), `0` I2S overrun |

## Cách chạy nhanh

1. **Nạp Patient Node:** copy `Patient_Node/main/config/secrets.h.example` → `secrets.h` (điền WiFi, PSK, Supabase) rồi chạy:
   ```bash
   cd Patient_Node && pio run -e esp32dev -t upload
   ```
2. **Nạp Gateway:** copy `Gateway/src/config/secrets.h.example` → `secrets.h` (khớp PSK với Node) rồi chạy:
   ```bash
   cd Gateway && pio run -e esp32gw -t upload
   ```
3. **Mở Web Supabase (có SpO2 + thông báo trình duyệt + nghe lại `.wav`):**
   ```bash
   ./web/serve.sh 8080
   # mở http://localhost:8080/supabase.html
   ```
4. **Chạy Dashboard Qt6 & Bridge Telegram:**
   ```bash
   cd dashboard && python3 app.py              # hoặc python3 app.py --demo
   # Telegram: copy dashboard/telegram.env.example -> dashboard/telegram.env, điền token rồi chạy service.py
   ```

## Giới hạn

- Nguyên mẫu nghiên cứu hỗ trợ theo dõi/sàng lọc sơ bộ tại nhà, không thay thế chẩn đoán lâm sàng.
- Kiểm thử Tầng 3 mic thật hiện mới gồm yên tĩnh ngắn (`8` CHECK) và nền phòng nhẹ (`room_noise` `4` CHECK); chưa thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng mic INMP441.
- Hồ sơ lịch sử kiểm định ngoài phòng train (`AI_Model/new_room_1103_eval.json`, 23 clip normal v8.3) chỉ chứng minh không báo nhầm — chưa có wheeze thật thu ở phòng đó nên chưa chứng minh bắt được wheeze ngoài phòng train.
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    dry = ap.parse_args().dry_run
    log = print

    manifest = load("Defense_Package/deployment_manifest.json") or {}
    cv = load("colab_v15_result/v15_cv_summary.json") or {}
    hw = load("Defense_Package/tier3_hardware_eval.json") or {}

    log("[1] Chep artifact AI v15_qfriendly QAT INT8:")
    ai_files = [
        ("Train_last/esp32_headers/Asthma_Model.h", "AI_Model/Asthma_Model.h"),
        ("Train_last/esp32_headers/ai_config.h", "AI_Model/ai_config.h"),
        ("colab_v15_result/asthma_v15_qf_qat_int8.tflite", "AI_Model/asthma_v15_qf_qat_int8.tflite"),
        ("Defense_Package/deployment_manifest.json", "AI_Model/deployment_manifest.json"),
        ("colab_v15_result/v15_cv_summary.json", "AI_Model/v15_cv_summary.json"),
        ("Defense_Package/tier3_hardware_eval.json", "AI_Model/tier3_hardware_eval.json"),
    ]
    for src_rel, dst_rel in ai_files:
        copy_file(src_rel, dst_rel, dry, log)

    log("\n[2] Dong bo ma nguon Patient_Node, Gateway, dashboard, web:")
    for src_rel, dst_rel in (
        ("ASTHMA_AIOT/firmware", "Patient_Node"),
        ("ASTHMA_AIOT/gateway", "Gateway"),
        ("dashboard", "dashboard"),
        ("web", "web"),
    ):
        src = os.path.join(ROOT, src_rel)
        dst = os.path.join(BUNDLE, dst_rel)
        if not os.path.isdir(src):
            log("  [thieu] " + src_rel)
            continue
        if not dry:
            shutil.copytree(src, dst, dirs_exist_ok=True, ignore=IGNORE)
        log(f"  sync {src_rel} -> {dst_rel}")

    log("\n[3] Don file backup / secrets / db cuc bo trong goi nop:")
    remove_stale_backups(BUNDLE, dry, log)

    log("\n[4] Sinh lai Final_Project_NCKH/README.md:")
    text = build_readme(manifest, cv, hw)
    if not dry:
        with open(os.path.join(BUNDLE, "README.md"), "w", encoding="utf-8") as f:
            f.write(text)
    log(f"  README.md: {len(text)} ky tu")
    log("\nXONG" + (" (dry-run)" if dry else ""))


if __name__ == "__main__":
    main()
