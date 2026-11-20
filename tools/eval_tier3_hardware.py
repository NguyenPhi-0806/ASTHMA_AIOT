#!/usr/bin/env python3
"""Tier-3 Live-Mic Hardware Evaluation tren ESP32-S3 that (/dev/ttyACM0).

Do truc tiep tren chip ESP32-S3 dang chay ban chot v15_qfriendly QAT INT8:
  1. Phase A (Ambient / VAD noise floor): doc stream [MIC] trong --ambient-sec giay,
     thong ke RMS min/median/p95/max, peak, OVR va dem so lan vuot nguong AI_VAD_THRESH (0.035).
  2. Phase B (Live CHECK + GATEWHY): chay --checks luot CHECK lien tiep (moi luot 10s
     thu am that INMP441 -> 3 cua so truot 5s = 3*N luot suy luan), ghi nhan:
     - Ty le bao dong gia (FPR WHEEZE / SUSPECTED) trong phong yen tinh
     - Phan bo xac suat Platt (p_normal, p_cough, p_wheeze) & chat luong am thanh (rms_hot, floored%)
     - Do tre suy luan Lat (mean +/- std, min, max), blk_cham (mean +/- std), ARENA bytes.
  3. (Tuy chon) --replay <dir>: phat clip wav bang paplay/aplay dong thoi bam CHECK de do recall qua loa.

Luu ket qua JSON tai Defense_Package/tier3_hardware_eval.json.
"""
import argparse
import datetime
import json
import os
import re
import statistics
import subprocess
import time
import serial

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_OUT = os.path.join(ROOT, "Defense_Package", "tier3_hardware_eval.json")

RE_MIC = re.compile(r"\[MIC\]\s+RMS=([\d.]+)\s+PEAK=(\d+)\s+OVR=(\d+)\s+RATE=(\d+).*?\(VAD>=([\d.]+)\)")
RE_AI = re.compile(r"\[AI\]\s+EV=(\w+)\s+CONF=([\d.]+)%\s+\S+\s+Pwr=([\d.]+)\s+Lat=(\d+)ms\s+ARENA=(\d+)\s+Q=(\d+)\s+D=(\d+)")
RE_TIM = re.compile(r"\[TIM\]\s+blk_cham=(\d+)ms\s+ev=(\w+)")
RE_GW_Q = re.compile(r"\[GATEWHY\]\s+q=(\d+)\s+peak=(\d+)\s+rms_hot=([\d.]+)\s+\(min\s+([\d.]+)\)\s+voice=([\d.]+)%\s+gap=([\d.]+)s")
RE_GW_MEL = re.compile(r"\[GATEWHY\]\s+mel:\s+min=([-\d.]+)\s+max=([-\d.]+)\s+floored=([\d.]+)%")
RE_GW_P = re.compile(r"\[GATEWHY\]\s+p:\s+normal=([\d.]+)\s+cough=([\d.]+)\s+wheeze=([\d.]+)")


def _stats(vals):
    if not vals:
        return None
    s = sorted(vals)
    n = len(s)
    p95 = s[min(n - 1, int(round(0.95 * (n - 1))))]
    return {
        "n": n,
        "min": round(float(s[0]), 5),
        "median": round(float(statistics.median(s)), 5),
        "mean": round(float(statistics.mean(s)), 5),
        "std": round(float(statistics.stdev(s)), 5) if n > 1 else 0.0,
        "p95": round(float(p95), 5),
        "max": round(float(s[-1]), 5),
    }


def ensure_quiet_mode(ser, quiet=True):
    """Dat trang thai quietserial mong muon bang cach doc phan hoi [CMD]."""
    ser.reset_input_buffer()
    ser.write(b"quietserial\n")
    t0 = time.time()
    want_token = "TAT" if quiet else "BAT"
    got_line = ""
    while time.time() - t0 < 1.5:
        line = ser.readline().decode("utf-8", errors="replace").strip()
        if "[CMD] log nen" in line:
            got_line = line
            break
    if want_token not in got_line:
        ser.write(b"quietserial\n")
        t1 = time.time()
        while time.time() - t1 < 1.5:
            line = ser.readline().decode("utf-8", errors="replace").strip()
            if "[CMD] log nen" in line:
                got_line = line
                break
    return got_line


