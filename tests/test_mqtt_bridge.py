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


def test_offline_state_without_broker():
    from dashboard.mqtt_bridge import Bridge as B
    b = B(None, "127.0.0.1", 18839)
    assert b.state == "offline"
