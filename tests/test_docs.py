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
    for token in ["89.4", "0.71", "60.3", "ASTHMA_LIKE"]:
        assert token in s, token
