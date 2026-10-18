"""Dashboard store: parse CompleteRecord JSON, history, alerts. No Qt import.
Thread-safe: paho callback thread writes, Qt timer thread reads (Lock)."""
import collections
import json
import threading

EVENT_LABELS = {0: "NON_ASTHMA", 1: "NON_ASTHMA", 2: "NON_ASTHMA",
                3: "ASTHMA_LIKE", 4: "ASTHMA_LIKE",
                5: "NON_ASTHMA", 6: "NON_ASTHMA"}  # 5/6 UNCERTAIN/BAD_AUDIO: hien thi, khong bao
ALERT_EVENTS = {3: "watch", 4: "high"}

MAX_EVENTS = 500
MAX_ALERTS = 100
MAX_RAW_BYTES = 4096  # CompleteRecord ~300B; hon la rac/tan cong


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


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
        # Gateway chi gui hr/spo2 khi do duoc (key presence = valid).
        hr = node.get("hr", 0)
        if _is_int(hr) and 0 < hr <= 300:
            r["hr"] = hr
        spo2 = node.get("spo2", 0xFFFF)
        if _is_int(spo2) and spo2 != 0xFFFF:
            if not 0 < spo2 <= 10000:
                return None
            r["spo2"] = spo2
        for k in ("temp_c", "hum_rh", "press_hpa", "tvoc_ppb",
                  "eco2_ppm", "lat", "lon"):
            src = node.get(k, d.get(k, None))
            if src is None:
                continue
            if not _is_num(src):
                return None
            r[k] = src
        if "utc" in node or "utc" in d:
            u = node.get("utc", d.get("utc"))
            if not isinstance(u, str) or len(u) > 32:
                return None
            r["utc"] = u
    except (TypeError, ValueError, AttributeError):
        return None
    return r


class Store:
    def __init__(self):
        self._lock = threading.Lock()
        self.events = collections.deque(maxlen=MAX_EVENTS)
        self.alerts = collections.deque(maxlen=MAX_ALERTS)
        self.status = {}
        self.drops = 0

    def add(self, record):
        if not isinstance(record, dict):
            with self._lock:
                self.drops += 1
            return False
        for k in ("seq", "event", "conf", "label"):
            if k not in record:
                with self._lock:
                    self.drops += 1
                return False
        with self._lock:
            self.events.appendleft(record)
            level = ALERT_EVENTS.get(record.get("event"))
            if level:
                self.alerts.appendleft({
                    "level": level,
                    "seq": record.get("seq"),
                    "conf": record.get("conf", 0),
                    "label": record.get("label"),
                    "ts": record.get("gw_ts_ms"),
                })
        return True

    def snapshot(self):
        """Copy duoi lock cho Qt timer (khong iterate deque dang bi ghi)."""
        with self._lock:
            return ([dict(e) for e in self.events],
                    [dict(a) for a in self.alerts],
                    dict(self.status))

    def set_status(self, status):
        if isinstance(status, dict):
            with self._lock:
                self.status = status
