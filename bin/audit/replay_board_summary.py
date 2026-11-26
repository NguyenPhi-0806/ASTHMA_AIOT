"""Gói bằng chứng của các lần replay qua loa (không phải test độ nhạy model).

Đọc bin/replay_results_*.csv → AUDIT_DELIVERABLES/evidence/replay_board_summary.json,
kèm cảnh báo rằng đây là phép đo CHUỖI ÂM HỌC (loa → không khí → mic), không phải
một phép đo recall của mô hình.
"""
from __future__ import annotations

import csv
import glob
import json
import os
import statistics

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))


def num(v, f=float):
    try:
        return f(v)
    except (TypeError, ValueError):
        return None


def summarize(path):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        for k in ("q", "p_wheeze", "p_normal", "p_cough", "pcm_rms", "pcm_peak", "lat_ms", "n_ge_alert", "n_ge_confirm", "n_q_rows"):
            r[k] = num(r.get(k), int if k in ("q", "pcm_peak", "n_ge_alert", "n_ge_confirm", "n_q_rows") else float)
    pw = [r["p_wheeze"] for r in rows if r["p_wheeze"] is not None]
    clip = [r for r in rows if (r["pcm_peak"] or 0) >= 32700]
    return {
        "file": os.path.relpath(path, ROOT),
        "n_clips": len(rows),
        "n_skipped": sum(1 for r in rows if str(r.get("_skip", "")).lower() == "true"),
        "n_flagged_too_quiet": sum(1 for r in rows if str(r.get("_too_quiet", "")).lower() == "true"),
        "n_events_non_none": sum(1 for r in rows if r.get("ev") not in (None, "NONE", "")),
        "n_pw_ge_alert": sum(1 for r in rows if (r.get("n_ge_alert") or 0) > 0),
        "n_pw_ge_confirm": sum(1 for r in rows if (r.get("n_ge_confirm") or 0) > 0),
        "p_wheeze_min": min(pw) if pw else None,
        "p_wheeze_median": round(statistics.median(pw), 4) if pw else None,
        "p_wheeze_max": max(pw) if pw else None,
        "p_wheeze_max_patient": max((r for r in rows if r["p_wheeze"] is not None),
                                    key=lambda r: r["p_wheeze"], default={}).get("patient"),
        "n_captured_at_clipping_level": len(clip),
        "pcm_peak_max": max((r["pcm_peak"] or 0) for r in rows) if rows else None,
        "quality_codes": {str(k): sum(1 for r in rows if r["q"] == k)
                          for k in sorted({r["q"] for r in rows if r["q"] is not None})},
    }


def main():
    out = {"warning": ("Replay qua loa KHONG do duoc recall cua mo hinh. Do la phep do chuoi "
                       "am hoc loa->khong khi->mic. Du lieu nay chi duoc dung de noi 'duong "
                       "loa->mic khong truyen duoc wheeze o muc am luong da thu'."),
           "runs": []}
    for p in sorted(glob.glob(os.path.join(ROOT, "bin", "replay_results_*.csv"))):
        out["runs"].append(summarize(p))
    dst = os.path.join(ROOT, "AUDIT_DELIVERABLES", "evidence", "replay_board_summary.json")
    json.dump(out, open(dst, "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
