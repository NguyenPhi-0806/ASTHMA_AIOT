#!/usr/bin/env python3
"""v9 - Train lai tu DAU voi du lieu that, sua 4 loi cua v8.3.

LOI CUA v8.3 (da do duoc, xem docs/LOI_v83.md):
  L1. Wheeze ICBHI duoc TRON NHIEU (SNR 5..15 dB) nhung normal ICBHI khong tron
      -> model hoc "co nhieu => wheeze". Do tren chinh du lieu train: ICBHI
      normal duoc cham 0.674 la wheeze.
  L2. Du lieu board chi chiem 2.3% (162 cua so normal / 7120).
  L3. Ro ri nhom: 47/47 benh nhan wheeze cung co trong tap base "icbhi".
  L4. ICBHI tren dia la 5 GIAY CANH DAY *sau* su kien wheeze (ten file
      ..._w5-10_w) -> khong co vung chuyen tiep, khac hoan toan tieng trong
      phong (im lang -> tieng -> im lang).

CACH LAM v9 (chi khac o phan DU LIEU, kien truc giu nguyen de so sanh duoc):
  1. Tach tap TEST theo BENH NHAN (20% ICBHI) CO DINH va KHONG BAO GIO dung
     de chinh bat cu thu gi. Test board cung tach rieng theo ten file.
  2. Khong con "wheeze tron nhieu" - moi lop deu duoc tron nhieu giong nhau
     (cung dai SNR) hoac khong lop nao tron.
  3. Cua so ICBHI co NGU CANH: lay tu audio goc voi cua so truot, co ban
     "bat dau som" cat wheeze o doan dau (mo phong vung chuyen tiep).
  4. Board duoc LAP lai dung muc de khong bi pha loang.
  5. Bao cao precision/recall/AUC do tren test CHUA TUNG DUNG.

Chay:
  report_build/.venv/bin/python tools/train_v9_clean.py            # full
  report_build/.venv/bin/python tools/train_v9_clean.py --smoke    # thu nhanh
Ra:
  trainV9/features.npz         feature cache (float16)
  trainV9/split.json           chi so cua so theo tap
  trainV9/v9_metrics.json      ket qua danh gia
  Train_last/esp32_headers/Asthma_Model_v9_f32.h
"""
import argparse
import collections
import glob
import hashlib
import json
import os
import sys
import time

import librosa
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import dsp_utils as D  # noqa: E402

ICBHI = os.environ.get("V10_ICBHI",
    os.path.join(ROOT, ".colab_local/Asthma_AI_Workspace/Processed_Dataset"))
BOARD = os.environ.get("V10_BOARD",
    os.path.join(ROOT, "ASTHMA_AIOT/tools/wav_receiver/dataset"))
SPRSOUND = os.environ.get("V10_SPRSOUND", "/home/nht/retrain_work/sprsound/Classification")
COUGHVID = os.environ.get("V10_COUGHVID", "/home/nht/retrain_work/data/cough")
OUT = os.environ.get("V10_OUT", os.path.join(ROOT, "trainV10"))
TAG = os.environ.get("V10_TAG", "v10")
DROP_SPR = os.environ.get("V11_DROP_SPR", "0") == "1"  # v11: bo SPRsound
NOISE_MIX_ICBHI = os.environ.get("V11_NOISE_ICBHI", "1") == "1"  # A/B: tron nhieu board vao ICBHI train
SR, NS = D.SAMPLE_RATE, D.TOTAL_SAMPLES          # 16000, 80000 (5 s)
SEED = 42
TEST_PATIENT_FRAC = 0.20
VAL_PATIENT_FRAC = 0.15
BOARD_TEST_FRAC = 0.20
CAP_NORMAL = 3000          # tran cua so normal dung de train (giu protocol v8)
BOARD_REPEAT = int(os.environ.get("V10_BOARD_REPEAT", "2"))  # v10: 8 -> 2 (v9 qua khop board)
SPR_REPEAT = int(os.environ.get("V10_SPR_REPEAT", "1"))     # SPRSound 8kHz, khac thiet bi
SNR_RANGE = (5.0, 20.0)    # tron nhieu cho CA 3 LOP, cung dai
CLEAN_PROB = 0.5           # ti le cua so giu nguyen (khong tron nhieu)
# Trong so 2 head. v8.3/v9/v10-lan-1 dung 1.0 / 2.0 -> head softmax bi bo roi
# (nhan wheeze chi 15.6% trong khi sigmoid bat 42%). v10 lan 2 can bang 1.0 / 1.0.
FLOAT_SOFTMAX_W = float(os.environ.get("V10_W_SOFTMAX", "1.0"))
FLOAT_WHEEZE_W = float(os.environ.get("V10_W_WHEEZE", "1.0"))


