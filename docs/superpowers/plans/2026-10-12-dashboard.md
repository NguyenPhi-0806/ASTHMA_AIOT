# Plan 4/4 — Dashboard + E2E + Docs Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Qt6/QML Dashboard (live session, event list, history, status/alerts over MQTT) plus end-to-end evidence and the NCKH doc set.

**Architecture:** New `dashboard/` project: pure-Python `store.py` (parse/validate CompleteRecord JSON, history, alert rules — fully pytest-covered, no Qt import) + thin Qt wrapper in `app.py` (PySide6 signals → QML models) + `mqtt_bridge.py` (paho-mqtt, handler injectable so tests run brokerless). QML in one `Main.qml` (4 panels inline). Docs as markdown under `Docs_NCKH/` + root `README.md`.

**Tech Stack:** Python 3.11, PySide6 (Qt6/QML, offscreen-capable), paho-mqtt, pytest.

**Spec:** `docs/superpowers/specs/2026-10-11-fullclone-aiot-parity-design.md` (sections 6-7)

## Global Constraints

- No git in this workspace: "commit" steps mean ledger lines in `.superpowers/sdd/2026-10-12-dashboard/progress.md`.
- Dashboard Python uses system `python3` (NOT the report venv, which lacks Qt). Tests run with system `python3 -m pytest`.
- JSON contract frozen from Plan 3 `gw_record.h`: `seq`, `node{event,conf,hr?,spo2?}`, `valid_mask`, `rssi_dbm`, `gw_ts_ms`, optional `temp_c/hum_rh/press_hpa/tvoc_ppb/eco2_ppm/lat/lon/utc`. Dashboard never invents keys.
- Labels: event 3/4 → `ASTHMA_LIKE`, else `NON_ASTHMA`; UI carries "mẫu gợi ý, không phải chẩn đoán" disclaimer. No clinical claims anywhere.
- If PySide6 import fails in this environment, QML smoke is skipped with a ledger note — store/bridge tests must still be 100% green without Qt.
- MQTT broker for hardware E2E is mosquitto on the operator PC (install doc, not code).

## Review Focus

- Malformed/truncated JSON must never crash the dashboard or poison history — expect garbage bytes to increment a drop counter with history unchanged.
- Event with `valid_mask=0` must render with "no env data", never 0.0°C/0% defaults — expect absent keys to stay absent in the view-model.
- `spo2:0xFFFF`-absent (key omitted by gateway) must not render as 0% — expect no spo2 row when the key is missing.
- History flood (1000 rapid messages) must stay bounded — expect cap 500 events / 100 alerts with oldest dropped.
- MQTT disconnect must show OFFLINE status, never freeze the UI — expect bridge state transitions exercised via injected disconnect.

## File structure

- Create `dashboard/store.py` — `parse_record(raw: bytes) -> dict|None`, `Store` class (`add(record)`, `events`, `alerts`, `status`, caps, drop counter).
- Create `dashboard/mqtt_bridge.py` — `Bridge` class (paho client, topics `asthma/events`, `asthma/status`, `on_message` → callback, `state` online/offline, injectable `feed()` for tests).
- Create `dashboard/app.py` — PySide6 entry: `DashboardModel(QObject)` wrapping `Store`, QML context properties, MQTT thread → signal marshaling.
- Create `dashboard/qml/Main.qml` — window with 4 panels: Session (last event + label + conf + vitals), Events (list), Alerts (list), Status (broker, gateway stats, mask bits).
- Create `dashboard/README.md` — run instructions (broker setup, `python3 app.py`, offscreen test).
- Create `tests/test_dashboard_store.py`, `tests/test_mqtt_bridge.py` — pytest, no Qt, no broker.
- Create `Docs_NCKH/Encrypt_AES-128-GCM.md` — wire contract from `secure_link.h` (56B/16B, AAD-12, nonce layout, PSK provisioning note, test vectors reference).
- Create `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` — short product sheet (roles, use cases, non-goals, acceptance numbers).
- Create `README.md` (root) — system overview, build order, firmware flash + DEV procedures index.

