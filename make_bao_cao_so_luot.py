# -*- coding: utf-8 -*-
"""Sinh Bao_cao_so_luot_Asthma_AIoT.docx — báo cáo tiến độ sơ lược (học thuật)."""
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

DOC = Document()
BODY_FONT = "Times New Roman"


def set_font(style_name, size, bold=False):
    st = DOC.styles[style_name]
    st.font.name = BODY_FONT
    st.font.size = Pt(size)
    st.font.bold = bold
    st.element.rPr.rFonts.set(qn("w:eastAsia"), BODY_FONT)


set_font("Normal", 13)
for s in ("Heading 1", "Heading 2", "Heading 3", "Title"):
    set_font(s, {"Title": 18, "Heading 1": 15, "Heading 2": 14, "Heading 3": 13}[s], True)
    DOC.styles[s].font.color.rgb = RGBColor(0, 0, 0)

for sec in DOC.sections:
    sec.top_margin = Cm(2.5)
    sec.bottom_margin = Cm(2.5)
    sec.left_margin = Cm(3.0)
    sec.right_margin = Cm(2.0)

p = DOC.styles["Normal"].paragraph_format
p.space_after = Pt(6)
p.line_spacing = 1.3


def para(text="", bold=False, italic=False, align=None, size=None, indent_cm=0):
    par = DOC.add_paragraph()
    run = par.add_run(text)
    run.bold, run.italic = bold, italic
    if size:
        run.font.size = Pt(size)
    if align:
        par.alignment = align
    if indent_cm:
        par.paragraph_format.first_line_indent = Cm(indent_cm)
    return par


def bullet(text, level=0):
    par = DOC.add_paragraph(text, style="List Bullet")
    par.paragraph_format.left_indent = Cm(0.75 * (level + 1))
    par.paragraph_format.space_after = Pt(3)
    return par


def numbered(text):
    par = DOC.add_paragraph(text, style="List Number")
    par.paragraph_format.left_indent = Cm(0.75)
    par.paragraph_format.space_after = Pt(3)
    return par


def shade(cell, hex_color):
    tcPr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:fill"), hex_color)
    tcPr.append(shd)


def table(headers, rows, widths=None, header_fill="D9D9D9"):
    t = DOC.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, h in enumerate(headers):
        hdr[i].text = ""
        run = hdr[i].paragraphs[0].add_run(h)
        run.bold = True
        run.font.size = Pt(11.5)
        run.font.name = BODY_FONT
        hdr[i].paragraphs[0].alignment = WD_ALIGN_PARAGRAPH.CENTER
        shade(hdr[i], header_fill)
    for r in rows:
        cells = t.add_row().cells
        for i, v in enumerate(r):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(v))
            run.font.size = Pt(11.5)
            run.font.name = BODY_FONT
            cells[i].paragraphs[0].paragraph_format.space_after = Pt(2)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    DOC.add_paragraph()
    return t


def caption(text):
    par = DOC.add_paragraph()
    run = par.add_run(text)
    run.italic = True
    run.font.size = Pt(11.5)
    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.space_after = Pt(8)
    return par


# ============================ TRANG BÌA ============================
for _ in range(3):
    DOC.add_paragraph()

para("BÁO CÁO TIẾN ĐỘ SƠ LƯỢC", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=20)
para("(Báo cáo định kỳ gửi giảng viên hướng dẫn)", italic=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, size=13)
DOC.add_paragraph()

para("ĐỀ TÀI", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=13)
para("NGHIÊN CỨU VÀ XÂY DỰNG HỆ THỐNG EDGE AIoT "
     "PHÁT HIỆN SỚM TIẾNG THỞ BẤT THƯỜNG (WHEEZE/COUGH) "
     "TRÊN VI ĐIỀU KHIỂN ESP32-S3",
     bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=14)

for _ in range(2):
    DOC.add_paragraph()

table(
    ["Nội dung", "Thông tin"],
    [
        ["Người thực hiện", "................................................"],
        ["Lớp / Khóa", "................................................"],
        ["Giảng viên hướng dẫn", "................................................"],
        ["Lĩnh vực", "Hệ thống nhúng, TinyML, Xử lý tín hiệu số, AI y tế"],
        ["Phiên bản báo cáo", "v1 — ngày 08/11/2026"],
        ["Phiên bản mô hình đang triển khai", "v9 float32 (104.124 B, CRC32 b45f9136)"],
    ],
    widths=[5.5, 10.0],
)

DOC.add_page_break()

