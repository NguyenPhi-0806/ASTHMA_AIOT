"""Host test cho kenh Firebase + giao thuc ghep noi BLE cua Patient Node.

Bien dich `Final_Project_NCKH/Patient_Node/tests/host/fb_payload_host.cpp` (chi dung
header thuan `cloud/fb_payload.h` + `network/ble_prov_proto.h`), chay va kiem:
  - su kien nao duoc ghi len Firestore (chi canh bao + ket qua CHECK, khong audio)
  - JSON :commit hop le, dung kieu Firestore, idempotent (exists=false), dung hop dong field
  - doc JSON tra ve cua Google Auth, urlencode refresh token
  - CONFIG/STATUS/INFO BLE khop hop dong voi app Flutter
"""
import json
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(ROOT, "Final_Project_NCKH", "Patient_Node")
SRC = os.path.join(NODE, "tests", "host", "fb_payload_host.cpp")

pytestmark = pytest.mark.skipif(shutil.which("g++") is None, reason="can g++")


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    exe = str(tmp_path_factory.mktemp("fb") / "fb_payload_host")
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-Wno-format-nonliteral",
                    "-I", os.path.join(NODE, "main"), SRC, "-o", exe], check=True)
    res = subprocess.run([exe], check=True, capture_output=True, text=True)
    kv = {}
    for ln in res.stdout.splitlines():
        k, _, v = ln.partition("\t")
        kv[k] = v
    return kv


def _fields(write):
    return write["update"]["fields"]


def test_upload_policy(out):
    # MONITOR: chi SUSPECTED(3)/WHEEZE(4). CHECK: moi su kien hop le 1..6.
    for ev in range(8):
        assert out[f"upload_{ev}_0"] == ("1" if ev in (3, 4) else "0"), ev
        assert out[f"upload_{ev}_1"] == ("1" if 1 <= ev <= 6 else "0"), ev


def test_wheeze_event_commit(out):
    assert out["ev_wheeze_docid"] == "e0000000123"
    c = json.loads(out["ev_wheeze"])
    ev_w, dev_w = c["writes"]
    assert ev_w["update"]["name"] == (
        "projects/demo-proj/databases/(default)/documents/devices/DEV123abc/events/e0000000123")
    f = _fields(ev_w)
    assert f["ownerUid"] == {"stringValue": "OWNER456xyz"}
    assert f["type"]["stringValue"] == "WHEEZE"
    assert f["severity"]["stringValue"] == "high"
    assert f["source"]["stringValue"] == "MONITOR"
    assert f["pWheeze"]["doubleValue"] == pytest.approx(0.75)
    assert f["conf"] == {"integerValue": "75"}
    assert f["seq"] == {"integerValue": "123"}
    assert f["hr"] == {"integerValue": "82"}
    assert f["spo2"]["doubleValue"] == pytest.approx(96.5)
    assert "audio" not in json.dumps(f).lower()
    assert ev_w["currentDocument"] == {"exists": False}
    assert ev_w["updateTransforms"] == [{"fieldPath": "createdAt", "setToServerValue": "REQUEST_TIME"}]
    # Ghi 2: devices/{D}.lastEvent + lastSeen
    assert dev_w["update"]["name"].endswith("/documents/devices/DEV123abc")
    assert dev_w["updateMask"]["fieldPaths"] == ["lastEvent.type", "lastEvent.pWheeze"]
    assert {t["fieldPath"] for t in dev_w["updateTransforms"]} == {"lastEvent.at", "lastSeen"}


def test_bad_audio_check_event(out):
    f = _fields(json.loads(out["ev_bad"])["writes"][0])
    assert f["type"]["stringValue"] == "BAD_AUDIO"
    assert f["severity"]["stringValue"] == "info"
    assert f["source"]["stringValue"] == "CHECK"
    assert f["badReason"]["stringValue"] == "CLIPPING"
    assert f["pNormal"]["doubleValue"] == 1.0 and f["pCough"]["doubleValue"] == 0.0
    assert "hr" not in f and "spo2" not in f and "test" not in f


def test_monitor_summary(out):
    assert out["sum_docid"] == "m0000000009abcdef01"
    f = _fields(json.loads(out["ev_summary"])["writes"][0])
    assert f["type"]["stringValue"] == "MONITOR_SUMMARY"
    assert f["severity"]["stringValue"] == "info"
    assert f["durationSec"] == {"integerValue": "3600"}
    assert [f[k]["integerValue"] for k in ("nNormal", "nCough", "nSuspected", "nWheeze", "nBad")] == \
        ["50", "4", "2", "1", "3"]
    # ty le khokhe = (1 + 0.5*2) / 57
    assert f["pWheeze"]["doubleValue"] == pytest.approx(2 / 57, abs=1e-4)


