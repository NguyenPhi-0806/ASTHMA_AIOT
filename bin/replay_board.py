"""Replay 40 clip wheeze ICBHI qua pipeline C++ thật trên board (qua ESP32).

Đây là script "THÍ NGHIỆM 1" trong Docs_NCKH/DOI_CHIEU_RA_SOAT_M00136_VS_REPO.md §D bước 4.

Khác với bin/audit_replay_infer.py (chạy Python + tflite trên PC), script này:
  1. Phát clip qua LOAĐIỆN THOẠI/loa ngoài (hoặc loa bluetooth) đặt cách INMP441
     20 / 50 / 100 cm (tùy cẩu hình).
  2. Trên board bấm CHECK (hoặc gửi lệnh serial "check") để board tự thu bằng INMP441,
     tự chạy DSP C++ và TFLM thật.
  3. Đọc serial, bắt các dòng "[AI] EV=... CONF=... Pwr=... Lat=... ARENA=... Q=..."
     để lấy kết quả THẬT của firmware, không phải của PC.
  4. Ghi 3 cột tách biệt:
       - q: AI_Q_OK / AI_Q_TOO_QUIET / AI_Q_CLIPPING / AI_Q_RUMBLE / AI_Q_NOISE
       - p_wheeze: xác suất trung vị (sau Platt, thang của T_ALERT/T_CONFIRM)
       - ev: NONE/NORMAL/COUGH/SUSPECTED_WHEEZE/WHEEZE/UNCERTAIN/BAD_AUDIO
     Điểm mấu chốt: "không tới được AI" (q != OK) là lỗi riêng, KHÔNG cộng vào recall.
     Recall thật = (số clip có ev == WHEEZE) / (số clip có q == OK).

NGƯỠNG ĐỌC TỪ ai_config.h, không hard-code: board boot in ra dòng
    "ASTHMA AIoT - Patient Node v3.1 (model 104124 bytes, Platt 0.7010/0.2379, ..."
    "[TFLM] OK: model 104124 bytes, arena ... bytes"
Script so khớp với kỳ vọng và cảnh báo nếu lệch.

Cách chạy:
    python3 bin/replay_board.py --port /dev/ttyACM0 --dist 50 --out replay_results_D50.csv

Firmware cần HỖ TRỢ: bấm CHECK (BTN_CHECK=GPIO4) hoặc gửi "check\\n" qua Serial.
Nếu firmware chưa có lệnh serial "check", script sẽ in hướng dẫn bấm nút.
"""
import argparse
import csv
import glob
import json
import os
import re
import subprocess
import sys
import time

ROOT = "/home/nht/Downloads/AI_Train"
REPLAY_DIR = os.path.join(ROOT, "replay_clips")
PAT_TRUSTED = {103, 104, 106, 107, 112, 114, 116, 117, 118}  # cập nhật sau khi audit
KEEP_SUSPECT = {110, 151}
PAT_NOISY = set()  # rms_band thấp: <0.02 → cảnh báo VAD
COOLDOWN_SEC = {"WHEEZE": 30, "SUSPECTED_WHEEZE": 15}  # khop ai_config.h AI_COOLDOWN_SEC / _SUSPECT_SEC


def load_manifest():
    p = os.path.join(REPLAY_DIR, "manifest.csv")
    with open(p, newline="") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        r["patient"] = int(r["patient"])
        r["rms_band"] = float(r["rms_band"])
        r["_skip"] = r["patient"] in KEEP_SUSPECT
        r["_too_quiet"] = r["rms_band"] < 0.02
    return rows