# ============================ TÓM TẮT ============================
DOC.add_heading("TÓM TẮT", level=1)
para(
    "Báo cáo trình bày tình trạng thực hiện đề tài tính đến ngày 08/11/2026, gồm ba phần: "
    "những nội dung đã hoàn thành kèm bằng chứng đo lường (Chương 2), những nội dung đang "
    "thực hiện và các tồn đọng về mặt phương pháp (Chương 3), và các vấn đề cần xin ý kiến "
    "giảng viên hướng dẫn (Chương 5).",
    indent_cm=1.0,
)
para(
    "Đề tài đã hoàn thành một chuỗi xử lý tín hiệu số đối chứng chính xác giữa Python và C++ "
    "(sai khác trung bình 0,00014 dB trên 40/40 clip thử), một mô hình DS-CNN 23.709 tham số "
    "chạy được trên ESP32-S3, cùng hệ thống truyền tin ESP-NOW/MQTT có mã hóa AES-128-GCM "
    "và giao diện giám sát. Trên tập kiểm thử độc lập ICBHI 2017 (2.628 cửa sổ, 24 bệnh nhân "
    "chưa từng thấy khi huấn luyện), mô hình đạt recall 59,7% tại tỉ lệ dương tính giả 16,5% "
    "(khoảng tin cậy 95% theo bệnh nhân: 39,2–79,8% và 7,2–29,6%).",
    indent_cm=1.0,
)
para(
    "Hạn chế nghiêm trọng nhất của đề tài là chưa thu được mẫu wheeze nào bằng chính "
    "micro của thiết bị: toàn bộ dữ liệu wheeze dùng cho huấn luyện và kiểm thử có nguồn gốc "
    "từ ống nghe y tế. Do đó độ nhạy của hệ thống trong điều kiện sử dụng thực tế hiện chưa "
    "thể định lượng, và đây là nội dung cần xin ý kiến hướng dẫn về mặt phương pháp và "
    "đạo đức nghiên cứu.",
    indent_cm=1.0,
)
para(
    "Từ khóa: TinyML, ESP32-S3, wheeze, DS-CNN, domain shift, hiệu chuẩn xác suất, "
    "edge computing.",
    italic=True, indent_cm=1.0,
)

DOC.add_page_break()

# ============================ CHƯƠNG 1 ============================
DOC.add_heading("CHƯƠNG 1. ĐẶT VẤN ĐỀ VÀ MỤC TIÊU", level=1)

DOC.add_heading("1.1. Bối cảnh", level=2)
para(
    "Hen suyễn và bệnh phổi tắc nghẽn mạn tính là các bệnh lý có đặc trưng âm học rõ rệt: "
    "tiếng thở rít (wheeze) và tiếng ho là hai dấu hiệu thường được dùng để theo dõi diễn tiến "
    "bệnh. Việc theo dõi liên tục tại nhà đòi hỏi một thiết bị có chi phí thấp, không truyền "
    "âm thanh thô ra ngoài và hoạt động độc lập với kết nối Internet.",
    indent_cm=1.0,
)
para(
    "Đề tài lựa chọn hướng tiếp cận edge-first: toàn bộ quá trình trích xuất đặc trưng và suy luận "
    "được thực hiện trên vi điều khiển, chỉ bản tin sự kiện (nhãn, độ tin cậy, thời điểm) được "
    "truyền đi, đã mã hóa.",
    indent_cm=1.0,
)

DOC.add_heading("1.2. Mục tiêu của đề tài", level=2)
bullet("Xây dựng chuỗi xử lý tín hiệu âm thanh đồng nhất về mặt số học giữa môi trường huấn "
       "luyện (Python) và môi trường triển khai (C++ trên vi điều khiển).")
bullet("Huấn luyện và lượng tử hóa một mô hình phân loại âm thanh hô hấp có kích thước phù hợp "
       "với tài nguyên vi điều khiển.")
bullet("Thiết kế kiến trúc truyền tin an toàn, có chống trùng lặp và có thể quan sát từ xa.")
bullet("Định lượng trung thực độ chính xác của hệ thống, bao gồm cả các giới hạn do lệch miền "
       "dữ liệu và quy mô mẫu.")

DOC.add_heading("1.3. Phạm vi", level=2)
para(
    "Đề tài là nghiên cứu tiền khả thi. Hệ thống chỉ đưa ra cảnh báo gợi ý, không thay thế "
    "chẩn đoán y khoa. Phạm vi kiểm chứng giới hạn ở một cấu hình phần cứng (ESP32-S3 + "
    "INMP441), một phòng thu và một người thu cho tập dữ liệu tự thu.",
    indent_cm=1.0,
)

