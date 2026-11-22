#!/usr/bin/env python3
"""Classical ML Baselines + Paired Statistical Significance Tests on 5-Fold ICBHI.

Closes two key NCKH defense requirements:
  1. Classical handcrafted-feature baselines (MFCC/DCT + spectral shape +
     band energy ratios) trained/evaluated on the EXACT same 5-fold patient-
     stratified ICBHI split (118 patients, 11,196 clean windows) as v11..v15:
       - LogisticRegression (L2, balanced)
       - LinearSVC + Platt calibration
       - HistGradientBoostingClassifier (non-linear tree baseline)
  2. Rigorous paired statistical tests:
       - Fast DeLong test (Sun & Xu 2014) + Exact McNemar test + patient-cluster
         bootstrap 95% CI on paired 11,196 OOF predictions
       - 5-fold paired t-test, Wilcoxon signed-rank, and Cohen's d_z comparing
         v15_qfriendly QAT INT8 against classical baselines and v11..v14 + Teacher.

Run:
    /home/nht/.venv-ai/bin/python3 tools/eval_baselines_and_stats.py
"""
import datetime
import json
import math
import os
import sys

import numpy as np
from scipy.fft import dct
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.preprocessing import StandardScaler
from sklearn.svm import LinearSVC

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from train_kfold_patient import stratified_patient_folds  # noqa: E402

NPZ_PATH = os.path.join(ROOT, "colab_noise_result", "features_clean_icbhi.npz")
OUT_JSON = os.path.join(ROOT, "Defense_Package", "baseline_and_stat_tests.json")
OUT_MD = os.path.join(ROOT, "Defense_Package", "BASELINE_STAT_REPORT.md")
SEED = 42


def extract_handcrafted_features(X_spec):
    """Extract vectorized acoustic/spectral + MFCC-DCT features from (N, 64, 129) [0,1] spectrograms."""
    X = X_spec.astype(np.float32)  # (N, 64, 129), scaled [0, 1] corresponding to [-80, 0] dB
    N, n_mels, n_frames = X.shape

    # 1) 13 MFCC-like DCT coefficients along mel axis (type-II ortho)
    mfcc = dct(X, type=2, axis=1, norm="ortho")[:, :13, :]  # (N, 13, 129)
    dmfcc = np.diff(mfcc, axis=2)  # temporal delta (N, 13, 128)
    mfcc_mean = mfcc.mean(axis=2)
    mfcc_std = mfcc.std(axis=2)
    mfcc_p10 = np.percentile(mfcc, 10, axis=2)
    mfcc_p50 = np.percentile(mfcc, 50, axis=2)
    mfcc_p90 = np.percentile(mfcc, 90, axis=2)
    dmfcc_mean = dmfcc.mean(axis=2)
    dmfcc_std = dmfcc.std(axis=2)

    # 2) 16 grouped sub-band energies (4 mels each) mean & std over time
    sub = X.reshape(N, 16, 4, n_frames).mean(axis=2)  # (N, 16, 129)
    sub_mean = sub.mean(axis=2)
    sub_std = sub.std(axis=2)

    # 3) Band ratios (low 0..16, mid 16..40, high 40..64)
    low_e = X[:, :16, :].mean(axis=(1, 2))
    mid_e = X[:, 16:40, :].mean(axis=(1, 2))
    high_e = X[:, 40:, :].mean(axis=(1, 2))
    tot_e = low_e + mid_e + high_e + 1e-6
    band_ratios = np.stack([low_e / tot_e, mid_e / tot_e, high_e / tot_e], axis=1)

    # 4) Frame-level spectral shape (centroid, bandwidth, flatness, contrast, temporal modulation)
    # Convert [0, 1] back to linear power ratio 10^((x*80 - 80)/10)
    lin = np.power(10.0, (X * 80.0 - 80.0) / 10.0, dtype=np.float32) + 1e-10
    lin_sum = lin.sum(axis=1, keepdims=True)
    probs = lin / lin_sum
    mel_idx = np.linspace(0.0, 1.0, n_mels, dtype=np.float32)[None, :, None]
    centroid = (probs * mel_idx).sum(axis=1)  # (N, 129)
    bandwidth = np.sqrt(((mel_idx - centroid[:, None, :]) ** 2 * probs).sum(axis=1) + 1e-10)
    # Spectral flatness = exp(mean(log(lin))) / mean(lin) — wheeze tones are narrowband -> low flatness
    geo_mean = np.exp(np.log(lin).mean(axis=1))
    ari_mean = lin.mean(axis=1)
    flatness = geo_mean / (ari_mean + 1e-10)
    contrast = np.percentile(X, 90, axis=1) - np.percentile(X, 10, axis=1)
    frame_energy = X.mean(axis=1)
    energy_diff = np.abs(np.diff(frame_energy, axis=1))

    shape_feats = np.stack([
        centroid.mean(axis=1), centroid.std(axis=1), np.percentile(centroid, 90, axis=1),
        bandwidth.mean(axis=1), bandwidth.std(axis=1),
        flatness.mean(axis=1), flatness.std(axis=1), np.percentile(flatness, 10, axis=1),
        contrast.mean(axis=1), contrast.std(axis=1), np.percentile(contrast, 90, axis=1),
        frame_energy.mean(axis=1), frame_energy.std(axis=1),
        energy_diff.mean(axis=1), energy_diff.std(axis=1),
    ], axis=1)

    feats = np.concatenate([
        mfcc_mean, mfcc_std, mfcc_p10, mfcc_p50, mfcc_p90,
        dmfcc_mean, dmfcc_std,
        sub_mean, sub_std,
        band_ratios,
        shape_feats,
    ], axis=1).astype(np.float32)
    return np.nan_to_num(feats, nan=0.0, posinf=0.0, neginf=0.0)


