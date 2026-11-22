"""service.py: build thuan (khong mang) + main thoat sach khi Ctrl-C."""


def test_build_wires_callbacks_and_no_persistence():
    from dashboard.service import build
    seen = []
    store, bridge = build({"on_event": seen.append, "on_alert": seen.append,
                           "host": "127.0.0.1", "port": 18839})
    assert store._path is None  # khong ghi file, khong tranh dashboard
    assert bridge.store is store and bridge.state == "offline"


def test_main_without_firebase_still_starts(monkeypatch, tmp_path):
    from dashboard import service
    monkeypatch.setenv("DASHBOARD_DB", str(tmp_path / "svc_test.db"))
    monkeypatch.setattr(service, "FirebaseSink", type("S", (), {"from_env": staticmethod(lambda: None)}))
    monkeypatch.setattr(service, "TelegramSink", type("T", (), {"from_env": staticmethod(lambda: None)}))
    monkeypatch.setattr(service.Bridge, "start", lambda self: None)
    monkeypatch.setattr(service.time, "sleep", lambda s: (_ for _ in ()).throw(KeyboardInterrupt))
    assert service.main() == 0  # Ctrl-C -> thoat sach
    assert (tmp_path / "svc_test.db").exists()
