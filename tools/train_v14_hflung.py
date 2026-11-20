#!/usr/bin/env python3
"""v14_hflung: Mo rong du lieu train bang HF_Lung_V1 (nguoi lon, CC BY 4.0)
va danh gia tren DUNG 5-fold ICBHI sach + phan tang (118 benh nhan, 0 ro ri).

So sanh truc tiep voi v13_kd (5-fold ICBHI AUC 0.7723 +/- 0.0803):
  - HF_Lung_V1 CHI dua vao tap TRAIN (khong bao gio cham vao val/test ICBHI).
  - Trich dac trung bang DUNG ham mel() (100-2000 Hz, 64x129, [0,1]) cua dsp_utils.py.
  - Loc cua so 5s sach: Wheeze thuan (khong crackle/stridor/rhonchi) & Normal thuan (co I/E).
  - Dung cong thuc thang v13_kd (Patient-balance + Joint ckpt + Focal + MobileNetV2 KD)
    -> Student 175.5 KB ESP32-S3 (0 op TFLM moi).
"""
import collections
import gc
import glob
import json
import os
import sys
import time
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_noise_result/features_clean_icbhi.npz")
HFLUNG_DIR = os.environ.get("HFLUNG_DIR", "/content/hflung")
OUT = os.environ.get("OUT", "/content/retrain/v14_out")
MAX_HF_PER_CLASS = int(os.environ.get("MAX_HF_PER_CLASS", "2500"))
FOLDS = int(os.environ.get("FOLDS", "5"))
SEED = 42

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import librosa  # noqa: E402
import dsp_utils as D  # noqa: E402
from train_kfold_patient import stratified_patient_folds  # noqa: E402
from train_v13_m1_kd import (  # noqa: E402
    make_3ch_features,
    train_teacher_and_soft_targets,
    train_student,
    aggregate,
    to_row,
)

SR, NS = D.SAMPLE_RATE, D.TOTAL_SAMPLES  # 16000, 80000 (5s)


def mel_exact(y):
    """DUNG y het ham mel() trong train_v9_clean.py / ESP32 ai_dsp.h."""
    y = y.astype(np.float32)
    m = float(np.max(np.abs(y)))
    if m > 1e-8:
        y = y / m
    y = D.apply_bandpass_filter(y)
    y = D.pre_emphasis(y)
    s = librosa.feature.melspectrogram(
        y=y, sr=SR, n_fft=D.N_FFT, hop_length=D.HOP_LENGTH,
        n_mels=D.N_MELS, fmin=D.LOW_CUT, fmax=D.HIGH_CUT,
        htk=False, norm="slaney",
    )
    db = librosa.power_to_db(s, ref=np.max, top_db=D.TOP_DB)
    return ((db + D.TOP_DB) / D.TOP_DB).astype(np.float16)


def parse_ts(tok):
    """Parse 'HH:MM:SS.mmm' hoac 'MM:SS.mmm' hoac giay float."""
    tok = tok.strip()
    if ":" in tok:
        parts = tok.split(":")
        if len(parts) == 3:
            return float(parts[0]) * 3600.0 + float(parts[1]) * 60.0 + float(parts[2])
        if len(parts) == 2:
            return float(parts[0]) * 60.0 + float(parts[1])
    return float(tok)


def parse_hflung_label(txt_path):
    """Doc file *_label.txt -> list[(kind, start_s, end_s)]."""
    events = []
    with open(txt_path, encoding="utf-8", errors="ignore") as f:
        for line in f:
            parts = line.strip().split()
            if len(parts) < 3:
                continue
            kind = parts[0].strip()
            try:
                s = parse_ts(parts[1])
                e = parse_ts(parts[2])
                if e > s:
                    events.append((kind, s, e))
            except ValueError:
                continue
    return events


