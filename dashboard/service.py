#!/usr/bin/env python3
"""Bridge headless: MQTT LAN -> Store -> Firestore + FCM. Chay song song dashboard Qt duoc.

Store o day khong truyen path (khong ghi file, khong tranh dashboard_store.json).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dashboard.firebase_sink import FirebaseSink  # noqa: E402
from dashboard.mqtt_bridge import Bridge  # noqa: E402
from dashboard.session_tracker import DEFAULT_WINDOW_SEC, SessionTracker  # noqa: E402
from dashboard.store import Store  # noqa: E402


def build(config):
    """Tao Store + Bridge (khong mang, de test)."""
    on_event = config.get("on_event")
    on_env = config.get("on_env")
    on_session = config.get("on_session")
    tracker = None
    if on_session is not None or "session_window_sec" in config:
        win = int(config.get("session_window_sec", DEFAULT_WINDOW_SEC))
        tracker = SessionTracker(window_sec=win, on_summary=on_session)

        def _fanout_event(rec):
            if on_event is not None:
                on_event(rec)
            tracker.add(rec)

        def _fanout_env(env):
            if on_env is not None:
                on_env(env)
            tracker.set_env(env)

        event_cb = _fanout_event
        env_cb = _fanout_env
    else:
        event_cb = on_event
        env_cb = on_env

    store = Store(on_event=event_cb, on_alert=config.get("on_alert"),
                  on_env=env_cb)
    store.session_tracker = tracker
    bridge = Bridge(store, config.get("host", "127.0.0.1"), int(config.get("port", 1883)))
    return store, bridge


def main():
    host = os.environ.get("GW_MQTT_HOST", "127.0.0.1")
    port = int(os.environ.get("GW_MQTT_PORT", "1883"))
    win_sec = int(os.environ.get("SESSION_WINDOW_SEC", str(DEFAULT_WINDOW_SEC)))
    sink = FirebaseSink.from_env()
    if sink is None:
        print("[SVC] chay local, khong sink: thieu FIREBASE_PROJECT_ID / GOOGLE_APPLICATION_CREDENTIALS", flush=True)
    else:
        sink.start()
    store, bridge = build({"host": host, "port": port,
                           "session_window_sec": win_sec,
                           "on_event": sink.on_event if sink else None,
                           "on_alert": sink.on_alert if sink else None,
                           "on_env": sink.on_env if sink else None,
                           "on_session": sink.on_session if sink else None})
    tracker = store.session_tracker
    bridge.start()
    print("[SVC] MQTT %s:%s sink=%s session_window=%ds"
          % (host, port, "on" if sink else "off", win_sec), flush=True)
    last_log = time.monotonic()
    try:
        while True:
            time.sleep(1)
            if tracker is not None:
                tracker.flush_expired()
            if sink is not None and time.monotonic() - last_log >= 60:
                last_log = time.monotonic()
                print("[SVC] events=%d dropped=%d failed=%d"
                      % (sink.sent, sink.dropped, sink.failed), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        bridge.stop()
        if tracker is not None:
            tracker.flush_all()
        if sink is not None:
            sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
