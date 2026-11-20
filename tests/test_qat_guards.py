"""Guards for QAT INT8 plan (Plan 1/4). Fast, no dataset, no training."""
import json
import math
import os

import pytest

try:
    import tensorflow  # noqa: F401
    _TF_OK = True
except ImportError:
    _TF_OK = False

# 09/11/2026: duong int8 QAT da deprecated (AI_USE_FLOAT_MODEL=1, xem
# model_manifest.json). Cac test nay chi chay duoc khi moi truong co
# tensorflow — khong con FAIL dai o python he thong thieu TF.
pytestmark = pytest.mark.skipif(not _TF_OK, reason="can tensorflow (moi truong QAT int8)")

BASE = os.path.join("Train_last", "models", "test_results.json")
QAT_REPORT = os.path.join("Train_last", "models", "qat_report.json")


def _baseline():
    with open(BASE) as f:
        d = json.load(f)
    rep = d.get("classification_report", d)
    acc = rep.get("accuracy", d.get("test_accuracy"))
    w = (rep.get("Wheeze", {}) or {}).get("recall", d.get("wheeze_recall"))
    return float(acc), float(w)


def test_baseline_loaded():
    acc, wr = _baseline()
    assert 0.85 <= acc <= 0.95, acc  # frozen v2.0 ~0.91
    assert 0.45 <= wr <= 0.75, wr  # frozen ~0.586


def test_qat_artifact_present():
    assert os.path.exists(QAT_REPORT)


def test_qat_fn_importable():
    import train_pipeline
    assert callable(getattr(train_pipeline, "qat_finetune", None))
    import inspect
    sig = inspect.signature(train_pipeline.qat_finetune)
    for p in ("model", "X_train", "Y_train", "out_tflite"):
        assert p in sig.parameters, p


def test_notebook_has_qat_cell():
    import json
    with open("Asthma_AI_Training_Colab.ipynb") as f:
        nb = json.load(f)
    srcs = ["".join(c.get("source", [])) for c in nb["cells"] if c.get("cell_type") == "code"]
    # QAT cell is inlined for Colab (train_pipeline.py is not uploaded there)
    assert any("qat_report.json" in s and "quantize_apply" in s for s in srcs)
    # dual-Keras fix: tfmot 0.8.1 binds tf_keras, notebook model is Keras3
    # -> QAT cell must rebuild under tf_keras and transfer weights via numpy
    assert any("tf_keras" in s and "set_weights" in s for s in srcs)
    # custom layer must be registered + applied inside quantize_scope (clone needs it)
    assert any("quantize_scope" in s for s in srcs)
    # SpecAugment (train-time aug) must be excluded from quantization via NoOp config
    assert any("NoOp" in s for s in srcs)
    # standalone BatchNorm is NOT in Default8Bit registry (no SepConv+BN fold pattern)
    # -> cell must give BN an explicit output-only config (tfmot's own canonical pattern)
    assert any("Default8BitOutputQuantizeConfig" in s for s in srcs)


def test_qat_gates():
    from tools.verify_qat import main
    assert main() == 0


def _deploy_model():
    """Model dang deploy, lay tu build flag -DAI_USE_FLOAT_MODEL trong platformio.ini.

    Day la nguon su that duy nhat cho lua chon model (ca header lan T phai theo no).
    """
    import re
    ini = open(os.path.join("ASTHMA_AIOT", "firmware", "platformio.ini")).read()
    is_float = bool(re.search(r"-DAI_USE_FLOAT_MODEL\s*=\s*1", ini))
    name = "Asthma_3Class_Float32.tflite" if is_float else "Asthma_3Class_QAT_Int8.tflite"
    return os.path.join("Train_last", "models", name), is_float


def test_header_matches_tflite():
    """Header dang cai phai dung bang model dang deploy (khong de lech model)."""
    import re
    tflite, _ = _deploy_model()
    header = os.path.join("Train_last", "esp32_headers", "Asthma_Model.h")
    assert os.path.exists(tflite) and os.path.exists(header)
    with open(header) as f:
        src = f.read()
    m = re.search(r"model_data_len\s*=\s*(\d+)", src)
    assert m, "model_data_len khong co trong header"
    assert int(m.group(1)) == os.path.getsize(tflite), (
        "Asthma_Model.h = %s bytes nhung model dang deploy %s = %s bytes"
        % (m.group(1), tflite, os.path.getsize(tflite)))


def test_verify_accepts_qat_int8():
    from tools.verify_qat import assert_int8_io
    assert_int8_io(os.path.join("Train_last", "models", "Asthma_3Class_QAT_Int8.tflite"))


def test_verify_rejects_float32():
    import pytest
    from tools.verify_qat import assert_int8_io
    with pytest.raises(AssertionError):
        assert_int8_io(os.path.join("Train_last", "models", "Asthma_3Class_Float32.tflite"))


