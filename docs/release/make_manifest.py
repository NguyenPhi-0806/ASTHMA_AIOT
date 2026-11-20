#!/usr/bin/env python3
"""Sinh Deployment Manifest chuan (SHA-256 + DSP + TFLM ops + Platt + Hardware)
cho ban trien khai mac dinh v15_qfriendly QAT INT8.

Dong bo dong thoi:
  - docs/release/model_manifest.json (manifest release cu duoc nang len v15)
  - Defense_Package/deployment_manifest.json (manifest cho bo bao ve)
  - Defense_Package/frozen_thresholds/{classification_threshold,vad_trigger,quality_gate}.json
"""
import datetime
import hashlib
import json
import os
import re
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def model_bytes_from_header(path):
    src = open(path, encoding="utf-8", errors="ignore").read()
    m_len = re.search(r"model_data_len\s*=\s*(\d+)", src)
    m_arr = re.search(r"model_data\[\][^=]*=\s*\{(.*?)\};", src, re.S)
    if not m_arr:
        raise ValueError(f"Missing model_data[] in {path}")
    raw = bytes(int(h, 16) for h in re.findall(r"0x([0-9a-fA-F]{2})", m_arr.group(1)))
    if m_len and int(m_len.group(1)) != len(raw):
        raise ValueError(f"model_data_len={m_len.group(1)} != parsed {len(raw)} bytes")
    return raw


def parse_ai_config(path):
    s = open(path, encoding="utf-8", errors="ignore").read()
    keys = (
        "AI_SAMPLE_RATE", "AI_AUDIO_DURATION_SEC", "AI_TOTAL_SAMPLES",
        "AI_FILTER_LOW_CUT", "AI_FILTER_HIGH_CUT", "AI_FILTER_ORDER",
        "AI_PRE_EMPHASIS_COEF", "AI_N_MELS", "AI_N_FFT", "AI_HOP_LENGTH",
        "AI_SPECTROGRAM_FRAMES", "AI_GLOBAL_MIN_DB", "AI_GLOBAL_MAX_DB",
        "AI_PLATT_A", "AI_PLATT_B", "AI_WHEEZE_T_ALERT", "AI_WHEEZE_T_CONFIRM",
        "AI_UNCERTAIN_THR", "AI_DEBOUNCE_K", "AI_DEBOUNCE_N",
        "AI_COOLDOWN_SEC", "AI_COOLDOWN_SUSPECT_SEC",
        "AI_VAD_THRESH", "AI_Q_MIN_RMS",
    )
    out = {}
    for k in keys:
        m = re.search(rf"#define\s+{k}\s+(-?[\d.]+)f?", s)
        if m:
            val = m.group(1)
            out[k] = float(val) if "." in val else int(val)
    return out


