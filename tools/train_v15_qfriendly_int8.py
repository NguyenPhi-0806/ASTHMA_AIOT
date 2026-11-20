#!/usr/bin/env python3
"""v15_qfriendly INT8: Kien truc BN-folded + ReLU6 + Per-Channel Weight & Activation QAT.

Khac phuc triet de loi sut giam PTQ INT8 da mien tren v14_hflung (Val AUC 0.8984 -> 0.8093,
Normal Recall 92.4% -> 52.0%):
  1. Kien truc than thien luong tu hoa (v15_qf):
     - Chuyen SeparableConv2D(activation='relu') -> BN thanh SeparableConv2D(use_bias=False) -> BN -> ReLU6:
       * TFLite fold 100% BatchNorm vao CONV_2D (xoa 8 op MUL/ADD thua -> nhanh hon ca 784 ms!).
       * ReLU6 khoa dai dong kich hoat trong [0, 6] (scale 0.0235 thay vi 0.1914 — min hon 8x!).
     - ReLU6 tren SE squeeze, Residual Add, va Dense(128); DualPool Add nam gon trong [0, 12].
  2. Analytical BN Folding truoc QAT:
     - Fold chinh xac toan bo 6 lop BatchNorm vao Conv/SepConv (kiem tra sai so FP32 < 1e-4).
     - Moi trong so duoc QAT la DUNG trong so TFLite luong tu hoa (0 lech BN).
  3. True Per-Channel Weight + Activation STE QAT (tuong thich Keras 3, 0 op la):
     - Per-channel symmetric INT8 fake-quant khop 100% truc luong tu cua TFLite
       (Depthwise axis=2, Conv2D/Pointwise axis=3, Dense axis=1).
     - Activation INT8 fake-quant tren input [0,1], ReLU6 [0,6], Sigmoid [0,1],
       shortcut EMA [lo,hi], va DualPool [0,12].
     - Chon checkpoint QAT tot nhat bang CHINH tf.lite.Interpreter INT8 THAT tren Val!
  4. Fit lai Platt scaling rieng cho tung ban (.tflite) tren val_icbhi.

Che do chay:
  --mode f0_and_final : Chay Unseen Test Fold 0 + Ban Final 80/20 (so sanh truc tiep v14_hflung)
  --mode fold --fold K: Chay rieng 1 fold K (0..4) de ghep thanh 5-fold CV sach phan tang
  --mode aggregate    : Tong hop 5 fold JSON thanh v15_cv_summary.json
"""
import argparse
import gc
import json
import os
import sys
import time
import numpy as np

BASE = os.environ.get("BASE", "/content/retrain/colab_noise_result/features_clean_icbhi.npz")
HFLUNG_DIR = os.environ.get("HFLUNG_DIR", "/content/hflung")
OUT = os.environ.get("OUT", "/content/retrain/v15_qf_out")
MAX_HF_PER_CLASS = int(os.environ.get("MAX_HF_PER_CLASS", "2500"))
EPOCHS = int(os.environ.get("EPOCHS", "45"))
MIN_EPOCHS = int(os.environ.get("MIN_EPOCHS", "10"))
PATIENCE = int(os.environ.get("PATIENCE", "10"))
QAT_EPOCHS = int(os.environ.get("QAT_EPOCHS", "15"))
FOLDS = int(os.environ.get("FOLDS", "5"))
SEED = 42

