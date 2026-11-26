"""Ban dong goi NCKH phai khop ban nguon ASTHMA_AIOT/gateway (tru src/config: secrets).

Mirror thu cong: moi lan sua gateway phai copy lai + chay test nay.
"""
import filecmp
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "ASTHMA_AIOT", "gateway")
PKG = os.path.join(ROOT, "Final_Project_NCKH", "Gateway")

FILES = [
    "src/env_sensors.cpp",
    "src/env_sensors.h",
    "src/gw_env.h",
    "src/gw_record.h",
    "src/gw_config.h",
    "src/gateway.ino",
    "src/uplink.cpp",
    "src/uplink.h",
    "platformio.ini",
]


def test_gateway_packaged_in_sync():
    for rel in FILES:
        a = os.path.join(SRC, rel)
        b = os.path.join(PKG, rel)
        assert os.path.exists(b), "thieu %s" % rel
        assert filecmp.cmp(a, b, shallow=False), "lech %s" % rel
