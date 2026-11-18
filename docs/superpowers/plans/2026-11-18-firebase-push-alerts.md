# Firebase push alerts Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bridge MQTT LAN lên Firestore và gửi push FCM khi có khò khè hoặc SpO₂ thấp, kèm PWA đọc Firestore để xem trên điện thoại.

**Architecture:** Tiến trình Python mới `dashboard/service.py` dùng lại `dashboard/store.py` (parse/dedup/cooldown) và `dashboard/mqtt_bridge.py` (paho). `Store` phát sự kiện/cảnh báo qua callback cho `dashboard/firebase_sink.py`, sink ghi Firestore và gọi FCM HTTP v1 bằng `firebase-admin`. PWA tĩnh trong `web/` đọc Firestore realtime và đăng ký token FCM. Không sửa firmware/gateway.

**Tech Stack:** Python 3.14 (venv), paho-mqtt, firebase-admin, pytest; web: ES modules + Firebase JS SDK qua CDN, service worker.

**Spec:** `docs/superpowers/specs/2026-11-18-firebase-push-alerts-design.md`

## Global Constraints

- Không sửa gì trong `ASTHMA_AIOT/firmware/**` và `ASTHMA_AIOT/gateway/**`.
- `Final_Project_NCKH/dashboard/store.py` phải **byte-identical** với `dashboard/store.py` (test `tests/test_dashboard_packaged.py`).
- Mọi thay đổi `dashboard/store.py` phải giữ `python3 dashboard/app.py --selftest` in ra `SELFTEST events=3 alerts=1`.
- Không thêm dependency runtime ngoài `firebase-admin`. `dashboard/firebase_sink.py` **không** import `firebase_admin` ở top-level (test chạy khi chưa cài).
- Callback từ `Store` không bao giờ được raise hay chặn luồng MQTT.
- Mã/comment theo phong cách repo: tiếng Việt không dấu trong comment, docstring ngắn.
- Ngưỡng: `ALERT_MIN_CONF = 30`, `ALERT_COOLDOWN_MS = 30000` (giữ nguyên), `SPO2_LOW = 9200`, `SPO2_COOLDOWN_MS = 300000`.
- Push chỉ cho `kind` `"wheeze"` và `"spo2"`; `kind` `"cough"` chỉ nằm trong danh sách local.

## Review Focus

- Firebase/mạng chết giữa chừng: `Store.add` vẫn trả `True`, MQTT không bị chặn, `sink.dropped` tăng.
- Callback ném exception: `Store.add` không raise, sự kiện vẫn được ghi vào deque.
- `spo2` thiếu key (hiện tại firmware luôn thiếu): không cảnh báo, không crash, không tạo field rỗng.
- Bản ghi trùng `(node_id, seq)`: không push lần hai.
- Hàng đợi sink đầy hoặc token FCM đã chết: bản ghi bị bỏ được đếm, token chết bị xoá khỏi Firestore.

---

### Task 1: Store phát callback + gắn `kind` cho alert

**Files:**
- Modify: `dashboard/store.py` (`Store.__init__`, `Store.add`, hằng số đầu file)
- Modify: `Final_Project_NCKH/dashboard/store.py` (copy nguyên byte)
- Test: `tests/test_dashboard_store.py`

**Interfaces:**
- Consumes: không có.
- Produces:
  - `Store(path: str | None = None, on_event: Callable[[dict], None] | None = None, on_alert: Callable[[dict], None] | None = None)`
  - `Store.add(record: dict) -> bool` (không đổi chữ ký)
  - Mỗi phần tử `Store.alerts` có thêm `"kind": "wheeze" | "cough"` và `"node_id"`.
  - `Store.events` không đổi.

- [ ] **Step 1: Viết test thất bại**

Thêm vào `tests/test_dashboard_store.py`:

