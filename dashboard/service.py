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
from dashboard.store import Store  # noqa: E402


def build(config):
    """Tao Store + Bridge (khong mang, de test)."""
    store = Store(on_event=config.get("on_event"), on_alert=config.get("on_alert"),
                  on_env=config.get("on_env"))
    bridge = Bridge(store, config.get("host", "127.0.0.1"), int(config.get("port", 1883)))
    return store, bridge


def main():
    host = os.environ.get("GW_MQTT_HOST", "127.0.0.1")
    port = int(os.environ.get("GW_MQTT_PORT", "1883"))
    sink = FirebaseSink.from_env()
    if sink is None:
        print("[SVC] chay local, khong sink: thieu FIREBASE_PROJECT_ID / GOOGLE_APPLICATION_CREDENTIALS", flush=True)
    else:
        sink.start()
    _store, bridge = build({"host": host, "port": port,
                            "on_event": sink.on_event if sink else None,
                            "on_alert": sink.on_alert if sink else None,
                            "on_env": sink.on_env if sink else None})
    bridge.start()
    print("[SVC] MQTT %s:%s sink=%s" % (host, port, "on" if sink else "off"), flush=True)
    last_log = time.monotonic()
    try:
        while True:
            time.sleep(1)
            if sink is not None and time.monotonic() - last_log >= 60:
                last_log = time.monotonic()
                print("[SVC] events=%d dropped=%d failed=%d"
                      % (sink.sent, sink.dropped, sink.failed), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        bridge.stop()
        if sink is not None:
            sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
