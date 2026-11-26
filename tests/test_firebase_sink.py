"""FirebaseSink: fake Firestore/messaging, khong can firebase-admin."""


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


def test_env_write_goes_to_env_collection_no_push():
    from dashboard.firebase_sink import FirebaseSink, SERVER_TS
    db, m = _DB(tokens=["tok1"]), _Messaging()
    s = FirebaseSink(db, m)
    s.on_env({"gw_id": "a4cf12", "temp_c": 26.5, "pm25": 35, "valid_mask": 17})
    s.flush()
    env_writes = [w for w in db.writes if w[0] == "env"]
    assert len(env_writes) == 1
    assert env_writes[0][1]["temp_c"] == 26.5 and env_writes[0][1]["pm25"] == 35
    assert env_writes[0][1]["server_ts"] is SERVER_TS
    assert m.sent == []  # env khong push FCM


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


def test_transient_error_retried_once():
    from dashboard.firebase_sink import FirebaseSink

    class FlakyDB(_DB):
        def __init__(self):
            super().__init__()
            self.calls = 0

        def collection(self, name):
            if name == "alerts":
                self.calls += 1
                if self.calls == 1:
                    raise TimeoutError("mang chap chon")
            return super().collection(name)

    db = FlakyDB()
    s = FirebaseSink(db, _Messaging())
    s.on_alert({"kind": "spo2", "level": "high", "spo2": 9000})
    s.flush()
    assert s.failed == 0  # lan dau loi, retry thanh cong
    assert any(p == "alerts" for p, _, _ in db.writes)


def test_real_sdk_message_wrapper():
    """Khi messaging la firebase_admin.messaging that (co Message & Notification),
    FirebaseSink phai boc dict thanh doi tuong Message thay vi truyen dict tho."""
    from dashboard.firebase_sink import FirebaseSink

    class _FakeNotification:
        def __init__(self, title, body):
            self.title, self.body = title, body

    class _FakeMessage:
        def __init__(self, token, notification, data):
            self.token, self.notification, self.data = token, notification, data

    class _RealLikeMessaging:
        Message = _FakeMessage
        Notification = _FakeNotification

        def __init__(self):
            self.sent = []

        def send(self, msg):
            assert isinstance(msg, _FakeMessage), "firebase_admin.messaging.send requires Message!"
            assert isinstance(msg.notification, _FakeNotification)
            self.sent.append(msg)

    db = _DB(tokens=["tok_real"])
    m = _RealLikeMessaging()
    s = FirebaseSink(db, m)
    s.on_alert({"kind": "wheeze", "level": "high", "conf": 86, "node_id": "aa"})
    s.on_session({"window_sec": 900, "risk": "moderate", "risk_label": "Theo doi",
                  "wheeze_burden_pct": 12.5, "n_wheeze": 2, "n_cough": 1})
    s.flush()
    assert len(m.sent) == 2
    assert m.sent[0].token == "tok_real"
    assert "khò khè" in m.sent[0].notification.title.lower()
    assert m.sent[1].data["kind"] == "session"