```python
def test_callbacks_fire_once_per_new_record():
    from dashboard.store import Store, parse_record
    got_events, got_alerts = [], []
    s = Store(on_event=got_events.append, on_alert=got_alerts.append)
    s.add(parse_record(_rec(1, 4, 80, 0)))
    assert len(got_events) == 1 and got_events[0]["seq"] == 1
    assert len(got_alerts) == 1 and got_alerts[0]["kind"] == "wheeze"
    assert got_alerts[0]["node_id"] == got_events[0].get("node_id")
    s.add(parse_record(_rec(1, 4, 80, 0)))  # trung (node,seq)
    assert len(got_events) == 1 and len(got_alerts) == 1  # khong push lan hai


def test_callback_exception_does_not_break_store():
    from dashboard.store import Store, parse_record

    def boom(_):
        raise RuntimeError("sink chet")

    s = Store(on_event=boom, on_alert=boom)
    assert s.add(parse_record(_rec(1, 4, 80, 0))) is True
    assert len(s.events) == 1 and len(s.alerts) == 1


def test_cough_alert_kind_is_cough():
    from dashboard.store import Store, parse_record
    s = Store()
    s.add(parse_record(_rec(1, 2, 70, 0)))
    assert s.alerts[0]["kind"] == "cough"
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `python3 -m pytest tests/test_dashboard_store.py -k "callback or cough_alert_kind" -v`
Expected: FAIL — `TypeError: __init__() got an unexpected keyword argument 'on_event'`.

- [ ] **Step 3: Cài đặt trong `dashboard/store.py`**

`__init__` nhận thêm 2 tham số, lưu vào `self._on_event`, `self._on_alert` (mặc định `None`). Trong `add()`, gom `new_record = dict(record)` và `new_alert` (nếu có) khi còn giữ lock, ra khỏi `with self._lock` mới gọi callback; mỗi lời gọi bọc `try/except Exception: pass`.

Alert tạo ra thêm `"kind"`: `"cough"` khi `event == 2`, `"wheeze"` khi `event in (3, 4)`, và `"node_id": key[0]`.

- [ ] **Step 4: Đồng bộ bản đóng gói + chạy test**

```bash
cp dashboard/store.py Final_Project_NCKH/dashboard/store.py
python3 -m pytest tests/test_dashboard_store.py tests/test_dashboard_packaged.py -v
python3 dashboard/app.py --selftest
```
Expected: PASS hết; selftest in `SELFTEST events=3 alerts=1`.

- [ ] **Step 5: Commit**

```bash
git add dashboard/store.py Final_Project_NCKH/dashboard/store.py tests/test_dashboard_store.py
git commit -m "feat(dashboard): store phat callback su kien/canh bao + kind cho alert"
```

---

### Task 2: Luật cảnh báo SpO₂

**Files:**
- Modify: `dashboard/store.py` (hằng số, `Store.__init__`, `Store.add`)
- Modify: `Final_Project_NCKH/dashboard/store.py` (copy nguyên byte)
- Test: `tests/test_dashboard_store.py`

**Interfaces:**
- Consumes: `Store.add`, `Store.alerts` từ Task 1.
- Produces: alert `{"kind": "spo2", "level": "high", "spo2": <int x100>, "node_id": ..., "ts": <gw_ts_ms>}`; hằng số `SPO2_LOW = 9200`, `SPO2_COOLDOWN_MS = 300000`.

- [ ] **Step 1: Viết test thất bại**

```python
def _spo2_rec(seq, spo2, ts, nid=None):
    d = '{"seq":%d,"node":{"event":0,"conf":90,"spo2":%d},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":%d' % (seq, spo2, ts)
    if nid:
        d += ',"node_id":"%s"' % nid
    return (d + "}").encode()


def test_spo2_low_alerts_with_cooldown():
    from dashboard.store import Store, parse_record
    s = Store()
    s.add(parse_record(_spo2_rec(1, 9500, 0)))
    assert len(s.alerts) == 0  # 95% binh thuong
    s.add(parse_record(_spo2_rec(2, 9100, 1000)))
    assert len(s.alerts) == 1 and s.alerts[0]["kind"] == "spo2"
    assert s.alerts[0]["level"] == "high" and s.alerts[0]["spo2"] == 9100
    s.add(parse_record(_spo2_rec(3, 9000, 2000)))
    assert len(s.alerts) == 1  # trong cooldown 300s
    s.add(parse_record(_spo2_rec(4, 9000, 301000)))
    assert len(s.alerts) == 2  # het cooldown -> bao lai


def test_spo2_absent_key_no_alert_no_crash():
    from dashboard.store import Store, parse_record
    s = Store()
    assert s.add(parse_record(_rec(1, 0, 90, 0))) is True
    assert len(s.alerts) == 0
    assert "spo2" not in s.events[0]