def main():
    hdr_path = os.path.join(ROOT, "Train_last", "esp32_headers", "Asthma_Model.h")
    cfg_path = os.path.join(ROOT, "Train_last", "esp32_headers", "ai_config.h")
    tfl_deploy = os.path.join(ROOT, "Train_last", "models", "Asthma_3Class_Float32.tflite")
    tfl_v15 = os.path.join(ROOT, "colab_v15_result", "asthma_v15_qf_qat_int8.tflite")
    v15_cv_p = os.path.join(ROOT, "colab_v15_result", "v15_cv_summary.json")
    v15_fin_p = os.path.join(ROOT, "colab_v15_result", "v15_final_metrics.json")
    tier3_p = os.path.join(ROOT, "Defense_Package", "tier3_hardware_eval.json")

    raw_hdr = model_bytes_from_header(hdr_path)
    raw_dep = open(tfl_deploy, "rb").read()
    raw_v15 = open(tfl_v15, "rb").read()

    sha_hdr = hashlib.sha256(raw_hdr).hexdigest()
    sha_dep = hashlib.sha256(raw_dep).hexdigest()
    sha_v15 = hashlib.sha256(raw_v15).hexdigest()
    assert sha_hdr == sha_dep == sha_v15, (
        f"SHA-256 mismatch! hdr={sha_hdr[:12]} dep={sha_dep[:12]} v15={sha_v15[:12]}"
    )

    cfg = parse_ai_config(cfg_path)
    cv = json.load(open(v15_cv_p))
    fin = json.load(open(v15_fin_p))
    v15_q = fin["variants"]["qat_int8"]
    tier3 = json.load(open(tier3_p)) if os.path.exists(tier3_p) else None

    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    manifest = {
        "schema_version": 2,
        "status": "FROZEN_DEFAULT_DEPLOYMENT",
        "generated_at": now,
        "generator": "docs/release/make_manifest.py",
        "model": {
            "id": "v15_qfriendly_qat_int8",
            "architecture": "DS-CNN 3x5 + SE(Conv1x1) + Residual + DualPool (BN-folded + ReLU6)",
            "quantization": "INT8 weights & activations (per-channel weight + activation STE QAT, float32 I/O boundary)",
            "bytes": len(raw_hdr),
            "crc32": format(zlib.crc32(raw_hdr) & 0xFFFFFFFF, "08x"),
            "sha256": sha_hdr,
            "n_graph_ops": v15_q["n_graph_ops"],
            "tflm_ops": v15_q["ops"],
            "unsupported_tflm_ops": v15_q["unsupported_tflm_ops"],
            "io_contract": {
                "input": {"shape": [1, cfg["AI_N_MELS"], cfg["AI_SPECTROGRAM_FRAMES"], 1], "dtype": "float32", "range": [0.0, 1.0]},
                "output_softmax": {"shape": [1, 3], "dtype": "float32", "classes": ["Normal", "Cough", "Wheeze"]},
                "output_wheeze": {"shape": [1, 1], "dtype": "float32", "calibration": "Platt"},
            },
        },
        "artifacts": {
            "source_tflite": "colab_v15_result/asthma_v15_qf_qat_int8.tflite",
            "deploy_tflite": "Train_last/models/Asthma_3Class_Float32.tflite",
            "firmware_header": "Train_last/esp32_headers/Asthma_Model.h",
            "config_header": "Train_last/esp32_headers/ai_config.h",
            "all_sha256_match": True,
        },
        "dsp_contract": {
            "profile": "F0 (validated by 5-fold A/B vs C4: +0.0501 AUC)",
            "sample_rate_hz": cfg["AI_SAMPLE_RATE"],
            "duration_sec": cfg["AI_AUDIO_DURATION_SEC"],
            "total_samples": cfg["AI_TOTAL_SAMPLES"],
            "bandpass_hz": [cfg["AI_FILTER_LOW_CUT"], cfg["AI_FILTER_HIGH_CUT"]],
            "filter_order": cfg["AI_FILTER_ORDER"],
            "pre_emphasis": cfg["AI_PRE_EMPHASIS_COEF"],
            "n_mels": cfg["AI_N_MELS"],
            "n_fft": cfg["AI_N_FFT"],
            "hop_length": cfg["AI_HOP_LENGTH"],
            "frames": cfg["AI_SPECTROGRAM_FRAMES"],
            "db_range": [cfg["AI_GLOBAL_MIN_DB"], cfg["AI_GLOBAL_MAX_DB"]],
        },
        "build": {
            "platformio_env": "env:esp32dev",
            "platformio_ini": "ASTHMA_AIOT/firmware/platformio.ini",
            "board": "esp32-s3-devkitc-1",
            "memory_type": "qio_opi",
            "tflm_lib": "nickjgniklu/ESP_TF@^2.1.2",
            "flags": ["-DAI_USE_FLOAT_MODEL=1", "-DESP_NN=1", "-DCONFIG_NN_OPTIMIZED=1", "-DARCH_ESP32_S3=1"],
        },
        "calibration_and_thresholds": {
            "platt": {"a": cfg["AI_PLATT_A"], "b": cfg["AI_PLATT_B"]},
            "T_ALERT": cfg["AI_WHEEZE_T_ALERT"],
            "T_CONFIRM": cfg["AI_WHEEZE_T_CONFIRM"],
            "uncertain_thr": cfg["AI_UNCERTAIN_THR"],
            "debounce": {"k": cfg["AI_DEBOUNCE_K"], "n": cfg["AI_DEBOUNCE_N"]},
            "cooldown_sec": {"wheeze": cfg["AI_COOLDOWN_SEC"], "suspected": cfg["AI_COOLDOWN_SUSPECT_SEC"]},
            "vad_thresh_rms": cfg["AI_VAD_THRESH"],
            "quality_gate_min_rms": cfg["AI_Q_MIN_RMS"],
        },
        "validation_5fold_icbhi_clean": cv["variants"]["qat_int8"]["aggregate"],
        "hardware_benchmark_esp32s3": {
            "device": "ESP32-S3 N8R8 240MHz (MAC 80:B5:4E:E8:0B:CC)",
            "flash_bytes": 1008165,
            "ram_bytes": 163468,
            "arena_bytes": 217196,
            "latency_ms_1win": tier3["live_check_summary"]["lat_ms"]["mean"] if tier3 and tier3["live_check_summary"]["lat_ms"] else 303.0,
            "blk_cham_ms_3win": tier3["live_check_summary"]["blk_cham_ms"]["mean"] if tier3 and tier3["live_check_summary"]["blk_cham_ms"] else 6098.0,
            "tier3_live_eval": "Defense_Package/tier3_hardware_eval.json" if tier3 else None,
        },
    }

    for dst in (
        os.path.join(ROOT, "docs", "release", "model_manifest.json"),
        os.path.join(ROOT, "Defense_Package", "deployment_manifest.json"),
    ):
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        json.dump(manifest, open(dst, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(f"Wrote {os.path.relpath(dst, ROOT)} (sha256={sha_hdr[:16]}...)")

    # Write 3 frozen threshold JSON files (analogous to Final_V1_Validation)
    fdir = os.path.join(ROOT, "Defense_Package", "frozen_thresholds")
    os.makedirs(fdir, exist_ok=True)

    cls_json = {
        "status": "FROZEN",
        "frozen_at": now,
        "model_id": "v15_qfriendly_qat_int8",
        "model_sha256": sha_hdr,
        "platt_calibration": {
            "a": cfg["AI_PLATT_A"],
            "b": cfg["AI_PLATT_B"],
            "fit_split": "val_icbhi (2,241 clean windows, 23 patients)",
        },
        "thresholds": {
            "T_ALERT_suspected": cfg["AI_WHEEZE_T_ALERT"],
            "T_CONFIRM_wheeze": cfg["AI_WHEEZE_T_CONFIRM"],
            "equivalent_p_raw": {"T_ALERT": 0.3332, "T_CONFIRM": 0.4207},
            "uncertain_margin": cfg["AI_UNCERTAIN_THR"],
        },
        "temporal_policy": {
            "debounce_wheeze": f"{cfg['AI_DEBOUNCE_K']}/{cfg['AI_DEBOUNCE_N']}",
            "vote_normal_cough": "majority 2/3",
            "cooldown_wheeze_sec": cfg["AI_COOLDOWN_SEC"],
            "cooldown_suspected_sec": cfg["AI_COOLDOWN_SUSPECT_SEC"],
        },
        "evidence": {
            "5fold_icbhi_clean": cv["variants"]["qat_int8"]["aggregate"],
            "val_icbhi_final": v15_q["val_icbhi"],
            "test_board_69": v15_q["test_board"],
            "test_coughvid_99": v15_q["test_coughvid"],
        },
    }
    json.dump(cls_json, open(os.path.join(fdir, "classification_threshold.json"), "w"), indent=2, ensure_ascii=False)

    vad_json = {
        "status": "FROZEN",
        "frozen_at": now,
        "source_header": "ASTHMA_AIOT/firmware/main/ai_vad.h + Train_last/esp32_headers/ai_config.h",
        "parameters": {
            "AI_VAD_THRESH_rms": cfg["AI_VAD_THRESH"],
            "AI_VAD_BLOCK_samples": 1600,
            "AI_VAD_BLOCK_ms": 100,
            "AI_VAD_NEED_consecutive": 4,
            "AI_PRE_SEC": 1,
            "AI_POST_SEC": 4,
        },
        "rationale": "Nang tu 0.020 len 0.035 sau khi do nen phong yen tinh INMP441 thuc te (0.001-0.026) de dat 0% false VAD trigger trong phong yen tinh.",
        "live_hardware_measurement": tier3["ambient_vad_eval"] if tier3 else None,
    }
    json.dump(vad_json, open(os.path.join(fdir, "vad_trigger.json"), "w"), indent=2, ensure_ascii=False)

    qgate_json = {
        "status": "FROZEN",
        "frozen_at": now,
        "source_header": "ASTHMA_AIOT/firmware/main/ai_dsp.h + Train_last/esp32_headers/ai_config.h",
        "parameters": {
            "AI_Q_MIN_RMS": cfg["AI_Q_MIN_RMS"],
            "clipping_check": "enabled (AI_Q_CLIPPING)",
            "spectral_rumble_noise_gate": "diagnostic-only (disabled for blocking after audit 03/11/2026 showed 30-90% false block on real coughs)",
        },
        "live_hardware_measurement": {
            "rms_hot": tier3["live_check_summary"]["rms_hot"] if tier3 else None,
            "floored_pct": tier3["live_check_summary"]["floored_pct"] if tier3 else None,
            "false_wheeze_alerts": tier3["live_check_summary"]["false_wheeze_alerts"] if tier3 else None,
            "n_checks": tier3["live_check_summary"]["n_checks"] if tier3 else None,
        },
    }
    json.dump(qgate_json, open(os.path.join(fdir, "quality_gate.json"), "w"), indent=2, ensure_ascii=False)
    print(f"Wrote 3 frozen threshold JSONs in {os.path.relpath(fdir, ROOT)}")


if __name__ == "__main__":
    main()