## Interfaces

- Task 1 produces: `store.parse_record/Store` API; Tasks 2-4 consume it.
- Task 2 produces: `Bridge.feed/on_message/state`; Task 4 consumes feed for E2E.
- Task 3 produces: running `app.py` + QML; Task 4 consumes it for offscreen smoke.
- Task 5 produces: docs; standalone.

### Task 1: store.py (parse + history + alerts)

**Files:**
- Create: `dashboard/store.py`
- Create: `tests/test_dashboard_store.py`
- Test: `python3 -m pytest tests/test_dashboard_store.py -v`

**Interfaces:**
- Consumes: JSON contract above.
- Produces: `parse_record(raw)->dict|None` (None + drop-count on any garbage); `Store.add(record)->bool`, `.events` (newest-first, cap 500), `.alerts` (cap 100), `.status` dict, `.drops`.

- [ ] **Step 1: Write the failing test**

```python
from dashboard.store import parse_record, Store

def test_parse_full_record():
    raw = b'{"seq":1001,"node":{"event":4,"conf":87,"hr":72},"valid_mask":7,"rssi_dbm":-61,"gw_ts_ms":5,"temp_c":26.5,"hum_rh":55.0,"press_hpa":1012.1}'
    r = parse_record(raw)
    assert r["label"] == "ASTHMA_LIKE" and r["seq"] == 1001 and r["temp_c"] == 26.5

def test_parse_garbage_drops():
    s = Store()
    assert s.add(parse_record(b"{truncated")) is False
    assert s.drops == 1 and s.events == []

def test_alert_rules_and_caps():
    s = Store()
    for i in range(600):
        s.add(parse_record(b'{"seq":%d,"node":{"event":4,"conf":60},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":%d}' % (i, i)))
    assert len(s.events) == 500 and len(s.alerts) == 100
    assert s.events[0]["seq"] == 599  # newest first

def test_mask_zero_no_env_defaults():
    s = Store()
    s.add(parse_record(b'{"seq":1,"node":{"event":0,"conf":90},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}'))
    assert "temp_c" not in s.events[0] and s.events[0]["label"] == "NON_ASTHMA"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_dashboard_store.py -v`
Expected: FAIL (no dashboard package).

- [ ] **Step 3: Write minimal implementation**

`store.py`: `parse_record` = `json.loads` guarded (bytes/str, must be dict with `seq`+`node.event`, else None); label map `{0,1,2: NON_ASTHMA, 3,4: ASTHMA_LIKE, else UNKNOWN}`; `Store.add(None)→False+drops++`; events/alerts as `collections.deque(maxlen=)`; alert entry `{level: "high" if event==4 else "watch", text, seq, ts}` only for events 3/4.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_dashboard_store.py -v`
Expected: PASS.

- [ ] **Step 5: Record in ledger.**

### Task 2: mqtt_bridge.py (paho, testable without broker)

**Files:**
- Create: `dashboard/mqtt_bridge.py`
- Create: `tests/test_mqtt_bridge.py`
- Test: `python3 -m pytest tests/test_mqtt_bridge.py -v`

**Interfaces:**
- Consumes: `Store` from Task 1.
- Produces: `Bridge(store, host, port)` with `.feed(topic, payload)` test path, `.state` in {offline, online}, real `start()/stop()` using paho.

- [ ] **Step 1: Write the failing test**

```python
from dashboard.store import Store
from dashboard.mqtt_bridge import Bridge

def test_feed_events_topic():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    b.feed("asthma/events", b'{"seq":9,"node":{"event":2,"conf":55},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":9}')
    assert len(s.events) == 1 and s.events[0]["seq"] == 9

def test_feed_status_topic():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    b.feed("asthma/status", b'{"uptime_ms":1000,"events":3,"mqtt":1}')
    assert s.status["events"] == 3

