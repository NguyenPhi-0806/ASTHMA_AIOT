#!/usr/bin/env python3
"""Telegram Bot notifier (stdlib-only, khong can Firebase/HTTPS/VAPID).

Chay song song voi FirebaseSink trong dashboard/service.py:
  - Day canh bao tuc thoi (<1s) ve dien thoai qua Telegram cho wheeze & SpO2 < 92%
    (tuy chon cough neu TELEGRAM_NOTIFY_COUGH=1).
  - Day bao cao phien (Wheeze Burden %, SpO2, PM2.5, khuyen nghi).
  - Day canh bao mat ket noi / ket noi lai Gateway.

Bien moi truong:
  TELEGRAM_BOT_TOKEN    Token tu @BotFather
  TELEGRAM_CHAT_ID      1 hoac nhieu chat_id cach nhau bang dau phay (vd: "12345,-100999")
  TELEGRAM_NOTIFY_COUGH "1" de gui ca canh bao ho (mac dinh "0")

Test nhanh:
  TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python3 -m dashboard.telegram_sink --test
"""
import json
import os
import queue
import sys
import threading
import time
import urllib.request

PUSH_KINDS = ("wheeze", "spo2")
QUEUE_MAX = 128
RETRY_DELAY_S = 0.5
HTTP_TIMEOUT_S = 8.0

RISK_ICON = {
    "low": "\U0001f7e2",
    "moderate": "\U0001f7e1",
    "high": "\U0001f534",
    "insufficient": "\u26aa",
}


def _http_post_json(url, body, timeout=HTTP_TIMEOUT_S):
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        if resp.status >= 400:
            raise RuntimeError("Telegram HTTP %d" % resp.status)
        return resp.read()