def test_spo2_recovery_then_drop_alerts_again():
    from dashboard.store import Store, parse_record
    s = Store()
    s.add(parse_record(_spo2_rec(1, 9100, 0)))
    s.add(parse_record(_spo2_rec(2, 9700, 10000)))
    s.add(parse_record(_spo2_rec(3, 9100, 400000)))
    assert len(s.alerts) == 2  # bao lai sau khi het cooldown
    assert all(a["kind"] == "spo2" for a in s.alerts)
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `python3 -m pytest tests/test_dashboard_store.py -k spo2 -v`
Expected: FAIL — `assert 0 == 1` (chưa có luật SpO₂).

- [ ] **Step 3: Cài đặt**

Trong `add()`, sau phần alert hiện có và vẫn trong lock: nếu `record.get("spo2")` là `int` và `< SPO2_LOW`, kiểm tra `self._spo2_last_alert.get(node_id)`; báo khi chưa có mốc trước đó, hoặc `ts - last >= SPO2_COOLDOWN_MS`, hoặc `ts < last` (gateway reboot làm `gw_ts_ms` chạy ngược — báo lại). Khi `spo2 >= SPO2_LOW` thì `self._spo2_last_alert.pop(node_id, None)`.

Thêm comment một dòng: `shortcut: cooldown spo2 khong luu qua restart, bao lai toi da 1 lan sau khi service khoi dong lai`.

- [ ] **Step 4: Đồng bộ bản đóng gói + chạy test**

```bash
cp dashboard/store.py Final_Project_NCKH/dashboard/store.py
python3 -m pytest tests/test_dashboard_store.py tests/test_dashboard_packaged.py tests/test_mqtt_bridge.py -v
python3 dashboard/app.py --selftest
```

- [ ] **Step 5: Commit**

```bash
git add dashboard/store.py Final_Project_NCKH/dashboard/store.py tests/test_dashboard_store.py
git commit -m "feat(dashboard): canh bao spo2 duoi 92% voi cooldown 5 phut"
```

---

### Task 3: FirebaseSink

**Files:**
- Create: `dashboard/firebase_sink.py`
- Create: `tests/test_firebase_sink.py`
- Modify: `dashboard/requirements.txt`

**Interfaces:**
- Consumes: `record: dict` từ `Store.events`, `alert: dict` từ `Store.alerts`.
- Produces:
  - `class FirebaseSink:`
    - `__init__(self, db, messaging, queue_max: int = 256)`
    - `on_event(self, record: dict) -> None`
    - `on_alert(self, alert: dict) -> None`
    - `start(self) -> None` (thread worker daemon)
    - `flush(self, timeout: float = 5.0) -> None` (chờ hàng đợi rỗng, dùng cho test)
    - `close(self, timeout: float = 5.0) -> None`
    - `dropped: int`, `sent: int`, `failed: int`
    - `@classmethod from_env(cls) -> "FirebaseSink | None"` — trả `None` nếu thiếu env; import `firebase_admin` bên trong thân hàm.
  - Hằng số: `PUSH_KINDS = ("wheeze", "spo2")`, `SERVER_TS = object()` (sentinel, test so sánh identity).
  - Hằng số `QUEUE_MAX = 256`, `TOKENS_COLLECTION_GROUP = "tokens"`.

- [ ] **Step 1: Test doubles + test thất bại**

`tests/test_firebase_sink.py`:

```python
class _Doc:
    def __init__(self, data, ref):
        self._data, self.reference = data, ref

    def to_dict(self):
        return self._data


class _Ref:
    def __init__(self, db, path):
        self.db, self.path = db, path

    def set(self, data, merge=False):
        self.db.writes.append((self.path, data, merge))

    def delete(self):
        self.db.deleted.append(self.path)

    def collection(self, name):
        return _Query(self.db, self.path + "/" + name)


class _Query:
    def __init__(self, db, path):
        self.db, self.path = db, path

    def add(self, data):
        self.db.writes.append((self.path, data, None))

    def document(self, doc_id):
        return _Ref(self.db, self.path + "/" + doc_id)

    def stream(self):
        return iter(self.db.tokens)


class _DB:
    def __init__(self, tokens=None):
        self.writes, self.deleted = [], []
        self.tokens = [_Doc({"token": t}, _Ref(self, "users/u1/tokens/" + t))
                       for t in (tokens or [])]

    def collection(self, name):
        return _Query(self, name)

    def collection_group(self, name):
        assert name == "tokens"
        return _Query(self, name)


class UnregisteredError(Exception):
    pass


class _Messaging:
    def __init__(self):
        self.sent, self.fail = [], False

    def send(self, msg):
        if self.fail:
            raise UnregisteredError("UNREGISTERED")
        self.sent.append(msg)
```