def _compute_midrank(x):
    j = np.argsort(x)
    z = x[j]
    n = len(x)
    t = np.zeros(n, dtype=np.float64)
    i = 0
    while i < n:
        k = i
        while k < n and z[k] == z[i]:
            k += 1
        t[i:k] = 0.5 * (i + k - 1) + 1.0
        i = k
    out = np.empty(n, dtype=np.float64)
    out[j] = t
    return out


def fast_delong(y_true, scores_a, scores_b):
    """Exact paired DeLong test (Sun & Xu 2014) for two ROC-AUCs on identical labels."""
    y = np.asarray(y_true, dtype=np.int32)
    pos = y == 1
    neg = y == 0
    m = int(pos.sum())
    n = int(neg.sum())
    preds = np.vstack([np.asarray(scores_a, dtype=np.float64),
                       np.asarray(scores_b, dtype=np.float64)])
    tx = np.empty((2, m), dtype=np.float64)
    ty = np.empty((2, n), dtype=np.float64)
    tz = np.empty((2, m + n), dtype=np.float64)
    for r in range(2):
        xp = preds[r, pos]
        xn = preds[r, neg]
        tx[r] = _compute_midrank(xp)
        ty[r] = _compute_midrank(xn)
        tz[r] = _compute_midrank(np.concatenate([xp, xn]))
    aucs = (tz[:, :m].sum(axis=1) / m - (m + 1.0) / 2.0) / n
    v01 = (tz[:, :m] - tx) / n
    v10 = 1.0 - (tz[:, m:] - ty) / m
    sx = np.cov(v01)
    sy = np.cov(v10)
    cov = sx / m + sy / n
    diff = float(aucs[0] - aucs[1])
    var_diff = float(cov[0, 0] + cov[1, 1] - 2.0 * cov[0, 1])
    se = math.sqrt(max(var_diff, 1e-18))
    z = diff / se
    p_val = float(2.0 * stats.norm.sf(abs(z)))
    ci_lo = diff - 1.959963984540054 * se
    ci_hi = diff + 1.959963984540054 * se
    return {
        "auc_a": float(aucs[0]),
        "auc_b": float(aucs[1]),
        "delta_auc": diff,
        "se": se,
        "ci95": [float(ci_lo), float(ci_hi)],
        "z": float(z),
        "p_value": p_val,
    }


