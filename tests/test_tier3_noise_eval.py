"""Unit tests for tools/eval_tier3_noise.py multi-scenario stress aggregation."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_mod():
    spec = importlib.util.spec_from_file_location(
        "eval_tier3_noise", os.path.join(ROOT, "tools", "eval_tier3_noise.py")
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_recompute_summary_multi_scenario_and_bad_reasons():
    m = _load_mod()
    db = {
        "schema_version": 1,
        "firmware": "esp32dev",
        "sessions": [
            {
                "session_id": "s1",
                "scenario": "speech",
                "trials": [
                    {"trial": 1, "event": "NORMAL", "bad_reason": None, "p_wheeze": 0.02, "rms_hot": 0.08},
                    {"trial": 2, "event": "SUSPECTED", "bad_reason": None, "p_wheeze": 0.21, "rms_hot": 0.11},
                    {"trial": 3, "event": "BAD_AUDIO", "bad_reason": "CLIPPING", "p_wheeze": -1.0, "rms_hot": 0.95},
                ],
            },
            {
                "session_id": "s2",
                "scenario": "fan",
                "trials": [
                    {"trial": 1, "event": "NORMAL", "bad_reason": None, "p_wheeze": 0.01, "rms_hot": 0.04},
                    {"trial": 2, "event": "NORMAL", "bad_reason": None, "p_wheeze": 0.015, "rms_hot": 0.05},
                ],
            },
        ],
        "by_scenario": {},
    }
    m._recompute_summary(db)
    sp = db["by_scenario"]["speech"]
    assert sp["n_checks"] == 3 and sp["n_windows"] == 9
    assert sp["false_wheeze_alerts"] == 1
    assert abs(sp["false_wheeze_rate"] - round(1 / 3, 4)) < 1e-6
    assert sp["bad_audio_reasons"] == {"CLIPPING": 1}
    assert sp["p_wheeze_platt"]["n"] == 2

    fn = db["by_scenario"]["fan"]
    assert fn["false_wheeze_alerts"] == 0 and fn["false_wheeze_rate"] == 0.0
