#!/usr/bin/env python3
"""Tier-3 Live-Mic Noise & Hard-Negative Stress Evaluation on ESP32-S3 (/dev/ttyACM0).

Mirror quy trinh kiem thu 6 nhom nhieu thuc te (speech, tv_podcast, fan, knock,
clap, room_noise) thu truc tiep qua INMP441 tren mach ESP32-S3 dang chay ban chot
v15_qfriendly QAT INT8 (da va FC per-channel + gate 3 nhanh).

Cach dung:
  1) Do truc tiep moi truong / giong noi that (nguoi noi / mo TV / bat quat / go ban):
       python3 tools/eval_tier3_noise.py --scenario speech --checks 5
       python3 tools/eval_tier3_noise.py --scenario fan --checks 5
       python3 tools/eval_tier3_noise.py --scenario tv_podcast --checks 5
       python3 tools/eval_tier3_noise.py --scenario knock --checks 5
  2) Do phat WAV qua loa (aplay) dong thoi bam CHECK:
       python3 tools/eval_tier3_noise.py --scenario speech_wav --wav my_speech.wav --checks 5
  3) Xem tong hop toan bo cac nhom da do:
       python3 tools/eval_tier3_noise.py --summary

Moi lan chay tu dong gop vao Defense_Package/tier3_noise_stress_eval.json (theo session_id).
"""
import argparse
import datetime
import json
import os
import re
import statistics
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))

DEFAULT_OUT = os.path.join(ROOT, "Defense_Package", "tier3_noise_stress_eval.json")
RE_BAD_REASON = re.compile(r"\[AI\]\s+EV=BAD_AUDIO\s+REASON=(\w+)")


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


def _load_db(path):
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            pass
    return {
        "schema_version": 1,
        "firmware": "esp32dev (v15_qfriendly QAT INT8 + per-channel FC + 3-branch gate)",
        "sessions": [],
        "by_scenario": {},
    }


def _recompute_summary(db):
    grouped = {}
    for sess in db["sessions"]:
        sc = sess["scenario"]
        g = grouped.setdefault(sc, {
            "n_sessions": 0, "n_checks": 0, "n_windows": 0,
            "event_counts": {}, "bad_audio_reasons": {},
            "false_wheeze_alerts": 0, "p_wheeze_vals": [], "rms_hot_vals": [],
        })
        g["n_sessions"] += 1
        for t in sess["trials"]:
            g["n_checks"] += 1
            g["n_windows"] += 3
            ev = t["event"]
            g["event_counts"][ev] = g["event_counts"].get(ev, 0) + 1
            if ev in ("WHEEZE", "SUSPECTED"):
                g["false_wheeze_alerts"] += 1
            if t.get("bad_reason"):
                r = t["bad_reason"]
                g["bad_audio_reasons"][r] = g["bad_audio_reasons"].get(r, 0) + 1
            if t.get("p_wheeze") is not None and t["p_wheeze"] >= 0:
                g["p_wheeze_vals"].append(t["p_wheeze"])
            if t.get("rms_hot") is not None and t["rms_hot"] >= 0:
                g["rms_hot_vals"].append(t["rms_hot"])

    summary = {}
    for sc, g in sorted(grouped.items()):
        n = max(g["n_checks"], 1)
        summary[sc] = {
            "n_sessions": g["n_sessions"],
            "n_checks": g["n_checks"],
            "n_windows": g["n_windows"],
            "event_counts": g["event_counts"],
            "bad_audio_reasons": g["bad_audio_reasons"],
            "false_wheeze_alerts": g["false_wheeze_alerts"],
            "false_wheeze_rate": round(g["false_wheeze_alerts"] / n, 4),
            "p_wheeze_platt": _stats(g["p_wheeze_vals"]),
            "rms_hot": _stats(g["rms_hot_vals"]),
        }
    db["by_scenario"] = summary
    db["updated_at"] = datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def print_summary(db):
    print("\n=== Tier-3 Live-Mic Noise Stress Summary ===")
    if not db.get("by_scenario"):
        print("  (Chua co du lieu stress nao)")
        return
    print(f"{'Scenario':16s} | {'Sess':>4s} | {'Chk':>4s} | {'FPR_WZ':>7s} | {'p_wz mean(max)':>16s} | {'Events'}")
    print("-" * 82)
    for sc, s in db["by_scenario"].items():
        pw = s["p_wheeze_platt"]
        pw_str = f"{pw['mean']*100:.2f}% ({pw['max']*100:.2f}%)" if pw else "-"
        print(f"{sc:16s} | {s['n_sessions']:4d} | {s['n_checks']:4d} | {s['false_wheeze_rate']*100:6.1f}% | {pw_str:>16s} | {s['event_counts']}")