def hflung_subject_id(wav_path):
    """Tach ma ngay/benh nhan tu ten file steth_YYYYMMDD_... hoac trunc_YYYY-MM-DD-..."""
    b = os.path.basename(wav_path)
    parts = b.split("_")
    if b.startswith("steth_") and len(parts) >= 2:
        return "hf_" + parts[1]
    if b.startswith("trunc_") and len(parts) >= 2:
        return "hf_" + "-".join(parts[1].split("-")[:3])
    return "hf_" + b[:16]


def extract_hflung_features(hf_dir, max_per_class=2500):
    """Quet HF_Lung_V1 -> trich toi da max_per_class cua so Wheeze + Normal sach (5s)."""
    t0 = time.time()
    wavs = sorted(glob.glob(os.path.join(hf_dir, "**", "*.wav"), recursive=True))
    print(f"[HF_Lung_V1] Found {len(wavs)} wav files in {hf_dir}", flush=True)

    # Loc danh sach ung vien cua so truoc khi load audio (cuc nhanh!)
    wz_cands = []  # (wav, start_s, subj)
    nm_cands = []
    bad_kinds = {"Stridor", "Rhonchi", "D", "Crackle", "CAS", "DAS"}
    n_labeled = 0
    for w in wavs:
        lbl_path = w[:-4] + "_label.txt"
        if not os.path.exists(lbl_path):
            continue
        events = parse_hflung_label(lbl_path)
        if not events:
            continue
        n_labeled += 1
        subj = hflung_subject_id(w)
        # 3 cua so 5s khong chong lan tren file 15s: [0..5], [5..10], [10..15]
        for ws in (0.0, 5.0, 10.0):
            we = ws + 5.0
            wz_ov = 0.0
            breath_ov = 0.0
            has_bad = False
            for kind, a, b in events:
                ov = min(we, b) - max(ws, a)
                if ov <= 0:
                    continue
                k_low = kind.lower()
                if k_low == "wheeze":
                    wz_ov += ov
                elif k_low in ("i", "e"):
                    breath_ov += ov
                elif kind in bad_kinds or k_low in ("stridor", "rhonchi", "d", "crackle"):
                    has_bad = True
            if has_bad:
                continue
            if wz_ov >= 0.30:
                wz_cands.append((w, ws, subj))
            elif wz_ov == 0.0 and breath_ov >= 1.50:
                nm_cands.append((w, ws, subj))

    print(
        f"[HF_Lung_V1] Labeled files={n_labeled} | candidates: wheeze={len(wz_cands)}, normal={len(nm_cands)}",
        flush=True,
    )

    # Chon deu theo subject (round-robin) de khong benh nhan nao chiem ap dao
    def sample_balanced(cands, limit, seed_add):
        rng = np.random.default_rng(SEED + seed_add)
        by_s = collections.defaultdict(list)
        for item in cands:
            by_s[item[2]].append(item)
        subjs = sorted(by_s.keys())
        rng.shuffle(subjs)
        for s in subjs:
            rng.shuffle(by_s[s])
        chosen = []
        idx = 0
        while len(chosen) < limit:
            added = False
            for s in subjs:
                if idx < len(by_s[s]):
                    chosen.append(by_s[s][idx])
                    added = True
                    if len(chosen) >= limit:
                        break
            if not added:
                break
            idx += 1
        return chosen

    wz_sel = sample_balanced(wz_cands, max_per_class, 11)
    nm_sel = sample_balanced(nm_cands, max_per_class, 22)
    print(f"[HF_Lung_V1] Selected: wheeze={len(wz_sel)}, normal={len(nm_sel)}", flush=True)

    # Nhom theo file wav de chi load moi file 1 lan
    by_file = collections.defaultdict(list)
    for w, ws, subj in wz_sel:
        by_file[w].append((ws, 2, subj))
    for w, ws, subj in nm_sel:
        by_file[w].append((ws, 0, subj))

    Xh, yh, path_h = [], [], []
    for i, (w, specs) in enumerate(by_file.items()):
        try:
            y_wav, _ = librosa.load(w, sr=SR, mono=True)
        except Exception:
            continue
        for ws, lbl, subj in specs:
            s0 = int(round(ws * SR))
            seg = y_wav[s0:s0 + NS]
            if len(seg) < NS:
                continue
            if float(np.max(np.abs(seg))) < 1e-4:
                continue
            Xh.append(mel_exact(seg))
            yh.append(lbl)
            path_h.append(subj)
        if (i + 1) % 500 == 0:
            print(f"  extracted {i+1}/{len(by_file)} files ({len(Xh)} windows, {time.time()-t0:.0f}s)", flush=True)

    Xh = np.stack(Xh)
    yh = np.array(yh, dtype=np.int64)
    path_h = np.array(path_h)
    print(
        f"[HF_Lung_V1] Done: {Xh.shape} | normal={(yh==0).sum()} wheeze={(yh==2).sum()} | {time.time()-t0:.0f}s",
        flush=True,
    )
    return Xh, yh, path_h


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--fold", type=int, default=None, help="Chay rieng 1 fold (giai phong 100% RAM sau moi fold)")
    ap.add_argument("--final", action="store_true", help="Chi train va xuat ban final 80/20")
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    # 1. Load clean ICBHI + board + coughvid
    d = np.load(BASE, allow_pickle=True)
    X0, y0, sp0, src0, pat0 = (
        d["X"], d["y"].astype(np.int64), d["split"], d["source"], d["patient"]
    )
    if "is_noisy" in d.files:
        keep = ~((src0 == "icbhi") & d["is_noisy"].astype(bool))
        X0, y0, sp0, src0, pat0 = X0[keep], y0[keep], sp0[keep], src0[keep], pat0[keep]

    # 2. Extract HF_Lung_V1 (cached in OUT if rerun)
    hf_cache = os.path.join(OUT, "hflung_features.npz")
    if os.path.exists(hf_cache):
        z = np.load(hf_cache, allow_pickle=True)
        Xh, yh, path_h = z["X"], z["y"].astype(np.int64), z["patient"]
        print(f"[HF_Lung_V1] Loaded cached {Xh.shape}", flush=True)
    else:
        Xh, yh, path_h = extract_hflung_features(HFLUNG_DIR, MAX_HF_PER_CLASS)
        np.savez_compressed(hf_cache, X=Xh, y=yh, patient=path_h)

    X = np.concatenate([X0, Xh], axis=0)
    y = np.concatenate([y0, yh], axis=0)
    sp_base = np.concatenate([sp0, np.full(len(yh), "train", dtype=object)], axis=0)
    src = np.concatenate([src0, np.full(len(yh), "hflung", dtype=object)], axis=0)
    pat = np.concatenate([pat0, path_h], axis=0)

    del X0, Xh
    gc.collect()

    ic = src == "icbhi"
    folds, stats = stratified_patient_folds(pat[ic], y[ic], FOLDS)
    print(f"Combined total={len(y)} (ICBHI={int(ic.sum())}, HFLung={int((src=='hflung').sum())})", flush=True)

    if args.fold is not None:
        k = args.fold
        test_p = set(folds[k])
        val_p = set(folds[(k + 1) % FOLDS])
        sp = sp_base.copy()
        sp[ic] = "train"
        sp[ic & np.isin(pat, list(test_p))] = "test"
        sp[ic & np.isin(pat, list(val_p))] = "val"

        print(f"\n========== FOLD {k} (ICBHI + HF_Lung_V1) ==========", flush=True)
        X3 = make_3ch_features(X)
        soft_p3, soft_pw, t_auc = train_teacher_and_soft_targets(X3, y, sp, src, pat, k, f"hf_f{k}")
        del X3
        gc.collect()

        Xf = X.astype(np.float32)[..., None]
        mkd, _ = train_student(
            Xf, y, sp, src, pat, k, f"v14_hf f{k}",
            soft_p3=soft_p3, soft_pw=soft_pw, kd_alpha=0.40,
        )
        rkd = to_row(k, mkd)
        rkd["teacher_auc"] = t_auc
        out_f = os.path.join(OUT, f"fold{k}.json")
        with open(out_f, "w") as f:
            json.dump(rkd, f, indent=1)
        print(f"SAVED {out_f}: {json.dumps(rkd)}", flush=True)
        return

    if args.final:
        print("\n================ FINAL v14_hflung (80/20 ICBHI + HF_Lung_V1) ================", flush=True)
        sp_final = sp_base.copy()
        sp_final[ic] = "train"
        sp_final[ic & np.isin(pat, list(set(folds[0])))] = "val"

        X3 = make_3ch_features(X)
        soft_p3_f, soft_pw_f, _ = train_teacher_and_soft_targets(X3, y, sp_final, src, pat, 100, "hf_final")
        del X3
        gc.collect()

        Xf = X.astype(np.float32)[..., None]
        final_tfl = os.path.join(OUT, "asthma_v14_hflung_f32.tflite")
        final_m, final_tfl_info = train_student(
            Xf, y, sp_final, src, pat, 100, "v14_hf_deploy",
            soft_p3=soft_p3_f, soft_pw=soft_pw_f, kd_alpha=0.40,
            export_tflite_path=final_tfl,
        )
        final_m["tflite"] = final_tfl_info
        with open(os.path.join(OUT, "v14_final_metrics.json"), "w") as f:
            json.dump(final_m, f, indent=1)
        print("EXPORT_V14_OK", flush=True)
        return

    # Full run (kept for completeness)
    rows_kd, teacher_aucs = [], []
    for k in range(FOLDS):
        test_p = set(folds[k])
        val_p = set(folds[(k + 1) % FOLDS])
        sp = sp_base.copy()
        sp[ic] = "train"
        sp[ic & np.isin(pat, list(test_p))] = "test"
        sp[ic & np.isin(pat, list(val_p))] = "val"

        print(f"\n========== FOLD {k} (ICBHI + HF_Lung_V1) ==========", flush=True)
        X3 = make_3ch_features(X)
        soft_p3, soft_pw, t_auc = train_teacher_and_soft_targets(X3, y, sp, src, pat, k, f"hf_f{k}")
        teacher_aucs.append(t_auc)
        del X3
        gc.collect()

        Xf = X.astype(np.float32)[..., None]
        mkd, _ = train_student(
            Xf, y, sp, src, pat, k, f"v14_hf f{k}",
            soft_p3=soft_p3, soft_pw=soft_pw, kd_alpha=0.40,
        )
        del Xf
        gc.collect()

        rkd = to_row(k, mkd)
        rkd["teacher_auc"] = t_auc
        rows_kd.append(rkd)
        print(f"  [v14_hf f{k}] {json.dumps(rkd)}", flush=True)

    agg_kd = aggregate(rows_kd)
    t_arr = np.array(teacher_aucs, float)
    teacher_agg = {
        "mean": round(float(t_arr.mean()), 4),
        "std": round(float(t_arr.std(ddof=1)), 4),
        "per_fold": teacher_aucs,
    }
    summary = {
        "experiment": "v14_hflung_kd",
        "hf_lung_samples": int((src == "hflung").sum()),
        "teacher_mobilenetv2": teacher_agg,
        "v14_kd": {"per_fold": rows_kd, "aggregate": agg_kd},
    }
    with open(os.path.join(OUT, "v14_cv_summary.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(f"\n>>> v14_hflung Teacher AUC: {teacher_agg}", flush=True)
    print(f">>> v14_hflung Student 5-FOLD AUC: {agg_kd['wheeze_auc']}", flush=True)
    print("\n=== DONE V14 HF_LUNG_V1 ===", flush=True)


if __name__ == "__main__":
    main()
