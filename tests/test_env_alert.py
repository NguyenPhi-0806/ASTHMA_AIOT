"""Host test cho logic canh bao moi truong cua Patient Node (env_alert.h).

Bien dich `Final_Project_NCKH/Patient_Node/tests/host/env_alert_host.cpp`, mo phong tung phut
va kiem: khi nao gui canh bao (ENV_ALERT), bao cao dinh ky (ENV_REPORT), pin yeu (BATTERY_LOW).
Moi gia tri la "phut:HANH_DONG:muc:ly_do" noi bang ";".
"""
import os
import shutil
import subprocess

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = os.path.join(ROOT, "Final_Project_NCKH", "Patient_Node")
SRC = os.path.join(NODE, "tests", "host", "env_alert_host.cpp")

pytestmark = pytest.mark.skipif(shutil.which("g++") is None, reason="can g++")


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    exe = str(tmp_path_factory.mktemp("env") / "env_alert_host")
    subprocess.run(["g++", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                    "-I", os.path.join(NODE, "main"), SRC, "-o", exe], check=True)
    res = subprocess.run([exe], check=True, capture_output=True, text=True)
    kv = {}
    for ln in res.stdout.splitlines():
        k, _, v = ln.partition("\t")
        kv[k] = v
    return kv


def test_calm_room_only_sends_periodic_reports(out):
    # Mac dinh 120 phut/lan, khong gui ngay luc khoi dong
    assert out["calm_3h"] == "120:REPORT:info:;240:REPORT:info:"
    assert out["calm_report30"] == "30:REPORT:info:;60:REPORT:info:;90:REPORT:info:"
    # lenh "envreport" -> gui ngay o lan danh gia ke tiep
    assert out["calm_force"] == "7:REPORT:info:"


def test_pm25_episode_confirm_escalate_clear_realert(out):
    # Xau 3 phut lien tiep moi bao; len muc cao -> bao lai; tot 10 phut -> het dot; xau lai -> bao
    assert out["pm_episode"] == ("12:ALERT:watch:PM25_HIGH;40:ALERT:high:PM25_HIGH;"
                                 "82:ALERT:watch:PM25_HIGH")


def test_hysteresis_and_spike_filter(out):
    # Dao dong 32..34 sau khi vuot 35,5: khong bat/tat lien tuc
    assert out["pm_hyst"] == "7:ALERT:watch:PM25_HIGH"
    # Gai nhieu 2 phut: khong bao
    assert out["pm_spike"] == ""


def test_weather_instability(out):
    # Ap suat giam 1,5 hPa/gio: qua -3 hPa sau ~2 gio -> canh bao thoi tiet xau di
    assert out["pressure_fall"] == "120:REPORT:info:;123:ALERT:watch:PRESSURE_DROP"
    # Nhiet do doi 6 C trong 40 phut
    assert out["temp_swing"] == "66:ALERT:watch:TEMP_SWING"
    assert out["dry_air"] == "2:ALERT:watch:HUMID_LOW"


def test_long_episode_reminds_every_3h_and_reports_keep_reasons(out):
    assert out["humid_long"] == ("2:ALERT:high:HUMID_HIGH;120:REPORT:info:HUMID_HIGH;"
                                 "182:ALERT:high:HUMID_HIGH;240:REPORT:info:HUMID_HIGH")


def test_missing_sensors(out):
    assert out["no_sensor"] == ""  # khong co so do nao -> khong gui gi
    assert out["pm_only"] == "20:REPORT:info:;32:ALERT:high:PM25_HIGH"  # BME280 hong


def test_battery_low_once_per_discharge(out):
    assert out["batlow"] == "5,12"
    assert out["batlow_usb"] == ""


def test_reason_string_and_clamp(out):
    assert out["reasons_str"] == "PM25_HIGH,HUMID_LOW,PRESSURE_DROP"
    assert out["reasons_small"] == "0|"  # khong vua bo dem -> rong, khong cat do
    assert out["clamp"] == "5,60,1440"
