"""Tong hop ket qua theo phien do (mac dinh 15 phut) cho Asthma AIoT.

Thiet ke 2 tang:
  - Tang 1 (Store): canh bao tuc thoi khi kho khe/SpO2 thap.
  - Tang 2 (SessionTracker): gom su kien theo phien (vi du 15 phut, hoac 1-2 phut khi demo),
    tinh Wheeze Burden %, chi so vitals, muc do rui ro 3 cap (low/moderate/high)
    va gui 1 ban bao cao de hieu ve app + push notification.

Khong import Qt/Firebase; thread-safe (Lock).
"""
import threading
import time

DEFAULT_WINDOW_SEC = 900  # 15 phut

RISK_META = {
    "low": {
        "label": "Ổn định",
        "advice": "Chưa ghi nhận dấu hiệu khò khè đáng ngại. Tiếp tục theo dõi bình thường.",
    },
    "moderate": {
        "label": "Cần theo dõi",
        "advice": "Có dấu hiệu khò khè rời rạc hoặc ho nhiều. Nên nghỉ ngơi và đo lại sau 15 phút.",
    },
    "high": {
        "label": "Cảnh báo cao",
        "advice": "Khò khè lặp lại nhiều hoặc SpO2 thấp. Cần chú ý theo dõi sát và tham khảo hướng dẫn bác sĩ.",
    },
    "insufficient": {
        "label": "Chưa đủ dữ liệu",
        "advice": "Âm thanh môi trường quá ồn hoặc chưa đủ mẫu hợp lệ. Hãy đo lại ở nơi yên tĩnh hơn.",
    },
}
DISCLAIMER = "Chỉ hỗ trợ theo dõi, không thay thế chẩn đoán y khoa."


class _Bucket:
    __slots__ = (
        "node_id", "started_at", "last_at",
        "n_total", "n_normal", "n_cough", "n_suspected", "n_wheeze",
        "n_uncertain", "n_bad_audio",
        "hrs", "spo2s",
    )

    def __init__(self, node_id, now):
        self.node_id = node_id
        self.started_at = now
        self.last_at = now
        self.n_total = 0
        self.n_normal = 0
        self.n_cough = 0
        self.n_suspected = 0
        self.n_wheeze = 0
        self.n_uncertain = 0
        self.n_bad_audio = 0
        self.hrs = []
        self.spo2s = []


def _env_notes(env):
    """Phan tich yeu to moi truong (PM2.5, do am) co the kich phat hen."""
    if not isinstance(env, dict):
        return []
    notes = []
    pm25 = env.get("pm25")
    if isinstance(pm25, (int, float)) and not isinstance(pm25, bool):
        if pm25 >= 55.0:
            notes.append("Bụi mịn PM2.5 rất cao (%.0f µg/m³) — dễ kích phát cơn hen" % pm25)
        elif pm25 >= 35.0:
            notes.append("Bụi mịn PM2.5 tăng (%.0f µg/m³) — nên đóng cửa/lọc khí" % pm25)
    hum = env.get("hum_rh")
    if isinstance(hum, (int, float)) and not isinstance(hum, bool):
        if hum >= 80.0:
            notes.append("Độ ẩm cao (%.0f%%) — dễ gây nặng ngực/nấm mốc" % hum)
        elif hum <= 30.0:
            notes.append("Không khí quá khô (%.0f%%) — dễ kích ứng đường thở" % hum)
    return notes


