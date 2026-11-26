"""Unit tests cho SQLite WAL HistoryDB + xuat CSV/JSON."""
import csv
import json
import threading

from dashboard.history_db import HistoryDB
from dashboard.store import Store, parse_record


def test_history_db_roundtrip_all_tables_and_reopen(tmp_path):
    db_file = str(tmp_path / "history.db")
    db = HistoryDB(db_file)
    s = Store(on_event=db.on_event, on_alert=db.on_alert, on_env=db.on_env)

    s.add(parse_record(
        b'{"seq":1,"node":{"event":1,"conf":92,"hr":75,"spo2":9800,"node_id":"aabbccddeeff"},'
        b'"valid_mask":31,"rssi_dbm":-55,"gw_ts_ms":1000,"temp_c":26.5,"hum_rh":60.0,'
        b'"press_hpa":1012.0,"pm25":18,"lat":10.87,"lon":106.79}'
    ))
    s.add(parse_record(
        b'{"seq":2,"node":{"event":4,"conf":88,"hr":96,"spo2":9100,"node_id":"aabbccddeeff"},'
        b'"valid_mask":17,"rssi_dbm":-58,"gw_ts_ms":5000,"temp_c":27.1,"pm25":62}'
    ))
    s.set_env({"gw_id": "gw01", "temp_c": 27.1, "hum_rh": 70.0, "pm25": 62, "valid_mask": 23, "gw_ts_ms": 6000})
    db.on_session({
        "node_id": "aabbccddeeff", "window_sec": 900, "duration_sec": 60,
        "risk": "high", "risk_label": "Cảnh báo cao",
        "wheeze_burden_pct": 50.0, "audio_quality_pct": 100.0,
        "n_total": 2, "n_valid": 2, "n_normal": 1, "n_cough": 0, "n_suspected": 0, "n_wheeze": 1,
        "hr_avg": 85.5, "hr_max": 96, "spo2_avg": 94.5, "spo2_min": 91.0,
        "env_pm25": 62, "env_note": "Bụi mịn PM2.5 rất cao", "advice": "Theo dõi sát",
    })
    db.close()

    # Mo lai DB sau restart -> van du ban ghi
    db2 = HistoryDB(db_file)
    c = db2.counts()
    assert c["events"] == 2
    assert c["alerts"] == 2  # 1 wheeze + 1 spo2 < 92%
    assert c["env"] == 1
    assert c["sessions"] == 1
    evs = db2.query_table("events", limit=10)
    assert evs[0]["seq"] == 2 and evs[0]["spo2"] == 91.0
    assert evs[1]["seq"] == 1 and evs[1]["spo2"] == 98.0

    # Export CSV UTF-8 BOM (mo Excel khong loi dau tieng Viet)
    csv_path = str(tmp_path / "exports" / "sessions.csv")
    n = db2.export_csv(csv_path, table="sessions")
    assert n == 1
    raw_bytes = open(csv_path, "rb").read()
    assert raw_bytes.startswith(b"\xef\xbb\xbf")
    with open(csv_path, "r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1 and rows[0]["risk_label"] == "Cảnh báo cao"

    # Export JSON tong hop
    json_path = str(tmp_path / "exports" / "report.json")
    summary = db2.export_json(json_path)
    assert summary == c
    data = json.loads(open(json_path, "r", encoding="utf-8").read())
    assert len(data["events"]) == 2 and data["sessions"][0]["risk_label"] == "Cảnh báo cao"
    db2.close()


def test_history_db_concurrent_writes_and_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("DASHBOARD_DB", "off")
    assert HistoryDB.from_env() is None

    db_file = str(tmp_path / "conc.db")
    monkeypatch.setenv("DASHBOARD_DB", db_file)
    db = HistoryDB.from_env()
    assert db is not None

    def worker(offset):
        for i in range(15):
            db.on_event({"seq": offset + i, "event": 1, "label": "NON_ASTHMA", "conf": 90})

    ts = [threading.Thread(target=worker, args=(k * 100,)) for k in range(3)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()

    assert db.counts()["events"] == 45
    assert db.errors == 0
    db.close()
