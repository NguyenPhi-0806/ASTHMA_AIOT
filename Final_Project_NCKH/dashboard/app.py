#!/usr/bin/env python3
"""Qt6 dashboard entry. --selftest: store->model without broker/Qt display.
--smoke: load QML offscreen, quit after 2 s. Default: live MQTT + window."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SELFTEST_RECORDS = [
    b'{"seq":1,"node":{"event":0,"conf":90},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}',
    b'{"seq":2,"node":{"event":4,"conf":87,"hr":72},"valid_mask":7,"rssi_dbm":-61,"gw_ts_ms":2,"temp_c":26.5,"hum_rh":55.0,"press_hpa":1012.1}',
    b'{"seq":3,"node":{"event":2,"conf":55},"valid_mask":0,"rssi_dbm":-72,"gw_ts_ms":3}',
]

# Kich ban demo realtime (--demo / nut Gia lap tren Qt6): chay khong can broker.
DEMO_STEPS = [
    {"record": {"seq": 101, "node": {"event": 1, "conf": 91, "hr": 74, "spo2": 9800, "node_id": "80b54ee80bcc"},
                "valid_mask": 31, "rssi_dbm": -58, "gw_ts_ms": 10000,
                "temp_c": 26.4, "hum_rh": 58.0, "press_hpa": 1011.8, "pm25": 18, "tvoc_ppb": 12, "eco2_ppm": 430,
                "lat": 10.8700, "lon": 106.7917, "utc": "08:00:10"},
     "env": {"gw_id": "demo_gw", "valid_mask": 23, "temp_c": 26.4, "hum_rh": 58.0, "press_hpa": 1011.8, "pm25": 18, "gw_ts_ms": 10000}},
    {"record": {"seq": 102, "node": {"event": 1, "conf": 88, "hr": 76, "spo2": 9700, "node_id": "80b54ee80bcc"},
                "valid_mask": 23, "rssi_dbm": -60, "gw_ts_ms": 20000,
                "temp_c": 26.7, "hum_rh": 61.0, "press_hpa": 1011.6, "pm25": 24},
     "env": {"gw_id": "demo_gw", "valid_mask": 23, "temp_c": 26.7, "hum_rh": 61.0, "press_hpa": 1011.6, "pm25": 24, "gw_ts_ms": 20000}},
    {"record": {"seq": 103, "node": {"event": 2, "conf": 78, "hr": 84, "spo2": 9600, "node_id": "80b54ee80bcc"},
                "valid_mask": 23, "rssi_dbm": -61, "gw_ts_ms": 35000,
                "temp_c": 27.1, "hum_rh": 68.0, "press_hpa": 1011.2, "pm25": 38},
     "env": {"gw_id": "demo_gw", "valid_mask": 23, "temp_c": 27.1, "hum_rh": 68.0, "press_hpa": 1011.2, "pm25": 38, "gw_ts_ms": 35000}},
    {"record": {"seq": 104, "node": {"event": 3, "conf": 48, "hr": 91, "spo2": 9500, "node_id": "80b54ee80bcc"},
                "valid_mask": 19, "rssi_dbm": -62, "gw_ts_ms": 55000,
                "temp_c": 27.5, "hum_rh": 76.0, "press_hpa": 1010.9, "pm25": 46},
     "env": {"gw_id": "demo_gw", "valid_mask": 19, "temp_c": 27.5, "hum_rh": 76.0, "press_hpa": 1010.9, "pm25": 46, "gw_ts_ms": 55000}},
    {"record": {"seq": 105, "node": {"event": 4, "conf": 86, "hr": 98, "spo2": 9300, "node_id": "80b54ee80bcc"},
                "valid_mask": 23, "rssi_dbm": -59, "gw_ts_ms": 90000,
                "temp_c": 27.9, "hum_rh": 82.0, "press_hpa": 1010.5, "pm25": 62},
     "env": {"gw_id": "demo_gw", "valid_mask": 23, "temp_c": 27.9, "hum_rh": 82.0, "press_hpa": 1010.5, "pm25": 62, "gw_ts_ms": 90000}},
    {"record": {"seq": 106, "node": {"event": 1, "conf": 89, "node_id": "80b54ee80bcc"},
                "valid_mask": 0, "rssi_dbm": -63, "gw_ts_ms": 115000},
     "env": {"gw_id": "demo_gw", "valid_mask": 0, "gw_ts_ms": 115000}},
]

SENSOR_BITS = (
    (0x01, "dht", "Nhiệt độ / Độ ẩm"),
    (0x02, "bmp", "Áp suất"),
    (0x04, "sgp", "VOC / eCO2"),
    (0x08, "gps", "GPS"),
    (0x10, "pm25", "PM2.5"),
)


def _decode_sensor_chips(mask):
    m = int(mask) if isinstance(mask, int) else 0
    return [{"key": k, "label": lbl, "active": bool(m & bit)} for bit, k, lbl in SENSOR_BITS]


def _view_env(env_now, last_valid=None):
    """Tong hop card moi truong (khong xoa trang khi goi heartbeat mask=0)."""
    env_d = env_now if isinstance(env_now, dict) else {}
    out = {}
    for k in ("temp_c", "hum_rh", "press_hpa", "pm25", "tvoc_ppb", "eco2_ppm"):
        v = env_d.get(k)
        if v is not None:
            out[k] = v
            out[k + "_stale"] = False
        elif last_valid and k in last_valid:
            out[k] = last_valid[k]["value"]
            out[k + "_stale"] = True
        else:
            out[k] = None
            out[k + "_stale"] = False
    pm = out.get("pm25")
    if pm is None:
        out["pm25_level"] = "none"
    elif pm >= 55.0:
        out["pm25_level"] = "high"
    elif pm >= 35.0:
        out["pm25_level"] = "moderate"
    else:
        out["pm25_level"] = "good"
    return out


def _view_session_report(events, env_view=None):
    """Tinh nhanh bao cao phien 2 tang ngay trong Qt6 (khop logic session_tracker.py)."""
    try:
        from dashboard.session_tracker import _Bucket, summarize_bucket
    except ImportError:
        return {"risk": "insufficient", "risk_label": "Chưa đủ dữ liệu",
                "wheeze_burden_pct": 0.0, "audio_quality_pct": 0.0,
                "n_total": 0, "n_valid": 0, "n_wheeze": 0, "n_suspected": 0,
                "n_cough": 0, "n_normal": 0, "env_note": "", "advice": ""}
    b = _Bucket("live", 0.0)
    for e in events[:30]:  # 30 su kien gan nhat
        b.n_total += 1
        ev = e.get("event")
        if ev in (0, 1):
            b.n_normal += 1
        elif ev == 2:
            b.n_cough += 1
        elif ev == 3:
            b.n_suspected += 1
        elif ev == 4:
            b.n_wheeze += 1
        elif ev == 5:
            b.n_uncertain += 1
        elif ev == 6:
            b.n_bad_audio += 1
        hr = e.get("hr")
        if isinstance(hr, int) and not isinstance(hr, bool) and 0 < hr <= 300:
            b.hrs.append(hr)
        sp = e.get("spo2")
        if isinstance(sp, int) and not isinstance(sp, bool) and 0 < sp <= 10000:
            b.spo2s.append(sp)
    return summarize_bucket(b, 60.0, 900, env=env_view)


def inject_demo_step(store, step_idx):
    """Nap 1 buoc demo vao Store (dung boi --demo va nut Gia lap trong QML)."""
    from dashboard.store import parse_record
    base = DEMO_STEPS[step_idx % len(DEMO_STEPS)]
    cycle = step_idx // len(DEMO_STEPS)
    rec_d = json.loads(json.dumps(base["record"]))
    rec_d["seq"] = rec_d["seq"] + cycle * 100
    rec_d["gw_ts_ms"] = rec_d["gw_ts_ms"] + cycle * 150000
    parsed = parse_record(json.dumps(rec_d))
    if parsed:
        store.add(parsed)
    env_d = dict(base["env"])
    env_d["gw_ts_ms"] = env_d["gw_ts_ms"] + cycle * 150000
    store.set_env(env_d)
    store.set_status({
        "uptime_ms": env_d["gw_ts_ms"],
        "events": len(store.events),
        "dups": 0,
        "drops": store.drops,
        "pub_ok": len(store.events),
        "pub_pending": 0,
        "qdrop": 0,
        "ack_fail": 0,
        "reprobes": 0,
        "wifi": 1,
        "mqtt": 1,
    })

# Module-level de tranh PySide type-registration quirks voi function-local class.


def run_selftest():
    from dashboard.store import Store, parse_record
    s = Store()
    for r in SELFTEST_RECORDS:
        s.add(parse_record(r))
    print(f"SELFTEST events={len(s.events)} alerts={len(s.alerts)}")
    assert len(s.events) == 3 and len(s.alerts) == 1
    assert s.events[0]["seq"] == 3
    return 0


# Module-level de tranh PySide type-registration quirks voi function-local class.
try:
    from PySide6.QtCore import (
        QObject as _QObject,
        Signal as _Signal,
        Slot as _Slot,
        Property as _Property,
        QTimer as _QTimer,
    )
    _QT_AVAILABLE = True
except ImportError:
    _QT_AVAILABLE = False


if _QT_AVAILABLE:
    class DemoController(_QObject):
        """Dieu khien gia lap realtime & xuat bao cao CSV/JSON tu giao dien QML."""
        autoChanged = _Signal()
        exportChanged = _Signal()

        def __init__(self, store, win, state_fn=None, interval_ms=2000, db=None, export_dir=None):
            super().__init__()
            self._store = store
            self._win = win
            self._state_fn = state_fn or (lambda: "DEMO")
            self._db = db
            self._export_dir = export_dir or os.environ.get(
                "DASHBOARD_EXPORT_DIR",
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "exports"),
            )
            self._export_notice = ""
            self._step = 0
            self._auto = False
            self._timer = _QTimer(self)
            self._timer.setInterval(interval_ms)
            self._timer.timeout.connect(self.stepDemo)

        @_Property(bool, notify=autoChanged)
        def autoRunning(self):
            return self._auto

        @_Property(str, notify=exportChanged)
        def exportNotice(self):
            return self._export_notice

        @_Slot()
        def stepDemo(self):
            inject_demo_step(self._store, self._step)
            self._step += 1
            push_to_window(self._win, self._store, self._state_fn(), db=self._db)

        @_Slot()
        def toggleAutoDemo(self):
            if self._auto:
                self._timer.stop()
                self._auto = False
            else:
                self._timer.start()
                self._auto = True
            self.autoChanged.emit()

        @_Slot(str, result=str)
        def exportCsv(self, table="events"):
            if self._db is None:
                self._export_notice = "Chưa bật kho SQLite (DASHBOARD_DB=off)"
                self.exportChanged.emit()
                return ""
            import datetime
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = os.path.join(self._export_dir, f"asthma_{table}_{ts}.csv")
            try:
                n = self._db.export_csv(out_path, table=table)
                self._export_notice = f"Đã xuất {n} dòng → exports/{os.path.basename(out_path)}"
            except Exception as e:
                self._export_notice = f"Lỗi xuất CSV: {e}"
                out_path = ""
            self.exportChanged.emit()
            return out_path

        @_Slot(result=str)
        def exportJson(self):
            if self._db is None:
                self._export_notice = "Chưa bật kho SQLite (DASHBOARD_DB=off)"
                self.exportChanged.emit()
                return ""
            import datetime
            ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            out_path = os.path.join(self._export_dir, f"asthma_report_{ts}.json")
            try:
                cnt = self._db.export_json(out_path)
                self._export_notice = (
                    f"Đã xuất JSON ({cnt['events']} sk, {cnt['alerts']} cb) → "
                    f"exports/{os.path.basename(out_path)}"
                )
            except Exception as e:
                self._export_notice = f"Lỗi xuất JSON: {e}"
                out_path = ""
            self.exportChanged.emit()
            return out_path

        def stop(self):
            if self._auto:
                self._timer.stop()
                self._auto = False
                self.autoChanged.emit()


def _pick_sticky(event_dict, field, last_valid):
    """Lay gia tri tu event moi nhat; neu thieu (None), giu gia tri hop le gan nhat (sticky)."""
    val = event_dict.get(field)
    if val is not None:
        return val, False
    if last_valid and field in last_valid:
        entry = last_valid[field]
        # Carried over tu goi truoc: gan co stale neu qua han hoac khong nam trong event hien tai
        return entry["value"], True
    return None, False


def _view_session(events, last_valid=None):
    if not events:
        return {"event": -1, "label": "-", "conf": 0, "hr": None, "hr_stale": False,
                "spo2": None, "spo2_stale": False,
                "temp": None, "temp_stale": False,
                "pm25": None, "pm25_stale": False,
                "gps": "", "gps_stale": False,
                "sub": "", "ts": ""}
    e = events[0]
    ev_code = e.get("event", -1)
    label = e.get("label", "-")
    conf = e.get("conf", 0)
    if label in ("UNCERTAIN", "BAD_AUDIO"):
        sub = "Kiểm tra mic / đo lại"
    elif ev_code == 2:
        sub = "Ho"
    elif ev_code in (3, 4):
        sub = "Khò khè"
    elif conf < 30:
        sub = "Độ tin cậy thấp"
    else:
        sub = ""
    hr, hr_stale = _pick_sticky(e, "hr", last_valid)
    spo2_raw, spo2_stale = _pick_sticky(e, "spo2", last_valid)
    spo2 = round(spo2_raw / 100.0, 1) if spo2_raw is not None else None
    temp, temp_stale = _pick_sticky(e, "temp_c", last_valid)
    pm25, pm25_stale = _pick_sticky(e, "pm25", last_valid)
    gps_str, gps_stale = "", False
    if e.get("lat") is not None and e.get("lon") is not None:
        gps_str = f"{e['lat']:.5f}, {e['lon']:.5f}"
    elif last_valid and "gps" in last_valid:
        gv = last_valid["gps"]["value"]
        gps_str = f"{gv['lat']:.5f}, {gv['lon']:.5f}"
        gps_stale = True
    return {"event": ev_code, "label": label, "conf": conf,
            "hr": hr, "hr_stale": hr_stale,
            "spo2": spo2, "spo2_stale": spo2_stale,
            "temp": temp, "temp_stale": temp_stale,
            "pm25": pm25, "pm25_stale": pm25_stale,
            "gps": gps_str, "gps_stale": gps_stale,
            "sub": sub, "ts": _view_ts(e)}


def _view_ts(e):
    """Chuoi thoi gian event: utc GPS > epoch NTP > uptime GW. Khong bao gio raise."""
    try:
        u = e.get("utc")
        if isinstance(u, str) and u:
            return u
        ep = e.get("gw_epoch")
        if isinstance(ep, (int, float)) and ep > 1700000000:
            import datetime
            dt = datetime.datetime.utcfromtimestamp(ep)
            ok = " (NTP)" if e.get("time_ok") else " (chưa đồng bộ)"
            return dt.strftime("%H:%M:%S") + ok
        ms = e.get("gw_ts_ms")
        if isinstance(ms, (int, float)):
            return "+%ds uptime GW (chưa đồng bộ)" % int(ms // 1000)
    except (ValueError, TypeError, OverflowError):
        pass
    return ""


def push_to_window(win, store, broker_state="offline", db=None):
    """Day store -> QML root props. QML tu refresh (property var co notify mac dinh)."""
    events, alerts, status = store.snapshot()  # snapshot duoi lock (paho thread ghi song song)
    now_ts = events[0].get("gw_ts_ms") if events else None
    last_valid = store.last_valid_snapshot(now_ts_ms=now_ts)
    env_now = store.env_snapshot()
    env_view = _view_env(env_now, last_valid=last_valid)
    mask = events[0].get("valid_mask", 0) if events else env_now.get("valid_mask", 0)
    win.setProperty("session", _view_session(events, last_valid=last_valid))
    win.setProperty("events", [dict(e) for e in events[:50]])  # QML chi ve 50 moi nhat, full giu disk/log
    win.setProperty("alerts", [dict(a) for a in alerts])
    win.setProperty("trends", store.trends_snapshot())
    win.setProperty("envData", env_view)
    win.setProperty("sensorChips", _decode_sensor_chips(mask))
    win.setProperty("sessionReport", _view_session_report(events, env_view))
    if db is not None:
        c = db.counts()
        db_stats = {
            "enabled": True,
            "path": db.path,
            "events": c["events"],
            "alerts": c["alerts"],
            "env": c["env"],
            "sessions": c["sessions"],
        }
    else:
        db_stats = {"enabled": False, "path": "", "events": 0, "alerts": 0, "env": 0, "sessions": 0}
    win.setProperty("dbStats", db_stats)
    win.setProperty("status", {
        "broker": broker_state.upper(),
        "events": len(events),
        "drops": status.get("drops", 0),
        "mask": mask,
        "uptime_ms": status.get("uptime_ms", 0),
        "pub_ok": status.get("pub_ok", 0),
        "pub_pending": status.get("pub_pending", 0),
        "qdrop": status.get("qdrop", 0),
        "ack_fail": status.get("ack_fail", 0),
        "reprobes": status.get("reprobes", 0),
        "wifi": status.get("wifi", 0),
        "mqtt": status.get("mqtt", 0),
    })


def run_smoke(demo=False):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if not _QT_AVAILABLE:
        print("SMOKE SKIP: PySide6 not installed")
        return 0
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
    from PySide6.QtCore import QTimer, QUrl

    from dashboard.history_db import HistoryDB
    from dashboard.store import Store, parse_record
    app = QApplication([])
    engine = QQmlApplicationEngine()
    qml = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "Main.qml")
    comp = QQmlComponent(engine)
    comp.loadUrl(QUrl.fromLocalFile(qml))
    win = comp.create()
    if win is None:
        print("SMOKE FAIL:", comp.errors())
        return 1
    db = HistoryDB(":memory:")
    s = Store(on_event=db.on_event, on_alert=db.on_alert, on_env=db.on_env)
    if demo:
        for i in range(len(DEMO_STEPS)):
            inject_demo_step(s, i)
        broker_state = "DEMO"
    else:
        for r in SELFTEST_RECORDS:
            s.add(parse_record(r))
        broker_state = "OFFLINE"
    ctrl = DemoController(s, win, state_fn=lambda: broker_state, db=db)
    win.setProperty("demoCtrl", ctrl)
    push_to_window(win, s, broker_state, db=db)
    QTimer.singleShot(800, app.quit)
    app.exec()
    db.close()
    print("SMOKE ok")
    return 0


def main():
    if "--selftest" in sys.argv:
        return run_selftest()
    demo_mode = "--demo" in sys.argv
    if "--smoke" in sys.argv:
        try:
            return run_smoke(demo=demo_mode)
        except ImportError:
            print("SMOKE SKIP: PySide6 not installed")
            return 0
    # Live / Demo mode.
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
    from PySide6.QtCore import QTimer, QUrl
    from dashboard.history_db import HistoryDB
    from dashboard.store import Store

    if demo_mode:
        db = HistoryDB(":memory:")
        store = Store(on_event=db.on_event, on_alert=db.on_alert, on_env=db.on_env)
        bridge = None
    else:
        from dashboard.mqtt_bridge import Bridge
        broker = os.environ.get("GW_MQTT_HOST", "127.0.0.1")
        port = int(os.environ.get("GW_MQTT_PORT", "1883"))
        store_path = os.environ.get(
            "DASHBOARD_STORE",
            os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "dashboard_store.json"),
        )
        db = HistoryDB.from_env()
        store = Store(
            path=store_path,
            on_event=db.on_event if db else None,
            on_alert=db.on_alert if db else None,
            on_env=db.on_env if db else None,
        )  # restart khong mat lich su + ghi SQLite WAL dai han
        bridge = Bridge(
            store,
            broker,
            port,
            username=os.environ.get("GW_MQTT_USER", "").strip() or None,
            password=os.environ.get("GW_MQTT_PASS", "").strip() or None,
            use_tls=os.environ.get("GW_MQTT_TLS", "0").strip().lower() in ("1", "true", "yes"),
            ca_certs=os.environ.get("GW_MQTT_CA_CERT", "").strip() or None,
            tls_insecure=os.environ.get("GW_MQTT_TLS_INSECURE", "0").strip().lower() in ("1", "true", "yes"),
        )
        bridge.start()

    app = QApplication([])
    engine = QQmlApplicationEngine()
    qml = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "Main.qml")
    comp = QQmlComponent(engine)
    comp.loadUrl(QUrl.fromLocalFile(qml))
    win = comp.create()
    if win is None:
        print("QML load failed:", comp.errors(), file=sys.stderr)
        if bridge is not None:
            bridge.stop()
        if db is not None:
            db.close()
        return 1

    state_fn = (lambda: "DEMO") if demo_mode else (lambda: bridge.state)
    ctrl = DemoController(store, win, state_fn=state_fn, db=db)
    win.setProperty("demoCtrl", ctrl)

    tick = 0

    def refresh():
        nonlocal tick
        tick += 1
        push_to_window(win, store, state_fn(), db=db)
        if bridge is not None and tick % 10 == 0:  # ~5s/lan, khong ghi disk moi 500ms
            store.save()

    timer = QTimer()
    timer.timeout.connect(refresh)
    timer.start(500)
    if demo_mode:
        ctrl.stepDemo()
        ctrl.toggleAutoDemo()
    else:
        refresh()
    rc = app.exec()
    ctrl.stop()
    if bridge is not None:
        store.save()  # giu lich su truoc khi thoat
        bridge.stop()
    if db is not None:
        db.close()
    return rc


if __name__ == "__main__":
    sys.exit(main())
