from dashboard.store import Store
from dashboard.mqtt_bridge import Bridge


def test_feed_events_topic():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    b.feed("asthma/events", b'{"seq":9,"node":{"event":2,"conf":55},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":9}')
    assert len(s.events) == 1 and s.events[0]["seq"] == 9


def test_feed_status_topic():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    b.feed("asthma/status", b'{"uptime_ms":1000,"events":3,"mqtt":1}')
    assert s.status["events"] == 3


def test_feed_garbage_and_unknown_topic():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    b.feed("asthma/events", b"junk{{{")
    b.feed("other/topic", b'{"a":1}')
    assert s.drops == 2 and len(s.events) == 0  # rac + topic la deu dem, khong im lang


def test_feed_never_raises():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    for topic, payload in [("asthma/events", None), ("asthma/events", 12345),
                           ("asthma/status", b"[1,2"), ("asthma/status", b"7"),
                           ("asthma/status", b"x" * 9000)]:
        assert b.feed(topic, payload) is False
    assert len(s.events) == 0


def test_feed_env_topic():
    import json
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    payload = json.dumps({"gw_id": "a4cf12", "temp_c": 26.5, "pm25": 35,
                          "valid_mask": 17, "gw_ts_ms": 9}).encode()
    assert b.feed("asthma/env", payload) is True
    assert s.env["temp_c"] == 26.5 and s.env["pm25"] == 35


def test_feed_env_garbage_and_subscribe_list():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    assert b.feed("asthma/env", b"{bad json") is False
    assert b.feed("asthma/env", b"[1,2]") is False  # khong phai dict
    assert s.env is None
    # topic la van dem drop nhu cu
    assert b.feed("other/topic", b'{"a":1}') is False
    assert s.drops == 1


def test_offline_state_without_broker():
    from dashboard.mqtt_bridge import Bridge as B
    b = B(None, "127.0.0.1", 18839)
    assert b.state == "offline"


def test_feed_bad_audio_reason_and_real_spo2_alert():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    ok = b.feed(
        "asthma/events",
        b'{"seq":11,"node":{"event":6,"conf":0,"bad_reason":"CLIPPING","hr":78,"spo2":9050},"valid_mask":0,"rssi_dbm":-65,"gw_ts_ms":1000}',
    )
    assert ok is True
    assert len(s.events) == 1
    assert s.events[0]["label"] == "BAD_AUDIO"
    assert s.events[0]["bad_reason"] == "CLIPPING"
    assert s.events[0]["spo2"] == 9050
    assert any(a["kind"] == "spo2" and a["level"] == "high" for a in s.alerts)


def test_feed_lwt_offline_status_and_tls_config():
    s = Store()
    b = Bridge(s, "broker.example", 8883, username="u", password="p", use_tls=True)
    assert b.use_tls is True and b.username == "u"
    assert b.feed("asthma/status", b'{"mqtt":0,"offline":1,"lwt":1}') is True
    assert s.status["offline"] == 1 and s.status["lwt"] == 1
