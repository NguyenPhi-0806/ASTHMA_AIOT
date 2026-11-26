import json

from dashboard.store import parse_record, Store


def test_parse_full_record():
    raw = b'{"seq":1001,"node":{"event":4,"conf":87,"hr":72},"valid_mask":7,"rssi_dbm":-61,"gw_ts_ms":5,"temp_c":26.5,"hum_rh":55.0,"press_hpa":1012.1}'
    r = parse_record(raw)
    assert r["label"] == "ASTHMA_LIKE" and r["seq"] == 1001 and r["temp_c"] == 26.5


def test_parse_garbage_drops():
    s = Store()
    assert s.add(parse_record(b"{truncated")) is False
    assert s.drops == 1 and list(s.events) == []


def test_alert_rules_and_caps():
    s = Store()
    for i in range(600):
        s.add(parse_record(b'{"seq":%d,"node":{"event":4,"conf":60},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":%d}' % (i, i * 1000)))
    assert len(s.events) == 500 and len(s.alerts) == 20  # cooldown 30s: bao o giay 0,30,...,570
    assert s.events[0]["seq"] == 599  # newest first


def test_mask_zero_no_env_defaults():
    s = Store()
    s.add(parse_record(b'{"seq":1,"node":{"event":0,"conf":90},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}'))
    assert "temp_c" not in s.events[0] and s.events[0]["label"] == "NON_ASTHMA"


def test_rejects_not_crash():
    s = Store()
    for bad in [None, 123, {"seq": 1}, b'{"seq":1}',  # thieu node
                b'{"seq":1,"node":{"event":9,"conf":50}}',  # event ngoai 0..6
                b'{"seq":1,"node":{"event":2,"conf":999}}',  # conf vuot 100
                b'{"seq":"abc","node":{"event":0,"conf":1}}',  # seq khong so
                b'{"seq":1,"node":{"event":0,"conf":1},"valid_mask":"x"}',
                b'{"seq":1,"node":{"event":0,"conf":1},"rssi_dbm":"far"}',
                b'{"seq":1,"node":{"event":0,"conf":1},"temp_c":"nong"}',
                b'x' * 5000,  # qua 4KB
                ]:
        assert parse_record(bad) is None
        assert s.add(parse_record(bad)) is False
    assert s.drops == 11 and len(s.events) == 0


def test_alert_levels_cover_all_events():
    s = Store()
    for ev in (0, 1, 5, 6):  # bo 2 ra: ho gio cung canh bao
        s.add(parse_record(('{"seq":%d,"node":{"event":%d,"conf":50},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}' % (ev, ev)).encode()))
    assert len(s.alerts) == 0  # chi 2/3/4 bao dong
    s.add(parse_record(b'{"seq":10,"node":{"event":3,"conf":50},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}'))
    assert len(s.alerts) == 1 and s.alerts[0]["level"] == "watch"
    assert s.events[0]["label"] == "ASTHMA_LIKE"
    assert parse_record(b'{"seq":11,"node":{"event":5,"conf":50},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}')["label"] == "UNCERTAIN"
    assert parse_record(b'{"seq":12,"node":{"event":2,"conf":55},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":2}')["label"] == "ASTHMA_LIKE"