# ============================ CHƯƠNG 2 ============================
DOC.add_heading("CHƯƠNG 2. KIẾN TRÚC HỆ THỐNG VÀ CÁC HẠNG MỤC ĐÃ HOÀN THÀNH", level=1)

DOC.add_heading("2.1. Kiến trúc tổng thể", level=2)
para("Hệ thống gồm ba tầng chức năng:", indent_cm=1.0)
bullet("Tầng biên (Patient Node): ESP32-S3, micro MEMS INMP441 lấy mẫu 16 kHz/16 bit, "
       "cảm biến MAX30102 (nhịp tim, SpO2), màn hình OLED SSD1306, suy luận bằng "
       "TensorFlow Lite for Microcontrollers.")
bullet("Tầng trung gian (Gateway): ESP32 nhận bản tin qua ESP-NOW mã hóa AES-128-GCM, "
       "phát lại qua MQTT; có bộ đệm 32 bản tin và chống trùng lặp theo cặp (node_id, seq).")
bullet("Tầng giám sát (Dashboard): ứng dụng Qt6/QML, lưu lịch sử cục bộ, hiển thị trạng thái "
       "và cảnh báo theo ngưỡng.")

DOC.add_heading("2.2. Chuỗi xử lý tín hiệu số (DSP)", level=2)
para("Cửa sổ phân tích dài 5 giây (80.000 mẫu). Chuỗi xử lý gồm các bước:", indent_cm=1.0)
numbered("Chuẩn hóa đỉnh biên độ (peak normalization).")
numbered("Lọc dải thông Butterworth bậc 5, 100–2000 Hz, triển khai dạng SOS (Direct Form II Transposed).")
numbered("Lọc tăng cường tần số cao (pre-emphasis), hệ số 0,97.")
numbered("STFT với cửa sổ Hann tuần hoàn, N_FFT = 1024, hop = 625 mẫu (39,0625 ms), thu được 129 khung.")
numbered("Ngân hàng lọc Mel kiểu Slaney, 64 dải, 100–2000 Hz.")
numbered("Chuyển sang thang dB và chuẩn hóa Min-Max toàn cục về [0, 1] với ngưỡng sàn 80 dB.")
para("Đầu ra là tensor [64 × 129 × 1] giá trị thực, tương thích với đầu vào mô hình.", indent_cm=1.0)

DOC.add_heading("2.3. Mô hình học sâu", level=2)
table(
    ["Thành phần", "Thông số"],
    [
        ["Kiến trúc", "DS-CNN 4 block (16/32/64/96 kênh), SeparableConv2D 3×3, BatchNorm, MaxPooling 2×2"],
        ["Đầu ra kép", "Softmax 3 lớp (normal/cough/wheeze) + Sigmoid 1 chiều (wheeze)"],
        ["Số tham số", "23.709 (23.293 huấn luyện, 416 BatchNorm)"],
        ["Kích thước tệp triển khai", "104.124 byte (float32, TensorFlow Lite)"],
        ["Hàm mất mát", "SCCE (w = 1,0) + BCE (w = 1,0)"],
        ["Tăng cường dữ liệu", "SpecAugment (6 dải tần, 10 khung), trộn nhiễu phòng SNR 5–20 dB, "
                               "chèn khoảng lặng đầu cửa sổ 0,08–0,9 s"],
    ],
    widths=[5.0, 10.5],
)
caption("Bảng 2.1. Cấu hình mô hình v9 đang triển khai.")

DOC.add_heading("2.4. Bộ dữ liệu", level=2)
para(
    "Dữ liệu huấn luyện và kiểm thử gồm 11.803 cửa sổ 5 giây từ ba nguồn: ICBHI 2017 "
    "(ống nghe y tế, 118 bệnh nhân), dữ liệu tự thu bằng INMP441 (325 file, 148 normal và "
    "177 cough), và các tập công khai dùng cho kiểm tra chéo (SPRSound, CoughVID).",
    indent_cm=1.0,
)
table(
    ["Tập", "Nguồn", "Cảm biến", "Normal", "Cough", "Wheeze", "Tổng cửa sổ"],
    [
        ["Train", "Board", "INMP441", "244", "294", "0", "538"],
        ["Train", "ICBHI", "Ống nghe", "6.033", "0", "1.593", "7.626"],
        ["Val", "ICBHI", "Ống nghe", "645", "0", "297", "942"],
        ["Test", "Board", "INMP441", "35", "34", "0", "69"],
        ["Test", "ICBHI", "Ống nghe", "1.482", "0", "1.146", "2.628"],
    ],
    widths=[1.6, 2.0, 2.6, 2.0, 2.0, 2.0, 2.7],
)
caption("Bảng 2.2. Ma trận phân bố dữ liệu. Việc chia tập theo bệnh nhân, không có bệnh nhân "
        "trùng giữa train/val/test. Lưu ý lớp Wheeze chỉ tồn tại ở nguồn ICBHI.")

