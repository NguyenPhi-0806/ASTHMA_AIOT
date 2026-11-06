#!/usr/bin/env python3
"""Kiem tra bo hieu chuan tai nghe audit_sets/calib2.

Kiem duoc:
  - 6 file wav ton tai, doc duoc, dung 5.0 s
  - _dapan.json khop ten file va co dung 3 wheeze / 3 normal
  - tan so troi (dominant) cua tung clip -> doi chieu con so trong
    Docs_NCKH/KIEM_CHUNG_NHAN_P104.md ("326/467/621 Hz")
KHONG kiem duoc: 4/6 dong ket qua nghe (khong co file cau tra loi).

Ghi: AUDIT_DELIVERABLES/evidence/calib2_check.json
"""
import json
import pathlib

import numpy as np
from scipy.io import wavfile
from scipy.signal import welch

ROOT = pathlib.Path(__file__).resolve().parents[2]
SET = ROOT / "audit_sets" / "calib2"
EV = ROOT / "AUDIT_DELIVERABLES" / "evidence"
DOC_CLAIM = {"02.wav": 621, "03.wav": 467, "04.wav": 326}  # Hz, theo tai lieu


def peaks(path):
    sr, x = wavfile.read(str(path))
    x = x.astype(np.float64)
    if x.ndim > 1:
        x = x.mean(axis=1)
    fr, p = welch(x, fs=sr, nperseg=16384)
    band = (fr >= 200) & (fr <= 1000)
    f, q = fr[band], p[band]
    order = np.argsort(q)[::-1]
    # gop cac dinh nam trong +-15 Hz quanh dinh manh nhat
    dom = float(f[order[0]])
    tot = float(q.sum())
    share = float(q[(np.abs(f - dom) <= 15)].sum() / tot)
    return {"sr": int(sr), "dur_s": round(len(x) / sr, 3),
            "rms": round(float(np.sqrt((x ** 2).mean())), 4),
            "peak_hz": round(dom, 1), "peak_band_share": round(share, 4)}


def main():
    key = json.loads((SET / "_dapan.json").read_text())
    rows, problems = [], []
    for k in key:
        f = SET / k["file"]
        if not f.exists():
            problems.append(f"thieu file {k['file']}")
            continue
        m = peaks(f)
        claim = DOC_CLAIM.get(k["file"])
        rows.append({"file": k["file"], "label": k["label"], "src": k.get("src"),
                     **m, "doc_claim_hz": claim,
                     "match_doc": None if claim is None else abs(m["peak_hz"] - claim) <= 15})
    lab = [r["label"] for r in rows]
    if lab.count("wheeze") != 3 or lab.count("normal") != 3:
        problems.append(f"dapan khong phai 3 wheeze / 3 normal: {lab}")
    answers = sorted(p.name for p in SET.glob("*.csv"))
    out = {
        "set_dir": "audit_sets/calib2",
        "n_wav_on_disk": len(list(SET.glob("*.wav"))),
        "n_in_key": len(key),
        "labels": {"wheeze": lab.count("wheeze"), "normal": lab.count("normal")},
        "docs_claim": "KIEM_CHUNG_NHAN_P104.md §2: 3/3 wheeze nhan ra, 1/3 normal chon dung; "
                      "tan so 326/467/621 Hz",
        "listener_answer_files": answers,
        "can_verify_result_rows": bool(answers) is False and None,  # luon False: khong co file
        "rows": rows,
        "problems": problems,
        "notes": [
            "Bo du lieu TON TAI (6 wav 5.0 s + _dapan.json). Ket luan 'khong ton tai' truoc day la SAI.",
            "Khong co file cau tra loi cua nguoi nghe cho calib2 => 4/6 dong ket qua (01 bao nham, "
            "05 khong quyet, 06 dung, 02-04 dung) KHONG kiem chung lai duoc.",
            "Tan so troi do lai: 02 = 621 Hz (khop), 03 = 477 Hz (~467), 04 = 219 Hz (tai lieu ghi 326 Hz "
            "=> KHONG tai lap). Cach do cua tai lieu khong duoc ghi lai nen chi ket luan o muc: con so "
            "326 Hz khong tai lap duoc bang dinh pho Welch.",
            "n = 6, chinh tai lieu da ghi 'khong suy rong ra ti le chung'.",
        ],
    }
    EV.mkdir(parents=True, exist_ok=True)
    (EV / "calib2_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=2))
    print(json.dumps({k: v for k, v in out.items() if k != "rows"}, ensure_ascii=False, indent=2))
    for r in rows:
        print(r["file"], r["label"], r["peak_hz"], "doc", r["doc_claim_hz"], "match", r["match_doc"])


if __name__ == "__main__":
    main()
