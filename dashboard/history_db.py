"""Kho luu tru lich su dai han SQLite (WAL mode) + xuat CSV/JSON cho Asthma AIoT.

0 thu vien ngoai (chi dung stdlib sqlite3/csv/json).
Thread-safe (Lock) va dung WAL + busy_timeout de app.py (Qt6) va service.py (headless)
co the doc/ghi dong thoi cung 1 file DB ma khong bi lock.
"""
import csv
import datetime
import json
import os
import sqlite3
import threading
import time

ALLOWED_TABLES = ("events", "alerts", "env", "sessions")

_SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at REAL NOT NULL,
    node_id TEXT,
    seq INTEGER,
    event INTEGER,
    label TEXT,
    conf INTEGER,
    hr INTEGER,
    spo2 REAL,
    temp_c REAL,
    hum_rh REAL,
    press_hpa REAL,
    pm25 REAL,
    tvoc_ppb REAL,
    eco2_ppm REAL,
    lat REAL,
    lon REAL,
    valid_mask INTEGER,
    rssi_dbm REAL,
    gw_ts_ms REAL,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(recorded_at DESC);
CREATE INDEX IF NOT EXISTS idx_events_node ON events(node_id, recorded_at DESC);

CREATE TABLE IF NOT EXISTS alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at REAL NOT NULL,
    node_id TEXT,
    seq INTEGER,
    level TEXT,
    kind TEXT,
    label TEXT,
    conf INTEGER,
    spo2 REAL,
    gw_ts_ms REAL,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_alerts_ts ON alerts(recorded_at DESC);

