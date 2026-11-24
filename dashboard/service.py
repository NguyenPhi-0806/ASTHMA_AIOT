#!/usr/bin/env python3
"""Bridge headless: MQTT LAN -> Store -> Firestore + FCM. Chay song song dashboard Qt duoc.

Store o day khong truyen path (khong ghi file, khong tranh dashboard_store.json).
"""
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dashboard.firebase_sink import FirebaseSink  # noqa: E402
from dashboard.history_db import HistoryDB  # noqa: E402
from dashboard.mqtt_bridge import Bridge  # noqa: E402
from dashboard.session_tracker import DEFAULT_WINDOW_SEC, SessionTracker  # noqa: E402
from dashboard.store import Store  # noqa: E402
from dashboard.telegram_sink import TelegramSink  # noqa: E402

DEFAULT_GW_OFFLINE_SEC = 600  # 10 phut khong nhan ban tin env/event -> canh bao mat ket noi


def _fanout(*callbacks):
    fns = [fn for fn in callbacks if fn is not None]
    if not fns:
        return None
    if len(fns) == 1:
        return fns[0]

    def _call(payload):
        for fn in fns:
            fn(payload)

    return _call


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
    bridge = Bridge(
        store,
        config.get("host", "127.0.0.1"),
        int(config.get("port", 1883)),
        username=config.get("username"),
        password=config.get("password"),
        use_tls=bool(config.get("use_tls", False)),
        ca_certs=config.get("ca_certs"),
        tls_insecure=bool(config.get("tls_insecure", False)),
    )
    return store, bridge


def main():
    host = os.environ.get("GW_MQTT_HOST", "127.0.0.1")
    port = int(os.environ.get("GW_MQTT_PORT", "1883"))
    mqtt_user = os.environ.get("GW_MQTT_USER", "").strip() or None
    mqtt_pass = os.environ.get("GW_MQTT_PASS", "").strip() or None
    mqtt_tls = os.environ.get("GW_MQTT_TLS", "0").strip().lower() in ("1", "true", "yes")
    mqtt_ca = os.environ.get("GW_MQTT_CA_CERT", "").strip() or None
    mqtt_insecure = os.environ.get("GW_MQTT_TLS_INSECURE", "0").strip().lower() in ("1", "true", "yes")
    win_sec = int(os.environ.get("SESSION_WINDOW_SEC", str(DEFAULT_WINDOW_SEC)))
    offline_sec = int(os.environ.get("GW_OFFLINE_SEC", str(DEFAULT_GW_OFFLINE_SEC)))

    fb_sink = FirebaseSink.from_env()
    tg_sink = TelegramSink.from_env()
    db_sink = HistoryDB.from_env()
    active_names = []
    if db_sink is not None:
        active_names.append("sqlite")
    if fb_sink is not None:
        fb_sink.start()
        active_names.append("firebase")
    if tg_sink is not None:
        tg_sink.start()
        active_names.append("telegram")
    if not active_names:
        print("[SVC] chay local, khong sink: thieu FIREBASE_* va TELEGRAM_*", flush=True)

    last_gw_seen = [None, "gateway"]  # [monotonic_ts, gw_id]

    def _mark_seen(payload):
        gid = payload.get("gw_id") or payload.get("node_id") or last_gw_seen[1]
        last_gw_seen[0] = time.monotonic()
        last_gw_seen[1] = gid
        if tg_sink is not None:
            tg_sink.on_online(gid)

    store, bridge = build({
        "host": host,
        "port": port,
        "username": mqtt_user,
        "password": mqtt_pass,
        "use_tls": mqtt_tls,
        "ca_certs": mqtt_ca,
        "tls_insecure": mqtt_insecure,
        "session_window_sec": win_sec,
        "on_event": _fanout(_mark_seen,
                            db_sink.on_event if db_sink else None,
                            fb_sink.on_event if fb_sink else None),
        "on_alert": _fanout(db_sink.on_alert if db_sink else None,
                            fb_sink.on_alert if fb_sink else None,
                            tg_sink.on_alert if tg_sink else None),
        "on_env": _fanout(_mark_seen,
                          db_sink.on_env if db_sink else None,
                          fb_sink.on_env if fb_sink else None),
        "on_session": _fanout(db_sink.on_session if db_sink else None,
                              fb_sink.on_session if fb_sink else None,
                              tg_sink.on_session if tg_sink else None),
    })
    tracker = store.session_tracker
    bridge.start()
    print("[SVC] MQTT %s:%s sink=%s session_window=%ds"
          % (host, port, "+".join(active_names) if active_names else "off", win_sec), flush=True)
    last_log = time.monotonic()
    try:
        while True:
            time.sleep(1)
            now_m = time.monotonic()
            if tracker is not None:
                tracker.flush_expired()
            if (tg_sink is not None and last_gw_seen[0] is not None
                    and now_m - last_gw_seen[0] >= offline_sec):
                tg_sink.on_offline(last_gw_seen[1], now_m - last_gw_seen[0])
            if (fb_sink is not None or tg_sink is not None) and now_m - last_log >= 60:
                last_log = now_m
                parts = []
                if fb_sink is not None:
                    parts.append("fb(sent=%d drop=%d fail=%d)" % (fb_sink.sent, fb_sink.dropped, fb_sink.failed))
                if tg_sink is not None:
                    parts.append("tg(sent=%d drop=%d fail=%d)" % (tg_sink.sent, tg_sink.dropped, tg_sink.failed))
                print("[SVC] " + " ".join(parts), flush=True)
    except KeyboardInterrupt:
        pass
    finally:
        bridge.stop()
        if tracker is not None:
            tracker.flush_all()
        if fb_sink is not None:
            fb_sink.close()
        if tg_sink is not None:
            tg_sink.close()
        if db_sink is not None:
            db_sink.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
