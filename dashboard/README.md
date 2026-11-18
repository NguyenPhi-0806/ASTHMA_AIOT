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

## Bridge Firebase (Linux, systemd)

`service.py` chay headless: nghe MQTT, ghi Firestore, gui push FCM. Chay song song
`app.py` duoc (ca hai cung nghe MQTT, chi `service.py` push).

```bash
python3 -m venv .venv-bridge
.venv-bridge/bin/pip install -r dashboard/requirements.txt
```

Bien moi truong:

- `GW_MQTT_HOST` / `GW_MQTT_PORT` — broker LAN (mac dinh `127.0.0.1:1883`).
- `FIREBASE_PROJECT_ID` — project Firebase.
- `GOOGLE_APPLICATION_CREDENTIALS` — duong dan service account JSON, de **ngoai repo**
  (vd `/etc/asthma/sa.json`). Thieu 2 bien nay thi service chay local, khong sink.
- `FCM_ENABLED=0` — van ghi Firestore, khong gui push.

Cai systemd (sua `<repo>` va `/path/.venv-bridge` trong unit truoc). Unit chay bang
user he thong `asthma`, **khong phai root** — tao user va cap quyen doc repo +
file service account:

```bash
sudo useradd --system --no-create-home --shell /usr/sbin/nologin asthma
sudo chmod 750 /etc/asthma && sudo chgrp asthma /etc/asthma
sudo chmod 640 /etc/asthma/sa.json   # phai doc duoc boi group asthma
sudo cp dashboard/asthma-bridge.service /etc/systemd/system/
sudo systemctl enable --now asthma-bridge
journalctl -u asthma-bridge -f
```

Kiem tra suc khoe: log moi 60 s `[SVC] events=<sent> dropped=<queue day> failed=<loi>`,
va Firestore `devices/{node_id}.last_seen` cap nhat khi co su kien.

## Da kiem tra (2026-11-18)

- `python3 -m pytest tests/ -q` -> `45 passed, 12 skipped` (12 skip la test firmware/can vat ly).
- `python3 dashboard/app.py --selftest` -> `SELFTEST events=3 alerts=1`.
- `env -u FIREBASE_PROJECT_ID -u GOOGLE_APPLICATION_CREDENTIALS timeout 5 python3 -m dashboard.service`
  -> in `[SVC] chay local, khong sink...` roi `rc=124`, khong traceback.
- Chua kiem tra: push that tren dien thoai va Firestore that (can project + service account;
  theo checklist `web/README.md`).