DOC.add_heading("2.5. Kết quả đã đạt được", level=2)

para("2.5.1. Đối chứng số học giữa Python và C++", bold=True)
para(
    "Kiểm tra ban đầu phát hiện firmware đệm 512 mẫu số 0 ở đầu tín hiệu rồi cắt khung tại "
    "f×625, trong khi Python dùng librosa với center=True. Hệ quả: 12/129 khung đầu bằng 0, "
    "tức 9,3% tensor đưa vào mô hình là im lặng giả, đồng thời mọi khung lệch 512 mẫu. "
    "Sau khi sửa, kết quả đối chứng trên 40 clip:",
    indent_cm=1.0,
)
table(
    ["Tầng", "Trước khi sửa", "Sau khi sửa"],
    [
        ["Sai khác mel dB — trung bình", "3,133 dB", "0,00014 dB"],
        ["Sai khác mel dB — lớn nhất", "21,57 dB", "0,0032 dB"],
        ["Tương quan", "0,95978", "1,00000"],
        ["Số clip đạt", "—", "40/40"],
    ],
    widths=[6.0, 4.5, 4.5],
)
caption("Bảng 2.3. Đối chứng chuỗi DSP giữa môi trường huấn luyện và firmware.")

para("2.5.2. Hiệu chuẩn xác suất và ngưỡng quyết định", bold=True)
para(
    "Áp dụng Platt Scaling với tham số a = 0,7010, b = 0,2379, hiệu chuẩn trên tập validation; "
    "ECE giảm từ 0,1486 xuống 0,0262. Hai ngưỡng vận hành được chọn theo tiêu chí precision "
    "của lớp wheeze ≥ 70%: T_ALERT = 0,3400 và T_CONFIRM = 0,4650.",
    indent_cm=1.0,
)

para("2.5.3. Kết quả trên tập kiểm thử độc lập ICBHI 2017", bold=True)
table(
    ["Ngưỡng", "Recall", "Precision", "FPR", "FPR KTC95% (theo bệnh nhân)"],
    [
        ["0,3132 (cấu hình cũ)", "70,5%", "66,4%", "27,6%", "—"],
        ["0,3400 (T_ALERT)", "67,7%", "67,8%", "24,8%", "14,1 – 38,4%"],
        ["0,4650 (T_CONFIRM)", "59,7%", "73,7%", "16,5%", "7,2 – 29,6%"],
    ],
    widths=[4.0, 2.4, 2.4, 2.2, 4.6],
)
caption("Bảng 2.4. Kết quả trên 2.628 cửa sổ test (1.146 wheeze, 1.482 normal, 24 bệnh nhân "
        "chưa từng thấy khi huấn luyện). AUC chưa hiệu chuẩn: 0,7849. Recall KTC95% tại "
        "T_CONFIRM: 39,2 – 79,8%.")
para(
    "Khoảng tin cậy được tính bằng cluster bootstrap theo bệnh nhân (20.000 lần lặp, seed "
    "20261106), do các cửa sổ của cùng một bệnh nhân không độc lập thống kê. Nếu tính theo "
    "cửa sổ, khoảng tin cậy hẹp hơn thực tế khoảng 6 lần.",
    indent_cm=1.0,
)
para(
    "Phân tích dương tính giả cho thấy mức tập trung cao: năm bệnh nhân chiếm 68,75% tổng số "
    "dương tính giả là p104 (67/90 cửa sổ), p185 (48/111), p151 (50/150), p157 (58/186) và "
    "p177 (30/102). Đây là chỉ dấu của hai khả năng chưa phân biệt được: sai nhãn ở nhóm bệnh "
    "nhân này, hoặc đặc trưng giọng của nhóm kích hoạt mô hình.",
    indent_cm=1.0,
)

