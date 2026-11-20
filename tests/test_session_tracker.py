"""Unit tests cho SessionTracker (bao cao phien 15 phut) + FirebaseSink.on_session + service wiring."""
from dashboard.firebase_sink import FirebaseSink
from dashboard.service import build
from dashboard.session_tracker import SessionTracker


def _rec(event=0, node_id="aabbccddeeff", seq=1, conf=80, hr=None, spo2=None):
    r = {"node_id": node_id, "seq": seq, "event": event, "conf": conf, "label": "TEST"}
    if hr is not None:
        r["hr"] = hr
    if spo2 is not None:
        r["spo2"] = spo2
    return r


def test_session_low_risk_and_flush_expired():
    out = []
    t = [1000.0]
    tr = SessionTracker(window_sec=900, on_summary=out.append, clock=lambda: t[0])

    tr.add(_rec(event=0, seq=1, hr=76, spo2=9800))
    t[0] += 300
    tr.add(_rec(event=0, seq=2, hr=80, spo2=9700))
    t[0] += 300
    tr.add(_rec(event=2, seq=3, hr=82, spo2=9750))  # 1 lan ho -> van low

    assert tr.flush_expired() == []
    assert out == []

    # Du 900s (15 phut) -> tu chot phien
    t[0] = 1900.0
    res = tr.flush_expired()
    assert len(res) == 1 and len(out) == 1
    s = out[0]
    assert s["risk"] == "low"
    assert s["n_total"] == 3 and s["n_valid"] == 3
    assert s["n_normal"] == 2 and s["n_cough"] == 1 and s["n_wheeze"] == 0
    assert s["wheeze_burden_pct"] == 0.0
    assert s["audio_quality_pct"] == 100.0
    assert s["hr_avg"] == 79.3 and s["hr_max"] == 82
    assert s["spo2_min"] == 97.0 and s["spo2_avg"] == 97.5


def test_session_moderate_and_high_multimodal():
    out = []
    tr = SessionTracker(window_sec=60, on_summary=out.append)

    # Moderate: 1 lan wheeze trong 10 mau (burden = 10% < 15%)
    for i in range(9):
        tr.add(_rec(event=0, seq=i), now=100.0 + i)
    tr.add(_rec(event=4, seq=9), now=110.0)
    s_mod = tr.flush_all(now=160.0)[0]
    assert s_mod["risk"] == "moderate"
    assert s_mod["wheeze_burden_pct"] == 10.0

    # High (da cam bien): 1 suspected + SpO2 93.0% (< 94%) -> high
    tr.add(_rec(event=0, seq=20, spo2=9600), now=200.0)
    tr.add(_rec(event=3, seq=21, spo2=9300), now=205.0)
    s_high = tr.flush_all(now=260.0)[0]
    assert s_high["risk"] == "high"
    assert s_high["spo2_min"] == 93.0


def test_session_insufficient_when_all_bad_audio():
    tr = SessionTracker(window_sec=60)
    tr.add(_rec(event=6, seq=1), now=10.0)
    tr.add(_rec(event=5, seq=2), now=15.0)
    s = tr.flush_all(now=70.0)[0]
    assert s["risk"] == "insufficient"
    assert s["n_valid"] == 0
    assert s["audio_quality_pct"] == 0.0


def test_firebase_sink_on_session_writes_and_pushes():
    written = {}
    sent = []

    class _Coll:
        def __init__(self, name):
            self.name = name

        def add(self, doc):
            written.setdefault(self.name, []).append(doc)

    class _TokenDoc:
        def __init__(self, tok):
            self._tok = tok

        def to_dict(self):
            return {"token": self._tok}

    class _DB:
        def collection(self, name):
            return _Coll(name)

        def collection_group(self, name):
            class _G:
                def stream(self_inner):
                    return [_TokenDoc("tok-user-1")]
            return _G()

    class _Msg:
        def send(self, payload):
            sent.append(payload)

    sink = FirebaseSink(_DB(), _Msg())
    summary = {
        "node_id": "aabbccddeeff",
        "window_sec": 900,
        "risk": "moderate",
        "risk_label": "Cần theo dõi",
        "n_wheeze": 1,
        "n_cough": 2,
        "wheeze_burden_pct": 10.0,
        "spo2_min": 96.0,
    }
    sink.on_session(summary)
    sink.flush()
    sink.close()

    assert len(written.get("sessions", [])) == 1
    assert written["sessions"][0]["risk"] == "moderate"
    assert len(sent) == 1
    assert "15 phút" in sent[0]["notification"]["title"]
    assert sent[0]["data"]["kind"] == "session"


def test_service_build_wires_session_tracker():
    got_events, got_sessions = [], []
    store, _bridge = build({
        "session_window_sec": 60,
        "on_event": got_events.append,
        "on_session": got_sessions.append,
    })
    assert store.session_tracker is not None
    store.set_env({"pm25": 62.0, "temp_c": 29.5, "hum_rh": 84.0, "valid_mask": 15})
    store.add(_rec(event=0, seq=1))
    assert len(got_events) == 1
    store.session_tracker.flush_all()
    assert len(got_sessions) == 1
    s = got_sessions[0]
    assert s["risk"] == "low"
    assert s["env_pm25"] == 62.0
    assert "PM2.5" in s["env_note"] and "Độ ẩm" in s["env_note"]