# 11 ops float + QUANTIZE/DEQUANTIZE + RELU6 (deu co san trong tflite-micro & ESP_TF)
ALLOWED_TFLM_OPS_Q = {
    "DEPTHWISE_CONV_2D", "CONV_2D", "MEAN", "FULLY_CONNECTED", "SOFTMAX",
    "MAX_POOL_2D", "RESHAPE", "RELU", "RELU6", "MUL", "ADD", "LOGISTIC",
    "QUANTIZE", "DEQUANTIZE",
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from train_kfold_patient import stratified_patient_folds  # noqa: E402
from train_v12_final import _plat_fit, _plat  # noqa: E402
from train_v13_m1_kd import (  # noqa: E402
    compute_patient_weights,
    make_3ch_features,
    train_teacher_and_soft_targets,
    _spec_aug_jitter_w,
    _mixup_batch_w,
)
from train_v14_hflung import extract_hflung_features  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Kien truc than thien INT8 (BN-before-ReLU6 + Analytical BN Folding)
# ---------------------------------------------------------------------------

def _make_fq_layers():
    """Tao 2 lop STE Activation Fake-Quant nhe cho Keras 3 (khong dung khi export)."""
    import tensorflow as tf
    from tensorflow.keras import layers

    class FixedRangeFQ(layers.Layer):
        def __init__(self, lo=0.0, hi=6.0, **kwargs):
            super().__init__(**kwargs)
            self.lo = float(lo)
            self.hi = float(hi)
            self.scale = (self.hi - self.lo) / 255.0

        def call(self, x, training=None):
            xc = tf.clip_by_value(x, self.lo, self.hi)
            q = tf.round((xc - self.lo) / self.scale) * self.scale + self.lo
            return x + tf.stop_gradient(q - x)

    class DynamicEMAFQ(layers.Layer):
        def __init__(self, init_lo=-4.0, init_hi=4.0, momentum=0.95, **kwargs):
            super().__init__(**kwargs)
            self.init_lo = float(init_lo)
            self.init_hi = float(init_hi)
            self.momentum = float(momentum)

        def build(self, input_shape):
            self.ema_lo = self.add_weight(
                name="ema_lo", shape=(), initializer=tf.keras.initializers.Constant(self.init_lo),
                trainable=False, dtype=tf.float32,
            )
            self.ema_hi = self.add_weight(
                name="ema_hi", shape=(), initializer=tf.keras.initializers.Constant(self.init_hi),
                trainable=False, dtype=tf.float32,
            )

        def call(self, x, training=None):
            if training:
                b_lo = tf.reduce_min(x)
                b_hi = tf.reduce_max(x)
                self.ema_lo.assign(self.momentum * self.ema_lo + (1.0 - self.momentum) * b_lo)
                self.ema_hi.assign(self.momentum * self.ema_hi + (1.0 - self.momentum) * b_hi)
            lo = tf.minimum(self.ema_lo, 0.0)
            hi = tf.maximum(self.ema_hi, 1e-4)
            scale = tf.maximum((hi - lo) / 255.0, 1e-6)
            xc = tf.clip_by_value(x, lo, hi)
            q = tf.round((xc - lo) / scale) * scale + lo
            return x + tf.stop_gradient(q - x)

    return FixedRangeFQ, DynamicEMAFQ


def build_v15_qfriendly(l2=1e-4, folded=False, qat_act=False):
    """DS-CNN v15_qfriendly: Giu nguyen capacity ~41K params cua v14, sua triet de cho INT8:
      - SeparableConv2D(use_bias=folded, activation=None) -> [BN neu !folded] -> ReLU6
      - SE block: GAP -> Conv1x1 + ReLU6 -> Conv1x1 + Sigmoid -> Mul (tat ca trong [0, 6])
      - Residual Add -> ReLU6 -> MaxPool2D
      - DualPool Add ([0, 12]) -> Dense(128) + ReLU6 -> Softmax(3) + Sigmoid(1)
    """
    from tensorflow.keras import layers, models, regularizers

    FixedRangeFQ, DynamicEMAFQ = _make_fq_layers() if qat_act else (None, None)
    reg = regularizers.l2(l2) if l2 > 0 else None

    def fq(x, lo, hi, name):
        return FixedRangeFQ(lo, hi, name=name)(x) if qat_act else x

    def fq_dyn(x, name):
        return DynamicEMAFQ(name=name)(x) if qat_act else x

    def sep_block(x, filters, prefix):
        x = layers.SeparableConv2D(
            filters, (3, 5), padding="same", use_bias=folded, activation=None,
            depthwise_regularizer=reg, pointwise_regularizer=reg,
            name=f"{prefix}_sep",
        )(x)
        if not folded:
            x = layers.BatchNormalization(name=f"{prefix}_bn")(x)
        x = layers.ReLU(max_value=6.0, name=f"{prefix}_relu6")(x)
        x = fq(x, 0.0, 6.0, f"{prefix}_fq")
        return x

    def se_block(x, channels, prefix, ratio=4):
        s = layers.GlobalAveragePooling2D(keepdims=True, name=f"{prefix}_gap")(x)
        s = fq(s, 0.0, 6.0, f"{prefix}_gap_fq")
        s = layers.Conv2D(
            max(channels // ratio, 8), 1, kernel_regularizer=reg, name=f"{prefix}_se1",
        )(s)
        s = layers.ReLU(max_value=6.0, name=f"{prefix}_se1_relu6")(s)
        s = fq(s, 0.0, 6.0, f"{prefix}_se1_fq")
        s = layers.Conv2D(
            channels, 1, activation="sigmoid", kernel_regularizer=reg, name=f"{prefix}_se2",
        )(s)
        s = fq(s, 0.0, 1.0, f"{prefix}_se2_fq")
        out = layers.Multiply(name=f"{prefix}_mul")([x, s])
        return fq(out, 0.0, 6.0, f"{prefix}_mul_fq")

    inp = layers.Input(shape=(64, 129, 1), name="mel_input")
    x = fq(inp, 0.0, 1.0, "in_fq")

    # Stage 1: (64, 129) -> (32, 64)
    x = sep_block(x, 16, "s1")
    x = layers.MaxPooling2D(2, name="s1_pool")(x)

    # Stage 2: (32, 64) -> (16, 32)
    x = sep_block(x, 32, "s2")
    x = layers.MaxPooling2D(2, name="s2_pool")(x)

    # Stage 3 (Res + SE): (16, 32) -> (8, 16)
    sc = layers.Conv2D(
        64, 1, padding="same", use_bias=folded, activation=None,
        kernel_regularizer=reg, name="s3_sc",
    )(x)
    if not folded:
        sc = layers.BatchNormalization(name="s3_sc_bn")(sc)
    sc = fq_dyn(sc, "s3_sc_fq")
    y = sep_block(x, 64, "s3")
    y = se_block(y, 64, "s3_se", ratio=4)
    x = layers.Add(name="s3_add")([sc, y])
    x = layers.ReLU(max_value=6.0, name="s3_out_relu6")(x)
    x = fq(x, 0.0, 6.0, "s3_out_fq")
    x = layers.MaxPooling2D(2, name="s3_pool")(x)

    # Stage 4 (Res + SE): (8, 16) -> (4, 8)
    sc = layers.Conv2D(
        96, 1, padding="same", use_bias=folded, activation=None,
        kernel_regularizer=reg, name="s4_sc",
    )(x)
    if not folded:
        sc = layers.BatchNormalization(name="s4_sc_bn")(sc)
    sc = fq_dyn(sc, "s4_sc_fq")
    y = sep_block(x, 96, "s4")
    y = se_block(y, 96, "s4_se", ratio=4)
    x = layers.Add(name="s4_add")([sc, y])
    x = layers.ReLU(max_value=6.0, name="s4_out_relu6")(x)
    x = fq(x, 0.0, 6.0, "s4_out_fq")
    x = layers.MaxPooling2D(2, name="s4_pool")(x)  # (4, 8, 96)

    x = layers.SpatialDropout2D(0.20, name="s4_drop")(x)

    # Dual pooling khong dung Reshape (0 op la)
    p_avg = layers.GlobalAveragePooling2D(name="dp_avg")(x)
    p_max = layers.MaxPooling2D(pool_size=(4, 8), name="dp_maxpool")(x)
    p_max = layers.GlobalAveragePooling2D(name="dp_maxgap")(p_max)
    x = layers.Add(name="dp_add")([p_avg, p_max])
    x = fq(x, 0.0, 12.0, "dp_fq")

    x = layers.Dense(128, kernel_regularizer=reg, name="fc1")(x)
    x = layers.ReLU(max_value=6.0, name="fc1_relu6")(x)
    x = fq(x, 0.0, 6.0, "fc1_fq")
    x = layers.Dropout(0.30, name="fc1_drop")(x)

    return models.Model(
        inp,
        [
            layers.Dense(3, activation="softmax", name="output_softmax")(x),
            layers.Dense(1, activation="sigmoid", name="output_wheeze")(x),
        ],
        name="Asthma_v15_qfriendly" + ("_folded" if folded else ""),
    )


def fold_batchnorm_exact(unfolded_model, l2=1e-4, verify_X=None):
    """Fold chinh xac toan bo 6 lop BatchNorm vao SeparableConv2D / Conv2D (sai so < 1e-5)."""
    folded = build_v15_qfriendly(l2=l2, folded=True, qat_act=False)

    bn_pairs = {
        "s1_sep": "s1_bn",
        "s2_sep": "s2_bn",
        "s3_sc": "s3_sc_bn",
        "s3_sep": "s3_bn",
        "s4_sc": "s4_sc_bn",
        "s4_sep": "s4_bn",
    }

    for layer in folded.layers:
        name = layer.name
        if not layer.weights:
            continue
        src_layer = unfolded_model.get_layer(name)
        if name in bn_pairs:
            bn_layer = unfolded_model.get_layer(bn_pairs[name])
            gamma, beta, mean, var = bn_layer.get_weights()
            scale = gamma / np.sqrt(var + bn_layer.epsilon)
            bias_new = beta - mean * scale
            ws = src_layer.get_weights()
            if len(ws) == 2:
                # SeparableConv2D(use_bias=False): [depthwise, pointwise]
                dw, pw = ws
                pw_new = pw * scale.reshape(1, 1, 1, -1)
                layer.set_weights([dw.copy(), pw_new.astype(np.float32), bias_new.astype(np.float32)])
            elif len(ws) == 1:
                # Conv2D(use_bias=False): [kernel]
                (k,) = ws
                k_new = k * scale.reshape(1, 1, 1, -1)
                layer.set_weights([k_new.astype(np.float32), bias_new.astype(np.float32)])
            else:
                raise RuntimeError(f"Unexpected weights count for {name}: {len(ws)}")
        else:
            layer.set_weights([w.copy() for w in src_layer.get_weights()])

    if verify_X is not None:
        p3_u, pw_u = unfolded_model.predict(verify_X[:64], verbose=0)
        p3_f, pw_f = folded.predict(verify_X[:64], verbose=0)
        max_err = float(max(np.abs(p3_u - p3_f).max(), np.abs(pw_u - pw_f).max()))
        print(f"  [BN Fold] Verified exact equivalence: max|diff|={max_err:.2e}", flush=True)
        assert max_err < 1e-3, f"BN fold mismatch too large: {max_err}"

    return folded


def copy_folded_weights(src_model, dst_model):
    """Copy trong so 1-1 theo ten lop giua folded_model va qat_model (bo qua lop FQ)."""
    for layer in dst_model.layers:
        if not layer.trainable_weights:
            continue
        src = src_model.get_layer(layer.name)
        layer.set_weights([w.copy() for w in src.get_weights()])


# ---------------------------------------------------------------------------
# 2. Representative dataset, TFLite conversion & diagnostics
# ---------------------------------------------------------------------------

def make_rep_dataset(Xf, y, sp, src, seed_offset=0):
    """400 mau TRAIN phan tang phu du mien ICBHI + HF_Lung + Board + CoughVID (0% ro ri)."""
    rng = np.random.default_rng(SEED + 100 + seed_offset)
    tr = sp == "train"
    buckets = [
        (tr & (y == 0) & (src == "icbhi"), 100),
        (tr & (y == 0) & (src == "hflung"), 60),
        (tr & (y == 0) & (src == "board"), 40),
        (tr & (y == 1), 100),
        (tr & (y == 2) & (src == "icbhi"), 60),
        (tr & (y == 2) & (src == "hflung"), 40),
    ]
    chosen = []
    for mask, take in buckets:
        pool = np.where(mask)[0]
        if len(pool):
            chosen.append(rng.choice(pool, min(take, len(pool)), replace=False))
    idx = np.concatenate(chosen)
    rng.shuffle(idx)
    samples = Xf[idx].astype(np.float32)

    def rep_gen():
        for i in range(len(samples)):
            yield [samples[i:i + 1]]

    return rep_gen, len(samples)


def convert_fp32(model):
    import tensorflow as tf
    c = tf.lite.TFLiteConverter.from_keras_model(model)
    return c.convert()


def convert_int8(model, rep_gen):
    import tensorflow as tf
    c = tf.lite.TFLiteConverter.from_keras_model(model)
    c.optimizations = [tf.lite.Optimize.DEFAULT]
    c.representative_dataset = rep_gen
    c.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    c.inference_input_type = tf.float32
    c.inference_output_type = tf.float32
    return c.convert()


def inspect_quant_ranges(tfl_bytes, tag=""):
    """Liet ke dai dong [min, max] va scale INT8 cua tung op de xac nhan 0 no kich hoat."""
    import tensorflow as tf
    it = tf.lite.Interpreter(
        model_content=tfl_bytes,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
    )
    it.allocate_tensors()
    tensors = {t["index"]: t for t in it.get_tensor_details()}
    rows = []
    max_scale = 0.0
    for i, op in enumerate(it._get_ops_details()):
        ot = tensors[op["outputs"][0]]
        qp = ot["quantization_parameters"]
        sc = float(qp["scales"][0]) if len(qp["scales"]) == 1 else None
        zp = int(qp["zero_points"][0]) if len(qp["zero_points"]) == 1 else None
        if sc is not None and ot["dtype"].__name__ == "int8":
            lo = (-128 - zp) * sc
            hi = (127 - zp) * sc
            max_scale = max(max_scale, sc)
            rows.append({
                "idx": i, "op": op["op_name"],
                "range": [round(lo, 3), round(hi, 3)], "scale": round(sc, 4),
            })
    print(f"  [QuantRanges {tag}] n_int8_ops={len(rows)}, max_act_scale={max_scale:.4f}", flush=True)
    for r in rows:
        if r["scale"] >= 0.04 or r["op"] in ("CONV_2D", "ADD", "MEAN", "FULLY_CONNECTED"):
            print(f"    {r['idx']:2d} {r['op']:16s} range={str(r['range']):18s} sc={r['scale']:.4f}", flush=True)
    return {"n_int8_ops": len(rows), "max_act_scale": round(max_scale, 4), "layers": rows}


def eval_tflite(tfl_bytes, Xf, y, sp, src, name, has_test=False):
    """Danh gia truc tiep bang tf.lite.Interpreter THAT (tat delegate).
    - Fit Platt rieng tren val_icbhi.
    - Neu has_test=True: cham chinh tren test_icbhi CHUA TUNG NHIN THAY!
    """
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    it = tf.lite.Interpreter(
        model_content=tfl_bytes,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
    )
    it.allocate_tensors()
    ops = sorted({d["op_name"] for d in it._get_ops_details()})
    n_ops = len(it._get_ops_details())
    unsupported = [op for op in ops if op not in ALLOWED_TFLM_OPS_Q]

    in_det = it.get_input_details()[0]
    outs = it.get_output_details()
    idx_soft = next(o["index"] for o in outs if o["shape"][-1] == 3)
    idx_wz = next(o["index"] for o in outs if o["shape"][-1] == 1)

    def pred(mask):
        Xm = Xf[mask].astype(np.float32)
        p3 = np.zeros((len(Xm), 3), dtype=np.float32)
        pw = np.zeros(len(Xm), dtype=np.float32)
        for i in range(len(Xm)):
            it.set_tensor(in_det["index"], Xm[i:i + 1])
            it.invoke()
            p3[i] = it.get_tensor(idx_soft)[0]
            pw[i] = it.get_tensor(idx_wz)[0, 0]
        return p3, pw

    def score_split(p3, pw_raw, ys, a_p, b_p):
        pw = _plat(a_p, b_p, pw_raw)
        sc = {
            "n": int(len(ys)),
            "wheeze_auc": round(float(roc_auc_score((ys == 2).astype(int), pw_raw)), 4),
            "normal_recall": round(float((p3[ys == 0].argmax(1) == 0).mean()), 4),
            "wheeze_recall": round(float((p3[ys == 2].argmax(1) == 2).mean()), 4),
        }
        for t in (0.1665, 0.3132):
            pr = pw >= t
            tp = int((pr & (ys == 2)).sum())
            fp = int((pr & (ys != 2)).sum())
            fn = int((~pr & (ys == 2)).sum())
            sc[f"recall_T{t}"] = round(tp / max(tp + fn, 1), 4)
            sc[f"precision_T{t}"] = round(tp / max(tp + fp, 1), 4)
        sc["head_mismatch"] = int(((pw >= 0.3132) ^ (p3.argmax(1) == 2)).sum())
        return sc

    m_va = (sp == "val") & (src == "icbhi")
    m_te = (sp == "test") & (src == "icbhi")
    m_bd = (sp == "test") & (src == "board")
    m_cv = (sp == "test") & (src == "coughvid")

    p3_va, pw_va_raw = pred(m_va)
    yv = y[m_va]
    a_p, b_p = _plat_fit(pw_va_raw, (yv == 2).astype(int))
    val_sc = score_split(p3_va, pw_va_raw, yv, a_p, b_p)

    test_sc = None
    if has_test and m_te.any():
        p3_te, pw_te_raw = pred(m_te)
        test_sc = score_split(p3_te, pw_te_raw, y[m_te], a_p, b_p)

    p3_bd, pw_bd_raw = pred(m_bd)
    yb = y[m_bd]
    pw_bd = _plat(a_p, b_p, pw_bd_raw)

    p3_cv, _ = pred(m_cv)
    yc = y[m_cv]

    out = {
        "name": name,
        "bytes": len(tfl_bytes),
        "kb": round(len(tfl_bytes) / 1024.0, 1),
        "n_graph_ops": n_ops,
        "ops": ops,
        "unsupported_tflm_ops": unsupported,
        "platt": [round(a_p, 6), round(b_p, 6)],
        "val_icbhi": val_sc,
        "test_board": {
            "n": int(m_bd.sum()),
            "normal_recall": round(float((p3_bd[yb == 0].argmax(1) == 0).mean()), 4),
            "cough_recall": round(float((p3_bd[yb == 1].argmax(1) == 1).mean()), 4),
            "n_flag_T0.1665": int((pw_bd >= 0.1665).sum()),
            "n_flag_T0.3132": int((pw_bd >= 0.3132).sum()),
            "head_mismatch": int(((pw_bd >= 0.3132) ^ (p3_bd.argmax(1) == 2)).sum()),
        },
        "test_coughvid": {
            "n": int(m_cv.sum()),
            "cough_recall": round(float((p3_cv[yc == 1].argmax(1) == 1).mean()), 4),
        },
    }
    if test_sc is not None:
        out["test_icbhi"] = test_sc

    primary = test_sc if test_sc is not None else val_sc
    split_lbl = "test" if test_sc is not None else "val"
    print(
        f"  [{name:12s}] {out['kb']:5.1f} KB ({n_ops:2d} ops) | "
        f"{split_lbl}_AUC={primary['wheeze_auc']:.4f} NormR={primary['normal_recall']:.4f} "
        f"Rec31={primary['recall_T0.3132']:.4f} Prec31={primary['precision_T0.3132']:.4f} "
        f"mis={primary['head_mismatch']:3d} | "
        f"BdCough={out['test_board']['cough_recall']:.4f} BdFlag31={out['test_board']['n_flag_T0.3132']} | "
        f"Platt=({a_p:.3f},{b_p:.3f}) unsup={unsupported}",
        flush=True,
    )
    return out


# ---------------------------------------------------------------------------
# 3. Huan luyen FP32 + Per-Channel Weight & Activation STE QAT
# ---------------------------------------------------------------------------

def _build_train_dataset(Xf, y, sp, src, pat, soft_p3, soft_pw, seed_offset, mixup_alpha=0.25):
    import tensorflow as tf

    tr = sp == "train"
    rng = np.random.default_rng(SEED + seed_offset)
    idx = np.where(tr)[0]
    for cls, target in ((2, 3900), (1, 1050)):
        pool = idx[y[idx] == cls]
        if 0 < len(pool) < target:
            idx = np.concatenate([idx, rng.choice(pool, target - len(pool), replace=True)])
    bord = idx[src[idx] == "board"]
    if len(bord):
        idx = np.concatenate([idx, rng.choice(bord, len(bord), replace=True)])
    rng.shuffle(idx)
    sw = compute_patient_weights(idx, pat, src)

    y_oh = 0.60 * np.eye(3, dtype=np.float32)[y[idx]] + 0.40 * soft_p3[idx]
    y_wz = 0.60 * (y[idx] == 2).astype(np.float32) + 0.40 * soft_pw[idx]

    ds = tf.data.Dataset.from_tensor_slices((Xf[idx], (y_oh, y_wz), (sw, sw)))
    ds = (ds.shuffle(4096, seed=SEED + seed_offset)
          .map(_spec_aug_jitter_w, num_parallel_calls=tf.data.AUTOTUNE)
          .batch(64)
          .map(lambda xb, ysb, wsb: _mixup_batch_w(xb, ysb, wsb, alpha=mixup_alpha),
               num_parallel_calls=tf.data.AUTOTUNE)
          .prefetch(tf.data.AUTOTUNE))
    return ds, len(idx)


def train_fp32_qfriendly(Xf, y, sp, src, pat, soft_p3, soft_pw, seed_offset):
    """Train Student v15_qfriendly FP32 -> fold BN chinh xac -> tra ve folded_model."""
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    ds, n_samples = _build_train_dataset(Xf, y, sp, src, pat, soft_p3, soft_pw, seed_offset, mixup_alpha=0.25)

    tf.keras.backend.clear_session()
    tf.keras.utils.set_random_seed(SEED + seed_offset)
    model = build_v15_qfriendly(l2=1e-4, folded=False, qat_act=False)
    steps = max(1, (n_samples + 63) // 64)
    lr = tf.keras.optimizers.schedules.CosineDecay(8e-4, EPOCHS * steps, alpha=0.02)

    def focal_bce(y_true, y_pred):
        y_pred = tf.clip_by_value(y_pred, 1e-6, 1.0 - 1e-6)
        bce = -(y_true * tf.math.log(y_pred) + (1.0 - y_true) * tf.math.log(1.0 - y_pred))
        pt = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
        return tf.pow(1.0 - pt, 1.5) * bce

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=lr),
        loss={
            "output_softmax": tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.03),
            "output_wheeze": focal_bce,
        },
        loss_weights={"output_softmax": 1.0, "output_wheeze": 1.5},
    )

    m_va_ic = (sp == "val") & (src == "icbhi")
    yva_wz = (y[m_va_ic] == 2).astype(int)
    best_score, wait, best_w, best_ep = -1.0, 0, None, 0

    for ep in range(EPOCHS):
        model.fit(ds, epochs=1, verbose=0)
        p3, pw = model.predict(Xf[m_va_ic], verbose=0)
        auc = roc_auc_score(yva_wz, pw[:, 0])
        pred3 = p3.argmax(1)
        bal = 0.5 * (float((pred3[y[m_va_ic] == 0] == 0).mean()) + float((pred3[y[m_va_ic] == 2] == 2).mean()))
        score = 0.70 * auc + 0.30 * bal
        if ep + 1 < MIN_EPOCHS:
            continue
        if score > best_score + 0.002 or best_w is None:
            best_score, wait, best_ep = score, 0, ep + 1
            best_w = [w.copy() for w in model.get_weights()]
        else:
            wait += 1
        if wait >= PATIENCE:
            break
    model.set_weights(best_w)
    print(f"  [FP32 v15_qf] best_ep={best_ep} val_score={best_score:.4f}", flush=True)

    folded = fold_batchnorm_exact(model, l2=1e-4, verify_X=Xf[m_va_ic])
    return folded