para("2.5.4. Kết quả trên dữ liệu tự thu bằng thiết bị", bold=True)
table(
    ["Chỉ số", "Giá trị", "Diễn giải"],
    [
        ["Số cửa sổ test", "69", "35 normal, 34 cough, 0 wheeze"],
        ["Số cửa sổ wheeze", "0", "Không thể tính recall"],
        ["Dương tính giả wheeze", "0/69", "p lớn nhất = 0,096"],
        ["Normal recall (argmax)", "62,9%", "—"],
        ["Cough recall (argmax)", "88,2%", "n nhỏ, KTC rộng"],
    ],
    widths=[5.0, 3.0, 7.5],
)
caption("Bảng 2.5. Kết quả trên tập dữ liệu thu bằng INMP441.")

para("2.5.5. Hệ thống truyền tin và tầng ứng dụng", bold=True)
bullet("AES-128-GCM cho đường ESP-NOW, PSK riêng cho từng cặp node–gateway, địa chỉ "
       "gateway tường minh (không broadcast).")
bullet("Bộ đệm 32 bản tin ở mỗi tầng, có đếm số bản tin bị bỏ; số thứ tự đơn điệu lưu trong "
       "NVS để chống trùng lặp sau khi khởi động lại.")
bullet("Dashboard Qt6 lưu lịch sử cục bộ, chống trùng lặp bằng bộ nhớ 1.000 khóa, hiển thị "
       "riêng các trạng thái UNCERTAIN/BAD_AUDIO thay vì coi là âm tính.")
bullet("Cơ chế phòng lỗi: mất cảm biến MAX30102 thì chuyển sang chế độ chỉ âm thanh; mất mô "
       "hình thì hiển thị AI OFFLINE và không bao giờ báo trạng thái READY giả.")

# ============================ CHƯƠNG 3 ============================
DOC.add_heading("CHƯƠNG 3. CÁC NỘI DUNG ĐANG THỰC HIỆN VÀ TỒN ĐỌNG", level=1)

DOC.add_heading("3.1. Hạn chế cốt lõi: bất đối xứng giữa miền dữ liệu và nhãn", level=2)
para(
    "Bảng 2.2 cho thấy một cấu trúc dữ liệu bất đối xứng: dữ liệu wheeze chỉ đến từ ICBHI "
    "(ống nghe), dữ liệu cough chủ yếu đến từ thiết bị (micro MEMS), và thiết bị không có "
    "mẫu wheeze nào. Hệ quả là bộ phân loại có thể đạt điểm cao trên tập kiểm thử bằng cách "
    "học chữ ký thiết bị thay vì đặc trưng bệnh lý. Đây là nguyên nhân được giả định cho "
    "việc chỉ số hiệu năng sụp đổ khi chuyển sang SPRSound (AUC 0,552).",
    indent_cm=1.0,
)
para(
    "Năm cấu hình huấn luyện lại (v10) nhằm khắc phục đều cho kết quả kém hơn v9 và dao động "
    "mạnh (recall wheeze 0,435 / 0,000 / 0,745 / 0,613 khi chỉ thay đổi một tham số), củng cố "
    "giả thuyết rằng đây là bài toán lệch miền chứ không phải bài toán điều chỉnh siêu tham số.",
    indent_cm=1.0,
)

DOC.add_heading("3.2. Các hạng mục đang thực hiện", level=2)
table(
    ["Hạng mục", "Tình trạng", "Trở ngại"],
    [
        ["Thu mẫu wheeze thật bằng INMP441", "Chưa có mẫu nào", "Điều kiện đạo đức y sinh và "
                                                               "tiếp cận bệnh nhân"],
        ["Audit nhãn mù trên 5 bệnh nhân chiếm 68,75% dương tính giả", "Đang thực hiện, "
         "mẫu nhỏ (60 cửa sổ)", "Cần người nghe độc lập"],
        ["Đo lại tỉ lệ kích hoạt nhầm do tiếng nói trên giọng thật", "Chưa thực hiện",
         "Chưa có bản ghi tiếng Việt thật trên thiết bị"],
        ["Đo độ trễ suy luận trực tiếp trên chip", "Chưa thực hiện", "Số liệu 1,6 s/cửa sổ "
                                                                     "hiện chưa rõ nguồn đo"],
        ["Mô hình cơ sở (baseline) đối chứng", "Chưa thực hiện", "Cần khoảng một ngày công"],
        ["k-fold và kiểm định McNemar giữa các phiên bản", "Chưa thực hiện",
         "Kết luận so sánh hiện dựa trên một lần chia"],
        ["Tái lập quá trình sinh đặc trưng", "Chưa sửa", "Hàm context_stems() gọi "
         "os.urandom(2), bỏ qua seed"],
        ["Kiểm thử đầu-cuối node → gateway → dashboard", "Chưa có log", "—"],
    ],
    widths=[6.5, 4.0, 5.0],
)
caption("Bảng 3.1. Tình trạng các hạng mục đang thực hiện.")