def test_report_gate():
    from tools.verify_qat import report_ok
    good = {"test_accuracy": 0.89, "wheeze_recall": 0.60,
            "data_source": "ICBHI+COSWARA-real", "using_synthetic": False}
    assert report_ok(good, 0.91)[0] is True
    assert report_ok(dict(good, data_source="synthetic run"), 0.91)[0] is False
    assert report_ok(dict(good, using_synthetic=True), 0.91)[0] is False
    assert report_ok(dict(good, test_accuracy=0.80), 0.91)[0] is False
    assert report_ok(dict(good, wheeze_recall=0.40), 0.91)[0] is False


def test_stratified_calibration_indices():
    import numpy as np
    from train_pipeline import stratified_calib_indices
    y = np.array([0] * 500 + [1] * 300 + [2] * 100)
    idx = stratified_calib_indices(y, per_class=200, seed=42)
    import collections
    assert collections.Counter(y[i] for i in idx) == {0: 200, 1: 200, 2: 100}
    assert len(set(idx)) == len(idx)


def test_ai_config_thresholds():
    import re
    src = open("Train_last/esp32_headers/ai_config.h").read()

    def num(name):
        m = re.search(r"#define\s+" + name + r"\s+([0-9.\-e]+)f?", src)
        assert m, name
        return float(m.group(1))

    assert num("AI_USE_FLOAT_MODEL") == 0  # mac dinh trong header; deploy chon bang build flag
    assert abs(num("AI_INPUT_SCALE") - 0.0039216) < 1e-6
    assert num("AI_INPUT_ZERO_POINT") == -128
    assert abs(num("AI_OUTPUT_SCALE") - 0.00390625) < 1e-7
    assert num("AI_OUTPUT_ZERO_POINT") == -128
    # Nguong la gia tri CO Y DOI theo tung model, chon tren tap VAL cua chinh
    # model dang deploy (xem ai_config.h). Truoc 04/11/2026 test nay chot cung:
    # "phai bang Platt(p_raw 0.40/0.70)" — do la rang buoc cua v8.x, va khi doi
    # sang v9 thi no buoc giu nguong v8 -> nguong khong con do cho model dang chay.
    # Kiem bang BAT BIEN dung nghia: nguong phai tang theo Platt va nam trong
    # dai quan sat duoc, khong phai bang mot hang so cua model cu.
    a, b = num("AI_PLATT_A"), num("AI_PLATT_B")

    def platt(raw):
        return 1.0 / (1.0 + math.exp(-(a * math.log(raw / (1 - raw)) + b)))

    t_alert, t_confirm = num("AI_WHEEZE_T_ALERT"), num("AI_WHEEZE_T_CONFIRM")
    # 1) Thu tu dung: ALERT phai de bao hon CONFIRM.
    assert t_alert < t_confirm, (t_alert, t_confirm)
    # 2) Ca hai phai la diem tren thang Platt cua model dang deploy, tuong ung
    #    p_raw trong khoang [0.05, 0.95] (ngoai khoang nay = loi cau hinh).
    for name, got in (("AI_WHEEZE_T_ALERT", t_alert),
                      ("AI_WHEEZE_T_CONFIRM", t_confirm)):
        assert 0.05 <= got <= 0.95, "%s = %.4f ngoai khoang hop le" % (name, got)
    # 3) OCR nguyen: nguong phai nearest-0.01 cua Platt(p_raw), tuc file config va
    #    Platt phai duoc cap nhat CUNG nhau (khong lech model/nguong nhu vu 03/11).
    for name, raw in (("AI_WHEEZE_T_ALERT", 0.373), ("AI_WHEEZE_T_CONFIRM", 0.464)):
        want = platt(raw)
        got = num(name)
        assert abs(got - want) < 0.01, (
            "%s = %.4f nhung Platt (%.4f, %.4f) tu p_raw %.3f cho %.4f"
            % (name, got, a, b, raw, want))


def test_temperature_matches_each_model():
    """Moi model co T fit rieng: doi model ma quen doi T thi xac suat vo nghia.

    Guard nay kiem tra CA HAI nhanh trong ai_config.h khop JSON fit tuong ung.
    """
    import re
    src = open("Train_last/esp32_headers/ai_config.h").read()
    m = re.search(
        r"#if\s+AI_USE_FLOAT_MODEL\s*\n\s*#define\s+AI_TEMPERATURE\s+([0-9.]+)f[^\n]*\n"
        r"\s*#else\s*\n\s*#define\s+AI_TEMPERATURE\s+([0-9.]+)f", src)
    assert m, "ai_config.h phai co 2 nhanh AI_TEMPERATURE theo AI_USE_FLOAT_MODEL"
    t_float, t_int8 = float(m.group(1)), float(m.group(2))

    with open(os.path.join("Train_last", "models", "temperature.json")) as f:
        j_float = json.load(f)["temperature"]
    with open(QAT_REPORT) as f:
        j_int8 = json.load(f)["temperature"]

    assert abs(t_float - j_float) < 1e-3, ("float32 T", t_float, j_float)
    assert abs(t_int8 - j_int8) < 1e-3, ("int8 T", t_int8, j_int8)