def summarize_bucket(b, ended_at, window_sec, env=None):
    """Chuyen 1 bucket thanh dict SessionSummary de ghi Firestore & hien thi app."""
    n_valid = b.n_normal + b.n_cough + b.n_suspected + b.n_wheeze
    audio_quality_pct = round(100.0 * n_valid / b.n_total, 1) if b.n_total else 0.0
    wheeze_burden_pct = (
        round(100.0 * (b.n_wheeze + 0.5 * b.n_suspected) / n_valid, 1)
        if n_valid else 0.0
    )

    hr_avg = round(sum(b.hrs) / len(b.hrs), 1) if b.hrs else None
    hr_max = max(b.hrs) if b.hrs else None
    spo2_avg = round(sum(b.spo2s) / len(b.spo2s) / 100.0, 1) if b.spo2s else None
    spo2_min = round(min(b.spo2s) / 100.0, 1) if b.spo2s else None

    if n_valid == 0:
        risk = "insufficient"
    elif (
        b.n_wheeze >= 3
        or wheeze_burden_pct >= 15.0
        or (spo2_min is not None and spo2_min < 92.0)
        or (spo2_min is not None and spo2_min < 94.0 and (b.n_wheeze + b.n_suspected) >= 1)
    ):
        risk = "high"
    elif b.n_wheeze >= 1 or b.n_suspected >= 2 or b.n_cough >= 5:
        risk = "moderate"
    else:
        risk = "low"

    meta = RISK_META[risk]
    duration_sec = max(1, int(round(ended_at - b.started_at)))
    env_d = env if isinstance(env, dict) else {}
    notes = _env_notes(env_d)
    return {
        "node_id": b.node_id,
        "window_sec": int(window_sec),
        "duration_sec": duration_sec,
        "started_epoch": int(b.started_at),
        "ended_epoch": int(ended_at),
        "risk": risk,
        "risk_label": meta["label"],
        "advice": meta["advice"],
        "disclaimer": DISCLAIMER,
        "n_total": b.n_total,
        "n_valid": n_valid,
        "n_normal": b.n_normal,
        "n_cough": b.n_cough,
        "n_suspected": b.n_suspected,
        "n_wheeze": b.n_wheeze,
        "n_uncertain": b.n_uncertain,
        "n_bad_audio": b.n_bad_audio,
        "audio_quality_pct": audio_quality_pct,
        "wheeze_burden_pct": wheeze_burden_pct,
        "hr_avg": hr_avg,
        "hr_max": hr_max,
        "spo2_avg": spo2_avg,
        "spo2_min": spo2_min,
        "env_pm25": env_d.get("pm25"),
        "env_temp_c": env_d.get("temp_c"),
        "env_hum_rh": env_d.get("hum_rh"),
        "env_note": "; ".join(notes),
    }


class SessionTracker:
    def __init__(self, window_sec=DEFAULT_WINDOW_SEC, on_summary=None, clock=None):
        self._window_sec = max(10, int(window_sec))
        self._on_summary = on_summary
        self._clock = clock or time.time
        self._lock = threading.Lock()
        self._buckets = {}  # node_id -> _Bucket
        self._env = None

    def set_env(self, env):
        """Cap nhat thong so moi truong moi nhat tu Gateway (PM2.5, nhiet do, do am)."""
        if isinstance(env, dict):
            with self._lock:
                self._env = dict(env)

    @property
    def window_sec(self):
        return self._window_sec

    def _emit(self, summary):
        if self._on_summary is None:
            return
        try:
            self._on_summary(dict(summary))
        except Exception:
            pass

    def add(self, record, now=None):
        """Ghi nhan 1 su kien vao phien hien tai; neu het cua so thi chot phien cu."""
        if not isinstance(record, dict) or "event" not in record:
            return None
        t = self._clock() if now is None else float(now)
        nid = record.get("node_id") or "unknown"
        emitted = None
        with self._lock:
            b = self._buckets.get(nid)
            if b is not None and t - b.started_at >= self._window_sec:
                emitted = summarize_bucket(b, t, self._window_sec, self._env)
                b = None
            if b is None:
                b = _Bucket(nid, t)
                self._buckets[nid] = b
            b.last_at = t
            b.n_total += 1
            ev = record.get("event")
            if ev in (0, 1):
                b.n_normal += 1
            elif ev == 2:
                b.n_cough += 1
            elif ev == 3:
                b.n_suspected += 1
            elif ev == 4:
                b.n_wheeze += 1
            elif ev == 5:
                b.n_uncertain += 1
            elif ev == 6:
                b.n_bad_audio += 1
            hr = record.get("hr")
            if isinstance(hr, int) and not isinstance(hr, bool) and 0 < hr <= 300:
                b.hrs.append(hr)
            spo2 = record.get("spo2")
            if isinstance(spo2, int) and not isinstance(spo2, bool) and 0 < spo2 <= 10000:
                b.spo2s.append(spo2)
        if emitted is not None:
            self._emit(emitted)
        return emitted

    def flush_expired(self, now=None):
        """Chot cac phien da du thoi gian (goi dinh ky moi giay trong service loop)."""
        t = self._clock() if now is None else float(now)
        ready = []
        with self._lock:
            done_ids = [
                nid for nid, b in self._buckets.items()
                if b.n_total > 0 and t - b.started_at >= self._window_sec
            ]
            for nid in done_ids:
                b = self._buckets.pop(nid)
                ready.append(summarize_bucket(b, t, self._window_sec, self._env))
        for s in ready:
            self._emit(s)
        return ready

    def flush_all(self, now=None):
        """Chot toan bo phien dang do (khi tat service hoac ket thuc thu cong)."""
        t = self._clock() if now is None else float(now)
        ready = []
        with self._lock:
            for nid in list(self._buckets.keys()):
                b = self._buckets.pop(nid)
                if b.n_total > 0:
                    ready.append(summarize_bucket(b, t, self._window_sec, self._env))
        for s in ready:
            self._emit(s)
        return ready
