"""Gateway vendor drift check: vendored secure_link must match node source."""
import filecmp
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _p(*parts):
    return os.path.join(ROOT, *parts)


def test_gw_vendor_in_sync():
    assert filecmp.cmp(_p("ASTHMA_AIOT", "firmware", "main", "secure_link.h"),
                       _p("ASTHMA_AIOT", "gateway", "src", "secure_link.h"), shallow=False)
    assert filecmp.cmp(_p("ASTHMA_AIOT", "firmware", "main", "secure_link.cpp"),
                       _p("ASTHMA_AIOT", "gateway", "src", "secure_link.cpp"), shallow=False)
