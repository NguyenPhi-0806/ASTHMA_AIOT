"""Mô phỏng ĐÚNG ĐƯỜNG SUY LUẬN CỦA FIRMWARE trên cùng tập cửa sổ ICBHI/BOARD.

Vì sao cần: firmware KHÔNG dùng trực tiếp softmax 3 lớp. `ai_tflm_f32_real` trong
Final_Project_NCKH/Patient_Node/main/ai_tflm.cpp làm:

    pw = sigmoid(AI_PLATT_A * logit(p_wheeze) + AI_PLATT_B)
    rest = 1 - pw
    prob[0] = rest * softmax[0]
    prob[1] = rest * softmax[1]
    prob[2] = pw

rồi `ai_decide` chạy debounce 2/3 (thanh ghi trượt 3) + argmax + ngưỡng UNCERTAIN.
Báo cáo cũ trích "argmax normal recall 0.892" — đó là argmax của softmax THUẦN,
KHÔNG phải thứ firmware làm. Script này tính lại cả hai để tách bạch.

Cách chạy:
    /home/nht/.venv-ai/bin/python bin/firmware_equiv_metrics.py
Ghi: bin/firmware_equiv_metrics.json
"""
from __future__ import annotations

import json
import os

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TABLE = os.path.join(ROOT, "AUDIT_DELIVERABLES", "evidence", "probs.npz")

# --- macro firmware (Train_last/esp32_headers/ai_config.h) -------------------
PLATT_A = 0.7010284662246704
PLATT_B = 0.23787225782871246
T_ALERT = 0.3400
T_CONFIRM = 0.4650
UNCERTAIN_THR = 0.10
DEBOUNCE_K = 2
DEBOUNCE_N = 3
COD_WHEEZE = 2
# ai_decision_t
OUT_NORMAL, OUT_COUGH, OUT_WHEEZE, OUT_SUSPECTED, OUT_UNCERTAIN = 0, 1, 2, 3, -1


def fw_probs(sm: np.ndarray, pw_raw: np.ndarray) -> np.ndarray:
    """Vector hoá phần mix trong ai_tflm_f32_real."""
    p = np.clip(pw_raw, 1e-6, 1 - 1e-6)
    pw = 1.0 / (1.0 + np.exp(-(PLATT_A * np.log(p / (1 - p)) + PLATT_B)))
    rest = 1.0 - pw
    out = np.empty_like(sm)
    out[:, 0] = rest * sm[:, 0]
    out[:, 1] = rest * sm[:, 1]
    out[:, 2] = pw
    return out


def decide_sequence(P: np.ndarray, t_alert=T_ALERT, t_confirm=T_CONFIRM,
                    uncertain=UNCERTAIN_THR, k=DEBOUNCE_K, nn=DEBOUNCE_N) -> np.ndarray:
    """Chạy ai_decide lần lượt qua các cửa sổ, giữ trạng thái ring buffer như firmware."""
    buf = np.zeros(nn)
    pos = 0
    filled = 0
    res = np.empty(len(P), dtype=np.int8)
    for i in range(len(P)):
        p = P[i]
        buf[pos] = 1.0 if p[COD_WHEEZE] >= t_alert else 0.0
        pos = (pos + 1) % nn
        if filled < nn:
            filled += 1
        if filled == nn and buf.sum() >= k:
            res[i] = OUT_WHEEZE if (t_confirm >= 0 and p[COD_WHEEZE] >= t_confirm) else OUT_SUSPECTED
            continue
        mx = float(p.max())
        if mx < uncertain:
            res[i] = OUT_UNCERTAIN
            continue
        arg = int(np.argmax(p))  # p[0]>p[1]>p[2] tie-break theo thứ tự như C
        if arg == COD_WHEEZE and (t_confirm < 0.0 or p[COD_WHEEZE] < t_confirm):
            res[i] = OUT_SUSPECTED
        else:
            res[i] = arg
    return res


def main():
    d = np.load(TABLE)
    y, split, src = d["y"], d["split"], d["source"]
    pat = d["patient"]
    sm, pw_raw, pc = d["P3"], d["pw"], d["pc"]
    P = fw_probs(sm, pw_raw)

    out = {"note": "firmware-equivalent: platt p_wheeze tron voi softmax, sau do ai_decide",
           "macros": dict(PLATT_A=PLATT_A, PLATT_B=PLATT_B, T_ALERT=T_ALERT,
                          T_CONFIRM=T_CONFIRM, UNCERTAIN_THR=UNCERTAIN_THR,
                          DEBOUNCE=f"{DEBOUNCE_K}/{DEBOUNCE_N}"),
           "sets": {}}

    for setname, m in (("test_icbhi", (split == "test") & (src == "icbhi")),
                       ("val_icbhi", (split == "val") & (src == "icbhi")),
                       ("test_board", (split == "test") & (src == "board"))):
        if not m.any():
            continue
        yy = y[m]
        # sắp theo (patient, thứ tự gốc) để giả lập chuỗi thời gian: các cửa sổ của
        # cùng bệnh nhân nằm liền nhau như trong một phiên ghi
        idx = np.where(m)[0]
        order = np.lexsort((idx, pat[idx]))
        idx = idx[order]
        yy = y[idx]
        S = sm[idx]
        Pw = pw_raw[idx]
        Pf = fw_probs(S, Pw)
        dec_fw = decide_sequence(Pf)
        dec_sm = decide_sequence(S)  # nếu firmware dùng softmax thuần (giả thuyết đối chứng)

        def rate(mask_true, dec, codes):
            sel = np.isin(yy, mask_true)
            if sel.sum() == 0:
                return None
            return round(float(np.mean(np.isin(dec[sel], codes))), 4)

        stem = {}
        for label, dec in (("firmware_mix", dec_fw), ("pure_softmax", dec_sm)):
            stem[label] = {
                "n": int(len(yy)),
                "wheeze_recall_confirmed": rate([2], dec, [OUT_WHEEZE]),
                "wheeze_recall_wheeze_or_suspected": rate([2], dec, [OUT_WHEEZE, OUT_SUSPECTED]),
                "normal_kept_normal": rate([0], dec, [OUT_NORMAL]),
                "normal_flagged_wheeze": rate([0], dec, [OUT_WHEEZE]),
                "normal_flagged_suspected": rate([0], dec, [OUT_SUSPECTED]),
                "normal_uncertain": rate([0], dec, [OUT_UNCERTAIN]),
                "cough_kept_cough": rate([1], dec, [OUT_COUGH]),
                "cough_flagged_wheeze": rate([1], dec, [OUT_WHEEZE, OUT_SUSPECTED]),
            }
            counts = {int(c): int((dec == c).sum()) for c in np.unique(dec)}
            stem[label]["decision_counts"] = {str(k): v for k, v in sorted(counts.items())}
        stem["counts_by_class"] = {str(c): int((yy == c).sum()) for c in np.unique(yy)}
        out["sets"][setname] = stem

    # thống kê đồng thuận 2 head
    ti = (split == "test") & (src == "icbhi")
    out["head_disagreement"] = {
        "test_icbhi_argmax_pairs": int((sm[ti].argmax(1) != fw_probs(sm[ti], pw_raw[ti]).argmax(1)).sum()),
        "all_windows": int(len(y)),
    }
    print(json.dumps(out, indent=1, ensure_ascii=False))
    with open(os.path.join(ROOT, "bin", "firmware_equiv_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)


if __name__ == "__main__":
    main()