def run_ambient_phase(ser, duration_sec):
    print(f"=== Phase A: Live Ambient MIC / VAD Noise Floor ({duration_sec}s) ===", flush=True)
    ensure_quiet_mode(ser, quiet=False)
    rms_vals, peak_vals, ovr_vals = [], [], []
    vad_thresh = 0.035
    t0 = time.time()
    while time.time() - t0 < duration_sec:
        line = ser.readline().decode("utf-8", errors="replace").strip()
        m = RE_MIC.search(line)
        if m:
            rms_vals.append(float(m.group(1)))
            peak_vals.append(int(m.group(2)))
            ovr_vals.append(int(m.group(3)))
            vad_thresh = float(m.group(5))
    n_exceed = sum(1 for r in rms_vals if r >= vad_thresh)
    res = {
        "duration_sec": duration_sec,
        "vad_thresh_firmware": vad_thresh,
        "rms": _stats(rms_vals),
        "peak": _stats(peak_vals),
        "total_overruns": int(sum(ovr_vals)),
        "n_exceed_vad_thresh": int(n_exceed),
        "false_vad_rate": round(n_exceed / max(len(rms_vals), 1), 4),
    }
    print(f"  Ambient samples={len(rms_vals)} | RMS={res['rms']} | OVR={res['total_overruns']} | exceed_VAD={n_exceed}", flush=True)
    return res


