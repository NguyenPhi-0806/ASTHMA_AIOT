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
        return {"label": "-", "conf": 0, "hr": -1, "temp": -1}
    e = events[0]
    return {"label": e.get("label", "-"), "conf": e.get("conf", 0),
            "hr": e.get("hr", -1), "temp": e.get("temp_c", -1)}


def push_to_window(win, store, broker_state="offline"):
    """Day store -> QML root props. QML tu refresh (property var co notify mac dinh)."""
    events, alerts, _ = store.snapshot()  # snapshot duoi lock (paho thread ghi song song)
    win.setProperty("session", _view_session(events))
    win.setProperty("events", [dict(e) for e in events])
    win.setProperty("alerts", [dict(a) for a in alerts])
    win.setProperty("status", {"broker": broker_state.upper(),
                               "events": len(events),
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

    store = Store()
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

    def refresh():
        push_to_window(win, store, bridge.state)

    timer = QTimer()
    timer.timeout.connect(refresh)
    timer.start(500)
    refresh()
    rc = app.exec()
    bridge.stop()
    return rc


if __name__ == "__main__":
    sys.exit(main())
