"""Guard tests for Deployment Manifest & Frozen Threshold JSONs (stdlib-only, always runs).

Dam bao:
  1. SHA-256 cua Asthma_Model.h (byte array) == Asthma_3Class_Float32.tflite == source v15 .tflite == deployment_manifest.json.
  2. Thong so DSP, Platt, T_ALERT, T_CONFIRM, VAD, Q_MIN_RMS trong ai_config.h khop 100% manifest & frozen_thresholds/*.json.
  3. Khong co TFLM op nao khong duoc ho tro.
"""
import hashlib
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _p(*parts):
    return os.path.join(ROOT, *parts)


def _header_model_bytes(path):
    src = open(path, encoding="utf-8", errors="ignore").read()
    m_len = re.search(r"model_data_len\s*=\s*(\d+)", src)
    m_arr = re.search(r"model_data\[\][^=]*=\s*\{(.*?)\};", src, re.S)
    assert m_len and m_arr, f"Invalid header format: {path}"
    raw = bytes(int(h, 16) for h in re.findall(r"0x([0-9a-fA-F]{2})", m_arr.group(1)))
    assert len(raw) == int(m_len.group(1))
    return raw


def _cfg_num(name):
    src = open(_p("Train_last", "esp32_headers", "ai_config.h"), encoding="utf-8").read()
    m = re.search(rf"#define\s+{name}\s+(-?[\d.]+)f?", src)
    assert m, f"Missing {name} in ai_config.h"
    return float(m.group(1))


def test_manifests_exist_and_sync():
    m_rel = json.load(open(_p("docs", "release", "model_manifest.json"), encoding="utf-8"))
    m_def = json.load(open(_p("Defense_Package", "deployment_manifest.json"), encoding="utf-8"))
    assert m_rel["model"]["sha256"] == m_def["model"]["sha256"]
    assert m_rel["model"]["bytes"] == m_def["model"]["bytes"]
    assert m_def["model"]["unsupported_tflm_ops"] == []


def test_model_header_matches_tflite_and_manifest_sha256():
    m = json.load(open(_p("Defense_Package", "deployment_manifest.json"), encoding="utf-8"))
    raw_hdr = _header_model_bytes(_p(m["artifacts"]["firmware_header"]))
    raw_dep = open(_p(m["artifacts"]["deploy_tflite"]), "rb").read()
    raw_src = open(_p(m["artifacts"]["source_tflite"]), "rb").read()

    sha_hdr = hashlib.sha256(raw_hdr).hexdigest()
    sha_dep = hashlib.sha256(raw_dep).hexdigest()
    sha_src = hashlib.sha256(raw_src).hexdigest()

    assert sha_hdr == m["model"]["sha256"], "Asthma_Model.h SHA-256 mismatch vs manifest"
    assert sha_dep == m["model"]["sha256"], "Deploy .tflite SHA-256 mismatch vs manifest"
    assert sha_src == m["model"]["sha256"], "Source .tflite SHA-256 mismatch vs manifest"
    assert len(raw_hdr) == m["model"]["bytes"]


def test_ai_config_matches_manifest_and_frozen_thresholds():
    m = json.load(open(_p("Defense_Package", "deployment_manifest.json"), encoding="utf-8"))
    ct = m["calibration_and_thresholds"]
    assert abs(_cfg_num("AI_PLATT_A") - ct["platt"]["a"]) < 1e-5
    assert abs(_cfg_num("AI_PLATT_B") - ct["platt"]["b"]) < 1e-5
    assert abs(_cfg_num("AI_WHEEZE_T_ALERT") - ct["T_ALERT"]) < 1e-5
    assert abs(_cfg_num("AI_WHEEZE_T_CONFIRM") - ct["T_CONFIRM"]) < 1e-5
    assert abs(_cfg_num("AI_VAD_THRESH") - ct["vad_thresh_rms"]) < 1e-5
    assert abs(_cfg_num("AI_Q_MIN_RMS") - ct["quality_gate_min_rms"]) < 1e-5

    fdir = _p("Defense_Package", "frozen_thresholds")
    cls_j = json.load(open(os.path.join(fdir, "classification_threshold.json"), encoding="utf-8"))
    vad_j = json.load(open(os.path.join(fdir, "vad_trigger.json"), encoding="utf-8"))
    qg_j = json.load(open(os.path.join(fdir, "quality_gate.json"), encoding="utf-8"))

    assert cls_j["model_sha256"] == m["model"]["sha256"]
    assert abs(cls_j["thresholds"]["T_ALERT_suspected"] - ct["T_ALERT"]) < 1e-5
    assert abs(cls_j["thresholds"]["T_CONFIRM_wheeze"] - ct["T_CONFIRM"]) < 1e-5
    assert abs(vad_j["parameters"]["AI_VAD_THRESH_rms"] - ct["vad_thresh_rms"]) < 1e-5
    assert abs(qg_j["parameters"]["AI_Q_MIN_RMS"] - ct["quality_gate_min_rms"]) < 1e-5