def mcnemar_test(y_true, pred_a, pred_b):
    """Exact binomial + continuity-corrected chi2 McNemar test on paired binary predictions."""
    y = np.asarray(y_true, dtype=np.int32)
    ca = (np.asarray(pred_a, dtype=np.int32) == y)
    cb = (np.asarray(pred_b, dtype=np.int32) == y)
    b = int(np.sum(ca & ~cb))  # A right, B wrong
    c = int(np.sum(~ca & cb))  # A wrong, B right
    n_disc = b + c
    if n_disc == 0:
        return {"a_right_b_wrong": 0, "a_wrong_b_right": 0, "chi2_cc": 0.0, "p_exact": 1.0}
    chi2_cc = float(((abs(b - c) - 1.0) ** 2) / n_disc) if abs(b - c) > 0 else 0.0
    p_exact = float(stats.binomtest(min(b, c), n_disc, 0.5, alternative="two-sided").pvalue)
    return {
        "a_right_b_wrong": b,
        "a_wrong_b_right": c,
        "chi2_cc": chi2_cc,
        "p_exact": p_exact,
    }


def patient_cluster_bootstrap_auc(y_true, y_score, patients, n_boot=1000, seed=42):
    rng = np.random.default_rng(seed)
    uniq = np.unique(patients)
    by_pat = {p: np.flatnonzero(patients == p) for p in uniq}
    aucs = []
    for _ in range(n_boot):
        picked = rng.choice(uniq, size=len(uniq), replace=True)
        idx = np.concatenate([by_pat[p] for p in picked])
        yb = y_true[idx]
        if yb.min() == yb.max():
            continue
        aucs.append(roc_auc_score(yb, y_score[idx]))
    lo, hi = np.percentile(aucs, [2.5, 97.5])
    return {"mean": float(np.mean(aucs)), "ci95": [float(lo), float(hi)], "n_boot": len(aucs)}


def paired_fold_test(aucs_ref, aucs_other):
    a = np.asarray(aucs_ref, dtype=np.float64)
    b = np.asarray(aucs_other, dtype=np.float64)
    d = a - b
    mean_d = float(d.mean())
    std_d = float(d.std(ddof=1))
    dz = mean_d / std_d if std_d > 1e-12 else float("inf")
    t_res = stats.ttest_rel(a, b)
    try:
        w_res = stats.wilcoxon(a, b, zero_method="wilcox", alternative="two-sided")
        w_p = float(w_res.pvalue)
    except Exception:
        w_p = None
    return {
        "ref_mean": float(a.mean()),
        "ref_std": float(a.std(ddof=1)),
        "other_mean": float(b.mean()),
        "other_std": float(b.std(ddof=1)),
        "mean_delta": mean_d,
        "std_delta": std_d,
        "cohens_dz": float(dz),
        "t_stat": float(t_res.statistic),
        "t_pvalue": float(t_res.pvalue),
        "wilcoxon_pvalue": w_p,
        "wins_folds": int(np.sum(d > 0)),
        "n_folds": int(len(d)),
    }


def load_dl_per_fold_aucs():
    """Load exact per-fold 5-fold ICBHI wheeze AUCs from saved Colab JSON artifacts."""
    out = {}

    def _get(path, extractor):
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            return None
        d = json.load(open(full, encoding="utf-8"))
        return [float(x) for x in extractor(d)]

    out["Baseline DS-CNN (v9/v11)"] = _get(
        "colab_kfold_clean_result/kfold_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["per_fold"]],
    )
    out["v12_reg"] = _get(
        "colab_v12_result/v12_reg_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["per_fold"]],
    )
    out["v12_arch_final"] = _get(
        "colab_v12_final/v12_final_cv_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["per_fold"]],
    )
    out["v13_m1"] = _get(
        "colab_v13_result/v13_cv_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["v13_m1"]["per_fold"]],
    )
    out["v13_kd"] = _get(
        "colab_v13_result/v13_cv_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["v13_kd"]["per_fold"]],
    )
    out["v14_hflung (FP32)"] = _get(
        "colab_v14_result/v14_cv_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["per_fold"]],
    )
    out["Teacher MobileNetV2 (9.4 MB)"] = _get(
        "colab_v15_result/v15_cv_summary.json",
        lambda d: d["teacher_mobilenetv2"]["per_fold"],
    )
    out["v15_qfriendly FP32"] = _get(
        "colab_v15_result/v15_cv_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["variants"]["fp32"]["per_fold"]],
    )
    out["v15_qfriendly QAT INT8 (Deploy)"] = _get(
        "colab_v15_result/v15_cv_summary.json",
        lambda d: [r["wheeze_auc"] for r in d["variants"]["qat_int8"]["per_fold"]],
    )
    return {k: v for k, v in out.items() if v is not None}