DOC.add_heading("3.3. Các thí nghiệm đã thực hiện và không đạt kết quả", level=2)
table(
    ["Thí nghiệm", "Kết quả", "Kết luận"],
    [
        ["Lượng tử hóa PTQ INT8", "Độ chính xác giảm 11–17%", "Không đáp ứng yêu cầu"],
        ["QAT INT8 cho kiến trúc đa đầu", "Chính xác 0,894 (delta 0,71%)",
         "Đạt kỹ thuật, chưa triển khai do ưu tiên độ chính xác"],
        ["Thêm lớp thứ tư (other_abnormal)", "Normal recall giảm còn 44,1%",
         "Không đáp ứng yêu cầu"],
        ["Cổng lọc phổ (band ratio, spectral flatness)", "Chặn được 30–90% mẫu ho nhưng "
         "cũng bỏ sót wheeze thật", "Không tách được hai loại lỗi"],
        ["Phát lại wheeze qua loa về micro thiết bị", "0/38 clip vượt ngưỡng",
         "Giới hạn vật lý: 99,1% năng lượng wheeze trong 100–500 Hz không truyền qua "
         "không khí ở khoảng cách 5–20 cm"],
        ["Thêm SPRSound và CoughVID vào huấn luyện", "Toàn bộ 5 cấu hình đều kém hơn v9",
         "Ô nhiễm miền, không nên lặp lại khi chưa có biện pháp thích nghi miền"],
    ],
    widths=[6.0, 5.0, 5.0],
)
caption("Bảng 3.2. Các hướng đã thử và không đạt. Việc ghi nhận các kết quả âm tính này nhằm "
        "bảo đảm tính minh bạch của quá trình nghiên cứu.")

DOC.add_heading("3.4. Tính nhất quán của số liệu", level=2)
para(
    "Quá trình rà soát phát hiện một số số liệu trong các tài liệu cũ chưa nhất quán với "
    "kết quả đo lại. Bảng dưới liệt kê các điểm cần thống nhất trước khi hoàn thiện báo cáo.",
    indent_cm=1.0,
)
table(
    ["Nội dung", "Giá trị A", "Giá trị B", "Đề xuất"],
    [
        ["Phiên bản đang chạy", "v9 float32, 104.124 B", "QAT INT8, 89,4% (README)",
         "Dùng v9 float32"],
        ["ECE sau hiệu chuẩn", "0,0262 (val)", "0,0771 (test)", "Báo cáo cả hai kèm tên tập"],
        ["Recall wheeze", "88% (val)", "59,7% (test @0,4650)", "Chỉ dùng 59,7% làm số chính"],
        ["Ngưỡng", "0,1665 / 0,3132", "0,3400 / 0,4650", "Dùng 0,3400 / 0,4650"],
        ["Số tham số", "69.910", "23.709", "Dùng 23.709"],
        ["Precision wheeze", "100% (báo cáo v2.0)", "48,47%", "Không dùng báo cáo v2.0"],
        ["FPR trên SPRSound", "41%", "59%", "Nêu rõ điều kiện đo (một cửa sổ / ngưỡng cảnh báo)"],
        ["Đơn vị tập board", "325 file", "607 cửa sổ / 69 cửa sổ test", "Thống nhất đơn vị cửa sổ"],
        ["Tính tái lập", "seed 42", "code gọi os.urandom(2)", "Sửa code hoặc ghi rõ là một lần chạy"],
    ],
    widths=[3.6, 3.6, 3.6, 4.7],
)
caption("Bảng 3.3. Các điểm số liệu cần thống nhất.")

# ============================ CHƯƠNG 4 ============================
DOC.add_heading("CHƯƠNG 4. ĐÁNH GIÁ VÀ KẾ HOẠCH TIẾP THEO", level=1)

