import re, shutil, zipfile, os, sys

DOCX = "/home/nht/Downloads/github_H-Thanh0603/AI_Train/Bao_cao_huan_luyen_AI_Asthma_ESP32.docx"
TMP = "unzip_tmp"
if os.path.exists(TMP): shutil.rmtree(TMP)
with zipfile.ZipFile(DOCX) as z: z.extractall(TMP)

doc_path = os.path.join(TMP, "word/document.xml")
doc = open(doc_path, encoding="utf-8").read()

# 1) bỏ pgNumType rỗng (cover section)
doc, n_empty = re.subn(r'<w:pgNumType/>', '', doc)

# 2) xác định footer của từng section theo thứ tự sectPr
sectprs = re.findall(r'<w:sectPr.*?</w:sectPr>', doc, re.S)
print("Số section:", len(sectprs))
rels = open(os.path.join(TMP, "word/_rels/document.xml.rels"), encoding="utf-8").read()
def footer_files(sect):
    ids = re.findall(r'<w:footerReference[^>]*r:id="(rId\d+)"', sect)
    files = []
    for rid in ids:
        m = re.search(rf'<Relationship Id="{rid}"[^>]*Target="(footer\d+\.xml)"', rels)
        if m: files.append(m.group(1))
    return files

assert len(sectprs) == 3, "cần đúng 3 section"
roman_footers = footer_files(sectprs[1])
arabic_footers = footer_files(sectprs[2])
print("Roman footers:", roman_footers, "| Arabic footers:", arabic_footers)

def patch(fname, fmt):
    p = os.path.join(TMP, "word", fname)
    xml = open(p, encoding="utf-8").read()
    xml, n = re.subn(r'(<w:instrText[^>]*>)\s*PAGE\s*(</w:instrText>)',
                     rf'\1 PAGE \\* {fmt} \\* MERGEFORMAT \2', xml)
    open(p, "w", encoding="utf-8").write(xml)
    print(f"  {fname}: patched {n} field(s) -> {fmt}")

for f in roman_footers: patch(f, "ROMAN")
for f in arabic_footers: patch(f, "arabic")

open(doc_path, "w", encoding="utf-8").write(doc)

# 3) đóng gói lại
out = DOCX
if os.path.exists(out): os.remove(out)
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    for root, _, files in os.walk(TMP):
        for fn in files:
            full = os.path.join(root, fn)
            z.write(full, os.path.relpath(full, TMP))
print("OK, pgNumType rỗng đã bỏ:", n_empty)
