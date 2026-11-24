"""Dashboard store: parse CompleteRecord JSON, history, alerts. No Qt import.
Thread-safe: paho callback thread writes, Qt timer thread reads (Lock)."""
import collections
import json
import math
import threading
import time

EVENT_LABELS = {0: "NON_ASTHMA", 1: "NON_ASTHMA", 2: "ASTHMA_LIKE",
                3: "ASTHMA_LIKE", 4: "ASTHMA_LIKE",
                5: "UNCERTAIN", 6: "BAD_AUDIO"}  # 2 Ho / 3 nghi kho khe / 4 kho khe = giong hen; 5/6 hien mau xam, khong bao
ALERT_EVENTS = {2: "watch", 3: "watch", 4: "high"}  # Ho = watch (chua chac chan), kho khe = high

# conf = XAC SUAT CUA CHINH LOP DUOC BAO (03/11/2026), khong con la max(3 lop) nhu firmware cu
# (max cu lam "ho nhe" hien WHEEZE 97% trong khi p_wheeze chi 0.55):
#   event 2 (ho)          -> p_cough
#   event 3/4 (nghi/kho khe) -> p_wheeze DA PLATT
# Platt la thang cua AI_WHEEZE_T_ALERT (0.3400) / T_CONFIRM (0.4650) nen khi event=4 thi
# conf luon >= ~31%. Nguong 30 nay vi vay chi con tac dung voi event 2 (ho).
ALERT_MIN_CONF = 30  # conf duoi nguong: ghi event, khong bao (chong spam SUSPECTED yeu)
ALERT_COOLDOWN_MS = 30000  # theo gw_ts_ms moi node; ts chay nguoc (reboot GW) -> reset
SPO2_LOW = 9200  # SpO2 x100: 9200 = 92.00% (nguong goi y, chua phai chi dinh y te)
SPO2_COOLDOWN_MS = 300000  # 5 phut / node
MAX_EVENTS = 500
MAX_ALERTS = 100
MAX_TREND = 30  # 30 diem gan nhat cho Sparkline realtime tren Qt6
MAX_RAW_BYTES = 4096  # CompleteRecord ~300B; hon la rac/tan cong
MAX_SEEN_KEYS = 1000  # dedup (node_id,seq) gan nhat
TREND_FIELDS = ("wheeze_conf", "hr", "spo2", "temp_c", "hum_rh", "pm25")

# Ban tin moi truong (topic asthma/env): range hop ly, field sai kieu bi bo rieng.
ENV_RANGES = {"temp_c": (-40.0, 85.0), "hum_rh": (0.0, 100.0),
              "press_hpa": (300.0, 1100.0), "pm25": (0.0, 1000.0)}
ENV_PASSTHROUGH = ("gw_id", "valid_mask", "gw_ts_ms", "gw_epoch")
STALE_TELEMETRY_MS = 300000  # 5 phut: qua nguong gan nhan stale nhung van giu gia tri hop le cuoi


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _is_valid_gps(lat, lon):
    """Toa do hop le: trong [-90..90]/[-180..180] va khong phai null-island (0, 0)."""
    if not (_is_num(lat) and _is_num(lon)):
        return False
    if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
        return False
    if abs(lat) < 1e-6 and abs(lon) < 1e-6:
        return False
    return True