Tests:

```python
def test_event_write_and_last_seen():
    from dashboard.firebase_sink import FirebaseSink, SERVER_TS
    db = _DB()
    s = FirebaseSink(db, _Messaging())
    s.on_event({"seq": 5, "event": 4, "conf": 80, "label": "ASTHMA_LIKE",
                "node_id": "aabbccddeeff", "gw_ts_ms": 10})
    s.flush()
    paths = [w[0] for w in db.writes]
    assert "devices/aabbccddeeff" in paths
    ev = [w for w in db.writes if w[0] == "devices/aabbccddeeff/events"][0][1]
    assert ev["seq"] == 5 and ev["server_ts"] is SERVER_TS


def test_wheeze_and_spo2_push_cough_does_not():
    from dashboard.firebase_sink import FirebaseSink
    db, m = _DB(tokens=["tok1"]), _Messaging()
    s = FirebaseSink(db, m)
    s.on_alert({"kind": "cough", "level": "watch", "event": 2, "conf": 70})
    s.on_alert({"kind": "wheeze", "level": "high", "event": 4, "conf": 87, "node_id": "aa"})
    s.on_alert({"kind": "spo2", "level": "high", "spo2": 9100, "node_id": "aa"})
    s.flush()
    assert len(m.sent) == 2
    assert "khò khè" in m.sent[0]["notification"]["title"].lower()
    assert "spo" in m.sent[1]["notification"]["title"].lower()


def test_dead_token_is_deleted():
    from dashboard.firebase_sink import FirebaseSink
    db, m = _DB(tokens=["dead"]), _Messaging()
    m.fail = True
    s = FirebaseSink(db, m)
    s.on_alert({"kind": "spo2", "level": "high", "spo2": 9000})
    s.flush()
    assert db.deleted and db.deleted[0].startswith("users/")


def test_queue_full_drops_without_raising():
    from dashboard.firebase_sink import FirebaseSink
    db = _DB()
    s = FirebaseSink(db, _Messaging(), queue_max=1)  # khong start worker
    s.on_event({"seq": 1, "event": 0, "conf": 90})
    s.on_event({"seq": 2, "event": 0, "conf": 90})
    assert s.dropped == 1


def test_from_env_returns_none_without_config(monkeypatch):
    from dashboard import firebase_sink
    monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
    monkeypatch.delenv("GOOGLE_APPLICATION_CREDENTIALS", raising=False)
    assert firebase_sink.FirebaseSink.from_env() is None


def test_write_error_counted_not_raised():
    from dashboard.firebase_sink import FirebaseSink

    class BoomDB(_DB):
        def collection(self, name):
            raise RuntimeError("firestore chet")

    s = FirebaseSink(BoomDB(), _Messaging())
    s.on_event({"seq": 1, "event": 0, "conf": 90})  # khong duoc raise
    s.flush()
    assert s.failed == 1 and s.dropped == 0 and s.sent == 0
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `python3 -m pytest tests/test_firebase_sink.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dashboard.firebase_sink'`.

- [ ] **Step 3: Cài đặt `dashboard/firebase_sink.py`**

