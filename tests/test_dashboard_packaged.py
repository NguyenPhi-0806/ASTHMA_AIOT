"""Ban dong goi nop NCKH phai chay dung bang ban demo (truoc day cham 4 ngay)."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "Final_Project_NCKH", "Dashboard_Qt6")
LIVE = os.path.join(ROOT, "dashboard")
FILES = ["store.py", "app.py", "mqtt_bridge.py", "qml/Main.qml"]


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