def test_concurrent_add_snapshot_no_race():
    import threading
    from dashboard.store import Store, parse_record
    s = Store()
    rec = parse_record(b'{"seq":1,"node":{"event":4,"conf":60},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}')
    errs = []

    def writer():
        try:
            for _ in range(300):
                s.add(dict(rec))
        except Exception as e:  # noqa
            errs.append(e)

    def reader():
        try:
            for _ in range(300):
                s.snapshot()
        except Exception as e:  # noqa
            errs.append(e)

    ts = [threading.Thread(target=writer) for _ in range(4)]
    ts += [threading.Thread(target=reader) for _ in range(4)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs
    assert len(s.events) == 1  # dedup (node,seq): 1200 ban giong nhau chi giu 1


def _rec(seq, event, conf, ts, nid="a4cf12345678"):
    return ('{"seq":%d,"node":{"event":%d,"conf":%d,"node_id":"%s"},'
            '"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":%d}' % (seq, event, conf, nid, ts)).encode()


def test_alert_conf_threshold_and_cooldown():
    from dashboard.store import Store, parse_record
    s = Store()
    assert s.add(parse_record(_rec(1, 4, 20, 0))) is True
    assert len(s.alerts) == 0  # conf 20 < nguong 30 -> khong bao
    assert s.add(parse_record(_rec(2, 4, 80, 0))) is True
    assert len(s.alerts) == 1
    assert s.add(parse_record(_rec(3, 4, 80, 10000))) is True
    assert len(s.alerts) == 1  # trong cooldown 30s -> khong bao lap
    assert s.add(parse_record(_rec(4, 4, 80, 31000))) is True
    assert len(s.alerts) == 2  # het cooldown -> bao lai


def test_cough_alerts_asthma_like():
    """Ho (event 2) bao ASTHMA_LIKE muc watch, van ton trong nguong conf va cooldown."""
    from dashboard.store import Store, parse_record
    s = Store()
    assert s.add(parse_record(_rec(1, 2, 20, 0))) is True  # ho, conf 20 < 30
    assert len(s.alerts) == 0  # khong bao, nhung van ghi su kien
    assert s.events[0]["label"] == "ASTHMA_LIKE"
    assert s.add(parse_record(_rec(2, 2, 70, 0))) is True
    assert len(s.alerts) == 1 and s.alerts[0]["level"] == "watch"
    assert s.add(parse_record(_rec(3, 2, 70, 5000))) is True  # trong cooldown 30s
    assert len(s.alerts) == 1  # khong bao lap


def test_cooldown_tach_theo_node():
    """Hai node khac nhau khong duoc chan cooldown cua nhau (Review Focus #3)."""
    from dashboard.store import Store, parse_record
    s = Store()
    assert s.add(parse_record(_rec(1, 2, 70, 0, nid="aaaaaaaaaaaa"))) is True
    assert len(s.alerts) == 1
    # cung moc thoi gian nhung node khac -> van phai bao
    assert s.add(parse_record(_rec(1, 2, 70, 1, nid="bbbbbbbbbbbb"))) is True
    assert len(s.alerts) == 2
    # node A trong cooldown -> ghi event, khong bao lap
    assert s.add(parse_record(_rec(2, 2, 70, 5000, nid="aaaaaaaaaaaa"))) is True
    assert len(s.alerts) == 2


def test_dedup_same_node_seq():
    from dashboard.store import Store, parse_record
    s = Store()
    assert s.add(parse_record(_rec(7, 4, 80, 0))) is True
    assert s.add(parse_record(_rec(7, 4, 80, 0))) is False  # trung (node,seq)
    assert len(s.events) == 1
    assert s.add(parse_record(_rec(7, 4, 80, 0, nid="001122334455"))) is True  # node khac
    assert len(s.events) == 2


def test_uncertain_bad_audio_own_labels_no_alert():
    from dashboard.store import Store, parse_record
    s = Store()
    s.add(parse_record(_rec(1, 5, 50, 1)))
    s.add(parse_record(_rec(2, 6, 50, 2)))
    assert [e["label"] for e in s.events] == ["BAD_AUDIO", "UNCERTAIN"]
    assert len(s.alerts) == 0


def test_persist_roundtrip(tmp_path):
    from dashboard.store import Store, parse_record
    p = str(tmp_path / "store.json")
    s = Store(path=p)
    s.add(parse_record(_rec(1, 0, 90, 1)))
    s.add(parse_record(_rec(2, 4, 80, 2)))
    s.save()
    s2 = Store(path=p)
    assert [e["seq"] for e in s2.events] == [2, 1]
    assert len(s2.alerts) == 1
    # cooldown con hieu luc qua restart: event trung node cach 10s khong bao lap
    assert s2.add(parse_record(_rec(3, 4, 80, 12000))) is True
    assert len(s2.alerts) == 1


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


def test_set_env_keeps_latest_and_emits():
    from dashboard.store import Store
    got = []
    s = Store(on_env=got.append)
    assert s.set_env({"gw_id": "a4cf12", "temp_c": 26.5, "hum_rh": 55.0,
                      "press_hpa": 1012.1, "pm25": 35, "valid_mask": 31,
                      "gw_ts_ms": 123, "gw_epoch": 1729170000}) is True
    assert s.env["temp_c"] == 26.5 and s.env["pm25"] == 35
    assert s.env["gw_id"] == "a4cf12" and s.env["valid_mask"] == 31
    assert len(got) == 1 and got[0]["temp_c"] == 26.5
    # ban tin moi ghi de ban cu
    s.set_env({"temp_c": 27.0})
    assert s.env == {"temp_c": 27.0}
    assert len(got) == 2


def test_set_env_drops_bad_fields_not_whole_packet():
    from dashboard.store import Store
    s = Store()
    assert s.set_env({"temp_c": 999.0, "hum_rh": "cao", "pm25": 12,
                      "press_hpa": 1013.0}) is True
    assert "temp_c" not in s.env and "hum_rh" not in s.env
    assert s.env["pm25"] == 12 and s.env["press_hpa"] == 1013.0
    # ban tin rong hop le (nhip song) van duoc nhan
    assert s.set_env({"valid_mask": 0, "gw_ts_ms": 1}) is True
    assert s.env == {"valid_mask": 0, "gw_ts_ms": 1}
    # toan bo rac -> drop
    assert s.set_env({"temp_c": "x", "junk": 1}) is False
    assert s.drops == 1
    assert s.set_env("khong phai dict") is False
    assert s.set_env(None) is False


def test_set_env_callback_exception_does_not_break():
    from dashboard.store import Store

    def boom(_):
        raise RuntimeError("sink chet")

    s = Store(on_env=boom)
    assert s.set_env({"temp_c": 25.0}) is True
    assert s.env["temp_c"] == 25.0


def test_snapshot_khong_doi_khi_co_env():
    """snapshot() van tra 3 tuple; env khong lot vao Qt."""
    from dashboard.store import Store, parse_record
    s = Store()
    s.set_env({"temp_c": 25.0})
    ev, al, st = s.snapshot()
    assert ev == [] and al == [] and isinstance(st, dict)


def test_null_vs_zero_and_gps_null_island_rejected():
    """0.0°C / -5.0°C va pm25=0 la hop le; GPS (0,0) bi loai bo."""
    r = parse_record(
        b'{"seq":10,"node":{"event":0,"conf":90},"valid_mask":25,"gw_ts_ms":1000,'
        b'"temp_c":0.0,"pm25":0,"lat":0.0,"lon":0.0}'
    )
    assert r["temp_c"] == 0.0 and r["pm25"] == 0
    assert "lat" not in r and "lon" not in r

    r_neg = parse_record(
        b'{"seq":11,"node":{"event":0,"conf":90},"valid_mask":9,"gw_ts_ms":2000,'
        b'"temp_c":-5.5,"lat":21.0285,"lon":105.8542}'
    )
    assert r_neg["temp_c"] == -5.5
    assert abs(r_neg["lat"] - 21.0285) < 1e-6 and abs(r_neg["lon"] - 105.8542) < 1e-6


def test_sticky_last_valid_and_staleness():
    """Giu gia tri hop le gan nhat qua goi mask=0 va gan co stale khi qua TTL."""
    s = Store()
    s.add(parse_record(
        b'{"seq":1,"node":{"event":0,"conf":88,"hr":76,"spo2":9800},"valid_mask":15,'
        b'"gw_ts_ms":1000,"temp_c":24.5,"lat":21.0285,"lon":105.8542}'
    ))
    # Goi sau thieu sensor + heartbeat env rong
    s.add(parse_record(b'{"seq":2,"node":{"event":4,"conf":85},"valid_mask":0,"gw_ts_ms":5000}'))
    s.set_env({"valid_mask": 0, "gw_ts_ms": 6000})

    fresh = s.last_valid_snapshot(now_ts_ms=5000, stale_ms=300000)
    assert fresh["hr"]["value"] == 76 and fresh["hr"]["stale"] is False
    assert fresh["spo2"]["value"] == 9800 and fresh["temp_c"]["value"] == 24.5
    assert abs(fresh["gps"]["value"]["lat"] - 21.0285) < 1e-6

    stale = s.last_valid_snapshot(now_ts_ms=400000, stale_ms=300000)
    assert stale["hr"]["value"] == 76 and stale["hr"]["stale"] is True
    assert stale["gps"]["stale"] is True


def test_trends_snapshot_bounded_and_ordered():
    """Chuoi trend giu toi da 30 diem theo thu tu cu -> moi cho Sparkline."""
    s = Store()
    for i in range(40):
        s.add(parse_record(
            ('{"seq":%d,"node":{"event":%d,"conf":%d,"hr":%d,"spo2":9700},'
             '"valid_mask":17,"gw_ts_ms":%d,"temp_c":%.1f,"pm25":%d}'
             % (i + 1, 4 if i % 2 else 1, 50 + (i % 40), 70 + i, (i + 1) * 1000, 25.0 + i * 0.1, 10 + i)).encode()
        ))
    tr = s.trends_snapshot()
    assert len(tr["hr"]) == 30 and tr["hr"][0] == 80.0 and tr["hr"][-1] == 109.0
    assert len(tr["pm25"]) == 30 and tr["pm25"][-1] == 49.0
    assert len(tr["wheeze_conf"]) == 30 and tr["wheeze_conf"][-1] > 0.0
    assert tr["spo2"][-1] == 97.0


def test_bridge_status_passes_reprobes():
    from dashboard.mqtt_bridge import Bridge, TOPIC_STATUS
    s = Store()
    b = Bridge(s, "127.0.0.1", 1883)
    ok = b.feed(TOPIC_STATUS, b'{"uptime_ms":60000,"pub_ok":12,"reprobes":3,"wifi":1,"mqtt":1}')
    assert ok is True
    assert s.status["reprobes"] == 3 and s.status["pub_ok"] == 12