def test_device_commits(out):
    w = json.loads(out["dev_link"])["writes"][0]
    f = _fields(w)
    assert f["name"]["stringValue"] == 'Phòng ngủ "bé"'
    assert f["ownerUid"]["stringValue"] == "OWNER456xyz"
    assert f["rssi"] == {"integerValue": "-61"}
    assert w["updateMask"]["fieldPaths"] == ["ownerUid", "name", "mac", "fw", "modelId", "mode", "rssi"]
    assert w["updateTransforms"] == [{"fieldPath": "lastSeen", "setToServerValue": "REQUEST_TIME"}]
    hb = json.loads(out["dev_heartbeat"])["writes"][0]
    assert "ownerUid" not in _fields(hb)  # heartbeat khong bao gio doi chu so huu
    assert hb["updateMask"]["fieldPaths"] == ["mac", "fw", "modelId", "mode"]
    assert "env" not in _fields(hb)  # khong co BME280 -> khong dung toi env


def test_heartbeat_with_env(out):
    hb = json.loads(out["dev_heartbeat_env"])["writes"][0]
    env = _fields(hb)["env"]["mapValue"]["fields"]
    assert env == {"t": {"doubleValue": pytest.approx(27.3)},
                   "rh": {"doubleValue": pytest.approx(65.0)},
                   "p": {"doubleValue": pytest.approx(1008.0)}}
    # Ghi tung field con; env.pm25 co trong mask nhung khong co gia tri -> xoa so bui cu.
    assert hb["updateMask"]["fieldPaths"] == ["mac", "fw", "modelId", "mode", "rssi",
                                              "env.t", "env.rh", "env.p", "env.pm25"]
    assert hb["updateTransforms"] == [
        {"fieldPath": "lastSeen", "setToServerValue": "REQUEST_TIME"},
        {"fieldPath": "env.at", "setToServerValue": "REQUEST_TIME"}]
    # So vo ly (day I2C long) -> bo env, heartbeat van di
    bad = json.loads(out["dev_heartbeat_badenv"])["writes"][0]
    assert "env" not in _fields(bad)
    assert not any(p.startswith("env") for p in bad["updateMask"]["fieldPaths"])
    assert bad["updateTransforms"] == [{"fieldPath": "lastSeen", "setToServerValue": "REQUEST_TIME"}]


def test_event_with_env(out):
    ev_w, dev_w = json.loads(out["ev_wheeze_env"])["writes"]
    f = _fields(ev_w)
    assert f["env"]["mapValue"]["fields"]["t"]["doubleValue"] == pytest.approx(27.3)
    assert set(f["env"]["mapValue"]["fields"]) == {"t", "rh", "p"}
    assert f["source"]["stringValue"] == "CHECK" and f["fw"]["stringValue"] == "3.3"
    # su kien khong co env (BME280 hong) -> khong co field env
    assert "env" not in _fields(json.loads(out["ev_wheeze"])["writes"][0])
    assert "env" not in _fields(dev_w)  # lastEvent khong mang env


def test_env_ranges_and_rounding(out):
    # bien BME280 hop le; ngoai mien / NaN -> false va valid=0
    assert out["env_ranges"] == "1,1,0,0,0,0,0,0"
    assert out["env_round"] == "-5.3,30.0,1013.3"


def test_overflow_and_missing_owner_never_emit_partial_json(out):
    assert out["overflow_and_missing"] == "0,0"


def test_json_reader(out):
    assert out["json_idToken"] == 'eyJ.a"b\\c'
    assert out["json_refreshToken"] == "AMf-vB_x"
    assert out["json_localId"] == "Zk9QxYz12"
    assert out["json_name"] == "Phòng"
    assert out["json_missing"] == "0"
    assert out["json_too_small"] == "0"


def test_urlencode(out):
    assert out["urlenc"] == "AMf-vB_x%2B%2F%3D.~"