# ---------------------------------------------------------------- DSP -------
def mel(y):
    """Giong het build_dataset_v8.mel() va firmware: 5 s, normalize, BP 100-2000,
    pre-emphasis, mel64, dB ref=max top_db 80, chuan hoa ve [0,1]."""
    y = librosa.util.fix_length(np.asarray(y, dtype=np.float32), size=NS)
    y = librosa.util.normalize(y)
    y = D.pre_emphasis(D.apply_bandpass_filter(y), D.PRE_COEF)
    s = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=D.N_FFT,
                                       hop_length=D.HOP_LENGTH, n_mels=D.N_MELS,
                                       fmin=D.LOW_CUT, fmax=D.HIGH_CUT,
                                       htk=False, norm="slaney")
    db = librosa.power_to_db(s, ref=np.max, top_db=D.TOP_DB)
    return np.clip((db + D.TOP_DB) / D.TOP_DB, 0, 1).astype(np.float16)


def mix_noise(y, noise, rng, snr_db):
    """Tron nhieu o SNR cho truoc (giong build_features_indomain.mix_noise)."""
    if len(noise) < len(y):
        noise = np.tile(noise, int(np.ceil(len(y) / max(len(noise), 1))))
    if len(noise) > len(y):
        off = int(rng.integers(0, len(noise) - len(y) + 1))
        noise = noise[off:off + len(y)]
    pn = float(np.mean(noise ** 2))
    if pn <= 1e-12:
        return y
    a = np.sqrt(float(np.mean(y ** 2)) / (pn * 10 ** (snr_db / 10.0)))
    return y * rng.uniform(0.6, 1.4) + a * noise


def split_stems(y, n=3):
    """Cac cua so 5 s khong chong lan (giu dung thoi gian cua su kien)."""
    if len(y) <= NS:
        return [y]
    k = 1 + (len(y) - NS) // NS
    k = min(k, n)
    starts = np.linspace(0, len(y) - NS, k).astype(int)
    return [y[s:s + NS] for s in starts]


def context_stems(y, n=3, lead_in=True):
    """Cua so co NGU CANH cho ICBHI (file 5 s canh day sau su kien):
    * lead_in: chen 0.08-0.9 s im lang vao dau -> co vung chuyen tiep.
    * echo:    lay doan cuoi file 5 s roi ghep im lang o cuoi (dao nguoc).
    Moi bien the la mot 'cua so' khac nhau, cung mot file."""
    out = []
    L = len(y)
    # Seed tu noi dung am thanh (dinh tuyet doi voi file, thay vi os.urandom
    # truoc day lam --rebuild sinh features khac moi lan chay).
    rng = np.random.default_rng(SEED + int.from_bytes(
        hashlib.sha1(y.astype(np.float32).tobytes()).digest()[:2], "little"))
    if lead_in and n > 0:
        lead = int(rng.uniform(0.08, 0.9) * SR)
        take = min(NS - lead, L)
        out.append(np.concatenate([np.zeros(lead, np.float32), y[:take]])[:NS])
        n -= 1
    if n > 0 and L > NS // 2:
        # dao nguoc: su kien o dau, im lang o cuoi
        rev = y[::-1]
        out.append(np.concatenate([rev, np.zeros(NS, np.float32)])[:NS])
        n -= 1
    if n > 0:
        out.extend(split_stems(y, n))
    return out[:3]