- `on_event`: `self._put(("event", record))`; `on_alert`: bỏ qua nếu `alert.get("kind") not in PUSH_KINDS`, ngược lại `self._put(("alert", alert))`.
- `_put`: `self._q.put_nowait(...)` trong `try/except queue.Full: self.dropped += 1`.
- Worker: lặp `item = self._q.get()`; `try: self._handle(item) except Exception: self.failed += 1 finally: self._q.task_done()` — một bản ghi lỗi không được làm chết worker.
- `_handle(("event", r))`: `db.collection("devices").document(r.get("node_id") or "unknown").set({"last_seen": SERVER_TS}, merge=True)`; `db.collection("devices").document(...).collection("events").add({**r, "server_ts": SERVER_TS})`. **Không** tự lọc field trừ `node_id` rỗng → `"unknown"`.
- `_handle(("alert", a))`: `db.collection("alerts").add({**a, "server_ts": SERVER_TS})`, sau đó đọc token: `[d.to_dict().get("token") for d in db.collection_group("tokens").stream()]`; với mỗi token gọi `messaging.send(_message(token, a))`.
- `_message`: `{"token": tok, "notification": {"title": ..., "body": ...}, "data": {"kind": str(a.get("kind")), "level": str(a.get("level"))}}`. Tiêu đề: spo2 → `"SpO2 thap"`, wheeze → `"Phat hien kho khe"`; body: spo2 → `f"SpO2 {a['spo2']/100:.0f}% - duoi 92%"`, wheeze → `f"Kho khe, do tin cay {a.get('conf', 0)}%"`.
- Token chết: `except Exception as e:` nếu `type(e).__name__ in ("UnregisteredError", "InvalidArgumentError", "SenderIdMismatchError")` hoặc `"UNREGISTERED" in str(e).upper()` → `doc.reference.delete()`; ngược lại `self.failed += 1`. Cần giữ cặp `(token, doc)` khi đọc tokens để xoá đúng doc.
- `start()` tạo `threading.Thread(target=self._run, daemon=True)` một lần (idempotent), `close()` đặt cờ dừng rồi `flush`.
- `from_env`: đọc `FIREBASE_PROJECT_ID`, `GOOGLE_APPLICATION_CREDENTIALS`, `FCM_ENABLED` (mặc định bật); `import firebase_admin; from firebase_admin import credentials, firestore, messaging` trong thân hàm; khởi tạo app một lần (`firebase_admin.get_app()` trong try/except `ValueError`).

- [ ] **Step 4: Chạy test**

Run: `python3 -m pytest tests/test_firebase_sink.py -v`
Expected: PASS 5 test.

- [ ] **Step 5: Pin dependency**

```bash
python3 -m venv .venv-bridge
.venv-bridge/bin/pip install -q firebase-admin
.venv-bridge/bin/python -c "import firebase_admin; print(firebase_admin.__version__)"
echo "firebase-admin==<version in ra ở trên>" >> dashboard/requirements.txt
```
Nếu `pip install firebase-admin` thất bại trên Python 3.14 (thường vì `grpcio`/`cryptography` chưa có wheel): dừng task, báo lại — không tự chuyển sang transport REST trong task này.

- [ ] **Step 6: Commit**

```bash
git add dashboard/firebase_sink.py tests/test_firebase_sink.py dashboard/requirements.txt
git commit -m "feat(dashboard): sink firestore + push fcm, token chet tu xoa"
```

---

### Task 4: service.py headless + vận hành

**Files:**
- Create: `dashboard/service.py`
- Create: `dashboard/asthma-bridge.service` (unit systemd mẫu)
- Modify: `dashboard/README.md`
- Test: `tests/test_dashboard_service.py`

**Interfaces:**
- Consumes: `Store(on_event, on_alert)`, `Bridge(store, host, port)`, `FirebaseSink.from_env()`.
- Produces: `build(config: dict) -> tuple[Store, Bridge]` (thuần, không mạng, để test) và `main() -> int`.

- [ ] **Step 1: Test thất bại**

```python
def test_build_wires_callbacks_and_no_persistence():
    from dashboard.service import build
    seen = []
    store, bridge = build({"on_event": seen.append, "on_alert": seen.append,
                           "host": "127.0.0.1", "port": 18839})
    assert store._path is None  # khong ghi file, khong tranh dashboard
    assert bridge.store is store and bridge.state == "offline"


def test_main_without_firebase_still_starts(monkeypatch):
    from dashboard import service
    monkeypatch.setattr(service, "FirebaseSink", type("S", (), {"from_env": staticmethod(lambda: None)}))
    monkeypatch.setattr(service.Bridge, "start", lambda self: None)
    monkeypatch.setattr(service.time, "sleep", lambda s: (_ for _ in ()).throw(KeyboardInterrupt))
    assert service.main() == 0  # Ctrl-C -> thoat sach
```

- [ ] **Step 2: Chạy test, xác nhận fail**

Run: `python3 -m pytest tests/test_dashboard_service.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'dashboard.service'`.

