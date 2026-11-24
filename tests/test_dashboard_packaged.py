"""Ban dong goi nop NCKH phai chay dung bang ban demo (truoc day cham 4 ngay)."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "Final_Project_NCKH", "dashboard")
LIVE = os.path.join(ROOT, "dashboard")
FILES = [
    "store.py",
    "app.py",
    "mqtt_bridge.py",
    "session_tracker.py",
    "history_db.py",
    "service.py",
    "telegram_sink.py",
    "firebase_sink.py",
    "asthma-bridge.service",
    "telegram.env.example",
    "qml/Main.qml",
    "qml/components/Theme.qml",
    "qml/components/Sparkline.qml",
    "qml/components/MetricTile.qml",
    "qml/components/SensorChip.qml",
]


def test_dong_goi_chay_duoc_theo_readme():
    """README goi 'python3 app.py' trong thu muc dashboard -> phai chay that."""
    import subprocess
    r = subprocess.run(["python3", "app.py", "--selftest"], cwd=PKG,
                       capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr[-500:]
    assert "SELFTEST events=3 alerts=1" in r.stdout


def test_dong_goi_giong_ban_chay():
    for f in FILES:
        a = open(os.path.join(PKG, f), "rb").read()
        b = open(os.path.join(LIVE, f), "rb").read()
        assert a == b, f


def test_dong_goi_bao_duoc_ca_ho():
    spec = importlib.util.spec_from_file_location("pkg_store", os.path.join(PKG, "store.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.EVENT_LABELS[2] == "ASTHMA_LIKE"
    assert m.ALERT_EVENTS[2] == "watch"