def parse_record(raw):
    """Parse one CompleteRecord. Returns dict or None (garbage never raises)."""
    try:
        if isinstance(raw, (bytes, bytearray)):
            raw = bytes(raw)
            if len(raw) > MAX_RAW_BYTES:
                return None
            raw = raw.decode("utf-8")
        elif not isinstance(raw, str):
            return None
        if len(raw) > MAX_RAW_BYTES:
            return None
        d = json.loads(raw)
    except (ValueError, UnicodeDecodeError, TypeError):
        return None
    if not isinstance(d, dict):
        return None
    node = d.get("node")
    if not isinstance(node, dict):
        return None
    try:
        seq = node.get("seq", d.get("seq"))
        event = node["event"]
        conf = node.get("conf", 0)
        if not _is_int(seq) or not _is_int(event) or not _is_int(conf):
            return None
        if event not in EVENT_LABELS or not 0 <= conf <= 100:
            return None
        mask = d.get("valid_mask", 0)
        if not _is_int(mask) or not 0 <= mask <= 0xFFFF:
            return None
        rssi = d.get("rssi_dbm")
        if rssi is not None and not _is_num(rssi):
            return None
        ts = d.get("gw_ts_ms")
        if ts is not None and not _is_num(ts):
            return None
        r = {"seq": seq, "event": event, "conf": conf,
             "label": EVENT_LABELS[event],
             "valid_mask": mask, "rssi_dbm": rssi, "gw_ts_ms": ts}
        nid = node.get("node_id")
        if nid is not None:
            if (not isinstance(nid, str) or len(nid) != 12 or
                    any(c not in "0123456789abcdefABCDEF" for c in nid)):
                return None
            r["node_id"] = nid.lower()
        for k in ("gw_epoch", "time_ok"):
            v = d.get(k)
            if v is not None:
                if not _is_int(v):
                    return None
                r[k] = v
        # Gateway chi gui hr/spo2 khi do duoc (key presence = valid).
        hr = node.get("hr", 0)
        if _is_int(hr) and 0 < hr <= 300:
            r["hr"] = hr
        spo2 = node.get("spo2", 0xFFFF)
        if _is_int(spo2) and spo2 != 0xFFFF:
            if not 0 < spo2 <= 10000:
                return None
            r["spo2"] = spo2
        bad_reason = node.get("bad_reason")
        if bad_reason is not None:
            if not isinstance(bad_reason, str) or len(bad_reason) > 24:
                return None
            r["bad_reason"] = bad_reason
        for k in ("temp_c", "hum_rh", "press_hpa", "pm25", "tvoc_ppb", "eco2_ppm"):
            src = node.get(k, d.get(k, None))
            if src is None:
                continue
            if not _is_num(src):
                return None
            if k in ENV_RANGES:
                lo, hi = ENV_RANGES[k]
                if not lo <= src <= hi:
                    continue
            r[k] = src
        lat = node.get("lat", d.get("lat", None))
        lon = node.get("lon", d.get("lon", None))
        if lat is not None or lon is not None:
            if not (_is_num(lat) and _is_num(lon)):
                return None
            if _is_valid_gps(lat, lon):
                r["lat"] = float(lat)
                r["lon"] = float(lon)
        if "utc" in node or "utc" in d:
            u = node.get("utc", d.get("utc"))
            if not isinstance(u, str) or len(u) > 32:
                return None
            r["utc"] = u
    except (TypeError, ValueError, AttributeError):
        return None
    return r


