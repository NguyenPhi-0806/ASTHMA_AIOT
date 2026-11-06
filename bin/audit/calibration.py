#!/usr/bin/env python3
"""Tinh calibration (ECE 15 bin + bang reliability) cho v9 tren tap val/test ICBHI.

Nguon xac suat: AUDIT_DELIVERABLES/evidence/probs.npz (bin/audit/probs.py).
Ghi: AUDIT_DELIVERABLES/evidence/calibration_v9.json

Luu y: Platt duoc fit tren val nen ECE val la in-sample; ECE test la out-of-sample.
"""
import json
import pathlib

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
EV = ROOT / "AUDIT_DELIVERABLES" / "evidence"
NB = 15


def ece(p, y, nb=NB):
    edges = np.linspace(0.0, 1.0, nb + 1)
    idx = np.clip(np.digitize(p, edges) - 1, 0, nb - 1)
    tot = 0.0
    rows = []
    for b in range(nb):
        m = idx == b
        n = int(m.sum())
        if n == 0:
            continue
        conf = float(p[m].mean())
        acc = float(y[m].mean())
        tot += n / len(p) * abs(acc - conf)
        rows.append({"bin": b, "lo": round(float(edges[b]), 4), "hi": round(float(edges[b + 1]), 4),
                     "n": n, "mean_p": round(conf, 4), "actual_rate": round(acc, 4)})
    return float(tot), rows


def brier(p, y):
    return float(((p - y) ** 2).mean())


def main():
    d = np.load(EV / "probs.npz", allow_pickle=True)
    pw, pc, y, split = d["pw"], d["pc"], d["y"].astype(int), d["split"].astype(str)
    src = d["source"].astype(str)
    out = {}
    for name, mask in (("val_icbhi", (split == "val") & (src == "icbhi")),
                       ("test_icbhi", (split == "test") & (src == "icbhi")),
                       ("test_board", (split == "test") & (src == "board"))):
        m = mask
        yy = (y[m] == 2).astype(float)
        if yy.size == 0:
            continue
        e_raw, rows_raw = ece(pw[m], yy)
        e_pl, rows_pl = ece(pc[m], yy)
        out[name] = {
            "n": int(yy.size), "base_rate": round(float(yy.mean()), 4),
            "mean_p_raw": round(float(pw[m].mean()), 4),
            "mean_p_platt": round(float(pc[m].mean()), 4),
            "ece_raw": round(e_raw, 4), "ece_platt": round(e_pl, 4),
            "brier_raw": round(brier(pw[m], yy), 4), "brier_platt": round(brier(pc[m], yy), 4),
            "reliability_platt": rows_pl,
        }
    # bootstrap ECE tren val (40 lan, resample cua so)
    m = (split == "val") & (src == "icbhi")
    yy = (y[m] == 2).astype(float)
    pp = pc[m]
    rng = np.random.default_rng(20261106)
    # resample CUNG mot chi so cho p va y (ban truoc dung 2 chi so doc lap -> ECE 0.259, vo nghia)
    vals = []
    for _ in range(40):
        idx = rng.integers(0, yy.size, yy.size)
        vals.append(ece(pp[idx], yy[idx])[0])
    out["val_icbhi"]["ece_platt_bootstrap40_mean"] = round(float(np.mean(vals)), 4)
    out["val_icbhi"]["ece_platt_bootstrap40_sd"] = round(float(np.std(vals)), 4)
    out["_note"] = ("ECE 15 bin. Platt fit tren val => ECE val in-sample, ECE test out-of-sample. "
                    "Bootstrap val resample cua so (khong theo cum ho so) => chi la chi bao do bat dinh.")
    (EV / "calibration_v9.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "reliability_platt"}
                      for k, v in out.items() if isinstance(v, dict)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
