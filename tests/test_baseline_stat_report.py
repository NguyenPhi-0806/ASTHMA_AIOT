"""Guard tests for Item 6 classical baselines & paired statistical tests report."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_baseline_stat_report_valid():
    jpath = os.path.join(ROOT, "Defense_Package", "baseline_and_stat_tests.json")
    mpath = os.path.join(ROOT, "Defense_Package", "BASELINE_STAT_REPORT.md")
    assert os.path.exists(jpath) and os.path.exists(mpath)

    d = json.load(open(jpath, encoding="utf-8"))
    assert d["dataset"]["n_icbhi_patients"] == 118
    assert d["dataset"]["n_icbhi_windows"] == 11196
    assert d["dataset"]["n_folds"] == 5

    for name in ("LogReg_SpectralMFCC", "LinearSVM_SpectralMFCC", "HistGBT_SpectralMFCC"):
        assert name in d["classical_baselines"]
        b = d["classical_baselines"][name]
        assert len(b["per_fold"]) == 5
        assert 0.5 < b["aggregate"]["wheeze_auc"]["mean"] < 0.95
        lo, hi = b["oof_patient_bootstrap_ci95"]
        assert 0.4 < lo < hi < 0.98

    # Paired DeLong & McNemar checks
    assert len(d["oof_window_paired_tests"]) == 3
    for pair in d["oof_window_paired_tests"].values():
        assert 0.0 <= pair["delong"]["p_value"] <= 1.0
        assert 0.0 <= pair["mcnemar"]["p_exact"] <= 1.0

    # v15_qfriendly beats all classical baselines on 5-fold CV
    v15_vs = d["v15_paired_5fold_tests"]
    for name in ("LogReg_SpectralMFCC", "LinearSVM_SpectralMFCC", "HistGBT_SpectralMFCC", "Baseline DS-CNN (v9/v11)"):
        assert name in v15_vs
        assert v15_vs[name]["mean_delta"] > 0.05
        assert v15_vs[name]["wins_folds"] == 5
        assert 0.0 <= v15_vs[name]["t_pvalue"] <= 0.05