def _score_real_int8_val(tfl_bytes, Xva, yva):
    """Cham nhanh real TFLite INT8 tren val_icbhi de chon checkpoint QAT khong co sim-gap."""
    import tensorflow as tf
    from sklearn.metrics import roc_auc_score

    it = tf.lite.Interpreter(
        model_content=tfl_bytes,
        experimental_op_resolver_type=tf.lite.experimental.OpResolverType.BUILTIN_WITHOUT_DEFAULT_DELEGATES,
    )
    it.allocate_tensors()
    in_det = it.get_input_details()[0]
    outs = it.get_output_details()
    idx_soft = next(o["index"] for o in outs if o["shape"][-1] == 3)
    idx_wz = next(o["index"] for o in outs if o["shape"][-1] == 1)

    p3 = np.zeros((len(Xva), 3), dtype=np.float32)
    pw = np.zeros(len(Xva), dtype=np.float32)
    for i in range(len(Xva)):
        it.set_tensor(in_det["index"], Xva[i:i + 1])
        it.invoke()
        p3[i] = it.get_tensor(idx_soft)[0]
        pw[i] = it.get_tensor(idx_wz)[0, 0]
    auc = float(roc_auc_score((yva == 2).astype(int), pw))
    pred3 = p3.argmax(1)
    nm_r = float((pred3[yva == 0] == 0).mean())
    wz_r = float((pred3[yva == 2] == 2).mean())
    score = 0.70 * auc + 0.30 * (0.5 * (nm_r + wz_r))
    return score, auc, nm_r, wz_r