- [ ] **Step 3: Cài đặt `dashboard/service.py`**

Đọc env `GW_MQTT_HOST` (mặc định `127.0.0.1`), `GW_MQTT_PORT` (1883). `build()` tạo `Store(on_event=..., on_alert=...)` **không** truyền `path`, rồi `Bridge(store, host, port)`. `main()`: sink = `FirebaseSink.from_env()`, `sink.start()` nếu có, `bridge.start()`, in một dòng trạng thái, rồi vòng `while True: time.sleep(1)`; bắt `KeyboardInterrupt` → đóng sink/bridge → `return 0`. Log định kỳ mỗi 60 s: `f"[SVC] events={sink.sent} dropped={sink.dropped} failed={sink.failed}"`. Cuối file: `if __name__ == "__main__": sys.exit(main())`, và chèn repo root vào `sys.path` giống `dashboard/app.py:8` để chạy được cả `python3 dashboard/service.py` lẫn `-m dashboard.service`.

- [ ] **Step 4: Chạy test**

Run: `python3 -m pytest tests/test_dashboard_service.py -v`
Expected: PASS.

- [ ] **Step 5: Tài liệu vận hành**

Trong `dashboard/README.md` thêm mục "Bridge Firebase (Linux, systemd)": lệnh cài venv, env cần đặt, `sudo cp dashboard/asthma-bridge.service /etc/systemd/system/ && sudo systemctl enable --now asthma-bridge`, cách xem log `journalctl -u asthma-bridge -f`. Unit mẫu: `Restart=always`, `RestartSec=5`, `Environment=GW_MQTT_HOST=...`, `Environment=GOOGLE_APPLICATION_CREDENTIALS=/etc/asthma/sa.json`, `ExecStart=/path/.venv-bridge/bin/python -m dashboard.service`, `WorkingDirectory=<repo>`.

- [ ] **Step 6: Commit**

```bash
git add dashboard/service.py dashboard/asthma-bridge.service dashboard/README.md tests/test_dashboard_service.py
git commit -m "feat(dashboard): service headless day firestore + unit systemd"
```

---

### Task 5: PWA + rules

**Files:**
- Create: `web/index.html`
- Create: `web/app.js`
- Create: `web/firebase-config.js`
- Create: `web/firebase-messaging-sw.js`
- Create: `web/firestore.rules`
- Create: `web/firebase.json`
- Create: `web/README.md`

**Interfaces:**
- Consumes: dữ liệu Firestore do Task 3 ghi: `devices/{node_id}` + `events`, `alerts`, `users/{uid}/tokens/{tokenHash}`.
- Produces: trang web tĩnh, không build step.

- [ ] **Step 1: `web/firestore.rules`**

```
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    function member() {
      return request.auth != null
        && exists(/databases/$(database)/documents/allowlist/$(request.auth.uid));
    }
    match /allowlist/{uid} { allow read, write: if false; }
    match /devices/{node} {
      allow read: if member();
      allow write: if false;
      match /events/{event} { allow read: if member(); allow write: if false; }
    }
    match /alerts/{alert} { allow read: if member(); allow write: if false; }
    match /users/{uid}/tokens/{token} {
      allow read, write: if request.auth != null && request.auth.uid == uid;
    }
  }
}
```

- [ ] **Step 2: `web/firebase-config.js`**

```js
// Dien tu Firebase console (Project settings > General > Your apps > Web app).
export const firebaseConfig = {
  apiKey: "REPLACE_ME",
  authDomain: "REPLACE_ME.firebaseapp.com",
  projectId: "REPLACE_ME",
  messagingSenderId: "REPLACE_ME",
  appId: "REPLACE_ME",
  vapidKey: "REPLACE_ME",
};
```

- [ ] **Step 3: `web/index.html`**

Một trang: form đăng nhập email/mật khẩu (ẩn sau khi đăng nhập), thẻ "hiện tại" (label, conf, HR, SpO₂, nhiệt độ, thời gian `server_ts`), danh sách 20 sự kiện, danh sách 10 cảnh báo, nút "Bật thông báo". `app.js` là `<script type="module" src="./app.js">`. CSS inline trong `<style>`, không framework.

- [ ] **Step 4: `web/app.js`**