def test_ble_config_contract(out):
    err, ssid, pw, owner, name, blynk = out["cfg_ok"].split("|")
    assert (err, ssid, pw, owner, name, blynk) == ("", "Nha Tro 2.4G", 'p@ss "word"', "uidOWNER123",
                                                   "Phòng ngủ", "")
    err, ssid, name = out["cfg_owner_only"].split("|")
    assert err == "" and ssid == "" and name == "Thiết bị Asthma"
    assert out["cfg_no_owner"] == "no_owner"
    assert out["cfg_not_json"] == "bad_json"
    assert out["cfg_long_ssid"] == "bad_json"


def test_ble_status_info_contract(out):
    assert json.loads(out["status"]) == {"state": "wifi_fail", "device_uid": "", "ip": "",
                                         "err": "wrong_password"}
    assert json.loads(out["info"]) == {"mac": "80b54ee80bcc", "fw": "3.2", "model": "v15",
                                       "has_wifi": True, "owner_set": False, "device_uid": "DEV123abc"}
    assert out["wifi_err"] == "wrong_password,wrong_password,no_ap,timeout,timeout"


def test_heartbeat_with_pm25_and_battery(out):
    hb = json.loads(out["dev_heartbeat_pm_batt"])["writes"][0]
    f = _fields(hb)
    assert f["env"]["mapValue"]["fields"]["pm25"] == {"doubleValue": pytest.approx(42.4)}
    assert f["battery"]["mapValue"]["fields"] == {"v": {"doubleValue": pytest.approx(3.88)},
                                                  "pct": {"integerValue": "63"}}
    mask = hb["updateMask"]["fieldPaths"]
    assert {"env.t", "env.rh", "env.p", "env.pm25", "battery.v", "battery.pct"} <= set(mask)
    assert "battery" not in mask and "env" not in mask  # ghi tung field con
    # BME280 hong, van co bui: chi ghi env.pm25, khong xoa t/rh/p cu
    only = json.loads(out["dev_heartbeat_pm_only"])["writes"][0]
    assert set(_fields(only)["env"]["mapValue"]["fields"]) == {"pm25"}
    assert [p for p in only["updateMask"]["fieldPaths"] if p.startswith("env")] == ["env.pm25"]
    assert "battery" not in _fields(only)
    assert "battery" not in only["updateMask"]["fieldPaths"]  # NULL = khong dung toi
    # Khong con thay pin -> xoa so pin cu
    nobat = json.loads(out["dev_heartbeat_no_batt"])["writes"][0]
    assert "battery" not in _fields(nobat)
    assert "battery" in nobat["updateMask"]["fieldPaths"]


def test_env_alert_event(out):
    assert out["ev_env_alert_docid"] == "v000000007700000abc"
    ev_w, dev_w = json.loads(out["ev_env_alert"])["writes"]
    f = _fields(ev_w)
    assert set(f) == {"ownerUid", "type", "severity", "source", "seq", "fw", "env", "reasons",
                      "dp3h", "battery"}
    assert f["type"] == {"stringValue": "ENV_ALERT"}
    assert f["severity"] == {"stringValue": "high"}
    assert f["source"] == {"stringValue": "ENV"}
    assert f["reasons"] == {"stringValue": "PM25_HIGH,HUMID_HIGH"}
    assert f["dp3h"]["doubleValue"] == pytest.approx(-3.5)
    assert set(f["env"]["mapValue"]["fields"]) == {"t", "rh", "p", "pm25"}
    assert ev_w["currentDocument"] == {"exists": False}
    # Ghi 2 chi cham lastSeen, KHONG doi lastEvent (giu ket qua AI gan nhat tren app)
    assert "update" not in dev_w
    assert dev_w["transform"]["document"].endswith("/documents/devices/DEV123abc")
    assert dev_w["transform"]["fieldTransforms"] == [
        {"fieldPath": "lastSeen", "setToServerValue": "REQUEST_TIME"}]


def test_env_report_and_battery_low_events(out):
    rep = _fields(json.loads(out["ev_env_report"])["writes"][0])
    assert set(rep) == {"ownerUid", "type", "severity", "source", "seq", "fw"}
    assert rep["type"] == {"stringValue": "ENV_REPORT"}
    assert rep["severity"] == {"stringValue": "info"}
    low = _fields(json.loads(out["ev_battery_low"])["writes"][0])
    assert low["type"] == {"stringValue": "BATTERY_LOW"}
    assert low["severity"] == {"stringValue": "watch"}
    assert "dp3h" not in low  # 500 hPa vo ly -> bo


def test_battery_and_pm_ranges(out):
    assert out["batt_pm_ranges"] == "1,1,0,0,0|1,0,0"