DOC.add_heading("4.1. Đánh giá mức độ hoàn thành", level=2)
table(
    ["Tiêu chí", "Mức đạt", "Ghi chú"],
    [
        ["Chuỗi DSP đồng nhất Python ↔ C++", "Đạt", "Sai khác 0,00014 dB, 40/40 clip"],
        ["Mô hình chạy được trên vi điều khiển", "Đạt", "104.124 B, arena 1,06 MB"],
        ["Hệ thống truyền tin an toàn", "Đạt", "AES-128-GCM, chống trùng lặp"],
        ["Định lượng độ chính xác trên dữ liệu ống nghe", "Đạt", "Recall 59,7% tại FPR 16,5%"],
        ["Định lượng độ nhạy trên chính thiết bị", "Chưa đạt", "Không có mẫu wheeze"],
        ["Kiểm chứng với nhiều người, nhiều phòng", "Chưa đạt", "Một người, một phòng"],
        ["So sánh với mô hình cơ sở", "Chưa đạt", "Chưa có baseline"],
        ["Đánh giá thống kê giữa các phiên bản", "Chưa đạt", "Chưa có k-fold, chưa có kiểm định"],
    ],
    widths=[7.0, 2.5, 6.0],
)
caption("Bảng 4.1. Đánh giá mức độ hoàn thành theo mục tiêu đề ra.")

DOC.add_heading("4.2. Kế hoạch thực hiện (theo thứ tự ưu tiên)", level=2)
table(
    ["Thứ tự", "Nội dung", "Thời lượng dự kiến", "Giá trị"],
    [
        ["1", "Khôi phục và thống nhất tài liệu số liệu; sửa README", "0,5 ngày", "Cao"],
        ["2", "Đo độ trễ suy luận trực tiếp trên chip", "1 buổi", "Cao"],
        ["3", "Xây dựng baseline logistic regression trên đặc trưng phổ thủ công", "1 buổi", "Cao"],
        ["4", "Kiểm định McNemar trên cặp dự đoán đã có", "2 giờ", "Cao"],
        ["5", "Thu mẫu wheeze thật bằng INMP441 (nếu được phép)", "1–2 buổi", "Rất cao"],
        ["6", "Sửa lỗi seed và huấn luyện lại để tái lập", "4–6 giờ (Colab)", "Trung bình"],
        ["7", "Kiểm thử đầu-cuối và ghi log", "1 buổi", "Trung bình"],
    ],
    widths=[1.6, 8.0, 3.4, 2.5],
)
caption("Bảng 4.2. Kế hoạch thực hiện đề xuất.")

# ============================ CHƯƠNG 5 ============================
DOC.add_heading("CHƯƠNG 5. CÁC NỘI DUNG XIN Ý KIẾN GIẢNG VIÊN HƯỚNG DẪN", level=1)
para(
    "Các câu hỏi dưới đây được nhóm theo chủ đề để thuận tiện trao đổi. Mỗi câu kèm bối cảnh "
    "dẫn xuất từ nội dung báo cáo.",
    indent_cm=1.0,
)

DOC.add_heading("5.1. Định vị học thuật của đề tài", level=2)
numbered("Trong trường hợp chưa có mẫu wheeze thu bằng chính micro của thiết bị, đề tài nên "
         "được định vị là nghiên cứu tiền khả thi (feasibility study) hay sản phẩm kỹ thuật? "
         "Việc kết luận \"chưa thể định lượng độ nhạy trên thiết bị\" có được xem là kết luận "
         "nghiên cứu hợp lệ?")
numbered("Đâu là điểm mới nên phát biểu làm đóng góp chính: (a) quy trình kiểm chứng lệch miền "
         "cho wheeze trên thiết bị biên; (b) phát hiện và khắc phục lỗi DSP trong firmware "
         "(12/129 khung im lặng giả) cùng quy trình đối chứng Python ↔ C++; hay (c) kiến trúc "
         "edge-first ba tầng có mã hóa và chống trùng lặp?")
numbered("Phạm vi cách diễn đạt kết luận: có nên dùng cụm \"phát hiện wheeze\" hay cần diễn đạt "
         "thận trọng hơn (\"phát hiện mẫu âm thanh gợi ý bất thường\")?")

DOC.add_heading("5.2. Vấn đề đạo đức và dữ liệu", level=2)
numbered("Việc thu mẫu wheeze bằng INMP441 từ người có bệnh lý hô hấp cần những thủ tục gì "
         "(phiếu đồng thuận, phê duyệt của hội đồng đạo đức, sự chấp thuận của đơn vị y tế)?")
numbered("Việc sửa nhãn ICBHI tại các bệnh nhân có dấu hiệu sai nhãn có được phép thực hiện "
         "không? Nếu có, yêu cầu về người đánh giá độc lập (đánh giá mù) cần đáp ứng tiêu "
         "chuẩn nào?")
numbered("Việc sử dụng SPRSound và CoughVID trong báo cáo, với vai trò kiểm tra chéo, có "
         "vướng điều kiện giấy phép dữ liệu không?")