def parse_serial_line(line):
    """Bắt [AI] EV=NORMAL CONF=97.2% BT Pwr=0.003 Lat=1620ms ARENA=1341152 Q=0 D=0"""
    m_ev = re.search(r"\[AI\] EV=(\w+).*?Pwr=([\d.]+).*?Lat=(\d+)ms.*?ARENA=(\d+).*?Q=(-?\d+)", line)
    if m_ev:
        return {
            "ev": m_ev.group(1),
            "p_wheeze": float(m_ev.group(2)),
            "lat_ms": int(m_ev.group(3)),
            "arena": int(m_ev.group(4)),
            "q": int(m_ev.group(5)),
        }
    m_boot = re.search(r"ASTHMA AIoT - Patient Node v([\d.]+) \(Platt ([\d.]+)/([\d.]+), T_ALERT ([\d.]+) T_CONFIRM ([\d.]+)\)", line)
    if m_boot:
        return {"boot": {
            "fw_version": m_boot.group(1),
            "platt_a": float(m_boot.group(2)),
            "platt_b": float(m_boot.group(3)),
            "t_alert": float(m_boot.group(4)),
            "t_confirm": float(m_boot.group(5)),
        }}
    m_tflm = re.search(r"\[TFLM\] OK: model (\d+) bytes crc32=([0-9a-f]{8}) arena (\d+) bytes", line)
    if m_tflm:
        return {"tflm_ok": {"model_bytes": int(m_tflm.group(1)),
                            "crc32": m_tflm.group(2), "arena": int(m_tflm.group(3))}}
    m_gate = re.search(r"\[GATEWHY\] Q=(\d+)", line)
    if m_gate:
        return {"gate": int(m_gate.group(1))}
    return None


MANIFEST = os.path.join(ROOT, "docs", "release", "model_manifest.json")

def load_expected():
    """Đọc kỳ vọng từ model_manifest.json — KHÔNG hard-code số trong script."""
    with open(MANIFEST, encoding="utf-8") as f:
        m = json.load(f)
    b = m["build"]
    return {
        "model_bytes": b["model_bytes"],
        "model_crc32": b.get("model_crc32"),
        "platt": (b["platt"]["a"], b["platt"]["b"]),
        "t_alert": b["thresholds"]["T_ALERT"],
        "t_confirm": b["thresholds"]["T_CONFIRM"],
    }

def boot_probe(port, wait_s=30.0):
    """Reset board rồi đọc tới hết banner boot (15 s). Trả log dạng list."""
    import serial
    ser = serial.Serial(port, 115200, timeout=1)
    ser.dtr = False
    ser.rts = True
    time.sleep(0.15)
    ser.rts = False
    lines, t0 = [], time.time()
    while time.time() - t0 < wait_s:
        raw = ser.readline()
        if raw:
            ln = raw.decode("utf-8", "ignore").strip()
            if ln:
                lines.append(ln)
    ser.close()
    return lines

def check_boot(serial_lines):
    """So boot log với manifest: model bytes, crc32, Platt, ngưỡng."""
    exp = load_expected()
    joined = "\n".join(serial_lines)
    m = re.search(r"\[TFLM\] OK: model (\d+) bytes crc32=([0-9a-f]{8})", joined)
    if not m:
        return False, "KHÔNG thấy [TFLM] OK — board chưa link TFLM thật hoặc boot fail", exp
    n, crc = int(m.group(1)), m.group(2)
    if n != exp["model_bytes"]:
        return False, f"model bytes = {n}, kỳ vọng {exp['model_bytes']} → SAI PHIÊN BẢN", exp
    if exp.get("model_crc32") and crc != exp["model_crc32"]:
        return False, f"crc32 = {crc}, kỳ vọng {exp['model_crc32']} → SAI MODEL", exp
    mb = re.search(r"\(Platt ([\d.]+)/([\d.]+), T_ALERT ([\d.]+) T_CONFIRM ([\d.]+)\)", joined)
    if not mb:
        return False, "KHÔNG thấy banner Platt/T — không xác minh được ngưỡng", exp
    pa, pb, ta, tc = (float(mb.group(i)) for i in range(1, 5))
    if (abs(pa - exp["platt"][0]) > 1e-4 or abs(pb - exp["platt"][1]) > 1e-4 or
            abs(ta - exp["t_alert"]) > 1e-4 or abs(tc - exp["t_confirm"]) > 1e-4):
        return False, (f"Platt/T lệch manifest: board {pa}/{pb} {ta}/{tc} "
                       f"vs manifest {exp['platt']} {exp['t_alert']}/{exp['t_confirm']}"), exp
    return True, f"model {n} B crc32={crc} Platt {pa}/{pb} T {ta}/{tc} — KHỚP manifest", exp