def test_feed_garbage_and_unknown_topic():
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    b.feed("asthma/events", b"junk{{{")
    b.feed("other/topic", b'{"a":1}')
    assert s.drops == 1 and s.events == []

def test_offline_state_without_broker():
    from dashboard.mqtt_bridge import Bridge as B
    b = B(None, "127.0.0.1", 18839)
    assert b.state == "offline"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_mqtt_bridge.py -v`
Expected: FAIL.

- [ ] **Step 3: Write minimal implementation**

`mqtt_bridge.py`: `Bridge.__init__(store, host, port)` (client None until start); `feed()` routes by topic suffix to store/status; real `start()` builds `paho.mqtt.client.Client`, `on_connect` sets online + subscribes both topics, `on_disconnect` sets offline, `on_message` calls `feed`; `stop()` disconnects. All paho imports inside `start()` so tests never need the package.

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest tests/test_mqtt_bridge.py -v`
Expected: PASS (no broker, no Qt needed).

- [ ] **Step 5: Record in ledger.**

### Task 3: QML UI + app.py wiring

**Files:**
- Create: `dashboard/qml/Main.qml`, `dashboard/app.py`, `dashboard/README.md`
- Test: offscreen QML load (only if PySide6 imports; else ledger skip-note) + `app.py --selftest` feeding 3 sample records through store→model.

**Interfaces:**
- Consumes: Tasks 1-2.
- Produces: runnable dashboard; `--selftest` output consumed by Task 4.

- [ ] **Step 1: Write the check**

```bash
python3 dashboard/app.py --selftest
```
Expected: FAIL (no app.py) — record output as RED.

- [ ] **Step 2: Implement**

`Main.qml` (QtQuick 2.15 + Controls): title + disclaimer label; Session panel (event label big, conf bar, hr/spo2/temp rows, hidden when key absent); Events ListView (seq + label + conf); Alerts ListView (red/watch colors); Status row (broker dot, counts, mask bits). No custom C++ plugins.
`app.py`: `DashboardModel(QObject)` with `pyqtProperty(list)` events/alerts + `pyqtSignal`s, `push_record(dict)` slot, `feed_json(bytes)` used by `--selftest` (3 canned records incl. mask-0) printing `SELFTEST events=N alerts=M`; normal mode: bridge thread + `QTimer` 500 ms model refresh.

- [ ] **Step 3: Verify**

Run: `python3 dashboard/app.py --selftest` → prints `SELFTEST events=3 alerts=1`. Run: `QT_QPA_PLATFORM=offscreen python3 dashboard/app.py --smoke` (loads QML, quits after 2 s) → exit 0 if PySide6 present, else ledger skip-note.

- [ ] **Step 4: Record in ledger.**

### Task 4: E2E evidence (gateway JSON → dashboard, brokerless + broker doc)

**Files:**
- Create: `tests/test_e2e.py`
- Test: `python3 -m pytest tests/test_e2e.py -v`

**Interfaces:**
- Consumes: Tasks 1-3.
- Produces: green E2E proof + broker setup doc section in `dashboard/README.md`.

- [ ] **Step 1: Write the failing test**

```python
def test_gateway_json_flows_to_dashboard():
    # Byte-identical shape to Plan 3 gw_pack_json output incl. mask-0 + gps variants.
    from dashboard.store import Store
    from dashboard.mqtt_bridge import Bridge
    s, b = Store(), Bridge(None, "x", 0)
    b.store = s
    records = [
      b'{"seq":1001,"node":{"event":4,"conf":87,"hr":72},"valid_mask":7,"rssi_dbm":-61,"gw_ts_ms":5,"temp_c":26.5,"hum_rh":55.0,"press_hpa":1012.1}',
      b'{"seq":1002,"node":{"event":0,"conf":90},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":6}',
      b'{"seq":1003,"node":{"event":2,"conf":55,"hr":0},"valid_mask":8,"rssi_dbm":-72,"gw_ts_ms":7,"lat":48.11730,"lon":11.51670,"utc":"12:35:19"}',
    ]
    for r in records: b.feed("asthma/events", r)
    assert [e["seq"] for e in s.events] == [1003, 1002, 1001]
    assert len(s.alerts) == 1 and s.alerts[0]["seq"] == 1001
    assert "temp_c" not in s.events[1]  # mask-0 stays keyless
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest tests/test_e2e.py -v`
Expected: FAIL before Tasks 1-2 land (run order may make it PASS directly — then it serves as regression proof; record which).

