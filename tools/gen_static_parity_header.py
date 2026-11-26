#!/usr/bin/env python3
"""Generate on-chip static profiling & parity reference header for ESP32-S3.

Mirrors the Tier-1 static profiling pattern:
  - Draws 6 deterministic real spectrograms (2 Normal, 2 Cough, 2 Wheeze) from
    colab_noise_result/features_clean_icbhi.npz.
  - Encodes inputs compactly as uint8 [0..255] in Flash and runs the exact
    deployed v15_qfriendly .tflite via ai_edge_litert / tflite on the exact
    dequantized float32 (u8 / 255.0f) tensors so Python and ESP32-S3 see
    bit-identical float32 inputs.
  - Emits:
      1. Train_last/esp32_headers/Static_Parity_Tensors.h
      2. Defense_Package/static_parity_reference.json

Run:
    /home/nht/.venv-ai/bin/python3 tools/gen_static_parity_header.py
"""
import datetime
import hashlib
import json
import math
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MANIFEST_PATH = os.path.join(ROOT, "Defense_Package", "deployment_manifest.json")
NPZ_PATH = os.path.join(ROOT, "colab_noise_result", "features_clean_icbhi.npz")
OUT_HDR = os.path.join(ROOT, "Train_last", "esp32_headers", "Static_Parity_Tensors.h")
OUT_JSON = os.path.join(ROOT, "Defense_Package", "static_parity_reference.json")

CLASS_NAMES = {0: "Normal", 1: "Cough", 2: "Wheeze"}


def load_interpreter(model_path):
    try:
        from ai_edge_litert.interpreter import Interpreter, OpResolverType
        return (
            Interpreter(
                model_path=model_path,
                experimental_op_resolver_type=OpResolverType.BUILTIN_REF,
            ),
            "ai_edge_litert(BUILTIN_REF)",
        )
    except ImportError:
        pass
    try:
        import tensorflow as tf
        return tf.lite.Interpreter(model_path=model_path), "tensorflow.lite"
    except ImportError:
        pass
    try:
        from tflite_runtime.interpreter import Interpreter
        return Interpreter(model_path=model_path), "tflite_runtime"
    except ImportError as exc:
        raise RuntimeError(
            "Need ai_edge_litert, tensorflow, or tflite_runtime to generate parity vectors"
        ) from exc


def platt_scale(p_raw, a, b):
    eps = 1e-4
    q = min(max(float(p_raw), eps), 1.0 - eps)
    z = math.log(q / (1.0 - q))
    return 1.0 / (1.0 + math.exp(-(a * z + b)))


