#!/usr/bin/env python3
"""Tinh xac suat cho MOI cua so trong trainV9/features.npz bang chinh model v9.

Ghi: AUDIT_DELIVERABLES/evidence/probs.npz voi cac key
    pw  : sigmoid tho cua dau wheeze (output [1,1])
    pc  : Platt(pw), dung dung A/B trong Train_last/esp32_headers/ai_config.h
    P3  : softmax 3 lop (output [1,3]), thu tu [normal, cough, wheeze]
    y   : nhan goc (0 normal, 1 cough, 2 wheeze)
    split, source, patient
Chay: /home/nht/.venv-ai/bin/python bin/audit/probs.py
"""
import os

import numpy as np
from ai_edge_litert.interpreter import Interpreter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "AUDIT_DELIVERABLES/evidence/probs.npz")
A, B = 0.7010284662246704, 0.23787225782871246

d = np.load(os.path.join(ROOT, "trainV9/features.npz"), allow_pickle=True)
X, y, split, src, patient = d["X"], d["y"], d["split"], d["source"], d["patient"]
it = Interpreter(model_path=os.path.join(ROOT, "trainV9/asthma_v9_f32.tflite"))
it.allocate_tensors()
inp = it.get_input_details()[0]
outs = it.get_output_details()
o1 = next(o for o in outs if o["shape"][-1] == 1)
o3 = next(o for o in outs if o["shape"][-1] == 3)
pw = np.zeros(len(y), np.float32)
P3 = np.zeros((len(y), 3), np.float32)
for i in range(len(y)):
    it.set_tensor(inp["index"], X[i][None, ..., None].astype(np.float32))
    it.invoke()
    pw[i] = float(it.get_tensor(o1["index"]).ravel()[0])
    P3[i] = it.get_tensor(o3["index"]).ravel()
z = np.log(np.clip(pw, 1e-6, 1 - 1e-6) / (1 - np.clip(pw, 1e-6, 1 - 1e-6)))
pc = 1 / (1 + np.exp(-(A * z + B)))
np.savez(OUT, pw=pw, pc=pc, P3=P3, y=y, split=split, source=src, patient=patient)
print("done", pw.shape, "->", OUT)
