"""Nhan phu tren dashboard: phan biet ho va kho khe du ca hai deu la ASTHMA_LIKE."""
from dashboard.app import _view_session


def _e(event, label, conf=60):
    return {"event": event, "label": label, "conf": conf, "seq": 1}


def test_sub_tach_ho_va_kho_khe():
    assert _view_session([_e(2, "ASTHMA_LIKE")])["sub"] == "Ho"
    assert _view_session([_e(3, "ASTHMA_LIKE")])["sub"] == "Kho khe"
    assert _view_session([_e(4, "ASTHMA_LIKE")])["sub"] == "Kho khe"


def test_sub_khong_de_len_nhan_khac():
    assert _view_session([_e(5, "UNCERTAIN")])["sub"] == "Kiem tra mic / do lai"
    assert _view_session([_e(1, "NON_ASTHMA", conf=10)])["sub"] == "Do tin cay thap"
    assert _view_session([_e(1, "NON_ASTHMA", conf=90)])["sub"] == ""
    assert _view_session([])["sub"] == ""
