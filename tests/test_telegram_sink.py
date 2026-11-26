"""Unit tests for TelegramSink (stdlib-only, no live network)."""
from dashboard.telegram_sink import TelegramSink


def test_wheeze_and_spo2_push_cough_skipped_by_default():
    posted = []
    s = TelegramSink("tok123", "111,222", post_fn=lambda url, body: posted.append((url, body)))
    s.on_alert({"kind": "cough", "level": "watch", "conf": 75, "node_id": "n1"})
    s.on_alert({"kind": "wheeze", "level": "high", "conf": 89, "node_id": "n1"})
    s.on_alert({"kind": "spo2", "level": "high", "spo2": 9000, "node_id": "n1"})
    s.flush()
    # 2 alerts x 2 chat_ids = 4 messages; cough skipped
    assert len(posted) == 4
    assert posted[0][0] == "https://api.telegram.org/bottok123/sendMessage"
    assert {p[1]["chat_id"] for p in posted[:2]} == {"111", "222"}
    assert "KHO KHE" in posted[0][1]["text"]
    assert "SpO2" in posted[2][1]["text"]
    assert s.sent == 4 and s.failed == 0


def test_cough_opt_in_and_session_format():
    posted = []
    s = TelegramSink("t", ["999"], notify_cough=True, post_fn=lambda u, b: posted.append(b))
    s.on_alert({"kind": "cough", "level": "watch", "conf": 70, "node_id": "n1"})
    s.on_session({
        "window_sec": 60, "risk": "high", "risk_label": "Canh bao cao",
        "wheeze_burden_pct": 25.0, "n_wheeze": 3, "n_suspected": 1, "n_cough": 2,
        "hr_avg": 92, "spo2_min": 91.0, "env_pm25": 48.0, "env_temp_c": 28.5, "env_hum_rh": 74.0,
        "advice": "Theo doi sat va lien he bac si",
    })
    s.flush()
    assert len(posted) == 2
    assert "HO" in posted[0]["text"]
    assert "25.0%" in posted[1]["text"] and "PM2.5: 48" in posted[1]["text"]


def test_offline_dedup_and_recovery():
    posted = []
    s = TelegramSink("t", "1", post_fn=lambda u, b: posted.append(b["text"]))
    s.on_offline("gw1", 650)
    s.on_offline("gw1", 700)  # dedup, khong spam
    s.on_online("gw1")
    s.on_online("gw1")  # dedup
    s.flush()
    assert len(posted) == 2
    assert "MAT KET NOI" in posted[0] and "KET NOI LAI" in posted[1]


def test_retry_once_and_count_failure():
    calls = [0]

    def flaky(url, body):
        calls[0] += 1
        if calls[0] == 1:
            raise TimeoutError("transient")

    s = TelegramSink("t", "1", post_fn=flaky)
    s.on_alert({"kind": "wheeze", "level": "high", "conf": 80})
    s.flush()
    assert s.sent == 1 and s.failed == 0

    s2 = TelegramSink("t", "1", post_fn=lambda u, b: (_ for _ in ()).throw(RuntimeError("down")))
    s2.on_alert({"kind": "wheeze", "level": "high", "conf": 80})
    s2.flush()
    assert s2.sent == 0 and s2.failed == 1


def test_from_env(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    assert TelegramSink.from_env() is None

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "abc:xyz")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "100, 200")
    monkeypatch.setenv("TELEGRAM_NOTIFY_COUGH", "1")
    s = TelegramSink.from_env()
    assert s is not None and s._chat_ids == ["100", "200"] and s._notify_cough is True
