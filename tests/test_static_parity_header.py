"""Guard tests for Tier-1 on-chip static parity artifacts (stdlib-only)."""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_static_parity_reference_matches_manifest():
    m = json.load(open(os.path.join(ROOT, "Defense_Package", "deployment_manifest.json"), encoding="utf-8"))
    ref = json.load(open(os.path.join(ROOT, "Defense_Package", "static_parity_reference.json"), encoding="utf-8"))
    hdr = open(os.path.join(ROOT, "Train_last", "esp32_headers", "Static_Parity_Tensors.h"), encoding="utf-8").read()

    assert ref["model_sha256"] == m["model"]["sha256"]
    assert ref["model_bytes"] == m["model"]["bytes"]
    assert ref["n_samples"] == 6
    assert len(ref["samples"]) == 6
    assert {s["true_class"] for s in ref["samples"]} == {0, 1, 2}

    for s in ref["samples"]:
        assert 0.0 <= s["ref_raw_wheeze"] <= 1.0
        assert 0.0 <= s["ref_cal_wheeze"] <= 1.0
        # INT8 Softmax output scale = 1/256 -> 3 classes sum within +/- 2/256 (~0.008) of 1.0
        assert abs(sum(s["ref_softmax"]) - 1.0) < 0.01

    m_sha = re.search(r'#define\s+PARITY_MODEL_SHA256\s+"([0-9a-f]+)"', hdr)
    m_bytes = re.search(r"#define\s+PARITY_MODEL_BYTES\s+(\d+)u", hdr)
    m_n = re.search(r"#define\s+PARITY_N_SAMPLES\s+(\d+)", hdr)
    assert m_sha and m_sha.group(1) == m["model"]["sha256"]
    assert m_bytes and int(m_bytes.group(1)) == m["model"]["bytes"]
    assert m_n and int(m_n.group(1)) == 6
