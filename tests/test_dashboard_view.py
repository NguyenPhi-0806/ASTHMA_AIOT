"""Nhan phu tren dashboard: phan biet ho va kho khe du ca hai deu la ASTHMA_LIKE."""
from dashboard.app import _view_session


def _e(event, label, conf=60):
    return {"event": event, "label": label, "conf": conf, "seq": 1}


def test_sub_tach_ho_va_kho_khe():
    assert _view_session([_e(2, "ASTHMA_LIKE")])["sub"] == "Ho"
    assert _view_session([_e(3, "ASTHMA_LIKE")])["sub"] == "Khò khè"
    assert _view_session([_e(4, "ASTHMA_LIKE")])["sub"] == "Khò khè"


def test_sub_khong_de_len_nhan_khac():
    assert _view_session([_e(5, "UNCERTAIN")])["sub"] == "Kiểm tra mic / đo lại"
    assert _view_session([_e(1, "NON_ASTHMA", conf=10)])["sub"] == "Độ tin cậy thấp"
    assert _view_session([_e(1, "NON_ASTHMA", conf=90)])["sub"] == ""
    assert _view_session([])["sub"] == ""


def test_view_session_sticky_and_zero_temp():
    """Nhiet do 0.0 / am khong bi coi la thieu; truong thieu lay tu last_valid va gan stale."""
    v0 = _view_session([{"event": 0, "label": "NON_ASTHMA", "conf": 90, "seq": 1, "temp_c": 0.0}])
    assert v0["temp"] == 0.0 and v0["temp_stale"] is False
    assert v0["hr"] is None

    lv = {
        "hr": {"value": 72, "stale": False},
        "spo2": {"value": 9700, "stale": False},
        "temp_c": {"value": -2.5, "stale": True},
        "gps": {"value": {"lat": 21.0285, "lon": 105.8542, "utc": "10:00:00"}, "stale": True},
    }
    vs = _view_session([{"event": 4, "label": "ASTHMA_LIKE", "conf": 80, "seq": 2}], last_valid=lv)
    assert vs["hr"] == 72 and vs["hr_stale"] is True
    assert vs["spo2"] == 97.0 and vs["spo2_stale"] is True
    assert vs["temp"] == -2.5 and vs["temp_stale"] is True
    assert "21.02850" in vs["gps"] and vs["gps_stale"] is True


def test_sensor_chips_env_view_and_demo_steps():
    from dashboard.app import _decode_sensor_chips, _view_env, _view_session_report, inject_demo_step
    from dashboard.store import Store

    chips = _decode_sensor_chips(0x15)  # bit0 dht + bit2 sgp + bit4 pm25
    by_k = {c["key"]: c["active"] for c in chips}
    assert by_k == {"dht": True, "bmp": False, "sgp": True, "gps": False, "pm25": True}

    s = Store()
    for i in range(6):
        inject_demo_step(s, i)
    assert len(s.events) == 6
    assert len(s.alerts) >= 2
    lv = s.last_valid_snapshot(now_ts_ms=115000)
    ev = _view_env(s.env_snapshot(), last_valid=lv)
    # Buoc cuoi mask=0 nhung sticky giu PM2.5=62 (muc high) va gan co stale
    assert ev["pm25"] == 62 and ev["pm25_stale"] is True and ev["pm25_level"] == "high"
    rep = _view_session_report(list(s.events), ev)
    assert rep["risk"] in ("moderate", "high")
    assert rep["wheeze_burden_pct"] > 0.0
    assert "PM2.5" in rep["env_note"]


def test_demo_controller_export_csv_and_json(tmp_path):
    from dashboard.app import _QT_AVAILABLE, DemoController, inject_demo_step
    from dashboard.history_db import HistoryDB
    from dashboard.store import Store

    if not _QT_AVAILABLE:
        return

    class _FakeWin:
        def __init__(self):
            self.props = {}

        def setProperty(self, k, v):
            self.props[k] = v

    db = HistoryDB(":memory:")
    s = Store(on_event=db.on_event, on_alert=db.on_alert, on_env=db.on_env)
    win = _FakeWin()
    ctrl = DemoController(s, win, state_fn=lambda: "DEMO", db=db, export_dir=str(tmp_path))
    for _ in range(5):
        ctrl.stepDemo()

    assert win.props["dbStats"]["events"] == 5
    csv_path = ctrl.exportCsv("events")
    assert csv_path.endswith(".csv") and "Đã xuất 5 dòng" in ctrl.exportNotice
    json_path = ctrl.exportJson()
    assert json_path.endswith(".json") and "Đã xuất JSON" in ctrl.exportNotice
    db.close()



