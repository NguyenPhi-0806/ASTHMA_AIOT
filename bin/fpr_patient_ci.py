"""Khoang tin cay FPR/recall theo BENH NHAN (cluster bootstrap), thay cho CI nam sai.

Vì sao: các cửa sổ 5s của cùng một bệnh nhân KHÔNG độc lập (cùng mic, cùng tiếng nền,
cùng vị trí đặt ống nghe). Binomial CI trên 1482 cửa sổ giả định 1482 quan sát độc lập
-> báo CI hẹp giả tạo. Ở đây resample THEO BỆNH NHÂN (cluster bootstrap).

Đồng thời in: (a) FPR theo từng patient, (b) share của top-5 patient trong tổng FP,
(c) FPR nếu loại từng patient nặng nhất (leave-one-patient-out) -> cho thấy con số
tổng hợp bị một vài bệnh nhân chi phối đến mức nào.

Cách chạy:
    /home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py

Ghi: bin/fpr_patient_ci.json

-------------------------------------------------------------------------------
LỊCH SỬ / LỖI ĐÃ SỬA (2026-11-06, kiểm toán)
-------------------------------------------------------------------------------
Bản trước tính `acc = p / (p + q)` với p = số DƯƠNG bị cờ, q = số ÂM KHÔNG bị cờ.
Đó là tỉ lệ (dương-bị-cờ)/(dương-bị-cờ + âm-không-cờ) — một đại lượng kiểu
precision — KHÔNG phải P(cờ | âm) = FPR. Vì vậy mọi KTC FPR/recall trước đây đều
sai lệch hệ thống (lệch về phía ... tuỳ tỉ lệ dương/âm) và KHÔNG được dùng lại.

Bản này dùng ước lượng tỉ lệ (ratio estimator) đúng định nghĩa:
    FPR = sum_b pf / sum_b nf ,  recall = sum_b pp / sum_b pp0
với pf = số FP của bệnh nhân b, nf = số cửa sổ âm của b, pp = số dương bị cờ,
pp0 = số dương. Chỉ bệnh nhân CÓ quan sát trong mẫu số được đưa vào tập resample
(trước đây tập nhãn lấy từ cả tập nên tính cả bệnh nhân 0 quan sát).
Song song xuất thêm CI phân tầng theo chuỗi ghi (rec_) vì nhãn "p<NNN>" chỉ duy
nhất TRONG một nguồn ICBHI, nên coi mỗi nhãn là một bệnh nhân là thiếu bảo thủ.
"""
import collections
import json
import re

import numpy as np

try:
    from ai_edge_litert.interpreter import Interpreter
except ImportError:
    from tensorflow.lite.python.interpreter import Interpreter

ROOT = "/home/nht/Downloads/AI_Train"
MODEL = f"{ROOT}/trainV9/asthma_v9_f32.tflite"
FEATURES = f"{ROOT}/trainV9/features.npz"
PLATT_A, PLATT_B = 0.7010284662246704, 0.23787225782871246
THRESHOLDS = {"T_ALERT(0.3400)": 0.3400, "T_CONFIRM(0.4650)": 0.4650}
N_BOOT = 20000
SEED = 20261106


