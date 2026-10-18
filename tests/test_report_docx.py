"""So trong bao cao .docx phai khop nguon that Train_last/models/test_results.json."""
import json
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _docx_text():
    with zipfile.ZipFile(os.path.join(ROOT, "Bao_cao_Asthma_AI_v2.0.docx")) as z:
        return z.read("word/document.xml").decode("utf-8")


def test_bao_cao_ghi_dung_so_mau_test():
    """So mau test trong bao cao = support cua classification_report (khop confusion matrix)."""
    t = json.load(open(os.path.join(ROOT, "Train_last", "models", "test_results.json")))
    n = int(t["classification_report"]["macro avg"]["support"])
    assert f"{n} mẫu test" in _docx_text()
