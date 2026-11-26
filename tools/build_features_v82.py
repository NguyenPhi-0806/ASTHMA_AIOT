#!/usr/bin/env python3
"""Build features_v82.npz = features_v8.npz + cua so OTHER_ABNORMAL (label 3).

Nguon: SPRSound train — su kien Fine/Coarse Crackle, Rhonchi, Stridor tu
event_annotation (khong dung cap ban ghi nhu v8). Cua so:
  - phu >= 0.30 s su kien other (cung nguong nhu wheeze SPRSound)
  - KHONG cham vao khoang wheeze nao (tru muc ho)
  - to da 2 cua so/ban ghi + 1 ban augment moi cua so (AUG_PER_WIN=1 nhu v8)
Mel/augment/lay cua so: dung truc tiep ham cua build_dataset_v8 (mot nguon su that).
Nhan: 0=Normal 1=Cough 2=Wheeze 3=OtherAbnormal (crackle/rhonchi/stridor).

Chay: ~/.venv-ai/bin/python tools/build_features_v82.py
Ra:   /home/nht/retrain_work/retrain/features_v82.npz (upload Drive thay features_v8)
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, "/home/nht/retrain_work/retrain")
sys.path.insert(0, "/home/nht/Downloads/AI_Train")
import librosa

import build_dataset_v8 as B   # mel, augment, wheeze_windows, SR, NS (mot nguon su that)

SPR = "/home/nht/retrain_work/sprsound/Classification"
OUT = "/home/nht/retrain_work/retrain/features_v82.npz"
OTHER_TYPES = ("Fine Crackle", "Coarse Crackle", "Rhonchi", "Stridor")
MIN_SEC = 0.30
MAX_WIN_PER_REC = 2


def subtract(iv, holes):
    """Cat cac doan iv bi holes (wheeze) chiem."""
    out = []
    for a, b in iv:
        segs = [(a, b)]
        for ha, hb in holes:
            nxt = []
            for x, y in segs:
                if hb <= x or ha >= y:
                    nxt.append((x, y))
                    continue
                if x < ha:
                    nxt.append((x, min(y, ha)))
                if y > hb:
                    nxt.append((max(x, hb), y))
            segs = nxt
        out += segs
    return [(a, b) for a, b in out if b - a >= MIN_SEC * B.SR]


def job(jp):
    wp = jp.replace("train_classification_json", "train_classification_wav").replace(".json", ".wav")
    if not os.path.exists(wp):
        return []
    j = json.load(open(jp))
    if j.get("record_annotation") == "Poor Quality":
        return []
    evs = j.get("event_annotation") or []
    wz = [(float(e["start"]) / 1000 * B.SR, float(e["end"]) / 1000 * B.SR)
          for e in evs if "Wheeze" in e["type"]]
    other = [(float(e["start"]) / 1000 * B.SR, float(e["end"]) / 1000 * B.SR)
             for e in evs if e["type"] in OTHER_TYPES]
    other = subtract(other, wz)
    if not other:
        return []
    y, _ = librosa.load(wp, sr=B.SR)
    if len(y) < B.NS:
        return []
    seed = int(__import__("hashlib").md5((wp + "|v82other").encode()).hexdigest()[:8], 16)
    rng = np.random.default_rng(seed)
    pos, _ = B.wheeze_windows(y, other, rng, n=MAX_WIN_PER_REC, min_sec=MIN_SEC)
    # chi giu cua so KHONG cham wheeze (loc lan cuoi vi cua so dai hon doan iv)
    pos = [w for w in pos
           if not any(max(0, min(len(y), hb) - max(0, ha)) for ha, hb in wz)]
    out = []
    for w in pos:
        out.append((B.mel(w), 3))
        out.append((B.mel(B.augment(w, rng)), 3))
    return out


def main():
    d = np.load("/home/nht/retrain_work/retrain/features_v8.npz", allow_pickle=True)
    X, Y, G, S = list(d["X"]), list(d["y"].astype(np.int8)), list(d["groups"]), list(d["source"])
    n0 = len(X)
    print("features_v8:", n0, "cua so | phan bo:", np.bincount(np.array(Y), minlength=4), flush=True)

    jps = sorted(__import__("glob").glob(f"{SPR}/train_classification_json/*.json"))
    print("SPRSound records:", len(jps), flush=True)
    n_rec = 0
    for i, jp in enumerate(jps):
        pairs = job(jp)
        if pairs:
            n_rec += 1
            grp = "SPR_" + os.path.basename(jp).split("_")[0]
            for m, lab in pairs:
                X.append(m); Y.append(lab); G.append(grp); S.append("sprsound")
        if (i + 1) % 200 == 0:
            print(f"  {i + 1}/{len(jps)} records, +{len(X) - n0} cua so", flush=True)
    print(f"them {len(X) - n0} cua so other_abnormal tu {n_rec} records", flush=True)
    print("phan bo moi:", np.bincount(np.array(Y), minlength=4), flush=True)
    np.savez_compressed(OUT, X=np.stack(X), y=np.array(Y, np.int8),
                        groups=np.array(G), source=np.array(S))
    print("luu:", OUT, "%.0f MB" % (os.path.getsize(OUT) / 1e6), flush=True)


if __name__ == "__main__":
    main()
