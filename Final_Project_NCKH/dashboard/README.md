# Asthma AIoT Dashboard (Qt6/QML)

Live view of Patient Node events via the Gateway MQTT uplink.
Research prototype display: labels are suggestions (`ASTHMA_LIKE` /
`NON_ASTHMA`), never diagnoses.

## Run

```bash
pip install PySide6 paho-mqtt
GW_MQTT_HOST=<pc-ip> GW_MQTT_PORT=1883 python3 dashboard/app.py
```

No broker / no display checks:

```bash
python3 dashboard/app.py --selftest   # store->model, expect events=3 alerts=1
QT_QPA_PLATFORM=offscreen python3 dashboard/app.py --smoke  # QML load, expect SMOKE ok
```

## MQTT broker (mosquitto, for hardware E2E)

```bash
sudo apt install mosquitto
mosquitto_sub -t 'asthma/#' -v
```

Point the Gateway at the PC: `GW_MQTT_HOST` = PC LAN IP in
`ASTHMA_AIOT/gateway/src/config/secrets.h`, then:

DEV-E2E: press Node CHECK → JSON line appears on `mosquitto_sub` with
matching `seq` + `valid_mask` bits for attached sensors → dashboard shows
the event. Kill mosquitto → Node still gets ACK, dashboard shows OFFLINE;
restart mosquitto → queued records drain.

## Layout

- `store.py` — parse/validate/history/alerts (no Qt, fully tested).
- `mqtt_bridge.py` — paho subscriber, handler injectable for tests.
- `app.py` — PySide6 entry; pushes store snapshots into QML root props
  every 500 ms (`push_to_window`, no context-property race by design).
- `qml/Main.qml` — Session / Events / Alerts / Status panels.