class Store:
    def __init__(self, path=None, on_event=None, on_alert=None, on_env=None):
        self._lock = threading.Lock()
        self.events = collections.deque(maxlen=MAX_EVENTS)
        self.alerts = collections.deque(maxlen=MAX_ALERTS)
        self.status = {}
        self.drops = 0
        self.env = None  # ban tin moi truong moi nhat (khong luu lich su)
        self._last_valid = {}  # field -> {"value": ..., "ts_ms": ..., "wall_ms": ..., "seq": ...}
        self._trends = {k: collections.deque(maxlen=MAX_TREND) for k in TREND_FIELDS}
        self._seen = set()  # (node_id, seq) da nhan: chong double-alert khi GW reboot/retry
        self._last_alert_ts = {}  # node_id -> gw_ts_ms bao cuoi (cooldown)
        self._spo2_last_alert = {}  # node_id -> gw_ts_ms bao spo2 cuoi (cooldown 5 phut)
        self._path = path
        self._on_event = on_event
        self._on_alert = on_alert
        self._on_env = on_env
        if path:
            self.load()

    @staticmethod
    def _emit(cb, payload):
        """Goi callback ngoai lock; loi cua sink khong duoc lam hong luong MQTT."""
        if cb is None:
            return
        try:
            cb(dict(payload))
        except Exception:
            pass

    def _drop(self):
        with self._lock:
            self.drops += 1
        return False

    def count_drop(self):
        """Ghi nhan 1 tin bi bo ngoai parse (topic la, queue tran). Khong bao gio raise."""
        with self._lock:
            self.drops += 1

    def _update_last_valid_locked(self, data, seq=None):
        """Giu gia tri hop le gan nhat cho tung truong (khong ghi de thanh null/0 khi goi sau thieu)."""
        now_wall = int(time.time() * 1000)
        ts = data.get("gw_ts_ms")
        ts_val = int(ts) if _is_num(ts) else None
        for k in ("hr", "spo2", "temp_c", "hum_rh", "press_hpa", "pm25", "tvoc_ppb", "eco2_ppm"):
            v = data.get(k)
            if v is not None:
                self._last_valid[k] = {"value": v, "ts_ms": ts_val, "wall_ms": now_wall, "seq": seq}
        lat, lon = data.get("lat"), data.get("lon")
        if _is_valid_gps(lat, lon):
            self._last_valid["gps"] = {
                "value": {"lat": float(lat), "lon": float(lon), "utc": data.get("utc", "")},
                "ts_ms": ts_val, "wall_ms": now_wall, "seq": seq,
            }
        # Cap nhat chuoi trend 30 diem cho Sparkline Qt6 (cu -> moi).
        for k in ("hr", "temp_c", "hum_rh", "pm25"):
            v = data.get(k)
            if v is not None:
                self._trends[k].append(float(v))
        if data.get("spo2") is not None:
            self._trends["spo2"].append(round(float(data["spo2"]) / 100.0, 1))
        ev = data.get("event")
        if _is_int(ev):
            # bieu dien muc nghi kho khe (event 3/4 lay conf; event khac = 0)
            wz_val = float(data.get("conf", 0)) if ev in (3, 4) else 0.0
            self._trends["wheeze_conf"].append(wz_val)

    def trends_snapshot(self):
        """Copy thread-safe cac chuoi 30 diem cho Canvas Sparkline."""
        with self._lock:
            return {k: list(v) for k, v in self._trends.items()}

    def env_snapshot(self):
        """Copy thread-safe ban tin moi truong gan nhat (hoac {})."""
        with self._lock:
            return dict(self.env) if isinstance(self.env, dict) else {}

    def last_valid_snapshot(self, now_ts_ms=None, now_wall_ms=None, stale_ms=STALE_TELEMETRY_MS):
        """Copy thread-safe cac gia tri hop le gan nhat kem co stale va tuoi du lieu."""
        wall = int(time.time() * 1000) if now_wall_ms is None else int(now_wall_ms)
        out = {}
        with self._lock:
            for k, entry in self._last_valid.items():
                age_ms = None
                if (now_ts_ms is not None and entry["ts_ms"] is not None
                        and now_ts_ms >= entry["ts_ms"]):
                    age_ms = int(now_ts_ms - entry["ts_ms"])
                elif entry["wall_ms"] is not None:
                    age_ms = max(0, wall - int(entry["wall_ms"]))
                stale = (age_ms is not None and age_ms > stale_ms)
                val = dict(entry["value"]) if isinstance(entry["value"], dict) else entry["value"]
                out[k] = {
                    "value": val,
                    "ts_ms": entry["ts_ms"],
                    "seq": entry["seq"],
                    "age_s": None if age_ms is None else round(age_ms / 1000.0, 1),
                    "stale": stale,
                }
        return out

    def add(self, record):
        if not isinstance(record, dict):
            return self._drop()
        for k in ("seq", "event", "conf", "label"):
            if k not in record:
                return self._drop()
        key = (record.get("node_id"), record.get("seq"))
        new_alerts = []
        with self._lock:
            if key in self._seen:
                self.drops += 1
                return False
            self.events.appendleft(record)
            self._update_last_valid_locked(record, seq=record.get("seq"))
            if len(self._seen) >= MAX_SEEN_KEYS:
                self._seen.clear()
                self._last_alert_ts.clear()
                self._spo2_last_alert.clear()
            self._seen.add(key)
            level = ALERT_EVENTS.get(record.get("event"))
            if level and record.get("conf", 0) >= ALERT_MIN_CONF:
                ts = record.get("gw_ts_ms")
                last = self._last_alert_ts.get(key[0])
                if (isinstance(ts, (int, float)) and isinstance(last, (int, float))
                        and 0 <= ts - last < ALERT_COOLDOWN_MS):
                    pass  # trong cooldown 30s -> ghi event, khong bao lap
                else:
                    self._last_alert_ts[key[0]] = ts
                    new_alert = {
                        "kind": "cough" if record.get("event") == 2 else "wheeze",
                        "level": level,
                        "node_id": key[0],
                        "seq": record.get("seq"),
                        "conf": record.get("conf", 0),
                        "label": record.get("label"),
                        "ts": record.get("gw_ts_ms"),
                    }
                    self.alerts.appendleft(new_alert)
                    new_alerts.append(new_alert)
            # shortcut: cooldown spo2 khong luu qua restart, bao lai toi da 1 lan sau khi service khoi dong lai
            spo2 = record.get("spo2")
            if _is_int(spo2):
                if spo2 < SPO2_LOW:
                    ts = record.get("gw_ts_ms")
                    last = self._spo2_last_alert.get(key[0])
                    if (isinstance(ts, (int, float)) and isinstance(last, (int, float))
                            and 0 <= ts - last < SPO2_COOLDOWN_MS):
                        pass  # trong cooldown 5 phut -> ghi event, khong bao lap
                    else:
                        self._spo2_last_alert[key[0]] = ts
                        a = {"kind": "spo2", "level": "high", "spo2": spo2,
                             "node_id": key[0], "ts": ts}
                        self.alerts.appendleft(a)
                        new_alerts.append(a)
                else:
                    self._spo2_last_alert.pop(key[0], None)  # hoi phuc -> lan tut sau bao lai
        self._emit(self._on_event, record)
        for a in new_alerts:
            self._emit(self._on_alert, a)
        return True

    def snapshot(self):
        """Copy duoi lock cho Qt timer (khong iterate deque dang bi ghi)."""
        with self._lock:
            st = dict(self.status)
            st["drops"] = self.drops  # drop cuc bo luon hien thi, khong phu thuoc broker
            return ([dict(e) for e in self.events],
                    [dict(a) for a in self.alerts],
                    st)

    def save(self):
        """Ghi lich su ra disk (ghi atomic qua file tam). Khong bao gio raise."""
        if not self._path:
            return False
        try:
            import os
            tmp = self._path + ".tmp"
            with self._lock:
                data = {"events": [dict(e) for e in self.events],
                        "alerts": [dict(a) for a in self.alerts],
                        "last_alert_ts": dict(self._last_alert_ts)}
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, self._path)
            return True
        except (OSError, ValueError, TypeError):
            return False

    def load(self):
        """Nap lich su tu disk (chi o khoi dong). Khong bao gio raise."""
        if not self._path:
            return False
        try:
            with open(self._path, encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                return False
            with self._lock:
                for e in data.get("events", [])[:MAX_EVENTS]:
                    if isinstance(e, dict) and "seq" in e:
                        self.events.append(e)
                        self._seen.add((e.get("node_id"), e.get("seq")))
                for a in data.get("alerts", [])[:MAX_ALERTS]:
                    if isinstance(a, dict):
                        self.alerts.append(a)
                lat = data.get("last_alert_ts", {})
                if isinstance(lat, dict):
                    for k, v in lat.items():
                        if isinstance(v, (int, float)):
                            self._last_alert_ts[k] = v
            return True
        except (OSError, ValueError, TypeError, AttributeError):
            return False

    def set_env(self, env):
        """Giu ban tin moi truong moi nhat. Field sai kieu/ngoai range bi bo rieng,
        khong bo ca ban tin. Tra True neu co it nhat 1 field hop le hoac ban tin
        rong hop le (valid_mask:0 van la nhip song). Khong bao gio raise."""
        if not isinstance(env, dict):
            return self._drop()
        clean = {}
        for k, (lo, hi) in ENV_RANGES.items():
            v = env.get(k)
            if v is None:
                continue
            if not _is_num(v) or not lo <= v <= hi:
                continue
            clean[k] = v
        for k in ENV_PASSTHROUGH:
            v = env.get(k)
            if v is None:
                continue
            if k == "gw_id":
                if isinstance(v, str) and 0 < len(v) <= 32:
                    clean[k] = v
            elif _is_int(v):
                clean[k] = v
        if not clean:
            return self._drop()
        with self._lock:
            self.env = clean
            self._update_last_valid_locked(clean, seq=None)
        self._emit(self._on_env, clean)
        return True

    def set_status(self, status):
        if isinstance(status, dict):
            with self._lock:
                self.status = status