def plat(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1.0 / (1.0 + np.exp(-(PLATT_A * np.log(p / (1 - p)) + PLATT_B)))


def infer_pw():
    d = np.load(FEATURES, allow_pickle=True)
    X, y, split, src = d["X"], d["y"], d["split"], d["source"]
    pat = np.array([str(p) for p in d["patient"]])
    it = Interpreter(model_path=MODEL)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    outs = it.get_output_details()
    o1 = next(o for o in outs if o["shape"][-1] == 1)
    pw = np.zeros(len(y), dtype=np.float32)
    for i in range(len(y)):
        it.set_tensor(inp["index"], X[i][None, ..., None].astype(np.float32))
        it.invoke()
        pw[i] = float(it.get_tensor(o1["index"]).ravel()[0])
    return pat, y, split, src, plat(pw)


def ratio_cluster_boot(num, den, group, rng, n_boot=N_BOOT):
    """Cluster bootstrap cho tỉ lệ sum(num)/sum(den) the nhom `group`.

    Chỉ các nhóm có den > 0 được đưa vào (chúng xác định mẫu số). trả về
    (lo, hi, point_estimate_ratio) với point = sum(num)/sum(den) trên dữ liệu gốc.
    """
    ids = np.unique(group)
    num_n = np.zeros(len(ids))
    den_n = np.zeros(len(ids))
    order = {g: i for i, g in enumerate(ids)}
    gi = np.array([order[g] for g in group])
    np.add.at(num_n, gi, num.astype(float))
    np.add.at(den_n, gi, den.astype(float))
    keep = den_n > 0
    num_n, den_n = num_n[keep], den_n[keep]
    point = float(num_n.sum() / den_n.sum()) if den_n.sum() else float("nan")
    n = len(num_n)
    acc = np.empty(n_boot)
    for b in range(n_boot):
        s = rng.integers(0, n, n)
        d = den_n[s].sum()
        acc[b] = num_n[s].sum() / d if d > 0 else np.nan
    acc = acc[~np.isnan(acc)]
    return (float(np.nanpercentile(acc, 2.5)),
            float(np.nanpercentile(acc, 97.5)), point)


def recording_of(pat_labels):
    """Gộp nhãn p<NNN> thành chuỗi ghi 'rec_<NNN>'.

    Nhãn `patient_of()` trong train_v9_clean.py là 'p' + số bản ghi, mà số bản ghi
    (vd 104 trong rec_104_1b1_...) chỉ duy nhất trong MỘT nguồn/thiết bị của ICBHI.
    Nếu không có thêm thông tin thiết bị, gộp theo số bản ghi là xấp xỉ bảo thủ
    (có thể gộp nhầm hai bệnh nhân khác nguồn có cùng số) — ghi rõ trong báo cáo.
    """
    out = []
    for p in pat_labels:
        m = re.match(r"^p(\d+)$", p)
        out.append("rec_" + m.group(1) if m else p)
    return np.array(out)


def main():
    pat, y, split, src, pc = infer_pw()
    rec_grp = recording_of(pat.tolist())
    rng = np.random.default_rng(SEED)
    out = {"method": "cluster bootstrap theo patient, uoc luong ti le sum(num)/sum(den)",
           "n_boot": N_BOOT, "seed": SEED,
           "note": "Cua so 5s cung patient KHONG doc lap -> bootstrap theo patient. "
                   "FPR = P(co | am), recall = P(co | duong).",
           "fixed_from": "ban cu tinh p/(p+q) (precision-like) cho ca FPR lan recall — SAI",
           "sets": {}}

    for tname, thr in THRESHOLDS.items():
        rec = {"T": thr}
        for setname, sm, pos_val, neg_val in (
            ("test_icbhi", split == "test", 2, 0),
            ("val_icbhi", split == "val", 2, 0),
        ):
            m = sm & (src == "icbhi")
            if not m.any():
                continue
            flag = pc >= thr
            pos = m & (y == pos_val)
            neg = m & (y == neg_val)
            if neg.sum() == 0 or pos.sum() == 0:
                continue

            fpr_pt = float(flag[neg].mean())
            rec_pt = float(flag[pos].mean())

            pf = (flag & neg)
            pp = (flag & pos)
            fpr_lo, fpr_hi, fpr_ratio = ratio_cluster_boot(pf, neg, pat, rng)
            rec_lo, rec_hi, rec_ratio = ratio_cluster_boot(pp, pos, pat, rng)
            # phân tầng theo chuỗi ghi (bảo thủ hơn)
            rf_lo, rf_hi, _ = ratio_cluster_boot(pf, neg, rec_grp, rng)
            rr_lo, rr_hi, _ = ratio_cluster_boot(pp, pos, rec_grp, rng)

            nneg = int(neg.sum())
            se = np.sqrt(max(fpr_pt * (1 - fpr_pt), 1e-12) / nneg)
            naive = (max(fpr_pt - 1.96 * se, 0), min(fpr_pt + 1.96 * se, 1))
            se_r = np.sqrt(max(rec_pt * (1 - rec_pt), 1e-12) / max(int(pos.sum()), 1))
            naive_r = (max(rec_pt - 1.96 * se_r, 0), min(rec_pt + 1.96 * se_r, 1))

            pp_stat = {}
            for p in sorted(set(pat[neg].tolist())):
                sel = neg & (pat == p)
                pp_stat[p] = {"n_normal": int(sel.sum()), "n_fp": int((sel & flag).sum()),
                              "fpr": round(float(flag[sel].mean()), 4)}
            tot_fp = int(flag[neg].sum())
            top = sorted(pp_stat.items(), key=lambda kv: -kv[1]["n_fp"])[:5]
            top_share = (sum(v["n_fp"] for _, v in top) / tot_fp) if tot_fp else 0.0
            loo = {}
            for p, _ in top:
                keep = neg & (pat != p)
                loo[p] = round(float(flag[keep].mean()), 4)

            rec[setname] = {
                "n_pos": int(pos.sum()), "n_neg": nneg,
                "n_patients_neg": len(pp_stat),
                "n_patients_pos": len(set(pat[pos].tolist())),
                "n_recordings_neg": len(set(rec_grp[neg].tolist())),
                "recall": round(rec_pt, 4),
                "recall_ci95_cluster": [round(rec_lo, 4), round(rec_hi, 4)],
                "recall_ci95_by_recording": [round(rr_lo, 4), round(rr_hi, 4)],
                "recall_ci95_naive_windows": [round(naive_r[0], 4), round(naive_r[1], 4)],
                "fpr": round(fpr_pt, 4),
                "fpr_ci95_cluster": [round(fpr_lo, 4), round(fpr_hi, 4)],
                "fpr_ci95_by_recording": [round(rf_lo, 4), round(rf_hi, 4)],
                "fpr_ci95_naive_windows": [round(naive[0], 4), round(naive[1], 4)],
                "ci_width_cluster": round(fpr_hi - fpr_lo, 4),
                "ci_width_by_recording": round(rf_hi - rf_lo, 4),
                "ci_width_naive": round(naive[1] - naive[0], 4),
                "per_patient_worst5": dict(top),
                "top5_share_of_all_fp": round(top_share, 4),
                "fpr_if_that_patient_removed": loo,
            }
        out["sets"][tname] = rec

    print(json.dumps(out, indent=1, ensure_ascii=False))
    with open(f"{ROOT}/bin/fpr_patient_ci.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
