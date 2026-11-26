"""So trong bao cao .docx phai khop nguon that Train_last/models/test_results.json."""
import json
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 09/11/2026: Bao_cao_Asthma_AI_v2.0.docx da duyet ra root (chi con ban luu
# tru Docs_NCKH/luu_tru/); test van doi chieu dung ban luu tru do, khong FAIL
# chi vi ban chinh khong con nam o goc repo.
_DOCX_V20 = os.path.join(ROOT, "Docs_NCKH", "luu_tru", "Bao_cao_Asthma_AI_v2.0.docx")


def _docx_text():
    with zipfile.ZipFile(_DOCX_V20) as z:
        return z.read("word/document.xml").decode("utf-8")


def test_bao_cao_ghi_dung_so_mau_test():
    """So mau test trong bao cao = support cua classification_report (khop confusion matrix)."""
    t = json.load(open(os.path.join(ROOT, "Train_last", "models", "test_results.json")))
    n = int(t["classification_report"]["macro avg"]["support"])
    assert f"{n} mẫu test" in _docx_text()