def send_check(port, timeout=45.0, wait_lines=20, pre_release=0.0, on_armed=None):
    """Kích hoạt 1 lần CHECK và đọc kết quả từ Serial.

    Firmware hiện tại (v3.1) KHÔNG có lệnh serial "check" — chỉ có nút vật lý.
    Script này thử gửi lệnh trước; nếu không thấy dòng [AI] EV= sau timeout
    thì in hướng dẫn bấm nút và đọc tiếp.

    Trả về (dict hoặc None, log lí do).
    """
    try:
        import serial
    except ImportError:
        return None, "Thiếu pyserial: pip install pyserial"

    try:
        ser = serial.Serial(port, 115200, timeout=timeout)
    except Exception as e:
        return None, f"Mở cổng thất bại: {e}"

    ser.reset_input_buffer()
    ser.write(b"check\n")
    ser.flush()
    # Cho board vao CHECK_REC roi MOI phat: firmware chuyen state o tick loop ke tiep.
    if on_armed is not None:
        time.sleep(pre_release)
        on_armed()

    # 06/11/2026: firmware in 3 dong "[Q] i=<0..2> CODE=<q> EV=<ev> PW=<p> PN.. PC.."
    # (mot dong moi lan chay) va cuoi cung la "[AI] EV=...". Doc ca 2, lay lan CUOI
    # theo quy tac cua app_state.h (e cua vong lap i=2).
    qrows, result, seen = [], None, []
    t_start = time.time()
    deadline = t_start + timeout
    while time.time() < deadline:
        raw = ser.readline()
        if not raw:
            continue
        line = raw.decode("utf-8", "ignore").strip()
        if not line:
            continue
        seen.append(line)
        m = re.search(r"\[Q\] i=(\d) CODE=(-?\d+) EV=(-?\d+) PW=([\d.]+) PN=([\d.]+) PC=([\d.]+)", line)
        if m:
            qrows.append({"i": int(m.group(1)), "q": int(m.group(2)), "ev_code": int(m.group(3)),
                          "pw": float(m.group(4)), "pn": float(m.group(5)), "pc": float(m.group(6))})
            continue
        if "[AI] EV=" in line:
            result = parse_serial_line(line)
            break
    ser.close()
    if not qrows and result is None:
        return None, {"lines": seen, "reason": "khong thay [Q] hay [AI]"}
    return {"q_rows": qrows, "ai": result}, {"lines": seen}