CREATE TABLE IF NOT EXISTS env (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at REAL NOT NULL,
    gw_id TEXT,
    temp_c REAL,
    hum_rh REAL,
    press_hpa REAL,
    pm25 REAL,
    tvoc_ppb REAL,
    eco2_ppm REAL,
    valid_mask INTEGER,
    gw_ts_ms REAL,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_env_ts ON env(recorded_at DESC);

CREATE TABLE IF NOT EXISTS sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    recorded_at REAL NOT NULL,
    node_id TEXT,
    window_sec INTEGER,
    duration_sec INTEGER,
    risk TEXT,
    risk_label TEXT,
    wheeze_burden_pct REAL,
    audio_quality_pct REAL,
    n_total INTEGER,
    n_valid INTEGER,
    n_normal INTEGER,
    n_cough INTEGER,
    n_suspected INTEGER,
    n_wheeze INTEGER,
    hr_avg REAL,
    hr_max REAL,
    spo2_avg REAL,
    spo2_min REAL,
    env_pm25 REAL,
    env_note TEXT,
    advice TEXT,
    raw_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_sessions_ts ON sessions(recorded_at DESC);
"""

_CSV_COLUMNS = {
    "events": (
        "id", "recorded_iso", "node_id", "seq", "event", "label", "conf",
        "hr", "spo2", "temp_c", "hum_rh", "press_hpa", "pm25",
        "tvoc_ppb", "eco2_ppm", "lat", "lon", "valid_mask", "rssi_dbm", "gw_ts_ms",
    ),
    "alerts": (
        "id", "recorded_iso", "node_id", "seq", "level", "kind", "label",
        "conf", "spo2", "gw_ts_ms",
    ),
    "env": (
        "id", "recorded_iso", "gw_id", "temp_c", "hum_rh", "press_hpa",
        "pm25", "tvoc_ppb", "eco2_ppm", "valid_mask", "gw_ts_ms",
    ),
    "sessions": (
        "id", "recorded_iso", "node_id", "window_sec", "duration_sec",
        "risk", "risk_label", "wheeze_burden_pct", "audio_quality_pct",
        "n_total", "n_valid", "n_normal", "n_cough", "n_suspected", "n_wheeze",
        "hr_avg", "hr_max", "spo2_avg", "spo2_min", "env_pm25", "env_note", "advice",
    ),
}


def _spo2_pct(raw):
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return round(raw / 100.0, 2) if raw > 100.0 else float(raw)
    return None


def _fmt_iso(ts):
    try:
        return datetime.datetime.fromtimestamp(float(ts)).strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, TypeError, OSError):
        return ""


class HistoryDB:
    """SQLite WAL storage cho Asthma AIoT (events, alerts, env, sessions)."""

    def __init__(self, path):
        self.path = path
        if path != ":memory:":
            parent = os.path.dirname(os.path.abspath(path))
            if parent:
                os.makedirs(parent, exist_ok=True)
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False, timeout=5.0)
        self._conn.row_factory = sqlite3.Row
        with self._lock:
            if path != ":memory:":
                self._conn.execute("PRAGMA journal_mode=WAL;")
                self._conn.execute("PRAGMA synchronous=NORMAL;")
            self._conn.execute("PRAGMA busy_timeout=5000;")
            self._conn.executescript(_SCHEMA_SQL)
            self._conn.commit()
        self.written = 0
        self.errors = 0

    @classmethod
    def from_env(cls, default_path=None):
        """Mo DB theo bien moi truong DASHBOARD_DB ('off'/'0'/'none' de tat)."""
        raw = os.environ.get("DASHBOARD_DB")
        if raw is not None:
            s = raw.strip()
            if s.lower() in ("off", "0", "none", "false", ""):
                return None
            return cls(s)
        if default_path is None:
            default_path = os.path.join(
                os.path.dirname(os.path.abspath(__file__)),
                "asthma_history.db",
            )
        return cls(default_path)

    # --- callbacks (khong bao gio raise) ---
    def on_event(self, record):
        if not isinstance(record, dict):
            return
        try:
            now = time.time()
            raw = json.dumps(record, ensure_ascii=False, separators=(",", ":"))
            with self._lock:
                self._conn.execute(
                    """INSERT INTO events (
                        recorded_at, node_id, seq, event, label, conf, hr, spo2,
                        temp_c, hum_rh, press_hpa, pm25, tvoc_ppb, eco2_ppm,
                        lat, lon, valid_mask, rssi_dbm, gw_ts_ms, raw_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        now,
                        record.get("node_id"),
                        record.get("seq"),
                        record.get("event"),
                        record.get("label"),
                        record.get("conf"),
                        record.get("hr"),
                        _spo2_pct(record.get("spo2")),
                        record.get("temp_c"),
                        record.get("hum_rh"),
                        record.get("press_hpa"),
                        record.get("pm25"),
                        record.get("tvoc_ppb"),
                        record.get("eco2_ppm"),
                        record.get("lat"),
                        record.get("lon"),
                        record.get("valid_mask"),
                        record.get("rssi_dbm"),
                        record.get("gw_ts_ms"),
                        raw,
                    ),
                )
                self._conn.commit()
                self.written += 1
        except Exception:
            self.errors += 1

    def on_alert(self, alert):
        if not isinstance(alert, dict):
            return
        try:
            now = time.time()
            raw = json.dumps(alert, ensure_ascii=False, separators=(",", ":"))
            with self._lock:
                self._conn.execute(
                    """INSERT INTO alerts (
                        recorded_at, node_id, seq, level, kind, label, conf,
                        spo2, gw_ts_ms, raw_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        now,
                        alert.get("node_id"),
                        alert.get("seq"),
                        alert.get("level"),
                        alert.get("kind"),
                        alert.get("label"),
                        alert.get("conf"),
                        _spo2_pct(alert.get("spo2")),
                        alert.get("gw_ts_ms"),
                        raw,
                    ),
                )
                self._conn.commit()
                self.written += 1
        except Exception:
            self.errors += 1

    def on_env(self, env):
        if not isinstance(env, dict):
            return
        try:
            now = time.time()
            raw = json.dumps(env, ensure_ascii=False, separators=(",", ":"))
            with self._lock:
                self._conn.execute(
                    """INSERT INTO env (
                        recorded_at, gw_id, temp_c, hum_rh, press_hpa, pm25,
                        tvoc_ppb, eco2_ppm, valid_mask, gw_ts_ms, raw_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        now,
                        env.get("gw_id"),
                        env.get("temp_c"),
                        env.get("hum_rh"),
                        env.get("press_hpa"),
                        env.get("pm25"),
                        env.get("tvoc_ppb"),
                        env.get("eco2_ppm"),
                        env.get("valid_mask"),
                        env.get("gw_ts_ms"),
                        raw,
                    ),
                )
                self._conn.commit()
                self.written += 1
        except Exception:
            self.errors += 1

    def on_session(self, summary):
        if not isinstance(summary, dict):
            return
        try:
            now = time.time()
            raw = json.dumps(summary, ensure_ascii=False, separators=(",", ":"))
            with self._lock:
                self._conn.execute(
                    """INSERT INTO sessions (
                        recorded_at, node_id, window_sec, duration_sec, risk, risk_label,
                        wheeze_burden_pct, audio_quality_pct, n_total, n_valid, n_normal,
                        n_cough, n_suspected, n_wheeze, hr_avg, hr_max, spo2_avg, spo2_min,
                        env_pm25, env_note, advice, raw_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        now,
                        summary.get("node_id"),
                        summary.get("window_sec"),
                        summary.get("duration_sec"),
                        summary.get("risk"),
                        summary.get("risk_label"),
                        summary.get("wheeze_burden_pct"),
                        summary.get("audio_quality_pct"),
                        summary.get("n_total"),
                        summary.get("n_valid"),
                        summary.get("n_normal"),
                        summary.get("n_cough"),
                        summary.get("n_suspected"),
                        summary.get("n_wheeze"),
                        summary.get("hr_avg"),
                        summary.get("hr_max"),
                        summary.get("spo2_avg"),
                        summary.get("spo2_min"),
                        summary.get("env_pm25"),
                        summary.get("env_note"),
                        summary.get("advice"),
                        raw,
                    ),
                )
                self._conn.commit()
                self.written += 1
        except Exception:
            self.errors += 1

    # --- query & export ---
    def counts(self):
        out = {}
        with self._lock:
            for tbl in ALLOWED_TABLES:
                row = self._conn.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()
                out[tbl] = int(row[0]) if row else 0
        return out

    def query_table(self, table="events", limit=500, since_epoch=None):
        if table not in ALLOWED_TABLES:
            raise ValueError(f"Unsupported table: {table}")
        lim = max(1, int(limit))
        with self._lock:
            if since_epoch is not None:
                rows = self._conn.execute(
                    f"SELECT * FROM {table} WHERE recorded_at >= ? ORDER BY id DESC LIMIT ?",
                    (float(since_epoch), lim),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    f"SELECT * FROM {table} ORDER BY id DESC LIMIT ?",
                    (lim,),
                ).fetchall()
        res = []
        for r in rows:
            d = dict(r)
            d.pop("raw_json", None)
            d["recorded_iso"] = _fmt_iso(d.get("recorded_at"))
            res.append(d)
        return res

    def export_csv(self, out_path, table="events", limit=10000):
        """Xuat bang ra CSV UTF-8 BOM (mo bang Excel khong loi dau tieng Viet)."""
        if table not in ALLOWED_TABLES:
            raise ValueError(f"Unsupported table: {table}")
        rows = self.query_table(table=table, limit=limit)
        parent = os.path.dirname(os.path.abspath(out_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        cols = _CSV_COLUMNS[table]
        with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            for r in rows:
                w.writerow({c: ("" if r.get(c) is None else r.get(c)) for c in cols})
        return len(rows)

    def export_json(self, out_path, limit=10000):
        """Xuat bao cao tong hop JSON (events, alerts, sessions, env)."""
        parent = os.path.dirname(os.path.abspath(out_path))
        if parent:
            os.makedirs(parent, exist_ok=True)
        payload = {
            "exported_at": _fmt_iso(time.time()),
            "db_path": self.path,
            "counts": self.counts(),
            "events": self.query_table("events", limit=limit),
            "alerts": self.query_table("alerts", limit=limit),
            "sessions": self.query_table("sessions", limit=limit),
            "env": self.query_table("env", limit=limit),
        }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return payload["counts"]

    def close(self):
        with self._lock:
            if self._conn is not None:
                try:
                    self._conn.close()
                finally:
                    self._conn = None
