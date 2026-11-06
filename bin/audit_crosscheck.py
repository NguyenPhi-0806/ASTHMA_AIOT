"""Đối chiếu kết quả audit nhãn mù với NHÃN GỐC và với DỰ ĐOÁN của model.

Chạy SAU khi đã nghe xong (`bin/audit_listen.py`). Ba việc:

1. Với các cửa sổ bị model báo Wheeze mà nhãn gốc là Normal (FP), kiểm tra
   người nghe có nghe thấy wheeze không. Nếu đa số nghe thấy wheeze -> nhãn
   ICBHI SAI chứ không phải model báo nhầm -> FPR thật thấp hơn FPR đo được.

2. Ước lượng FPR "đã hiệu chỉnh" theo 2 giả thuyết, để biết ảnh hưởng đến
   con số nào trong báo cáo:
   H1 (bảo thủ): chỉ các cửa sổ người nghe gõ đúng "w" trong một mẫu 60 file
       được tính là nhãn sai. Ngoại suy theo tỉ lệ (không dùng điểm ước lượng
       thô vì mẫu nhỏ).
   H2: FP được chấm theo cùng tỉ lệ "Normal thực sự là wheeze" đo trên NHÓM
       đúng cửa sổ đó.

3. In bảng để dán vào báo cáo, kèm cảnh báo mẫu nhỏ (n=60 nên KTC rất rộng).

Cách chạy:
    /home/nht/.venv-ai/bin/python bin/audit_crosscheck.py --dir audit_blind
Ghi: bin/audit_crosscheck.json
"""
from __future__ import annotations

import argparse
import csv
import json
import os

import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
MODEL = f"{ROOT}/trainV9/asthma_v9_f32.tflite"
FEATURES = f"{ROOT}/trainV9/features.npz"
PLATT_A, PLATT_B = 0.7010284662246704, 0.23787225782871246
T_ALERT, T_CONFIRM = 0.34, 0.465