def pcm_levels(port, timeout=25.0):
    """Đọc PCM 5 s mà board VỪA dùng (lệnh 'dump') và trả (rms, peak) của 0.5 s đầu.

    Mục đích: gán cho mỗi dòng kết quả một chỉ báo nhiễu nền của chính lần đo đó.
    peak > ~25000 trong 0.5 s đầu hầu như luôn là tiếng người trong phòng.
    Thất bại (không có dump) trả (None, None) — KHÔNG bịa số.
    """
    import numpy as np
    try:
        import serial
    except ImportError:
        return None, None
    try:
        ser = serial.Serial(port, 115200, timeout=timeout)
        ser.write(b"dump\n")
        ser.flush()
        buf, t0 = b"", time.time()
        while time.time() - t0 < timeout:
            buf += ser.read(8192)
            if len(buf) > 161000:
                break
        ser.close()
        # Bám mốc header "[DUMP] prob ...\n" rồi đọc đúng 160000 byte.
        # (Truoc day dem newline dau tien -> lech 49 byte neu banner boot chua xong.)
        k = buf.find(b"[DUMP] prob")
        if k < 0:
            return None, None
        nl = buf.find(b"\n", k)
        raw = buf[nl + 1:nl + 1 + 160000]
        if len(raw) < 160000:
            return None, None
        d = np.frombuffer(raw, dtype="<i2")[:80000].astype(np.float64) / 32768.0
        head = d[:8000]
        return round(float(np.sqrt(np.mean(head ** 2))), 4), int(np.max(np.abs(head)) * 32768)
    except Exception:
        return None, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", required=False, default=None,
                    help="Cổng serial của board, vd /dev/ttyACM0")
    ap.add_argument("--dist", type=int, default=50,
                    help="Khoảng cách loa↔mic (cm); 5/10 cm = áp gần để loa nhỏ vẫn đủ mức — chỉ để ghi nhãn file output")
    ap.add_argument("--out", default=None)
    ap.add_argument("--alsa-dev", default="plughw:CARD=PCH,DEV=0",
                    help="Thiết bị ALSA phát ra LOA MÁY (mặc định). Tránh để PipeWire "
                         "route sang tai nghe Bluetooth — khi đó mic INMP441 KHÔNG nghe được "
                         "gì và mọi số đo trở thành 0 wheeze giả.")
    ap.add_argument("--volume", type=int, default=None,
                    help="Ghim âm lượng loa (phần trăm, vd 15) trước mỗi clip. "
                         "Không ghìm thì PipeWire có thể tự nâng và làm ồn/không so sánh được.")
    ap.add_argument("--sink-check", action="store_true",
                    help="Chỉ kiểm tra định tuyến âm thanh rồi thoát")
    ap.add_argument("--manual", action="store_true",
                    help="Không có board: chỉ in danh sách clip và checklist")
    ap.add_argument("--dry-run", action="store_true",
                    help="In manifest đã lọc, không phát/replay")
    args = ap.parse_args()

    clips = load_manifest()
    run = [r for r in clips if not r["_skip"]]
    skip = [r for r in clips if r["_skip"]]
    print(f"Tổng {len(clips)} clip | dùng {len(run)} | bỏ {len(skip)} (patient {KEEP_SUSPECT})")
    if skip:
        print("  BỎ:", ", ".join(f"{r['file']}" for r in skip))
    quiet = [r for r in clips if r["_too_quiet"]]
    if quiet:
        print(f"  CẢNH BÁO: {len(quiet)} clip có rms_band < 0.02 → có thể không trigger VAD 0.02:")
        for r in quiet:
            print(f"    {r['file']}  rms={r['rms_band']}")
    if args.dry_run or args.manual:
        for r in clips:
            mark = "SKIP" if r["_skip"] else ("QUIET" if r["_too_quiet"] else "OK")
            print(f"  [{mark}] {r['file']:60s} pat={r['patient']:3d} rms={r['rms_band']:.3f}")
        return 0

    if args.port is None:
        print("Thiếu --port; dùng --manual để xem danh sách.")
        return 2

    # Kiểm tra loa thật sự phát ra loa máy: phát 0.3 s âm và đọc mức mic board.
    if args.sink_check:
        # Đo ĐÚNG điều cần đo: mic board có nghe thấy loa không (rms lúc phát vs lúc im).
        print("Kiểm tra đường âm thanh: aplay -D", args.alsa_dev)
        clip0 = os.path.join(REPLAY_DIR, run[0]["file"])
        proc = subprocess.Popen(["aplay", "-q", "-D", args.alsa_dev, clip0],
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        time.sleep(0.5)
        res, _ = send_check(args.port)
        proc.wait(timeout=60)
        pw = res["q_rows"][-1]["pw"] if res and res["q_rows"] else None
        q = res["q_rows"][-1]["q"] if res and res["q_rows"] else None
        print(f"  lúc phát: q={q} p_wheeze={pw}")
        res2, _ = send_check(args.port)
        pw2 = res2["q_rows"][-1]["pw"] if res2 and res2["q_rows"] else None
        print(f"  lúc im  : p_wheeze={pw2}")
        if pw is not None and pw2 is not None and abs(pw - pw2) < 0.01:
            print("  => NGHI NGỜ: p gần như không đổi giữa có/không phát -> mic KHÔNG nghe được loa.")
        else:
            print("  => OK: mic có phản ứng với âm thanh phát ra.")
        return 0

    out = args.out or os.path.join(ROOT, "bin", f"replay_results_D{args.dist}.csv")
    rows = []

    # 1) Xác minh firmware TRƯỚC khi đo. Không khớp manifest -> không đo.
    boot_lines = boot_probe(args.port)
    ok, msg, exp = check_boot(boot_lines)
    print("Boot:", msg)
    if not ok:
        print("DỪNG: firmware không khớp model_manifest.json — số đo sẽ vô nghĩa.")
        return 3
    t_alert, t_confirm = exp["t_alert"], exp["t_confirm"]

    # 2) Phát audio + kích CHECK
    player = "aplay"
    if subprocess.run(["which", "aplay"], capture_output=True).returncode != 0:
        print("Không có aplay (alsa-utils). Cài: sudo apt install alsa-utils")
        return 2
    print(f"Dùng aplay -D {args.alsa_dev}  (ép ra loa máy, không route Bluetooth)")

    for k, r in enumerate(run, 1):
        path = os.path.join(REPLAY_DIR, r["file"])
        if not os.path.exists(path):
            print("  thiếu file:", r["file"]); continue
        # 06/11/2026: ghìm âm lượng trước MỖI clip. PipeWire/gnome-shell có lúc tự
        # nâng volume; không ghìm thì lần đo sau to hơn lần trước -> kết quả không
        # so sánh được (và làm ồn người xung quanh).
        if args.volume is not None:
            subprocess.run(["wpctl", "set-volume", str(args.volume), f"{args.volume}"],
                           capture_output=True)
        cmd = [player, "-q", "-D", args.alsa_dev, path]
        # 06/11/2026 SUA LOI THU TU: truoc day phat truoc roi moi gui "check" -> board
        # thu 5 s tu luc NHAN lenh (sau ~0.3 s), con clip co >=0.5 s im lang dau nen
        # co the bo mat gan het wheeze (do thuc te: clip 03 mat toan bo -> NORMAL).
        # Gio: gui "check" TRUOC, cho board vao CHECK_REC (thay dong [Q] khong, ma xac
        # nhan bang dong "[CMD]" khong co -> du 0.25 s) roi moi phat.
        # Board co 50 khoi x 100 ms = 5 s; phat clip 6 s de phu het cua so.
        res = None
        _cmd = list(cmd)
        def _start(_c=_cmd):
            return subprocess.Popen(_c, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            res, log = send_check(args.port, pre_release=0.25, on_armed=_start)
        except Exception as e:
            print("  lỗi:", e)
        # 06/11/2026 SUA LOI COOLDOWN (audit): ai_infer.h giu cooldown WHEEZE 30 s /
        # SUSPECTED 15 s, nhung vong lap truoc day chi nghi 0.5 s -> neu mot clip ra
        # WHEEZE, MOI clip trong ~30 s tiep theo bi chan va ghi ev=NONE, lam recall
        # bi ha gia ma khong ai thay. Gio doi du cooldown sau moi lan co canh bao.
        if rec.get("ev") in ("WHEEZE", "SUSPECTED_WHEEZE") and k < len(run):
            cd_s = COOLDOWN_SEC.get(rec["ev"], 30) + 2
            print(f"  ... doi {cd_s} s de het cooldown ({rec['ev']}) truoc clip ke tiep")
            time.sleep(cd_s)
        time.sleep(0.5)  # cho aplay giai phong thiet bi; clip 6 s > cua so 5 s
        rec = dict(r)
        if res is None:
            rec.update(ev="NO_RESULT", p_wheeze="", q="", lat_ms="")
        else:
            qrows = res["q_rows"]
            ai = res["ai"]
            # q và p lấy từ lần chạy CUỐI (i=2) — đúng quy tắc app_state.h
            last_q = qrows[-1] if qrows else None
            rec["q"] = last_q["q"] if last_q else ""
            rec["p_wheeze"] = round(last_q["pw"], 4) if last_q else ""
            rec["p_normal"] = round(last_q["pn"], 4) if last_q else ""
            rec["p_cough"] = round(last_q["pc"], 4) if last_q else ""
            rec["n_q_rows"] = len(qrows)
            # Mức nền đo được của clip này: RMS/peak của chính PCM board đã dùng, lấy
            # phần 0.5 s đầu (trước khi loa phát hết công suất). Dùng để TÁCH về sau
            # clip bị tiếng nói/nhiễu phòng chen vào (max ~30000 = có tiếng người).
            rec["pcm_rms"], rec["pcm_peak"] = pcm_levels(args.port)
            # 3 lần chạy: bao nhiêu lần vượt ngưỡng (thay cho median 3 cửa sổ cũ)
            rec["n_ge_alert"] = sum(1 for x in qrows if x["pw"] >= t_alert)
            rec["n_ge_confirm"] = sum(1 for x in qrows if x["pw"] >= t_confirm)
            rec["ev"] = (ai["ev"] if ai else
                         ("WHEEZE" if (last_q and last_q["ev_code"] == 4) else "NONE"))
            rec["lat_ms"] = ai["lat_ms"] if ai else ""
        rows.append(rec)
        print(f"  [{k:2d}/{len(run)}] {r['file'][:44]:46s} "
              f"ev={rec['ev']:12s} q={str(rec['q']):3s} p={str(rec['p_wheeze']):8s} "
              f"ge_alert={rec.get('n_ge_alert', '-'):>2}/3")

    # 3) Tổng hợp — tách "không tới AI" khỏi "AI bỏ sót"
    # 06/11/2026: phát hiện đường truyền âm thanh chết (loa câm / route sang tai nghe BT).
    # Nếu 0/N clip vượt ngưỡng VÀ p trung bình gần mức nhiễu, kết quả KHÔNG nói gì về
    # model — chỉ nói loa/mic không gặp nhau. Chặn để không ai trích nhầm thành recall.
    pw_all = [x["p_wheeze"] for x in rows if isinstance(x.get("p_wheeze"), float)]
    if pw_all:
        import statistics as _st
        print(f"\np_wheeze: n={len(pw_all)} min={min(pw_all):.4f} med={_st.median(pw_all):.4f} "
              f"max={max(pw_all):.4f}  q=OK {sum(1 for x in rows if x.get('q')==0)}/{len(rows)}")
        if max(pw_all) < t_alert and _st.median(pw_all) < 0.10:
            print("\n!!! CẢNH BÁO: toàn bộ p_wheeze nằm dưới T_ALERT và quanh mức 0.05.")
            print("!!! Kiểm tra: (1) loa có phát ra loa MÁY không (--alsa-dev), (2) tai nghe")
            print("!!! Bluetooth có đang nhận âm thanh thay loa không, (3) mic INMP441 có")
            print("!!! trigger không. Kết quả này KHÔNG được dùng làm recall.")

    ok_rows = [x for x in rows if x.get("q") == 0]
    bad = [x for x in rows if x.get("q") != 0]
    print(f"\n=== TỔNG HỢP (D={args.dist} cm, T_ALERT={t_alert} T_CONFIRM={t_confirm}) ===")
    print(f"clip: {len(rows)} | q=OK: {len(ok_rows)} | KHÔNG tới AI: {len(bad)}")
    if bad:
        import collections as _c
        print("  lý do không tới AI:", dict(_c.Counter(str(x["q"]) for x in bad)))
        for x in bad:
            print(f"    {x['file'][:50]} q={x['q']} rms={x['rms_band']}")
    n = len(ok_rows)
    if n:
        n_ge3 = sum(1 for x in ok_rows if x.get("n_ge_alert") == 3)
        n_ge1 = sum(1 for x in ok_rows if (x.get("n_ge_alert") or 0) >= 1)
        n_ge3c = sum(1 for x in ok_rows if x.get("n_ge_confirm") == 3)
        n_ge1c = sum(1 for x in ok_rows if (x.get("n_ge_confirm") or 0) >= 1)
        print(f"  3/3 lần >= T_ALERT   : {n_ge3}/{n} = {n_ge3/n*100:.1f}%")
        print(f"  1/3 lần >= T_ALERT   : {n_ge1}/{n} = {n_ge1/n*100:.1f}%")
        print(f"  3/3 lần >= T_CONFIRM : {n_ge3c}/{n} = {n_ge3c/n*100:.1f}%")
        print(f"  1/3 lần >= T_CONFIRM : {n_ge1c}/{n} = {n_ge1c/n*100:.1f}%")
        print("  (KHÔNG cộng {0} clip 'không tới AI' vào recall — nếu cộng là che mất lỗi VAD/gate)".format(len(bad)))
        print(f"  recall nếu quy ước 'không tới AI = bỏ sót': {n_ge1}/{len(rows)} = {n_ge1/len(rows)*100:.1f}%")

    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["file", "patient", "source", "rms_band",
                                          "q", "p_wheeze", "p_normal", "p_cough",
                                          "n_q_rows", "n_ge_alert", "n_ge_confirm",
                                          "pcm_rms", "pcm_peak",
                                          "ev", "lat_ms", "_skip", "_too_quiet"],
                           extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    print("Đã ghi:", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
