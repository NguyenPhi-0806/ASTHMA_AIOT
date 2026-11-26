#!/usr/bin/env python3
"""Chung minh payload trong Asthma_Model.h == trainV9/asthma_v9_f32.tflite (byte by byte) + CRC32.

Ghi: AUDIT_DELIVERABLES/evidence/model_identity.json
"""
import hashlib
import json
import os
import re
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
H = os.path.join(ROOT, "Train_last/esp32_headers/Asthma_Model.h")
T = os.path.join(ROOT, "trainV9/asthma_v9_f32.tflite")


def payload(path):
    out = bytearray()
    for line in open(path, encoding="utf-8", errors="ignore"):
        m = re.findall(r"0x([0-9a-fA-F]{2})", line)
        if m and "{" in line or (m and len(m) > 2 and not line.lstrip().startswith("#")):
            out += bytes(int(x, 16) for x in m)
    return bytes(out)


def hb(b):
    return {"bytes": len(b), "sha256": hashlib.sha256(b).hexdigest(), "md5": hashlib.md5(b).hexdigest(),
            "crc32": format(zlib.crc32(b) & 0xFFFFFFFF, "08x")}


tfl = open(T, "rb").read()
pay = payload(H)
res = {"header_file": hb(open(H, "rb").read()), "header_payload": hb(pay), "tflite": hb(tfl),
       "payload_equals_tflite": pay == tfl,
       "n_diff_bytes": sum(1 for a, b in zip(pay, tfl) if a != b) + abs(len(pay) - len(tfl))}
print(json.dumps(res, indent=1))
assert res["payload_equals_tflite"], "HEADER PAYLOAD != TFLITE"
json.dump(res, open(os.path.join(ROOT, "AUDIT_DELIVERABLES/evidence/model_identity.json"), "w"), indent=1)