def plat(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return 1.0 / (1.0 + np.exp(-(PLATT_A * np.log(p / (1 - p)) + PLATT_B)))


def model_probs():
    try:
        from ai_edge_litert.interpreter import Interpreter
    except ImportError:
        from tensorflow.lite.python.interpreter import Interpreter
    d = np.load(FEATURES, allow_pickle=True)
    X = d["X"]
    it = Interpreter(model_path=MODEL)
    it.allocate_tensors()
    inp = it.get_input_details()[0]
    o1 = next(o for o in it.get_output_details() if o["shape"][-1] == 1)
    pw = np.zeros(len(X), dtype=np.float32)
    for i in range(len(X)):
        it.set_tensor(inp["index"], X[i][None, ..., None].astype(np.float32))
        it.invoke()
        pw[i] = float(it.get_tensor(o1["index"]).ravel()[0])
    return plat(pw)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    ph = k / n
    den = 1 + z * z / n
    ctr = (ph + z * z / (2 * n)) / den
    half = z * np.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / den
    return (max(0.0, ctr - half), min(1.0, ctr + half))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="audit_blind")
    a = ap.parse_args()

    answers = list(csv.DictReader(open(os.path.join(a.dir, "answers.csv"), encoding="utf-8")))
    order = {r["seq"]: r for r in
             csv.DictReader(open(os.path.join(a.dir, "order.csv"), encoding="utf-8"))}
    done = [r for r in answers if r["answer"].strip()]
    # 06/11/2026 SUA LOI (audit): truoc day chi chan khi 0 cau tra loi. Voi 2/60 cau
    # tra loi, script van in "ti le nhan sai" + "FPR da hieu chinh" tu mau 2 -> vo nghia.
    # Nguong toi thieu: >= 30 cau va >= 50% so file, neu khong thi TU CHOI ket luan.
    MIN_N, MIN_FRAC = 30, 0.5
    if len(done) < MIN_N or len(done) < MIN_FRAC * len(answers):
        print(f"TỪ CHỐI: mới có {len(done)}/{len(answers)} câu trả lời "
              f"(cần ≥{MIN_N} và ≥{int(MIN_FRAC*100)}%).")
        print("Không đủ dữ liệu để tính tỉ lệ nhãn sai hay hiệu chỉnh FPR — "
              "mọi con số suy ra từ mẫu này là vô nghĩa.")
        out = {"refused": True, "n_listened": len(done), "n_total": len(answers),
               "reason": f"can >= {MIN_N} va >= {int(MIN_FRAC*100)}% so file"}
        json.dump(out, open("bin/audit_crosscheck.json", "w"), indent=1, ensure_ascii=False)
        json.dump(out, open("bin/audit_crosscheck_refused.json", "w"), indent=1, ensure_ascii=False)
        print("Ghi: bin/audit_crosscheck.json (refused=true)")
        return 1

    print(f"Đã nghe {len(done)}/{len(answers)} file. Bỏ 'không chắc' (u) khi tính tỉ lệ.\n")

    # ---- 1. Bảng chéo: nhãn gốc x người nghe
    grid = {}
    for r in done:
        o = order[r["seq"]]
        grid.setdefault((o["cls"], r["answer"].strip().lower()), 0)
        grid[(o["cls"], r["answer"].strip().lower())] += 1

    cls_list = ["Normal", "Wheeze", "Cough"]
    ans_list = ["n", "w", "c", "u"]
    print(f"{'nhãn gốc':10s}" + "".join(f"{x:>6s}" for x in ans_list) + "   n_có_chắc")
    for c in cls_list:
        row = [grid.get((c, x), 0) for x in ans_list]
        sure = sum(row[:3])
        if sure or row[3]:
            print(f"{c:10s}" + "".join(f"{v:6d}" for v in row) + f"{sure:12d}")

    # ---- 2. Các cửa sổ gốc Normal nhưng người nghe bảo wheeze
    n_norm = sum(grid.get(("Normal", x), 0) for x in "nwc")  # 'u' (khong chac) khong tinh
    n_norm_w = grid.get(("Normal", "w"), 0)
    rate, (lo, hi) = n_norm_w / max(n_norm, 1), wilson(n_norm_w, n_norm)
    print(f"\nTrong {n_norm} cửa sổ nhãn gốc Normal đã nghe chắc (n/w/c; bỏ 'u'): "
          f"{n_norm_w} được nghe là wheeze = {rate * 100:.1f}% "
          f"(KTC95% Wilson {lo * 100:.1f}–{hi * 100:.1f}%)")

    # ---- 3. Ảnh hưởng lên FPR
    d = np.load(FEATURES, allow_pickle=True)
    split, y, pat = d["split"], d["y"], np.array([str(p) for p in d["patient"]])
    pc = model_probs()
    m = (split == "test") & (y == 0)
    for T, name in ((T_ALERT, "T_ALERT 0.3400"), (T_CONFIRM, "T_CONFIRM 0.4650")):
        nfp = int(((pc >= T) & m).sum())
        nneg = int(m.sum())
        adj = nfp * (1 - rate)
        fpr_adj_lo = nfp * (1 - hi) / nneg   # tỉ lệ cao -> ít FP còn lại
        fpr_adj_hi = nfp * (1 - lo) / nneg   # tỉ lệ thấp -> nhiều FP còn lại
        print(f"\n{name}")
        print(f"  FPR đo được          : {nfp}/{nneg} = {nfp / nneg:.4f}")
        print(f"  FPR nếu nhãn sai {rate * 100:.1f}%: {adj:.0f}/{nneg} = {adj / nneg:.4f} "
              f"(KTC thô {fpr_adj_lo:.4f}–{fpr_adj_hi:.4f})")

    out = {"n_listened": len(done), "n_total": len(answers),
           "grid": {f"{c}|{x}": v for (c, x), v in grid.items()},
           "normal_heard_as_wheeze": n_norm_w, "n_normal_sure": n_norm,
           "rate": round(rate, 4), "rate_ci_wilson": [round(lo, 4), round(hi, 4)]}
    json.dump(out, open("bin/audit_crosscheck.json", "w"), indent=1, ensure_ascii=False)
    pass
    print("\nGhi: bin/audit_crosscheck.json")
    json.dump({"source": "audit_blind", "n_listened": len(done), "result": "computed"},
              open("bin/audit_crosscheck_refused.json", "w"), indent=1, ensure_ascii=False)
    print("Ghi: bin/audit_crosscheck_refused.json (ket qua: n_listened=%d)" % len(done))
    print("\nCẢNH BÁO: mẫu chỉ ~60 file. Tỉ lệ này dùng để ĐỊNH HƯỚNG, "
          "không phải để thay số chính thức. Muốn thay được số chính thức "
          "phải kiểm tra nhiều hơn, ưu tiên các cửa sổ model báo FP.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
