import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _p(*parts):
    return os.path.join(ROOT, *parts)


def test_docs_present():
    for f in ["Docs_NCKH/Encrypt_AES-128-GCM.md", "Docs_NCKH/NCKH_PRODUCT_DEFINITION.md", "README.md"]:
        assert os.path.exists(_p(f)), f


def test_aes_doc_contract():
    s = open(_p("Docs_NCKH/Encrypt_AES-128-GCM.md")).read()
    for token in ["56", "16", "AAD", "PSK", "nonce"]:
        assert token in s, token


def test_product_numbers():
    s = open(_p("Docs_NCKH/NCKH_PRODUCT_DEFINITION.md")).read()
    # Cac so cua ban CU (91.0 / 0.829 / 0.581) chi con trong quarantine_V5.md,
    # da bi thay boi v8.x — chot cung chung trong tai lieu chinh la sai.
    # Kiem dieu BAT BIEN: tai lieu phai trich so cua model dang deploy.
    for token in ["ASTHMA_LIKE", "NON_ASTHMA", "v8.3", "0/162", "0.917"]:
        assert token in s, token
    # so cua ban v5 khong duoc quay lai tai lieu chinh
    for stale in ["91.0", "0.829"]:
        assert stale not in s, stale


def test_bundle_states_float32_deploy():
    """Goi nop NCKH phai noi ro ban dang chay la float32 (khong chi quang cao INT8)."""
    s = open(_p("Final_Project_NCKH/README.md")).read()
    assert "float32" in s.lower()