class TelegramSink:
    def __init__(self, bot_token, chat_ids, queue_max=QUEUE_MAX,
                 notify_cough=False, post_fn=None):
        self._token = str(bot_token).strip()
        if isinstance(chat_ids, str):
            self._chat_ids = [c.strip() for c in chat_ids.split(",") if c.strip()]
        else:
            self._chat_ids = [str(c).strip() for c in chat_ids if str(c).strip()]
        self._notify_cough = bool(notify_cough)
        self._post = post_fn or _http_post_json
        self._q = queue.Queue(maxsize=queue_max)
        self._stop = threading.Event()
        self._thread = None
        self._start_lock = threading.Lock()
        self._offline_alerted = False
        self.dropped = 0
        self.sent = 0
        self.failed = 0

    @property
    def api_url(self):
        return f"https://api.telegram.org/bot{self._token}/sendMessage"

    # --- callbacks (khong bao gio raise) ---
    def on_alert(self, alert):
        kind = alert.get("kind")
        allowed = PUSH_KINDS + (("cough",) if self._notify_cough else ())
        if kind not in allowed:
            return
        self._put(("alert", dict(alert)))

    def on_session(self, summary):
        self._put(("session", dict(summary)))

    def on_offline(self, gw_id="gateway", age_sec=600):
        if self._offline_alerted:
            return
        self._offline_alerted = True
        self._put(("offline", {"gw_id": gw_id, "age_sec": int(age_sec)}))

    def on_online(self, gw_id="gateway"):
        if not self._offline_alerted:
            return
        self._offline_alerted = False
        self._put(("online", {"gw_id": gw_id}))

    def _put(self, item):
        try:
            self._q.put_nowait(item)
        except queue.Full:
            self.dropped += 1

    # --- lifecycle ---
    def start(self):
        with self._start_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def flush(self, timeout=5.0):
        self.start()
        deadline = time.monotonic() + timeout
        while self._q.unfinished_tasks and time.monotonic() < deadline:
            time.sleep(0.005)

    def close(self, timeout=5.0):
        self.flush(timeout)
        self._stop.set()
        t = self._thread
        if t is not None:
            t.join(timeout)

    # --- worker ---
    def _run(self):
        while True:
            try:
                item = self._q.get(timeout=0.2)
            except queue.Empty:
                if self._stop.is_set():
                    return
                continue
            try:
                text = self.format_message(item[0], item[1])
                for cid in self._chat_ids:
                    self._send_one(cid, text)
            finally:
                self._q.task_done()

    def _send_one(self, chat_id, text):
        payload = {
            "chat_id": chat_id,
            "text": text,
            "disable_web_page_preview": True,
        }
        try:
            try:
                self._post(self.api_url, payload)
                self.sent += 1
            except Exception:
                time.sleep(RETRY_DELAY_S)
                self._post(self.api_url, payload)
                self.sent += 1
        except Exception as e:
            self.failed += 1
            print("[TG] gui that bai sau 2 lan: %s" % type(e).__name__, flush=True)

    @staticmethod
    def format_message(kind, payload):
        if kind == "alert":
            ak = payload.get("kind")
            nid = payload.get("node_id") or "node"
            if ak == "spo2":
                spo2_pct = payload.get("spo2", 0) / 100.0
                return (
                    f"\u26a0\ufe0f CANH BAO SpO2 THAP ({nid})\n"
                    f"SpO2: {spo2_pct:.0f}% (< 92%)\n"
                    f"Kiem tra nhip tho & vi tri cam bien ngay."
                )
            if ak == "cough":
                return (
                    f"\U0001f7e1 Ghi nhan HO ({nid})\n"
                    f"Do tin cay: {payload.get('conf', 0)}%"
                )
            lvl = "XAC NHAN" if payload.get("level") == "high" else "NGHI NGO"
            return (
                f"\U0001f6a8 PHAT HIEN KHO KHE [{lvl}] ({nid})\n"
                f"Do tin cay: {payload.get('conf', 0)}%\n"
                f"(Mau am thanh goi y - khong thay the chan doan bac si)"
            )
        if kind == "session":
            mins = max(1, int(round(payload.get("window_sec", 900) / 60)))
            risk = str(payload.get("risk", "low"))
            icon = RISK_ICON.get(risk, "\u26aa")
            lbl = payload.get("risk_label") or risk
            lines = [
                f"{icon} BAO CAO PHIEN {mins} PHUT: {lbl}",
                f"Ty le kho khe: {payload.get('wheeze_burden_pct', 0.0):.1f}% "
                f"(Kho khe: {payload.get('n_wheeze', 0)} | Nghi ngo: {payload.get('n_suspected', 0)} | Ho: {payload.get('n_cough', 0)})",
            ]
            vitals = []
            if payload.get("hr_avg") is not None:
                vitals.append(f"HR TB: {payload['hr_avg']} bpm")
            if payload.get("spo2_min") is not None:
                vitals.append(f"SpO2 min: {payload['spo2_min']:.0f}%")
            if vitals:
                lines.append("Sinh hieu: " + " | ".join(vitals))
            envs = []
            if payload.get("env_pm25") is not None:
                envs.append(f"PM2.5: {payload['env_pm25']:.0f} ug/m3")
            if payload.get("env_temp_c") is not None:
                envs.append(f"{payload['env_temp_c']:.1f} C")
            if payload.get("env_hum_rh") is not None:
                envs.append(f"Am {payload['env_hum_rh']:.0f}%")
            if envs:
                lines.append("Moi truong: " + " | ".join(envs))
            if payload.get("advice"):
                lines.append("Goi y: " + str(payload["advice"]))
            return "\n".join(lines)
        if kind == "offline":
            mins = max(1, int(round(payload.get("age_sec", 600) / 60)))
            return f"\U0001f50c MAT KET NOI GATEWAY ({payload.get('gw_id', 'gw')}) qua {mins} phut khong nhan nhip song."
        if kind == "online":
            return f"\u2705 GATEWAY DA KET NOI LAI ({payload.get('gw_id', 'gw')})."
        return str(payload)

    @classmethod
    def from_env(cls):
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
        chat_ids = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
        if not token or not chat_ids:
            return None
        notify_cough = os.environ.get("TELEGRAM_NOTIFY_COUGH", "0").strip() == "1"
        return cls(token, chat_ids, notify_cough=notify_cough)


def main():
    if "--test" not in sys.argv:
        print("Usage: TELEGRAM_BOT_TOKEN=... TELEGRAM_CHAT_ID=... python3 -m dashboard.telegram_sink --test")
        return 1
    sink = TelegramSink.from_env()
    if sink is None:
        print("ERROR: thieu TELEGRAM_BOT_TOKEN hoac TELEGRAM_CHAT_ID", file=sys.stderr)
        return 2
    sink.start()
    sink.on_alert({"kind": "wheeze", "level": "high", "conf": 88, "node_id": "test_esp32s3"})
    sink.close(timeout=10.0)
    print(f"[TG] test done: sent={sink.sent} failed={sink.failed}")
    return 0 if sink.sent > 0 and sink.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