def run_one_check(ser, idx, timeout_sec=24.0):
    ser.reset_input_buffer()
    ser.write(b"check\n")
    t0 = time.time()
    rec = {"trial": idx, "ai": None, "tim": None, "gatewhy": {}}
    while time.time() - t0 < timeout_sec:
        line = ser.readline().decode("utf-8", errors="replace").strip()
        if not line:
            continue
        m_ai = RE_AI.search(line)
        if m_ai:
            rec["ai"] = {
                "event": m_ai.group(1),
                "conf_pct": float(m_ai.group(2)),
                "pwr": float(m_ai.group(3)),
                "lat_ms": int(m_ai.group(4)),
                "arena_bytes": int(m_ai.group(5)),
                "q_depth": int(m_ai.group(6)),
                "drops": int(m_ai.group(7)),
            }
        m_tim = RE_TIM.search(line)
        if m_tim:
            rec["tim"] = {"blk_cham_ms": int(m_tim.group(1)), "event": m_tim.group(2)}
            break
    # Run gatewhy immediately after check
    time.sleep(0.2)
    ser.reset_input_buffer()
    ser.write(b"gatewhy\n")
    t1 = time.time()
    while time.time() - t1 < 4.0:
        line = ser.readline().decode("utf-8", errors="replace").strip()
        if not line:
            continue
        mq = RE_GW_Q.search(line)
        if mq:
            rec["gatewhy"]["q"] = int(mq.group(1))
            rec["gatewhy"]["peak"] = int(mq.group(2))
            rec["gatewhy"]["rms_hot"] = float(mq.group(3))
            rec["gatewhy"]["q_min_rms"] = float(mq.group(4))
            rec["gatewhy"]["voice_pct"] = float(mq.group(5))
            rec["gatewhy"]["gap_sec"] = float(mq.group(6))
        mm = RE_GW_MEL.search(line)
        if mm:
            rec["gatewhy"]["mel_min_db"] = float(mm.group(1))
            rec["gatewhy"]["mel_max_db"] = float(mm.group(2))
            rec["gatewhy"]["floored_pct"] = float(mm.group(3))
        mp = RE_GW_P.search(line)
        if mp:
            rec["gatewhy"]["p_normal"] = float(mp.group(1))
            rec["gatewhy"]["p_cough"] = float(mp.group(2))
            rec["gatewhy"]["p_wheeze"] = float(mp.group(3))
            break
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--ambient-sec", type=int, default=20)
    ap.add_argument("--checks", type=int, default=8)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()

    ser = serial.Serial(args.port, args.baud, timeout=0.4)
    time.sleep(0.5)

    ambient = run_ambient_phase(ser, args.ambient_sec)

    print(f"=== Phase B: {args.checks} Live CHECK + GATEWHY cycles (3*{args.checks} AI windows) ===", flush=True)
    ensure_quiet_mode(ser, quiet=True)
    trials = []
    for i in range(1, args.checks + 1):
        r = run_one_check(ser, i)
        trials.append(r)
        ev = r["ai"]["event"] if r["ai"] else (r["tim"]["event"] if r["tim"] else "TIMEOUT")
        lat = r["ai"]["lat_ms"] if r["ai"] else -1
        blk = r["tim"]["blk_cham_ms"] if r["tim"] else -1
        pw = r["gatewhy"].get("p_wheeze", -1.0)
        rh = r["gatewhy"].get("rms_hot", -1.0)
        print(f"  [Trial {i:2d}/{args.checks}] EV={ev:10s} Lat={lat:3d}ms blk={blk:4d}ms p_wz={pw:.3f} rms_hot={rh:.4f}", flush=True)
        time.sleep(0.5)

    # Restore quietserial OFF? Leave quietserial OFF so manual serial monitor sees live [MIC]
    ensure_quiet_mode(ser, quiet=False)
    ser.close()

    ev_counts = {}
    lats, blks, arenas, p_wz, p_nm, p_cg, rms_hots, flooreds = [], [], [], [], [], [], [], []
    n_false_wz = 0
    for r in trials:
        ev = r["ai"]["event"] if r["ai"] else (r["tim"]["event"] if r["tim"] else "TIMEOUT")
        ev_counts[ev] = ev_counts.get(ev, 0) + 1
        if ev in ("WHEEZE", "SUSPECTED"):
            n_false_wz += 1
        if r["ai"]:
            lats.append(r["ai"]["lat_ms"])
            arenas.append(r["ai"]["arena_bytes"])
        if r["tim"]:
            blks.append(r["tim"]["blk_cham_ms"])
        gw = r["gatewhy"]
        if "p_wheeze" in gw:
            p_wz.append(gw["p_wheeze"])
            p_nm.append(gw["p_normal"])
            p_cg.append(gw["p_cough"])
        if "rms_hot" in gw:
            rms_hots.append(gw["rms_hot"])
        if "floored_pct" in gw:
            flooreds.append(gw["floored_pct"])

    out = {
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "port": args.port,
        "firmware_env": "esp32dev (v15_qfriendly QAT INT8 + ESP-NN S3 SIMD)",
        "ambient_vad_eval": ambient,
        "live_check_summary": {
            "n_checks": args.checks,
            "n_ai_windows": args.checks * 3,
            "event_counts": ev_counts,
            "false_wheeze_alerts": n_false_wz,
            "false_wheeze_rate": round(n_false_wz / max(args.checks, 1), 4),
            "lat_ms": _stats(lats),
            "blk_cham_ms": _stats(blks),
            "arena_bytes": sorted(set(arenas)),
            "p_normal": _stats(p_nm),
            "p_cough": _stats(p_cg),
            "p_wheeze_platt": _stats(p_wz),
            "rms_hot": _stats(rms_hots),
            "floored_pct": _stats(flooreds),
        },
        "trials": trials,
    }
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)
    print(f"\nSaved Tier-3 hardware eval: {args.out}", flush=True)
    print(json.dumps(out["live_check_summary"], indent=2, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