def run_check_with_reason(ser, idx, wav_path=None, timeout_sec=22.0):
    from eval_tier3_hardware import RE_AI, RE_TIM, RE_GW_Q, RE_GW_MEL, RE_GW_P

    player = None
    if wav_path:
        player = subprocess.Popen(
            ["aplay", "-q", wav_path],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
    try:
        ser.reset_input_buffer()
        ser.write(b"check\n")
        t0 = time.time()
        ev = "TIMEOUT"
        lat_ms, blk_ms, bad_reason = -1, -1, None
        while time.time() - t0 < timeout_sec:
            line = ser.readline().decode("utf-8", errors="replace").strip()
            if not line:
                continue
            mb = RE_BAD_REASON.search(line)
            if mb:
                ev = "BAD_AUDIO"
                bad_reason = mb.group(1)
            ma = RE_AI.search(line)
            if ma:
                ev = ma.group(1)
                lat_ms = int(ma.group(4))
            mt = RE_TIM.search(line)
            if mt:
                blk_ms = int(mt.group(1))
                if ev == "TIMEOUT":
                    ev = mt.group(2)
                break
            if ev == "BAD_AUDIO" and bad_reason is not None:
                break
    finally:
        if player is not None and player.poll() is None:
            player.terminate()
            try:
                player.wait(timeout=2.0)
            except Exception:
                player.kill()

    # Query gatewhy
    time.sleep(0.15)
    ser.reset_input_buffer()
    ser.write(b"gatewhy\n")
    t1 = time.time()
    rms_hot, p_wz, p_nm, p_cg = -1.0, -1.0, -1.0, -1.0
    while time.time() - t1 < 3.5:
        line = ser.readline().decode("utf-8", errors="replace").strip()
        if not line:
            continue
        mq = RE_GW_Q.search(line)
        if mq:
            rms_hot = float(mq.group(3))
        mp = RE_GW_P.search(line)
        if mp:
            p_nm = float(mp.group(1))
            p_cg = float(mp.group(2))
            p_wz = float(mp.group(3))
            break

    return {
        "trial": idx,
        "event": ev,
        "bad_reason": bad_reason,
        "lat_ms": lat_ms,
        "blk_cham_ms": blk_ms,
        "rms_hot": rms_hot,
        "p_normal": p_nm,
        "p_cough": p_cg,
        "p_wheeze": p_wz,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="/dev/ttyACM0")
    ap.add_argument("--baud", type=int, default=115200)
    ap.add_argument("--scenario", default="room_noise",
                    help="e.g. room_noise, speech, tv_podcast, fan, knock, clap")
    ap.add_argument("--session-id", default=None)
    ap.add_argument("--checks", type=int, default=5)
    ap.add_argument("--wav", default=None, help="Optional WAV to play via aplay during each CHECK")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--summary", action="store_true")
    args = ap.parse_args()

    db = _load_db(args.out)
    if args.summary:
        print_summary(db)
        return 0

    import serial
    from eval_tier3_hardware import ensure_quiet_mode

    sid = args.session_id or f"{args.scenario}_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    ser = serial.Serial(args.port, args.baud, timeout=0.4)
    time.sleep(0.4)
    ensure_quiet_mode(ser, quiet=True)

    print(f"=== Tier-3 Stress Scenario='{args.scenario}' session='{sid}' ({args.checks} CHECKs) ===", flush=True)
    trials = []
    for i in range(1, args.checks + 1):
        rec = run_check_with_reason(ser, i, wav_path=args.wav)
        trials.append(rec)
        extra = f" reason={rec['bad_reason']}" if rec["bad_reason"] else ""
        print(
            f"  [{i:2d}/{args.checks}] EV={rec['event']:10s}{extra} "
            f"Lat={rec['lat_ms']:3d}ms blk={rec['blk_cham_ms']:4d}ms "
            f"p_wz={rec['p_wheeze']:.3f} rms_hot={rec['rms_hot']:.4f}",
            flush=True,
        )
        time.sleep(0.4)

    ensure_quiet_mode(ser, quiet=False)
    ser.close()

    db["sessions"].append({
        "session_id": sid,
        "scenario": args.scenario,
        "recorded_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "wav": os.path.basename(args.wav) if args.wav else None,
        "trials": trials,
    })
    _recompute_summary(db)
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(db, f, indent=2, ensure_ascii=False)
    print_summary(db)
    print(f"\nSaved: {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