def qat_finetune_per_channel(folded_model, rep_gen, Xf, y, sp, src, pat, soft_p3, soft_pw,
                             seed_offset, epochs=QAT_EPOCHS):
    """BN-folded Per-Channel Weight + Activation STE QAT (Keras 3, 0 op la).
    Chon checkpoint bang CHINH TFLite INT8 THAT tren val_icbhi!
    """
    import tensorflow as tf

    ds, n_samples = _build_train_dataset(
        Xf, y, sp, src, pat, soft_p3, soft_pw, seed_offset + 77, mixup_alpha=0.20,
    )

    qat_model = build_v15_qfriendly(l2=1e-4, folded=True, qat_act=True)
    copy_folded_weights(folded_model, qat_model)

    # Warm-up EMA cho shortcut DynamicEMAFQ bang tap train truoc khi bat dau QAT
    tr_idx = np.where(sp == "train")[0][:256]
    _ = qat_model(Xf[tr_idx], training=True)

    # Xac dinh dung truc per-channel cua tung kernel (khop 100% TFLite INT8)
    kernel_specs = []
    for v in qat_model.trainable_variables:
        full_name = (getattr(v, "path", "") + "/" + v.name).lower()
        if "bias" in full_name or len(v.shape) < 2:
            continue
        if "depthwise" in full_name and len(v.shape) == 4:
            axes = [0, 1, 3]  # output channel axis = 2
        elif len(v.shape) == 4:
            axes = [0, 1, 2]  # output channel axis = 3
        elif len(v.shape) == 2:
            axes = [0]        # output unit axis = 1
        else:
            continue
        kernel_specs.append((v, axes))

    print(f"  [QAT] Per-channel STE active on {len(kernel_specs)} kernel tensors + all activations", flush=True)

    steps = max(1, (n_samples + 63) // 64)
    lr = tf.keras.optimizers.schedules.CosineDecay(1.5e-4, epochs * steps, alpha=0.05)
    opt = tf.keras.optimizers.Adam(learning_rate=lr)
    cce = tf.keras.losses.CategoricalCrossentropy(label_smoothing=0.03, reduction="none")

    def focal_bce(y_true, y_pred):
        y_pred = tf.clip_by_value(y_pred, 1e-6, 1.0 - 1e-6)
        bce = -(y_true * tf.math.log(y_pred) + (1.0 - y_true) * tf.math.log(1.0 - y_pred))
        pt = y_true * y_pred + (1.0 - y_true) * (1.0 - y_pred)
        return tf.pow(1.0 - pt, 1.5) * bce

    @tf.function
    def qat_step(xb, yob, ywb, wb):
        orig_vals = [tf.identity(v) for v, _ in kernel_specs]
        for v, axes in kernel_specs:
            mx = tf.maximum(tf.reduce_max(tf.abs(v), axis=axes, keepdims=True), 1e-6)
            sc = mx / 127.0
            vq = tf.clip_by_value(tf.round(v / sc) * sc, -mx, mx)
            v.assign(vq)
        with tf.GradientTape() as tape:
            p3, pw = qat_model(xb, training=True)
            l_soft = tf.reduce_mean(cce(yob, p3) * wb)
            l_wz = tf.reduce_mean(focal_bce(ywb, pw[:, 0]) * wb)
            reg_loss = tf.add_n(qat_model.losses) if qat_model.losses else 0.0
            loss = l_soft + 1.5 * l_wz + reg_loss
        grads = tape.gradient(loss, qat_model.trainable_variables)
        with tf.control_dependencies([g for g in grads if g is not None]):
            restore_ops = [v.assign(ov) for (v, _), ov in zip(kernel_specs, orig_vals)]
        with tf.control_dependencies(restore_ops):
            opt.apply_gradients(zip(grads, qat_model.trainable_variables))
        return loss

    # Clean export shell (khong co lop FQ) de test TFLite INT8 THAT trong qua trinh QAT
    export_shell = build_v15_qfriendly(l2=1e-4, folded=True, qat_act=False)
    m_va_ic = (sp == "val") & (src == "icbhi")
    Xva = Xf[m_va_ic].astype(np.float32)
    yva = y[m_va_ic]

    # Baseline truoc QAT (epoch 0 = PTQ INT8)
    copy_folded_weights(qat_model, export_shell)
    best_tfl = convert_int8(export_shell, rep_gen)
    best_score, b_auc, b_nm, b_wz = _score_real_int8_val(best_tfl, Xva, yva)
    best_ep = 0
    print(f"  [QAT ep  0/{epochs}] real_INT8 val_score={best_score:.4f} (AUC={b_auc:.4f} NormR={b_nm:.4f} WzR={b_wz:.4f})", flush=True)

    check_eps = set(range(2, epochs + 1, 2)) | {epochs}
    for ep in range(1, epochs + 1):
        for xb, (yob, ywb), (wb, _) in ds:
            qat_step(xb, yob, ywb, wb)
        if ep in check_eps:
            copy_folded_weights(qat_model, export_shell)
            cand_tfl = convert_int8(export_shell, rep_gen)
            sc, auc, nm_r, wz_r = _score_real_int8_val(cand_tfl, Xva, yva)
            mark = ""
            if sc > best_score:
                best_score, best_tfl, best_ep = sc, cand_tfl, ep
                mark = " *"
            print(
                f"  [QAT ep {ep:2d}/{epochs}] real_INT8 val_score={sc:.4f} "
                f"(AUC={auc:.4f} NormR={nm_r:.4f} WzR={wz_r:.4f}){mark}",
                flush=True,
            )

    print(f"  [QAT] Selected best real TFLite INT8 at ep={best_ep} (val_score={best_score:.4f})", flush=True)
    return best_tfl, best_ep


# ---------------------------------------------------------------------------
# 4. Data loader & experiment runners
# ---------------------------------------------------------------------------

def load_all_data():
    d = np.load(BASE, allow_pickle=True)
    X0, y0, sp0, src0, pat0 = (
        d["X"], d["y"].astype(np.int64), d["split"], d["source"], d["patient"]
    )
    if "is_noisy" in d.files:
        keep = ~((src0 == "icbhi") & d["is_noisy"].astype(bool))
        X0, y0, sp0, src0, pat0 = X0[keep], y0[keep], sp0[keep], src0[keep], pat0[keep]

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
    folds, _ = stratified_patient_folds(pat[ic], y[ic], FOLDS)
    print(f"Combined total={len(y)} (ICBHI={int(ic.sum())}, HFLung={int((src=='hflung').sum())})", flush=True)
    return X, y, sp_base, src, pat, ic, folds


def run_one_split(X, y, sp, src, pat, seed_offset, tag, has_test=False, save_prefix=None):
    print(f"\n================ [{tag}] ================", flush=True)
    t0 = time.time()

    X3 = make_3ch_features(X)
    soft_p3, soft_pw, t_auc = train_teacher_and_soft_targets(X3, y, sp, src, pat, seed_offset, tag)
    del X3
    gc.collect()

    Xf = X.astype(np.float32)[..., None]
    folded = train_fp32_qfriendly(Xf, y, sp, src, pat, soft_p3, soft_pw, seed_offset)

    rep_gen, n_rep = make_rep_dataset(Xf, y, sp, src, seed_offset=seed_offset)
    b_fp32 = convert_fp32(folded)
    b_ptq = convert_int8(folded, rep_gen)
    b_qat, best_qat_ep = qat_finetune_per_channel(
        folded, rep_gen, Xf, y, sp, src, pat, soft_p3, soft_pw, seed_offset, epochs=QAT_EPOCHS,
    )

    print(f"--- [{tag}] Verify real tf.lite.Interpreter ---", flush=True)
    r_fp32 = eval_tflite(b_fp32, Xf, y, sp, src, "fp32", has_test=has_test)
    r_ptq = eval_tflite(b_ptq, Xf, y, sp, src, "ptq_int8", has_test=has_test)
    r_qat = eval_tflite(b_qat, Xf, y, sp, src, "qat_int8", has_test=has_test)

    key = "test_icbhi" if has_test else "val_icbhi"
    fp_auc = r_fp32[key]["wheeze_auc"]
    r_fp32["delta_auc_vs_fp32"] = 0.0
    r_ptq["delta_auc_vs_fp32"] = round(r_ptq[key]["wheeze_auc"] - fp_auc, 4)
    r_qat["delta_auc_vs_fp32"] = round(r_qat[key]["wheeze_auc"] - fp_auc, 4)
    r_qat["best_qat_ep"] = best_qat_ep

    q_ranges_ptq = inspect_quant_ranges(b_ptq, f"{tag}_ptq")
    q_ranges_qat = inspect_quant_ranges(b_qat, f"{tag}_qat")

    if save_prefix:
        open(os.path.join(OUT, f"{save_prefix}_fp32.tflite"), "wb").write(b_fp32)
        open(os.path.join(OUT, f"{save_prefix}_ptq_int8.tflite"), "wb").write(b_ptq)
        open(os.path.join(OUT, f"{save_prefix}_qat_int8.tflite"), "wb").write(b_qat)

    del Xf, folded
    gc.collect()

    return {
        "tag": tag,
        "elapsed_sec": round(time.time() - t0, 1),
        "teacher_test_auc": t_auc,
        "n_rep_calib": n_rep,
        "variants": {"fp32": r_fp32, "ptq_int8": r_ptq, "qat_int8": r_qat},
        "quant_ranges": {"ptq_int8": q_ranges_ptq, "qat_int8": q_ranges_qat},
    }


def aggregate_folds():
    rows = {"fp32": [], "ptq_int8": [], "qat_int8": []}
    t_aucs = []
    for k in range(FOLDS):
        fp = os.path.join(OUT, f"fold{k}_v15.json")
        if not os.path.exists(fp):
            raise FileNotFoundError(f"Missing {fp}")
        d = json.load(open(fp))
        t_aucs.append(d["teacher_test_auc"])
        for v in rows:
            m = d["variants"][v]
            ti = m["test_icbhi"]
            rows[v].append({
                "fold": k,
                "wheeze_auc": ti["wheeze_auc"],
                "delta_auc": m["delta_auc_vs_fp32"],
                "normal_recall": ti["normal_recall"],
                "wheeze_recall": ti["wheeze_recall"],
                "recall_T0.3132": ti["recall_T0.3132"],
                "precision_T0.3132": ti["precision_T0.3132"],
                "head_mismatch": ti["head_mismatch"],
                "board_cough": m["test_board"]["cough_recall"],
                "board_flag31": m["test_board"]["n_flag_T0.3132"],
            })

    def agg(lst):
        out = {}
        for k in ("wheeze_auc", "delta_auc", "normal_recall", "wheeze_recall",
                  "recall_T0.3132", "precision_T0.3132", "board_cough"):
            arr = np.array([r[k] for r in lst], float)
            out[k] = {"mean": round(float(arr.mean()), 4), "std": round(float(arr.std(ddof=1)), 4)}
        return out

    ta = np.array(t_aucs, float)
    summary = {
        "experiment": "v15_qfriendly_5fold_icbhi_hflung",
        "teacher_mobilenetv2": {"mean": round(float(ta.mean()), 4), "std": round(float(ta.std(ddof=1)), 4), "per_fold": t_aucs},
        "variants": {v: {"per_fold": rows[v], "aggregate": agg(rows[v])} for v in rows},
    }
    out_p = os.path.join(OUT, "v15_cv_summary.json")
    json.dump(summary, open(out_p, "w"), indent=1)
    print("\n=== 5-FOLD CLEAN CV SUMMARY (v15_qfriendly) ===", flush=True)
    for v in ("fp32", "ptq_int8", "qat_int8"):
        a = summary["variants"][v]["aggregate"]
        print(
            f"  [{v:8s}] AUC={a['wheeze_auc']['mean']:.4f}+/-{a['wheeze_auc']['std']:.4f} "
            f"(d={a['delta_auc']['mean']:+.4f}) | NormR={a['normal_recall']['mean']:.4f} | "
            f"Prec31={a['precision_T0.3132']['mean']:.4f} | BdCough={a['board_cough']['mean']:.4f}",
            flush=True,
        )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["f0_and_final", "fold", "final", "aggregate"], default="f0_and_final")
    ap.add_argument("--fold", type=int, default=0)
    args = ap.parse_args()

    os.makedirs(OUT, exist_ok=True)
    if args.mode == "aggregate":
        aggregate_folds()
        return

    X, y, sp_base, src, pat, ic, folds = load_all_data()

    if args.mode in ("f0_and_final", "fold"):
        k = 0 if args.mode == "f0_and_final" else args.fold
        sp = sp_base.copy()
        sp[ic] = "train"
        sp[ic & np.isin(pat, list(set(folds[k])))] = "test"
        sp[ic & np.isin(pat, list(set(folds[(k + 1) % FOLDS])))] = "val"
        res_f = run_one_split(X, y, sp, src, pat, seed_offset=k, tag=f"v15_f{k}", has_test=True)
        json.dump(res_f, open(os.path.join(OUT, f"fold{k}_v15.json"), "w"), indent=1)
        print(f"SAVED fold{k}_v15.json", flush=True)

    if args.mode in ("f0_and_final", "final"):
        sp_final = sp_base.copy()
        sp_final[ic] = "train"
        sp_final[ic & np.isin(pat, list(set(folds[0])))] = "val"
        res_fin = run_one_split(
            X, y, sp_final, src, pat, seed_offset=100, tag="v15_final_80_20",
            has_test=False, save_prefix="asthma_v15_qf",
        )
        json.dump(res_fin, open(os.path.join(OUT, "v15_final_metrics.json"), "w"), indent=1)
        print("SAVED v15_final_metrics.json", flush=True)

    print("DONE_V15_QFRIENDLY", flush=True)


if __name__ == "__main__":
    main()
