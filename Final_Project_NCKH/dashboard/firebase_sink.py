"""Ghi Firestore + push FCM cho su kien/canh bao. Khong import Qt, khong import firebase_admin o top-level.

Trien khai: mot thread worker daemon; caller (thread MQTT) chi put vao queue.
Hang doi day -> bo ban ghi + tang dropped (mat cloud con hon chan duong du lieu).
"""
import os
import queue
import threading
import time

PUSH_KINDS = ("wheeze", "spo2")
SERVER_TS = object()  # sentinel cho test; from_env() doi sang firestore.SERVER_TIMESTAMP
QUEUE_MAX = 256
TOKENS_COLLECTION_GROUP = "tokens"

_DEAD_TOKEN_ERRORS = ("UnregisteredError", "InvalidArgumentError", "SenderIdMismatchError")
RETRY_DELAY_S = 0.5  # mot lan thu lai theo spec §6


class FirebaseSink:
    def __init__(self, db, messaging, queue_max=QUEUE_MAX):
        self._db = db
        self._messaging = messaging
        self._server_ts = SERVER_TS
        self._q = queue.Queue(maxsize=queue_max)
        self._stop = threading.Event()
        self._thread = None
        self._start_lock = threading.Lock()
        self.dropped = 0
        self.sent = 0
        self.failed = 0

    # --- callbacks tu Store (khong bao gio raise) ---
    def on_event(self, record):
        self._put(("event", record))

    def on_alert(self, alert):
        if alert.get("kind") not in PUSH_KINDS:
            return  # ho (cough) chi nam trong danh sach local, khong push
        self._put(("alert", alert))

    def on_env(self, env):
        self._put(("env", env))

    def on_session(self, summary):
        self._put(("session", summary))

    def _put(self, item):
        try:
            self._q.put_nowait(item)
        except queue.Full:
            self.dropped += 1

    # --- vong doi ---
    def start(self):
        with self._start_lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()

    def flush(self, timeout=5.0):
        """Cho worker xu ly het queue. Tu start neu chua chay (test goi flush truoc start)."""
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
                try:
                    self._handle(item)
                except Exception:
                    time.sleep(RETRY_DELAY_S)
                    self._handle(item)
            except Exception as e:
                # Mot ban ghi loi 2 lan thi bo, khong lam chet worker, va phai log
                # (chi log kind, khong log du lieu suc khoe).
                self.failed += 1
                print("[SINK] bo %s sau 2 lan loi: %s" % (item[0], type(e).__name__),
                      flush=True)
            finally:
                self._q.task_done()

    def _handle(self, item):
        kind, payload = item
        if kind == "event":
            node = payload.get("node_id") or "unknown"
            ref = self._db.collection("devices").document(node)
            ref.set({"last_seen": self._server_ts}, merge=True)
            ref.collection("events").add({**payload, "server_ts": self._server_ts})
            return
        if kind == "env":
            self._db.collection("env").add({**payload, "server_ts": self._server_ts})
            return
        if kind == "session":
            self._db.collection("sessions").add({**payload, "server_ts": self._server_ts})
            if self._messaging is None:
                return
            self._broadcast(self._session_message, payload)
            return
        self._db.collection("alerts").add({**payload, "server_ts": self._server_ts})
        if self._messaging is None:
            return
        self._broadcast(self._message, payload)

    def _to_sdk_message(self, msg_dict):
        """Wrap dict thanh firebase_admin.messaging.Message khi dung SDK that;
        giu nguyen dict cho mock don gian trong unit test."""
        msg_cls = getattr(self._messaging, "Message", None)
        notif_cls = getattr(self._messaging, "Notification", None)
        if msg_cls is not None and notif_cls is not None:
            n = msg_dict.get("notification") or {}
            data = {str(k): str(v) for k, v in (msg_dict.get("data") or {}).items()}
            return msg_cls(
                token=msg_dict["token"],
                notification=notif_cls(title=n.get("title", ""), body=n.get("body", "")),
                data=data,
            )
        return msg_dict

    def _broadcast(self, builder, payload):
        for doc in self._db.collection_group(TOKENS_COLLECTION_GROUP).stream():
            token = doc.to_dict().get("token")
            if not token:
                continue
            try:
                self._messaging.send(self._to_sdk_message(builder(token, payload)))
                self.sent += 1
            except Exception as e:
                if _is_dead_token(e):
                    try:
                        doc.reference.delete()
                        print("[SINK] xoa token chet", flush=True)
                    except Exception:
                        self.failed += 1
                else:
                    self.failed += 1

    @staticmethod
    def _session_message(token, summary):
        mins = max(1, int(round(summary.get("window_sec", 900) / 60)))
        risk_lbl = summary.get("risk_label", summary.get("risk", ""))
        title = "Báo cáo phiên %d phút: %s" % (mins, risk_lbl)
        parts = [
            "Khò khè: %d" % summary.get("n_wheeze", 0),
            "Ho: %d" % summary.get("n_cough", 0),
            "Tỷ lệ khò khè: %.1f%%" % summary.get("wheeze_burden_pct", 0.0),
        ]
        if summary.get("spo2_min") is not None:
            parts.append("SpO2 thấp nhất: %.0f%%" % summary["spo2_min"])
        if summary.get("env_pm25") is not None and summary["env_pm25"] >= 35.0:
            parts.append("PM2.5: %.0f µg/m³" % summary["env_pm25"])
        return {
            "token": token,
            "notification": {"title": title, "body": " | ".join(parts)},
            "data": {
                "kind": "session",
                "risk": str(summary.get("risk", "low")),
                "node_id": str(summary.get("node_id", "unknown")),
            },
        }

    @staticmethod
    def _message(token, alert):
        if alert.get("kind") == "spo2":
            title = "SpO2 thấp"
            body = "SpO2 %d%% - dưới 92%%" % (alert.get("spo2", 0) / 100)
        else:
            title = "Phát hiện khò khè"
            body = "Khò khè, độ tin cậy %s%%" % alert.get("conf", 0)
        return {"token": token,
                "notification": {"title": title, "body": body},
                "data": {"kind": str(alert.get("kind")), "level": str(alert.get("level"))}}

    @classmethod
    def from_env(cls):
        """None khi thieu env; import firebase_admin chi khi that su can."""
        project = os.environ.get("FIREBASE_PROJECT_ID")
        cred_path = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS")
        if not project or not cred_path:
            return None
        import firebase_admin
        from firebase_admin import credentials, firestore, messaging
        try:
            app = firebase_admin.get_app()
        except ValueError:
            app = firebase_admin.initialize_app(credentials.Certificate(cred_path),
                                                {"projectId": project})
        db = firestore.client(app)
        msg = None if os.environ.get("FCM_ENABLED", "1") == "0" else messaging
        sink = cls(db, msg)
        sink._server_ts = firestore.SERVER_TIMESTAMP
        return sink


def _is_dead_token(exc):
    return (type(exc).__name__ in _DEAD_TOKEN_ERRORS
            or "UNREGISTERED" in str(exc).upper())
