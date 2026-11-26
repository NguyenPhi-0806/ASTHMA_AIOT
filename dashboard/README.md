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

## Cam bien moi truong o Gateway

Gateway doc cam bien phong va publish `asthma/env` moi **120 s** (ca khi khong
co su kien ho/kho khe — ban tin rong `valid_mask:0` van gui lam nhip song).
Duong di: `asthma/env` → bridge → Firestore `env/{autoId}` → PWA hien card
"Moi truong"; qua **10 phut** khong co ban tin moi PWA bao "Thiet bi mat ket noi".

Dau day:

- **BME280** (I2C, dia chi `0x76`, dung chung SDA=GPIO21 / SCL=GPIO22):
  `3V3 - GND - SDA - SCL`. Cho ca nhiet do, do am, ap suat trong 1 lan doc.
  **Chi cam mot cam bien I2C** — BMP280 cung dia chi `0x76`, cam ca hai se xung dot.
- **PMS5003** (PM2.5, UART 9600 8N1): `5V - GND - TX -> GPIO25` (RX cua ESP).
  Cam bien chi can cap dien + duong TX; **khong can noi RX** cua cam bien.
  Luu y: cam bien 5V — tin hieu TX xuong muc 3.3V tuy model; neu doc rac thi
  kiem tra muc dien kem theo datasheet.
- **SGP30** (tVOS/eCO2, I2C) giu nguyen; vang mat thi bit tuong ung khong bat.

Neu cam bien PM2.5 khong phai PMS5003 (vd SDS011/GP2Y), chi can thay phan giai
ma khung UART trong `gateway/src/env_sensors.cpp` (`pms5003_parse` + `env_pm_read`);
duong du lieu phia sau (mask bit4 `SENSOR_PM_BIT4`, record JSON `"pm25"`,
Firestore `env`, PWA) khong doi.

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

## Da kiem tra (2026-11-19)

- `python3 -m pytest tests/ -q` -> `54 passed, 12 skipped`.
- Host test gateway (`tools/dsp_parity/test_gw_env|record|uplink|link`): PASS,
  gom ca field/JSON `pm25` va ban tin env.
- `pio run -e esp32gw` trong `ASTHMA_AIOT/gateway` va `Final_Project_NCKH/Gateway`:
  SUCCESS (RAM 19.6%, Flash 62.4%).
- Chua kiem tra: cam bien that (BME280 dia chi 0x76, PMS5003 tren GPIO25),
  push that tren dien thoai va Firestore that.

## Da kiem tra (2026-11-18)

- `python3 -m pytest tests/ -q` -> `45 passed, 12 skipped` (12 skip la test firmware/can vat ly).
- `python3 dashboard/app.py --selftest` -> `SELFTEST events=3 alerts=1`.
- `env -u FIREBASE_PROJECT_ID -u GOOGLE_APPLICATION_CREDENTIALS timeout 5 python3 -m dashboard.service`
  -> in `[SVC] chay local, khong sink...` roi `rc=124`, khong traceback.
- Chua kiem tra: push that tren dien thoai va Firestore that (can project + service account;
  theo checklist `web/README.md`).