def sprsound_windows(y, path, label):
    """Identical 5 s / 2.5 s grid for both classes; no padding or reversal.

    Keep wheeze windows only with annotated wheeze overlap; keep normal
    windows only with normal annotation overlap and no abnormal event.
    Short recordings and windows without supporting annotation are omitted.
    """
    annotation = os.path.join(SPRSOUND, "train_classification_json",
                              os.path.basename(path)[:-4] + ".json")
    with open(annotation) as stream:
        events = json.load(stream).get("event_annotation") or []
    if len(y) < NS:
        return []
    intervals = []
    for event in events:
        start = max(0, int(float(event["start"]) * SR / 1000))
        end = min(len(y), int(float(event["end"]) * SR / 1000))
        if end > start:
            intervals.append((start, end, event.get("type")))
    starts = sorted(set(list(range(0, len(y) - NS + 1, NS // 2))
                        + [len(y) - NS]))
    windows = []
    for start in starts:
        end = start + NS
        types = {kind for a, b, kind in intervals if min(end, b) > max(start, a)}
        if label == 2:
            keep = "Wheeze" in types and not (types - {"Normal", "Wheeze"})
        else:
            keep = "Normal" in types and not (types - {"Normal"})
        if keep:
            windows.append(y[start:end])
    return windows


# ------------------------------------------------------------- loading ------
def patient_of(path):
    """ICBHI: rec_<so benh nhan>_... -> 'p<so>'. Board: ten file khong co so benh nhan."""
    b = os.path.basename(path)
    if b.startswith("rec_"):
        return "p" + b.split("_")[1]
    return "b" + os.path.splitext(b)[0]


def load(path):
    try:
        y, _ = librosa.load(path, sr=SR, mono=True)
        return y.astype(np.float32)
    except Exception as e:
        print(f"  [skip] {os.path.basename(path)}: {e}", flush=True)
        return None


def collect_files():
    """Tra ve list (path, label, patient, source)."""
    items = []
    for sub, lbl, src in (("0_Normal", 0, "icbhi"), ("2_Wheeze", 2, "icbhi")):
        fs = sorted(glob.glob(os.path.join(ICBHI, sub, "*.wav")))
        for f in fs:
            items.append((f, lbl, patient_of(f), src))
        print(f"  {sub}: {len(fs)} file", flush=True)
    for sub, lbl in (("normal", 0), ("cough", 1), ("wheeze", 2)):
        fs = sorted(glob.glob(os.path.join(BOARD, sub, "*.wav")))
        for f in fs:
            if "_partial" in os.path.basename(f):
                continue          # file bi cat giua chung khi gui
            items.append((f, lbl, patient_of(f), "board"))
        print(f"  board/{sub}: {len(fs)} file", flush=True)

    if not DROP_SPR:
        # SPRSound (BV Nhi Dong Singapore, 8 kHz) — nguon CONG KHAI khac mien thiet bi.
        # Nhan theo event_annotation cua tung file json. Chi giu file sach (khong
        # Poor Quality). Tach benh nhan theo 8 so dau cua ten file.
        js_dir = os.path.join(SPRSOUND, "train_classification_json")
        wav_dir = os.path.join(SPRSOUND, "train_classification_wav")
        n_spr = 0
        for f in sorted(glob.glob(os.path.join(wav_dir, "*.wav"))):
            jf = os.path.join(js_dir, os.path.basename(f)[:-4] + ".json")
            if not os.path.exists(jf):
                continue
            try:
                d = json.load(open(jf))
            except Exception:
                continue
            if d.get("record_annotation") == "Poor Quality":
                continue
            ts = {e.get("type") for e in (d.get("event_annotation") or [])}
            crackle = bool(ts & {"Fine Crackle", "Coarse Crackle"})
            if "Wheeze" in ts and not crackle and len(ts - {"Normal"}) == 1:
                lbl = 2
            elif crackle or (ts & {"Rhonchi", "Stridor"}) or len(ts - {"Normal"}) > 1:
                continue          # bo: crackle/ronchi/stridor va file tron nhieu loai
            elif not ts - {"Normal"}:
                lbl = 0
            else:
                continue
            items.append((f, lbl, "spr" + os.path.basename(f).split("_")[0], "sprsound"))
            n_spr += 1
        print(f"  sprsound: {n_spr} file (chi Normal/Wheeze sach)", flush=True)


    # CoughVID: chi dung lam nhieu/do bai (chi co lop cough)
    fs = sorted(glob.glob(os.path.join(COUGHVID, "*.wav")))
    for f in fs:
        items.append((f, 1, "cv" + os.path.basename(f).split("_")[0], "coughvid"))
    print(f"  coughvid: {len(fs)} file (lop cough)", flush=True)
    return items


# --------------------------------------------------------------- build ------
def build(args):
    os.makedirs(OUT, exist_ok=True)
    print("=== v9: thu thap file ===", flush=True)
    items = collect_files()
    rng = np.random.default_rng(SEED)

    # ------------------------------------------------------------------
    # Chia tap THEO BENH NHAN, RIENG TUNG NGUON va CO DINH MUC TIEU.
    #
    # v10 lan 1 BI LOI: gop ca 3 nguon (icbhi+sprsound+coughvid) thanh 1 danh
    # sach benh nhan roi shuffle lay 20%. CoughVID 444 "benh nhan" chiem 65%
    # danh sach -> 119 benh nhan ICBHI gan nhu khong roi vao TEST, ket qua
    # test_icbhi = 621 cua so TOAN WHEEZE, normal = 0 -> precision 1.0 ao.
    #
    # v10 lan 2 (day): moi nguon tu chia, va uu tien giu CAN BANG normal/wheeze.
    #   - ICBHI: tach theo benh nhan. Benh nhan co ca normal lan wheeze (38 nguoi)
    #     la quan trong nhat vi moi nguoi la 1 ca "day du".
    #   - SPRSound: 8 chu so dau ten file la ma benh nhan.
    #   - CoughVID: chi co lop cough -> danh cho test chong bao dong, tach rieng.
    # ------------------------------------------------------------------
    def pat_label_count(src_name):
        """{patient: set(label)} trong 1 nguon."""
        d = collections.defaultdict(set)
        for _f, l, p, s in items:
            if s == src_name:
                d[p].add(l)
        return d

    def make_split(d, frac_test, frac_val):
        """Uu tien benh nhan co DU 2 lop (normal+wheeze) vao test, roi moi den 1 lop."""
        both = sorted(p for p, ls in d.items() if {0, 2} <= ls)
        only0 = sorted(p for p, ls in d.items() if ls == {0})
        only2 = sorted(p for p, ls in d.items() if ls == {2})
        other = sorted(p for p in d if p not in set(both) | set(only0) | set(only2))
        for lst in (both, only0, only2, other):      # cung 1 rng => tai lap duoc
            rng.shuffle(lst)
        tst, val = [], []
        # Allocate each patient stratum independently; retain training patients
        # instead of filling test quotas by consuming the rare positive stratum.
        for group in (both, only0, only2, other):
            n = len(group)
            if n < 3:
                continue  # scarce groups stay in training
            nt = max(1, int(round(frac_test * n)))
            nv = max(1, int(round(frac_val * n)))
            nt = min(nt, n - 2)
            nv = min(nv, n - nt - 1)
            tst.extend(group[:nt])
            val.extend(group[nt:nt + nv])
        return set(tst), set(val)

    split_of = {}
    for src_name, ft, fv in (("icbhi", TEST_PATIENT_FRAC, VAL_PATIENT_FRAC),
                             ("sprsound", TEST_PATIENT_FRAC, VAL_PATIENT_FRAC),
                             ("coughvid", TEST_PATIENT_FRAC, VAL_PATIENT_FRAC)):
        d = pat_label_count(src_name)
        if not d:
            if DROP_SPR and src_name == "sprsound":
                # v11: SPRsound bi loai khoi items, nhung make_split cua v9 van
                # da tieu thu rng tren 4 nhom benh nhan (both=33, only0=191,
                # only2=7, other=0). Phai tieu thu rng y het de split
                # coughvid/board cua v11 trung voi v9.
                for _n in (33, 191, 7, 0):
                    rng.shuffle([0] * _n)
            continue
        tst, val = make_split(d, ft, fv)
        for p in d:
            split_of[p] = "test" if p in tst else ("val" if p in val else "train")
        n0 = sum(1 for p in tst if 0 in d[p])
        n2 = sum(1 for p in tst if 2 in d[p])
        print(f"  {src_name}: {len(d)} benh nhan -> test {len(tst)} "
              f"(co normal {n0}, co wheeze {n2}), val {len(val)}", flush=True)

    board_pat = sorted({p for _, _, p, s in items if s == "board"})
    rng.shuffle(board_pat)
    board_test = set(board_pat[:max(1, int(round(BOARD_TEST_FRAC * len(board_pat))))])
    for p in board_pat:
        split_of[p] = "test" if p in board_test else "train"
    test_p = {p for p, s in split_of.items() if s == "test"}
    val_p = {p for p, s in split_of.items() if s == "val"}
    print(f"  file board: {len(board_pat)} -> test {len(board_test)}", flush=True)

    # Fail before feature extraction if any respiratory source lacks a class.
    for source in ("icbhi", "sprsound"):
        source_items = [item for item in items if item[3] == source]
        if not source_items:
            continue
        for partition in ("train", "val", "test"):
            labels = {lbl for _, lbl, pat, _ in source_items
                      if split_of[pat] == partition}
            if not {0, 2} <= labels:
                raise ValueError(f"{source}/{partition} missing normal or wheeze: {labels}")

    # ---- 1) trich feature ----
    X, Y, SPLIT, SRC, PAT, IS_NOISY = [], [], [], [], [], []
    t0 = time.time()
    # Build the noise pool BEFORE processing any source. Held-out audio
    # must never contribute to training augmentation.
    noise_pool = []
    noise_paths = []
    for path, lbl, pat, src in items:
        if src != "board" or lbl != 0 or split_of.get(pat) != "train":
            continue
        y_noise = load(path)
        if y_noise is None or len(y_noise) < SR // 3:
            continue
        noise_pool.append(y_noise)
        noise_paths.append(path)
        if len(noise_pool) >= 40:
            break
    with open(os.path.join(OUT, "noise_manifest.json"), "w") as stream:
        json.dump({"policy": "board-normal-train-only; preloaded before all sources",
                   "noise_mix_icbhi": NOISE_MIX_ICBHI,
                   "paths": noise_paths, "seed": SEED}, stream, indent=2)

    def add(y, lbl, split, src, pat, noise_it):
        """Them 1 cua so goc + ban tron nhieu (CHO CA 3 LOP nhu nhau)."""
        X.append(mel(y)); Y.append(lbl); SPLIT.append(split); SRC.append(src); PAT.append(pat); IS_NOISY.append(False)
        if split == "train" and noise_it is not None and len(noise_pool) and (NOISE_MIX_ICBHI or src != "icbhi"):
            noise = noise_pool[int(noise_it.integers(len(noise_pool)))]
            z = mix_noise(y, noise, noise_it, float(noise_it.uniform(*SNR_RANGE)))
            X.append(mel(z)); Y.append(lbl); SPLIT.append(split); SRC.append(src); PAT.append(pat); IS_NOISY.append(True)

    for i, (path, lbl, pat, src) in enumerate(items):
        if src in ("icbhi", "sprsound", "coughvid"):
            split = "test" if pat in test_p else ("val" if pat in val_p else "train")
        else:
            split = "test" if pat in board_test else "train"
        y = load(path)
        if y is None or len(y) < SR // 3:
            continue
        it = np.random.default_rng(SEED + i)
        if src == "sprsound":
            wins = sprsound_windows(y, path, lbl)
        else:
            wins = context_stems(y) if src == "icbhi" else split_stems(y)
        for w in wins:
            add(w.astype(np.float32), lbl, split, src, pat, it)
        if (i + 1) % 400 == 0:
            print(f"  {i + 1}/{len(items)} file, {len(X)} cua so, "
                  f"{time.time() - t0:.0f}s", flush=True)

    if SPR_REPEAT > 1:
        keep = [i for i, s in enumerate(SRC) if s == "sprsound" and SPLIT[i] == "train"]
        if keep:
            X += [X[i] for i in keep] * (SPR_REPEAT - 1)
            Y += [Y[i] for i in keep] * (SPR_REPEAT - 1)
            SPLIT += [SPLIT[i] for i in keep] * (SPR_REPEAT - 1)
            SRC += [SRC[i] for i in keep] * (SPR_REPEAT - 1)
            PAT += [PAT[i] for i in keep] * (SPR_REPEAT - 1)
            IS_NOISY += [IS_NOISY[i] for i in keep] * (SPR_REPEAT - 1)
    X = np.stack(X)
    Y = np.array(Y, np.int16)
    SPLIT = np.array(SPLIT)
    SRC = np.array(SRC)
    PAT = np.array(PAT)
    IS_NOISY = np.array(IS_NOISY, dtype=bool)
    print(f"  xong: {X.shape} | nhan {np.bincount(Y).tolist()} | "
          f"noisy={int(IS_NOISY.sum())} | {time.time() - t0:.0f}s", flush=True)

    np.savez_compressed(os.path.join(OUT, "features.npz"),
                        X=X, y=Y, split=SPLIT, source=SRC, patient=PAT,
                        is_noisy=IS_NOISY)
    json.dump({"patients_test": sorted(test_p), "patients_val": sorted(val_p),
               "board_test": sorted(board_test), "seed": SEED},
              open(os.path.join(OUT, "split.json"), "w"), indent=1)
    return X, Y, SPLIT, SRC, PAT


# --------------------------------------------------------------- train ------
def _build():
    from tensorflow.keras import layers, models
    inp = layers.Input(shape=(64, 129, 1), name="mel_input")
    x = inp
    for f in (16, 32, 64, 96):
        x = layers.SeparableConv2D(f, 3, padding="same", activation="relu")(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D(2)(x)
    x = layers.SpatialDropout2D(0.15)(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.25)(x)
    return models.Model(inp, [layers.Dense(3, activation="softmax", name="output_softmax")(x),
                              layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)],
                        name="Asthma_v9")


def _aug(x, ys):
    """SpecAugment: che 0..6 dai mel va 0..10 khung thoi gian (giong v8.3)."""
    import tensorflow as tf
    for _ in range(2):
        f = tf.random.uniform([], 0, 7, dtype=tf.int32)
        f0 = tf.random.uniform([], 0, 64 - f + 1, dtype=tf.int32)
        x = tf.concat([x[:f0], tf.zeros_like(x[f0:f0 + f]), x[f0 + f:]], 0)
        t = tf.random.uniform([], 0, 11, dtype=tf.int32)
        t0 = tf.random.uniform([], 0, 129 - t + 1, dtype=tf.int32)
        x = tf.concat([x[:, :t0], tf.zeros_like(x[:, t0:t0 + t]), x[:, t0 + t:]], 1)
    return x, ys


def _plat_fit(p, lab):
    from sklearn.linear_model import LogisticRegression
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    lr = LogisticRegression(C=1e6, solver="lbfgs", max_iter=1000)
    lr.fit(z.reshape(-1, 1), lab)
    return float(lr.coef_[0][0]), float(lr.intercept_[0])


def _plat(a, b, p):
    z = np.log(np.clip(p, 1e-6, 1 - 1e-6) / (1 - np.clip(p, 1e-6, 1 - 1e-6)))
    return 1.0 / (1.0 + np.exp(-(a * z + b)))


def train(args):
    os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    d = np.load(os.path.join(OUT, "features.npz"), allow_pickle=True)
    X, y, sp, src = d["X"], d["y"].astype(np.int64), d["split"], d["source"]
    Xf = X.astype(np.float32)[..., None]
    tr, va, te = sp == "train", sp == "val", sp == "test"

    # Lop 1 (cough) chi co trong du lieu board -> train thi thieu, val khong co.
    # Giu nguyen so mau v8.3 da dung: oversample wheeze 1.3x, cough 0.35x CAP.
    rng = np.random.default_rng(SEED)
    idx = np.where(tr)[0]
    for cls, target in ((2, int(1.3 * CAP_NORMAL)), (1, int(0.35 * CAP_NORMAL))):
        pool = idx[y[idx] == cls]
        if 0 < len(pool) < target:
            idx = np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])
    # Board lap lai cho khoi bi pha loang (chi trong train; test giu nguyen)
    bord = idx[src[idx] == "board"]
    if len(bord):
        idx = np.concatenate([idx] + [rng.choice(bord, len(bord), replace=True)
                                      for _ in range(BOARD_REPEAT - 1)])
    rng.shuffle(idx)
    print(f"  train {len(idx)} cua so (tu {int(tr.sum())} goc) | "
          f"nhan {np.bincount(y[idx], minlength=3).tolist()}", flush=True)

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED)
    tf.config.experimental.enable_op_determinism()
    model = _build()
    model.compile(optimizer=tf.keras.optimizers.Adam(5e-4),
                  loss={"output_softmax": tf.keras.losses.SparseCategoricalCrossentropy(),
                        "output_wheeze": tf.keras.losses.BinaryCrossentropy()},
                  # v10 lan 1: softmax 1.0 / wheeze 2.0 (keo tu v8.3) -> head softmax
                  # gan nhan wheeze chi 15.6% trong khi head sigmoid bat 42%: hai head
                  # LECH NHAU, firmware doc nhan 3 lop nen se bo sot. v10 lan 2 can bang
                  # 1.0 / 1.0 de ca hai head cung hoc, deu nhau.
                  loss_weights={"output_softmax": FLOAT_SOFTMAX_W,
                                "output_wheeze": FLOAT_WHEEZE_W})
    from sprsound_balance import sprsound_weights
    enabled = os.environ.get("SPR_BALANCE", "0") == "1"
    weights = sprsound_weights(y, src, sp, idx, enabled)
    with open(os.path.join(OUT, "sampling_weights.json"), "w") as stream:
        json.dump({"enabled": enabled, "seed": SEED,
                   "spr_normal_weight": float(weights[(src[idx] == "sprsound") & (y[idx] == 0)].sum()),
                   "spr_wheeze_weight": float(weights[(src[idx] == "sprsound") & (y[idx] == 2)].sum())}, stream, indent=2)
    ds = tf.data.Dataset.from_tensor_slices(
        (Xf[idx], (y[idx], (y[idx] == 2).astype(np.float32)), (weights, weights)))
    def weighted_aug(x, targets, sample_weights):
        x, targets = _aug(x, targets)
        return x, targets, sample_weights
    options = tf.data.Options()
    options.experimental_deterministic = True
    ds = (ds.shuffle(4096, seed=SEED).map(weighted_aug, num_parallel_calls=4)
          .batch(64).prefetch(2).with_options(options))
    best_auc, wait, best_w = -1.0, 0, None
    yva_wz = (y[va] == 2).astype(int)
    for ep in range(args.epochs):
        model.fit(ds, epochs=1, verbose=0)
        pv = model.predict(Xf[va], verbose=0)[1][:, 0]
        auc = roc_auc_score(yva_wz, pv)
        if auc > best_auc + 0.002:
            best_auc, wait = auc, 0
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        print(f"  epoch {ep + 1}: val_wheeze_auc={auc:.4f} (best {best_auc:.4f})", flush=True)
        if wait >= args.patience:
            print("  early stop", flush=True)
            break
    model.set_weights(best_w)

    pv = model.predict(Xf[va], verbose=0)
    a_platt, b_platt = _plat_fit(pv[1][:, 0], yva_wz)
    print(f"  Platt a={a_platt:.4f} b={b_platt:.4f}", flush=True)

    def report(mask, name):
        p = model.predict(Xf[mask], verbose=0)
        pw_raw = p[1][:, 0]
        pw = _plat(a_platt, b_platt, pw_raw)
        yt = y[mask]
        res = {"n": int(mask.sum())}
        if (yt == 2).sum() and (yt != 2).sum():
            res["wheeze_auc"] = round(float(roc_auc_score((yt == 2).astype(int), pw_raw)), 4)
        for t in (0.1665, 0.3132):
            pred = pw >= t
            tp = int((pred & (yt == 2)).sum())
            fp = int((pred & (yt != 2)).sum())
            fn = int((~pred & (yt == 2)).sum())
            res[f"T{t}"] = {"recall": round(tp / max(tp + fn, 1), 4),
                            "precision": round(tp / max(tp + fp, 1), 4),
                            "n_flag": tp + fp}
        for cls, nm in ((0, "normal"), (1, "cough"), (2, "wheeze")):
            m_c = yt == cls
            if m_c.sum():
                res[f"{nm}_recall"] = round(float((p[0][m_c].argmax(1) == cls).mean()), 4)
        # Do lech 2 head: so cua so ma sigmoid bao wheeze (sau Platt) voi so cua so
        # ma softmax cung gan nhan wheeze. Lech > 15 diem % = 2 head khong dong y.
        flag_sig = pw >= 0.3132
        flag_soft = p[0].argmax(1) == 2
        res["head_flag_sigmoid"] = int(flag_sig.sum())
        res["head_flag_softmax"] = int(flag_soft.sum())
        res["head_mismatch"] = int((flag_sig ^ flag_soft).sum())
        print(f"  [{name}] {json.dumps(res, ensure_ascii=False)}", flush=True)
        return res

    out = {"platt": [a_platt, b_platt]}
    for srcn in ("icbhi", "sprsound", "coughvid", "board"):
        m_v, m_t = va & (src == srcn), te & (src == srcn)
        if m_v.sum():
            out["val_" + srcn] = report(m_v, "val/" + srcn)
        if m_t.sum():
            out["test_" + srcn] = report(m_t, "TEST/" + srcn)
    json.dump(out, open(os.path.join(OUT, f"{TAG}_metrics.json"), "w"), indent=1)

    conv = tf.lite.TFLiteConverter.from_keras_model(model)
    tfl = conv.convert()
    open(os.path.join(OUT, f"asthma_{TAG}_f32.tflite"), "wb").write(tfl)
    print(f"  tflite: {len(tfl)} bytes", flush=True)
    it = tf.lite.Interpreter(model_content=tfl)
    it.allocate_tensors()
    print("  contract in", it.get_input_details()[0]["shape"],
          "out", [list(o["shape"]) for o in it.get_output_details()], flush=True)
    return tfl, a_platt, b_platt


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--rebuild", action="store_true", help="trich lai feature tu audio")
    ap.add_argument("--epochs", type=int, default=40)
    ap.add_argument("--patience", type=int, default=8)
    args = ap.parse_args()
    if args.rebuild or not os.path.exists(os.path.join(OUT, "features.npz")):
        build(args)
    train(args)