- [ ] **Step 3: Wire broker doc**

Append to `dashboard/README.md`: mosquitto install (`sudo apt install mosquitto`), `mosquitto_sub -t 'asthma/#'`, gateway `GW_MQTT_HOST` pointed at PC IP, DEV-E2E steps (Node CHECK → JSON on sub → dashboard shows).

- [ ] **Step 4: Run full dashboard suite**

Run: `python3 -m pytest tests/test_dashboard_store.py tests/test_mqtt_bridge.py tests/test_e2e.py -v`
Expected: PASS all.

- [ ] **Step 5: Record in ledger.**

### Task 5: NCKH docs (AES spec + product sheet + root README)

**Files:**
- Create: `Docs_NCKH/Encrypt_AES-128-GCM.md`, `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md`, `README.md`
- Test: `tests/test_docs.py` — asserts files exist, AES doc states 56/16/AAD-12/PSK-note, product doc states non-goals + acceptance numbers (89.4%/0.71%/60.3%), root README links plans + DEV procedures.

**Interfaces:**
- Consumes: `secure_link.h` contract (Task: read it), Plan 1 numbers from `qat_report.json`.
- Produces: doc set; nothing downstream.

- [ ] **Step 1: Write the failing test**

```python
import os
def test_docs_present():
    for f in ["Docs_NCKH/Encrypt_AES-128-GCM.md", "Docs_NCKH/NCKH_PRODUCT_DEFINITION.md", "README.md"]:
        assert os.path.exists(f), f
def test_aes_doc_contract():
    s = open("Docs_NCKH/Encrypt_AES-128-GCM.md").read()
    for token in ["56", "16", "AAD", "PSK", "nonce"]:
        assert token in s, token
def test_product_numbers():
    s = open("Docs_NCKH/NCKH_PRODUCT_DEFINITION.md").read()
    for token in ["89.4", "0.71", "60.3", "ASTHMA_LIKE"]:
        assert token in s, token
```

- [ ] **Step 2: Run test to verify it fails**

Run: `report_build/.venv/bin/python -m pytest tests/test_docs.py -v`
Expected: FAIL (no docs).

- [ ] **Step 3: Write the docs**

AES doc: parties/keys (PSK-128 per pair, provisioning note), packet layout table (magic/ver/type/seq/nonce12/ct16/tag16/rfu4 = 56 B), AAD = 12 header bytes incl. rfu + zero-policy, nonce = seq LE + random + fixed tail, retry/seq/dedup behavior, test reference (`test_secure.cpp` XOR stub noted as logic-only).
Product sheet: goal, 3 blocks + ownership, 3 use cases, thresholds (0.05/0.45/T 0.315), acceptance (QAT 89.4 delta 0.71 wheeze 60.3; parity <0.5 dB pending DSP run; TFLM arena/latency from DEV-01), non-goals (no LTE/GPS cert, no raw streaming, no diagnosis).
Root README: architecture diagram, repo map, quickstart per block, DEV/DEV-GW checklists, plan/spec links.

- [ ] **Step 4: Run test to verify it passes**

Run: `report_build/.venv/bin/python -m pytest tests/test_docs.py -v`
Expected: PASS.

- [ ] **Step 5: Record in ledger.**