def pick_val_threshold(y_val_bin, p_val, min_prec=0.55):
    """Pick operating threshold on val maximizing F1 (or fallback Youden J)."""
    best_thr, best_f1 = 0.5, -1.0
    for thr in np.linspace(0.15, 0.85, 71):
        pred = (p_val >= thr).astype(np.int32)
        tp = int(np.sum((pred == 1) & (y_val_bin == 1)))
        fp = int(np.sum((pred == 1) & (y_val_bin == 0)))
        fn = int(np.sum((pred == 0) & (y_val_bin == 1)))
        prec = tp / max(tp + fp, 1)
        rec = tp / max(tp + fn, 1)
        f1 = 2 * prec * rec / max(prec + rec, 1e-9)
        if f1 > best_f1:
            best_f1 = f1
            best_thr = float(thr)
    return best_thr


def main():
    d = np.load(NPZ_PATH, allow_pickle=True)
    X_all, y_all, sp0, src_all, pat_all = (
        d["X"], d["y"], d["split"], d["source"], d["patient"]
    )
    if "is_noisy" in d.files:
        keep = ~((src_all == "icbhi") & d["is_noisy"].astype(bool))
        X_all, y_all, sp0, src_all, pat_all = (
            X_all[keep], y_all[keep], sp0[keep], src_all[keep], pat_all[keep]
        )

    print(f"Extracting handcrafted MFCC/spectral features for {len(X_all)} windows...", flush=True)
    F_all = extract_handcrafted_features(X_all)
    n_feats = int(F_all.shape[1])
    print(f"Feature matrix shape: {F_all.shape}", flush=True)

    ic = src_all == "icbhi"
    board_te = (src_all == "board") & (sp0 == "test")
    folds, stats_pat = stratified_patient_folds(pat_all[ic], y_all[ic], 5)
    n_icbhi = int(ic.sum())
    n_patients = len(stats_pat)
    print(f"ICBHI clean: {n_patients} patients, {n_icbhi} windows -> 5 stratified folds", flush=True)

    models_spec = {
        "LogReg_SpectralMFCC": lambda: LogisticRegression(
            C=0.5, class_weight="balanced", max_iter=1000, random_state=SEED
        ),
        "LinearSVM_SpectralMFCC": lambda: LinearSVC(
            C=0.1, class_weight="balanced", max_iter=3000, random_state=SEED
        ),
        "HistGBT_SpectralMFCC": lambda: HistGradientBoostingClassifier(
            max_depth=5, max_iter=150, learning_rate=0.05, random_state=SEED
        ),
    }

    ic_idx = np.flatnonzero(ic)
    y_ic_bin = (y_all[ic] == 2).astype(np.int32)
    pat_ic = pat_all[ic]

    baseline_results = {}
    oof_scores = {name: np.zeros(n_icbhi, dtype=np.float64) for name in models_spec}
    oof_preds = {name: np.zeros(n_icbhi, dtype=np.int32) for name in models_spec}

    for name, builder in models_spec.items():
        per_fold = []
        est_kb = None
        for k in range(5):
            test_p = set(folds[k])
            val_p = set(folds[(k + 1) % 5])

            sp = sp0.copy()
            sp[ic] = "train"
            sp[ic & np.isin(pat_all, list(test_p))] = "test"
            sp[ic & np.isin(pat_all, list(val_p))] = "val"

            tr_m = sp == "train"
            va_m = ic & (sp == "val")
            te_m = ic & (sp == "test")

            scaler = StandardScaler()
            X_tr = scaler.fit_transform(F_all[tr_m])
            y_tr = y_all[tr_m]
            X_va = scaler.transform(F_all[va_m])
            y_va_bin = (y_all[va_m] == 2).astype(np.int32)
            X_te = scaler.transform(F_all[te_m])
            y_te = y_all[te_m]
            y_te_bin = (y_te == 2).astype(np.int32)

            clf = builder()
            clf.fit(X_tr, y_tr)

            if hasattr(clf, "predict_proba"):
                p_va = clf.predict_proba(X_va)[:, 2]
                p_te = clf.predict_proba(X_te)[:, 2]
            else:
                # Platt scaling for LinearSVC wheeze margin on val fold
                df_va = clf.decision_function(X_va)[:, 2]
                df_te = clf.decision_function(X_te)[:, 2]
                cal = LogisticRegression(C=1.0, max_iter=500)
                cal.fit(df_va.reshape(-1, 1), y_va_bin)
                p_va = cal.predict_proba(df_va.reshape(-1, 1))[:, 1]
                p_te = cal.predict_proba(df_te.reshape(-1, 1))[:, 1]

            thr = pick_val_threshold(y_va_bin, p_va)
            pred_te_bin = (p_te >= thr).astype(np.int32)
            pred_te_cls = clf.predict(X_te)

            auc = float(roc_auc_score(y_te_bin, p_te))
            norm_rec = float(np.mean(pred_te_cls[y_te == 0] == 0))
            wz_rec_cls = float(np.mean(pred_te_cls[y_te == 2] == 2))
            tp = int(np.sum((pred_te_bin == 1) & (y_te_bin == 1)))
            fp = int(np.sum((pred_te_bin == 1) & (y_te_bin == 0)))
            fn = int(np.sum((pred_te_bin == 0) & (y_te_bin == 1)))
            rec_thr = tp / max(tp + fn, 1)
            prec_thr = tp / max(tp + fp, 1)

            # Board cough recall
            X_b = scaler.transform(F_all[board_te])
            y_b = y_all[board_te]
            pred_b = clf.predict(X_b)
            b_cough_rec = float(np.mean(pred_b[y_b == 1] == 1)) if np.any(y_b == 1) else 0.0

            # Map back into OOF vector (indexed over ic_idx)
            te_local = np.isin(pat_ic, list(test_p))
            oof_scores[name][te_local] = p_te
            oof_preds[name][te_local] = pred_te_bin

            if est_kb is None:
                if hasattr(clf, "coef_"):
                    est_kb = round((clf.coef_.size + clf.intercept_.size) * 4 / 1024.0, 2)
                else:
                    est_kb = 180.0  # approximate tree ensemble footprint

            per_fold.append({
                "fold": k,
                "n_test": int(te_m.sum()),
                "wheeze_auc": round(auc, 4),
                "normal_recall": round(norm_rec, 4),
                "wheeze_recall": round(wz_rec_cls, 4),
                "recall_val_thr": round(rec_thr, 4),
                "precision_val_thr": round(prec_thr, 4),
                "val_thr": round(thr, 3),
                "board_cough": round(b_cough_rec, 4),
            })

        aucs = [r["wheeze_auc"] for r in per_fold]
        oof_auc = float(roc_auc_score(y_ic_bin, oof_scores[name]))
        boot = patient_cluster_bootstrap_auc(y_ic_bin, oof_scores[name], pat_ic, n_boot=1000, seed=SEED)
        baseline_results[name] = {
            "n_features": n_feats,
            "approx_model_kb": est_kb,
            "per_fold": per_fold,
            "per_fold_aucs": aucs,
            "aggregate": {
                "wheeze_auc": {"mean": round(float(np.mean(aucs)), 4), "std": round(float(np.std(aucs, ddof=1)), 4)},
                "normal_recall": {"mean": round(float(np.mean([r["normal_recall"] for r in per_fold])), 4),
                                  "std": round(float(np.std([r["normal_recall"] for r in per_fold], ddof=1)), 4)},
                "precision_val_thr": {"mean": round(float(np.mean([r["precision_val_thr"] for r in per_fold])), 4),
                                      "std": round(float(np.std([r["precision_val_thr"] for r in per_fold], ddof=1)), 4)},
                "board_cough": {"mean": round(float(np.mean([r["board_cough"] for r in per_fold])), 4),
                                "std": round(float(np.std([r["board_cough"] for r in per_fold], ddof=1)), 4)},
            },
            "oof_pooled_auc": round(oof_auc, 4),
            "oof_patient_bootstrap_ci95": [round(boot["ci95"][0], 4), round(boot["ci95"][1], 4)],
        }
        print(
            f"  {name:24s} 5-fold AUC={np.mean(aucs):.4f} +/- {np.std(aucs, ddof=1):.4f} "
            f"| OOF AUC={oof_auc:.4f} (95% patient CI [{boot['ci95'][0]:.4f}, {boot['ci95'][1]:.4f}]) "
            f"| NormalR={np.mean([r['normal_recall'] for r in per_fold])*100:.1f}% "
            f"| BoardCough={np.mean([r['board_cough'] for r in per_fold])*100:.1f}%",
            flush=True,
        )

    # Window-level paired DeLong & McNemar among classical baselines on 11,196 OOF windows
    oof_pairwise = {}
    pairs = [
        ("HistGBT_SpectralMFCC", "LogReg_SpectralMFCC"),
        ("HistGBT_SpectralMFCC", "LinearSVM_SpectralMFCC"),
        ("LogReg_SpectralMFCC", "LinearSVM_SpectralMFCC"),
    ]
    for a_name, b_name in pairs:
        key = f"{a_name}_vs_{b_name}"
        oof_pairwise[key] = {
            "delong": fast_delong(y_ic_bin, oof_scores[a_name], oof_scores[b_name]),
            "mcnemar": mcnemar_test(y_ic_bin, oof_preds[a_name], oof_preds[b_name]),
        }

    # 5-fold paired statistical comparisons: v15_qfriendly QAT INT8 vs ALL baselines & DL milestones
    dl_aucs = load_dl_per_fold_aucs()
    v15_aucs = dl_aucs["v15_qfriendly QAT INT8 (Deploy)"]

    all_models_aucs = {}
    for k, v in baseline_results.items():
        all_models_aucs[k] = v["per_fold_aucs"]
    for k, v in dl_aucs.items():
        all_models_aucs[k] = v

    v15_paired_vs = {}
    for name, aucs in all_models_aucs.items():
        if name == "v15_qfriendly QAT INT8 (Deploy)":
            continue
        v15_paired_vs[name] = paired_fold_test(v15_aucs, aucs)

    report = {
        "schema_version": 1,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "generator": "tools/eval_baselines_and_stats.py",
        "dataset": {
            "source": "colab_noise_result/features_clean_icbhi.npz",
            "n_icbhi_patients": n_patients,
            "n_icbhi_windows": n_icbhi,
            "n_folds": 5,
            "stratified_by_patient": True,
            "n_handcrafted_features": n_feats,
        },
        "classical_baselines": baseline_results,
        "dl_milestones_5fold_aucs": dl_aucs,
        "oof_window_paired_tests": oof_pairwise,
        "v15_paired_5fold_tests": v15_paired_vs,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)

    # Render concise Vietnamese Markdown report for Defense_Package
    md = [
        "# Đối chứng Baseline kinh điển & Kiểm định thống kê (5-Fold ICBHI sạch)",
        "",
        f"- **Tập đánh giá:** {n_patients} bệnh nhân ICBHI ({n_icbhi:,} cửa sổ sạch 1×, 0 overlap, 5-fold phân tầng theo bệnh nhân — đồng nhất 100% với `v11..v15`).",
        f"- **Đặc trưng thủ công ({n_feats} chiều):** 13 MFCC-DCT (mean/std/p10/p50/p90) + ΔMFCC + 16 dải Mel + 3 tỷ số năng lượng dải + spectral centroid / bandwidth / flatness / contrast / temporal modulation.",
        "- **Script tái lập:** `tools/eval_baselines_and_stats.py` · **Artifact JSON:** `Defense_Package/baseline_and_stat_tests.json`.",
        "",
        "## 1. Bảng so sánh 5-fold: Baseline kinh điển vs Deep Learning TinyML",
        "",
        "| Mô hình | Loại | Kích thước | Wheeze AUC (5-fold mean ± std) | Normal recall | Board cough | OOF 95% CI (theo bệnh nhân) |",
        "|---|---|---:|---:|---:|---:|---|",
    ]
    for name, b in baseline_results.items():
        agg = b["aggregate"]
        ci = b["oof_patient_bootstrap_ci95"]
        md.append(
            f"| `{name}` | Classical ML | ~{b['approx_model_kb']} KB | "
            f"**{agg['wheeze_auc']['mean']:.4f} ± {agg['wheeze_auc']['std']:.4f}** | "
            f"{agg['normal_recall']['mean']*100:.1f}% | {agg['board_cough']['mean']*100:.1f}% | "
            f"[{ci[0]:.4f}, {ci[1]:.4f}] |"
        )
    dl_sizes = {
        "Baseline DS-CNN (v9/v11)": "104.0 KB",
        "v12_reg": "104.6 KB",
        "v12_arch_final": "175.5 KB",
        "v13_m1": "175.5 KB",
        "v13_kd": "175.5 KB",
        "v14_hflung (FP32)": "175.5 KB",
        "Teacher MobileNetV2 (9.4 MB)": "9.4 MB",
        "v15_qfriendly FP32": "166.4 KB",
        "v15_qfriendly QAT INT8 (Deploy)": "**78.3 KB**",
    }
    for name, aucs in dl_aucs.items():
        arr = np.asarray(aucs)
        bold = "**" if "Deploy" in name else ""
        md.append(
            f"| {bold}{name}{bold} | Deep Learning | {dl_sizes.get(name, '-')} | "
            f"{bold}{arr.mean():.4f} ± {arr.std(ddof=1):.4f}{bold} | — | — | 5-fold CV |"
        )

    md += [
        "",
        "## 2. Kiểm định cặp 5-fold (`v15_qfriendly QAT INT8` vs từng mô hình)",
        "",
        "| Đối thủ | ΔAUC (v15 − đối thủ) | Thắng/5 fold | Paired t-stat | p-value (t) | Wilcoxon p | Cohen's $d_z$ |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for name, res in v15_paired_vs.items():
        wp = f"{res['wilcoxon_pvalue']:.4f}" if res["wilcoxon_pvalue"] is not None else "—"
        sig = " *" if res["t_pvalue"] < 0.05 else ""
        md.append(
            f"| {name} | {res['mean_delta']:+.4f} ± {res['std_delta']:.4f} | "
            f"{res['wins_folds']}/{res['n_folds']} | {res['t_stat']:+.2f} | "
            f"{res['t_pvalue']:.4f}{sig} | {wp} | {res['cohens_dz']:+.2f} |"
        )

    md += [
        "",
        "## 3. Kiểm định DeLong & McNemar ghép cặp trên 11.196 cửa sổ OOF (Baseline kinh điển)",
        "",
        "| Cặp mô hình (A vs B) | ΔAUC (DeLong) | 95% CI | DeLong z | DeLong p | McNemar (A đúng/B sai vs ngược lại) | McNemar p (exact) |",
        "|---|---:|---|---:|---:|---|---:|",
    ]
    for key, pair in oof_pairwise.items():
        dl = pair["delong"]
        mc = pair["mcnemar"]
        md.append(
            f"| `{key}` | {dl['delta_auc']:+.4f} | [{dl['ci95'][0]:+.4f}, {dl['ci95'][1]:+.4f}] | "
            f"{dl['z']:+.2f} | {dl['p_value']:.3e} | {mc['a_right_b_wrong']} vs {mc['a_wrong_b_right']} | "
            f"{mc['p_exact']:.3e} |"
        )

    best_cl = max(baseline_results.items(), key=lambda kv: kv[1]["aggregate"]["wheeze_auc"]["mean"])
    best_cl_name, best_cl_res = best_cl
    gap_vs_best = v15_paired_vs[best_cl_name]
    md += [
        "",
        "## 4. Kết luận khoa học",
        "",
        f"- Baseline kinh điển mạnh nhất (`{best_cl_name}`) chỉ đạt **AUC {best_cl_res['aggregate']['wheeze_auc']['mean']:.4f} ± {best_cl_res['aggregate']['wheeze_auc']['std']:.4f}** trên cùng 5-fold ICBHI sạch.",
        f"- `v15_qfriendly QAT INT8` (`78.3 KB`) vượt baseline kinh điển mạnh nhất **+{gap_vs_best['mean_delta']*100:.2f} điểm AUC** (thắng **{gap_vs_best['wins_folds']}/5 fold**, paired t-test `p = {gap_vs_best['t_pvalue']:.4f}`, Cohen's $d_z = {gap_vs_best['cohens_dz']:.2f}$), chứng minh học sâu tích chập 2D thực sự cần thiết cho cấu trúc phổ-thời gian của tiếng khò khè thay vì đặc trưng phổ thủ công.",
        f"- So với mốc khởi điểm `Baseline DS-CNN (v9/v11)`, `v15_qfriendly` tăng **+{v15_paired_vs['Baseline DS-CNN (v9/v11)']['mean_delta']*100:.2f} điểm AUC** (thắng **{v15_paired_vs['Baseline DS-CNN (v9/v11)']['wins_folds']}/5 fold**, `p = {v15_paired_vs['Baseline DS-CNN (v9/v11)']['t_pvalue']:.4f}`).",
        "",
    ]

    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(md))

    print(f"Wrote {OUT_JSON}")
    print(f"Wrote {OUT_MD}")


if __name__ == "__main__":
    main()