numbered("Tập dữ liệu tự thu (325 file) và tệp đặc trưng có thể nộp kèm hay không, và cần "
         "ẩn danh ở mức nào?")

DOC.add_heading("5.3. Quyết định kỹ thuật", level=2)
numbered("Nên chuyển sang QAT INT8 (giảm 104 KB xuống khoảng 44 KB, giảm độ trễ) đánh đổi "
         "0,71% độ chính xác, hay giữ float32 và ghi nhận độ trễ lớn vào phần hạn chế?")
numbered("Chuẩn hóa Min-Max toàn cục [−80, 0] dB nên được thay bằng PCEN hoặc instance "
         "normalization hay để lại cho hướng phát triển? Việc thay đổi kéo theo huấn luyện "
         "lại, hiệu chuẩn lại và cập nhật toàn bộ bảng kết quả.")
numbered("Có nên bổ sung lớp thứ tư (speech) để giảm tỉ lệ kích hoạt nhầm bởi tiếng nói, "
         "trong khi tiền lệ cho thấy việc thêm lớp có thể làm giảm mạnh recall của lớp normal?")
numbered("Bộ tham số VAD và quality gate nên được thống nhất theo giá trị nào trong ba giá "
         "trị hiện có trong tài liệu?")

DOC.add_heading("5.4. Phương pháp đánh giá và trình bày báo cáo", level=2)
numbered("Có bắt buộc bổ sung mô hình cơ sở (logistic regression / MFCC + SVM) để chứng minh "
         "sự cần thiết của học sâu không?")
numbered("Có cần thực hiện k-fold và kiểm định McNemar giữa các phiên bản, hay so sánh trên "
         "một lần chia được chấp nhận ở mức độ đồ án này?")
numbered("Các kết quả âm tính ở Bảng 3.2 nên được trình bày đầy đủ trong báo cáo hay chỉ "
         "tóm tắt?")
numbered("Cấu trúc báo cáo nên theo mô hình báo cáo kỹ thuật hay báo cáo nghiên cứu "
         "(câu hỏi nghiên cứu → giả thuyết → thí nghiệm → kết luận)?")
numbered("Hạn nộp chính thức và số vòng chỉnh sửa còn lại là bao nhiêu?")
numbered("Hội đồng đánh giá thiên về tính khả thi kỹ thuật hay tính chặt chẽ khoa học?")

DOC.add_heading("5.5. Phương án dự phòng", level=2)
numbered("Trong trường hợp không thể thu wheeze thật trước thời hạn, có thể chấp nhận "
         "phương án điều chỉnh phạm vi thành \"phát hiện wheeze qua kênh ống nghe (ICBHI) "
         "và phát hiện ho/normal trên thiết bị\" không?")

# ============================ PHỤ LỤC ============================
DOC.add_heading("PHỤ LỤC A. NGUỒN SỐ LIỆU VÀ LỆNH TÁI LẬP", level=1)
bullet("bin/replay_v9_metrics.json — kết quả mô hình v9 trên tập val/test ICBHI và tập board, "
       "tái lập bằng bin/replay_v9_metrics.py.")
bullet("bin/fpr_patient_ci.json — khoảng tin cậy cluster bootstrap theo bệnh nhân (20.000 lần "
       "lặp, seed 20261106), tái lập bằng bin/fpr_patient_ci.py.")
bullet("bin/replay_results_D5_vol15.csv, bin/replay_results_D20.csv — kết quả phát lại "
       "wheeze qua loa.")
bullet("AI_REVIEW_PACKAGE_ASTHMA_AI/metrics/ — tệp số liệu tổng hợp của các phiên bản.")
bullet("docs/release/model_manifest.json — SHA-256, CRC32 và kích thước mô hình đang triển khai.")

DOC.add_heading("PHỤ LỤC B. GHI CHÚ VỀ TÌNH TRẠNG TÀI LIỆU", level=1)
para(
    "Một số tài liệu tham chiếu trước đây (Bảng số liệu chuẩn, Bộ câu hỏi hội đồng, Danh mục "
    "hạn chế) hiện không còn hiện diện trong thư mục làm việc. Nội dung tương ứng đã được "
    "tái lập từ các tệp số liệu gốc trong bin/ và AI_REVIEW_PACKAGE_ASTHMA_AI/. Các tài liệu "
    "này cần được khôi phục và đồng bộ với bảng số liệu mới trước khi nộp chính thức.",
    indent_cm=1.0,
)

OUT = "Bao_cao_so_luot_Asthma_AIoT.docx"
DOC.save(OUT)
print("saved", OUT)
