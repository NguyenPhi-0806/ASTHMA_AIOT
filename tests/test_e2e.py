def test_gateway_json_flows_to_dashboard():
    # Byte-identical shape to Plan 3 gw_pack_json output incl. mask-0 + gps variants.
    from dashboard.store import Store
    from dashboard.mqtt_bridge import Bridge
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    records = [
        b'{"seq":1001,"node":{"event":4,"conf":87,"hr":72},"valid_mask":7,"rssi_dbm":-61,"gw_ts_ms":5,"temp_c":26.5,"hum_rh":55.0,"press_hpa":1012.1}',
        b'{"seq":1002,"node":{"event":0,"conf":90},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":6}',
        b'{"seq":1003,"node":{"event":2,"conf":55,"hr":0},"valid_mask":8,"rssi_dbm":-72,"gw_ts_ms":7,"lat":48.11730,"lon":11.51670,"utc":"12:35:19"}',
    ]
    for r in records:
        b.feed("asthma/events", r)
    assert [e["seq"] for e in s.events] == [1003, 1002, 1001]
    assert len(s.alerts) == 1 and s.alerts[0]["seq"] == 1001
    assert "temp_c" not in s.events[1]  # mask-0 stays keyless
