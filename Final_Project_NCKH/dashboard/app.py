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
    from PySide6.QtCore import QObject as _QObject, Signal as _Signal, Property as _Property
    _QT_AVAILABLE = True
except ImportError:
    _QT_AVAILABLE = False


def _view_session(events):
    if not events:
        return {"label": "-", "conf": 0, "hr": -1, "temp": -1, "sub": "", "ts": ""}
    e = events[0]
    label = e.get("label", "-")
    conf = e.get("conf", 0)
    if label in ("UNCERTAIN", "BAD_AUDIO"):
        sub = "Kiem tra mic / do lai"
    elif e.get("event") == 2:
        sub = "Ho"
    elif e.get("event") in (3, 4):
        sub = "Kho khe"
    elif conf < 30:
        sub = "Do tin cay thap"
    else:
        sub = ""
    return {"label": label, "conf": conf,
            "hr": e.get("hr", -1), "temp": e.get("temp_c", -1), "sub": sub,
            "ts": _view_ts(e)}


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
            ok = " (NTP)" if e.get("time_ok") else " (chua sync)"
            return dt.strftime("%H:%M:%S") + ok
        ms = e.get("gw_ts_ms")
        if isinstance(ms, (int, float)):
            return "+%ds uptime GW (chua sync)" % int(ms // 1000)
    except (ValueError, TypeError, OverflowError):
        pass
    return ""


def push_to_window(win, store, broker_state="offline"):
    """Day store -> QML root props. QML tu refresh (property var co notify mac dinh)."""
    events, alerts, status = store.snapshot()  # snapshot duoi lock (paho thread ghi song song)
    win.setProperty("session", _view_session(events))
    win.setProperty("events", [dict(e) for e in events[:50]])  # QML chi ve 50 moi nhat, full giu disk/log
    win.setProperty("alerts", [dict(a) for a in alerts])
    win.setProperty("status", {"broker": broker_state.upper(),
                               "events": len(events),
                               "drops": status.get("drops", 0),
                               "mask": events[0].get("valid_mask", 0) if events else 0})


def run_smoke():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    if not _QT_AVAILABLE:
        print("SMOKE SKIP: PySide6 not installed")
        return 0
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
    from PySide6.QtCore import QTimer, QUrl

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
    s = Store()
    for r in SELFTEST_RECORDS:
        s.add(parse_record(r))
    push_to_window(win, s)
    QTimer.singleShot(2000, app.quit)
    app.exec()
    print("SMOKE ok")
    return 0


def main():
    if "--selftest" in sys.argv:
        return run_selftest()
    if "--smoke" in sys.argv:
        try:
            return run_smoke()
        except ImportError:
            print("SMOKE SKIP: PySide6 not installed")
            return 0
    # Live mode.
    os.environ.setdefault("QT_QPA_PLATFORM", "xcb")
    from PySide6.QtWidgets import QApplication
    from PySide6.QtQml import QQmlApplicationEngine, QQmlComponent
    from PySide6.QtCore import QTimer, QUrl
    from dashboard.store import Store
    from dashboard.mqtt_bridge import Bridge

    broker = os.environ.get("GW_MQTT_HOST", "127.0.0.1")
    port = int(os.environ.get("GW_MQTT_PORT", "1883"))

    store_path = os.environ.get("DASHBOARD_STORE",
                                os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                             "dashboard_store.json"))
    store = Store(path=store_path)  # restart khong mat lich su
    bridge = Bridge(store, broker, port)
    bridge.start()
    app = QApplication([])
    engine = QQmlApplicationEngine()
    qml = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qml", "Main.qml")
    comp = QQmlComponent(engine)
    comp.loadUrl(QUrl.fromLocalFile(qml))
    win = comp.create()
    if win is None:
        print("QML load failed:", comp.errors(), file=sys.stderr)
        return 1

    tick = 0

    def refresh():
        nonlocal tick
        tick += 1
        push_to_window(win, store, bridge.state)
        if tick % 10 == 0:  # ~5s/lan, khong ghi disk moi 500ms
            store.save()

    timer = QTimer()
    timer.timeout.connect(refresh)
    timer.start(500)
    refresh()
    rc = app.exec()
    store.save()  # giu lich su truoc khi thoat
    bridge.stop()
    return rc


if __name__ == "__main__":
    sys.exit(main())