def select_samples(npz_path):
    z = np.load(npz_path, allow_pickle=True)
    X = z["X"]
    y = z["y"]
    src = z["source"]
    pat = z["patient"]
    sp = z["split"]

    # Deterministic selection: 2 Normal (icbhi test), 2 Cough (board/coughvid test), 2 Wheeze (icbhi test)
    specs = [
        (0, (y == 0) & (src == "icbhi") & (sp == "test"), 2),
        (1, (y == 1) & (sp == "test"), 2),
        (2, (y == 2) & (src == "icbhi") & (sp == "test"), 2),
    ]
    chosen = []
    for cls_id, mask, count in specs:
        idxs = np.flatnonzero(mask)
        if len(idxs) < count:
            idxs = np.flatnonzero(y == cls_id)
        # Spread across sorted indices for diversity
        picks = [int(idxs[len(idxs) // 4]), int(idxs[(3 * len(idxs)) // 4])][:count]
        for idx in picks:
            spec_f = np.clip(X[idx].astype(np.float32), 0.0, 1.0)
            u8 = np.clip(np.rint(spec_f * 255.0), 0, 255).astype(np.uint8)
            chosen.append({
                "index": idx,
                "true_class": int(cls_id),
                "class_name": CLASS_NAMES[cls_id],
                "source": str(src[idx]),
                "patient": str(pat[idx]),
                "split": str(sp[idx]),
                "u8": u8,
            })
    return chosen


def main():
    manifest = json.load(open(MANIFEST_PATH, encoding="utf-8"))
    model_path = os.path.join(ROOT, manifest["artifacts"]["deploy_tflite"])
    raw_bytes = open(model_path, "rb").read()
    model_sha256 = hashlib.sha256(raw_bytes).hexdigest()
    assert model_sha256 == manifest["model"]["sha256"], "Model SHA-256 mismatch vs manifest!"

    platt_a = float(manifest["calibration_and_thresholds"]["platt"]["a"])
    platt_b = float(manifest["calibration_and_thresholds"]["platt"]["b"])

    interp, runtime_name = load_interpreter(model_path)
    interp.allocate_tensors()
    in_det = interp.get_input_details()[0]
    out_dets = interp.get_output_details()

    sm_det = None
    wz_det = None
    for od in out_dets:
        last_dim = int(od["shape"][-1])
        if last_dim == 3:
            sm_det = od
        elif last_dim == 1:
            wz_det = od
    assert sm_det is not None and wz_det is not None, f"Unexpected outputs: {out_dets}"

    samples = select_samples(NPZ_PATH)
    records = []
    for i, s in enumerate(samples):
        # Exact float32 input that ESP32-S3 reconstructs from uint8
        x_f32 = (s["u8"].astype(np.float32) / 255.0).reshape(1, 64, 129, 1)
        interp.set_tensor(in_det["index"], x_f32)
        interp.invoke()
        sm = interp.get_tensor(sm_det["index"]).reshape(-1).astype(np.float64)
        raw_wz = float(interp.get_tensor(wz_det["index"]).reshape(-1)[0])
        raw_wz_clamped = min(max(raw_wz, 0.0), 1.0)
        cal_wz = platt_scale(raw_wz_clamped, platt_a, platt_b)
        rest = 1.0 - cal_wz
        fused = [rest * float(sm[0]), rest * float(sm[1]), cal_wz]
        argmax_fused = int(np.argmax(fused))
        records.append({
            "id": i,
            "dataset_index": s["index"],
            "true_class": s["true_class"],
            "class_name": s["class_name"],
            "source": s["source"],
            "patient": s["patient"],
            "split": s["split"],
            "input_sha256": hashlib.sha256(s["u8"].tobytes()).hexdigest(),
            "ref_softmax": [float(sm[0]), float(sm[1]), float(sm[2])],
            "ref_raw_wheeze": raw_wz_clamped,
            "ref_cal_wheeze": cal_wz,
            "ref_fused_prob": fused,
            "ref_argmax": argmax_fused,
        })

    # Write JSON traceability artifact
    ref_json = {
        "schema_version": 1,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "generator": "tools/gen_static_parity_header.py",
        "runtime": runtime_name,
        "model_id": manifest["model"]["id"],
        "model_sha256": model_sha256,
        "model_bytes": len(raw_bytes),
        "platt": {"a": platt_a, "b": platt_b},
        "input_encoding": "uint8_to_float32_div_255",
        "n_samples": len(records),
        "samples": records,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(ref_json, f, indent=2)

    # Write C/C++ header for ESP32-S3 Flash (PROGMEM)
    lines = [
        "#ifndef STATIC_PARITY_TENSORS_H",
        "#define STATIC_PARITY_TENSORS_H",
        "// Auto-generated by tools/gen_static_parity_header.py — DO NOT EDIT BY HAND.",
        f"// Model: {manifest['model']['id']} ({len(raw_bytes)} bytes)",
        f"// SHA-256: {model_sha256}",
        f"// Runtime: {runtime_name} | Input: uint8 / 255.0f -> float32 [1,64,129,1]",
        "#include <stdint.h>",
        "#ifdef ARDUINO",
        "#include <pgmspace.h>",
        "#else",
        "#ifndef PROGMEM",
        "#define PROGMEM",
        "#endif",
        "#endif",
        "",
        f'#define PARITY_MODEL_SHA256 "{model_sha256}"',
        f"#define PARITY_MODEL_BYTES  {len(raw_bytes)}u",
        f"#define PARITY_N_SAMPLES    {len(records)}",
        "#define PARITY_TENSOR_LEN   (64 * 129)",
        "",
        "typedef struct {",
        "    const char *label;",
        "    int true_class;",
        "    float ref_sm[3];",
        "    float ref_raw_wz;",
        "    float ref_cal_wz;",
        "    float ref_fused[3];",
        "    int ref_argmax;",
        "} parity_ref_t;",
        "",
        "static const parity_ref_t PARITY_REFS[PARITY_N_SAMPLES] = {",
    ]
    for r in records:
        lbl = f"{r['class_name']}_{r['source']}_{r['patient']}"
        sm = r["ref_softmax"]
        fu = r["ref_fused_prob"]
        lines.append(
            f'    {{"{lbl}", {r["true_class"]}, '
            f'{{{sm[0]:.7f}f, {sm[1]:.7f}f, {sm[2]:.7f}f}}, '
            f'{r["ref_raw_wheeze"]:.7f}f, {r["ref_cal_wheeze"]:.7f}f, '
            f'{{{fu[0]:.7f}f, {fu[1]:.7f}f, {fu[2]:.7f}f}}, {r["ref_argmax"]}}},'
        )
    lines.append("};")
    lines.append("")
    lines.append("static const uint8_t PARITY_INPUTS_U8[PARITY_N_SAMPLES][PARITY_TENSOR_LEN] PROGMEM = {")
    for s in samples:
        flat = s["u8"].reshape(-1)
        lines.append("  {")
        for off in range(0, len(flat), 24):
            chunk = ",".join(str(int(v)) for v in flat[off:off + 24])
            lines.append(f"    {chunk},")
        lines.append("  },")
    lines.append("};")
    lines.append("")
    lines.append("#endif  // STATIC_PARITY_TENSORS_H")
    lines.append("")

    with open(OUT_HDR, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"Generated {OUT_HDR} ({os.path.getsize(OUT_HDR):,} bytes)")
    print(f"Generated {OUT_JSON} ({len(records)} samples, runtime={runtime_name})")
    for r in records:
        print(
            f"  [{r['id']}] {r['class_name']:6s} ({r['source']:8s}/{r['patient']}) "
            f"raw_wz={r['ref_raw_wheeze']:.4f} cal_wz={r['ref_cal_wheeze']:.4f} "
            f"sm={[round(x, 4) for x in r['ref_softmax']]} argmax={r['ref_argmax']}"
        )


if __name__ == "__main__":
    main()