Imports từ CDN gstatic SDK `11.0.2`: `firebase-app.js`, `firebase-auth.js`, `firebase-firestore.js`, `firebase-messaging.js`. Luồng:
1. `onAuthStateChanged` → chưa đăng nhập thì hiện form.
2. Đăng nhập xong: query `devices` (lấy 1 doc), `collectionGroup?` không — biết node_id từ doc đầu tiên; subscribe `devices/{node}/events` orderBy `server_ts` desc limit 20 và `alerts` limit 10.
3. `server_ts` hiển thị bằng `d.server_ts.toDate().toLocaleString("vi-VN")`.
4. Nút "Bật thông báo": `getToken(messaging, {vapidKey})`; hash SHA-256 token bằng `crypto.subtle.digest`; `setDoc(doc(db, "users", uid, "tokens", hash), {token, platform: navigator.platform, updated_at: serverTimestamp()})`.
5. Mọi lỗi hiển thị trong một `div#msg`; không `alert()`.

- [ ] **Step 5: `web/firebase-messaging-sw.js`**

```js
importScripts("https://www.gstatic.com/firebasejs/11.0.2/firebase-app-compat.js");
importScripts("https://www.gstatic.com/firebasejs/11.0.2/firebase-messaging-compat.js");
// Cau hinh lap lai tu firebase-config.js (service worker khong doc duoc ES module).
firebase.initializeApp({ apiKey: "REPLACE_ME", projectId: "REPLACE_ME", messagingSenderId: "REPLACE_ME", appId: "REPLACE_ME" });
firebase.messaging().onBackgroundMessage((payload) => {
  const n = payload.notification || {};
  self.registration.showNotification(n.title || "Asthma AIoT", { body: n.body || "" });
});
```

- [ ] **Step 6: `web/firebase.json`**

```json
{ "hosting": { "public": ".", "ignore": ["firebase.json", "**/.*", "**/node_modules/**", "README.md", "firestore.rules"] } }
```

- [ ] **Step 7: `web/README.md` checklist tay**

Ghi rõ: (1) tạo project, bật Firestore/Auth email-password, tắt self sign-up, tạo user + doc `allowlist/{uid}`; (2) Cloud Messaging → Web Push certificate → lấy `vapidKey`; (3) điền 2 file config; (4) dán rules vào console (hoặc `firebase deploy --only firestore:rules` với `firestore.rules` cạnh `firebase.json`); (5) `cd web && firebase deploy --only hosting`; (6) mở trên điện thoại, đăng nhập, "Thêm vào màn hình chính", bấm "Bật thông báo"; (7) kiểm tra: publish 1 record khò khè bằng `mosquitto_pub -t asthma/events -m '{"seq":1,"node":{"event":4,"conf":87},"valid_mask":0,"gw_ts_ms":1}'` → điện thoại rung trong vài giây; (8) publish record event 2 → **không** có thông báo, chỉ có trong danh sách.

- [ ] **Step 8: Kiểm tra cú pháp + commit**

```bash
node --check web/app.js 2>/dev/null || echo "node khong co, bo qua"
python3 -c "import json;json.load(open('web/firebase.json'))"
git add web
git commit -m "feat(web): PWA doc firestore + dang ky push FCM"
```

---

### Task 6: Nghiệm thu toàn bộ

**Files:**
- Modify: `dashboard/README.md` (mục kiểm tra sau triển khai)

- [ ] **Step 1: Chạy toàn bộ test**

Run: `python3 -m pytest tests/ -q`
Expected: PASS toàn bộ (không có test nào bị bỏ qua mới).

- [ ] **Step 2: Selftest dashboard không đổi hành vi**

Run: `python3 dashboard/app.py --selftest`
Expected: `SELFTEST events=3 alerts=1`.

- [ ] **Step 3: Chạy service ở chế độ không Firebase**

```bash
env -u FIREBASE_PROJECT_ID -u GOOGLE_APPLICATION_CREDENTIALS timeout 5 python3 -m dashboard.service; echo "rc=$?"
```
Expected: in cảnh báo "chay local, khong sink" và `rc=124` (bị timeout giết), không traceback.

- [ ] **Step 4: Ghi kết quả + commit**

Thêm vào `dashboard/README.md` mục "Da kiem tra": ngày, 3 lệnh trên, kết quả.

```bash
git add dashboard/README.md
git commit -m "docs(dashboard): nghiem thu bridge firebase"
```
