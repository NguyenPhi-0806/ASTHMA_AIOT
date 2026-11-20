#!/usr/bin/env python3
"""Tao bo 12 Slide PowerPoint bao ve NCKH chuyen nghiep (16:9):
Slide_Bao_Ve_Asthma_AIoT_v14.pptx — dong bo 100% Defense_Package/Evidence_Index.csv."""
import os
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "Defense_Package", "figures")
OUT = os.path.join(ROOT, "Slide_Bao_Ve_Asthma_AIoT_v14.pptx")

NAVY = RGBColor(0x0F, 0x2B, 0x46)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
ACCENT = RGBColor(0x02, 0x84, 0xC7)
AMBER = RGBColor(0xD9, 0x77, 0x06)
RED = RGBColor(0xDC, 0x26, 0x26)
BG = RGBColor(0xF8, 0xFA, 0xFC)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x1E, 0x29, 0x3B)
MUTED = RGBColor(0x64, 0x74, 0x8B)
CARD_BG = RGBColor(0xFF, 0xFF, 0xFF)
BORDER = RGBColor(0xCB, 0xD5, 0xE1)


def set_bg(slide, color):
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def add_header(slide, title, subtitle="", page_num=None):
    set_bg(slide, BG)
    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(0), Inches(13.333), Inches(1.05))
    bar.fill.solid()
    bar.fill.fore_color.rgb = NAVY
    bar.line.fill.background()

    strip = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(1.05), Inches(13.333), Inches(0.06))
    strip.fill.solid()
    strip.fill.fore_color.rgb = TEAL
    strip.line.fill.background()

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(11.6), Inches(0.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.name = "DejaVu Sans"
    r.font.size = Pt(22)
    r.font.bold = True
    r.font.color.rgb = WHITE

    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.55), Inches(0.62), Inches(11.6), Inches(0.35))
        p2 = tb2.text_frame.paragraphs[0]
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = "DejaVu Sans"
        r2.font.size = Pt(12)
        r2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    if page_num is not None:
        ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(12.2), Inches(0.3))
        pf = ft.text_frame.paragraphs[0]
        pf.alignment = PP_ALIGN.RIGHT
        rf = pf.add_run()
        rf.text = f"Asthma AIoT — NCKH 2026  |  Trang {page_num}/12"
        rf.font.name = "DejaVu Sans"
        rf.font.size = Pt(9.5)
        rf.font.color.rgb = MUTED


def add_card(slide, left, top, w, h, title=None, body_lines=None, accent=TEAL, title_size=14, body_size=12):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(w), Inches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = CARD_BG
    card.line.color.rgb = BORDER
    card.line.width = Pt(1)

    bar = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(left), Inches(top), Inches(0.08), Inches(h))
    bar.fill.solid()
    bar.fill.fore_color.rgb = accent
    bar.line.fill.background()

    y = top + 0.14
    if title:
        tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(y), Inches(w - 0.34), Inches(0.4))
        p = tb.text_frame.paragraphs[0]
        r = p.add_run()
        r.text = title
        r.font.name = "DejaVu Sans"
        r.font.size = Pt(title_size)
        r.font.bold = True
        r.font.color.rgb = accent
        y += 0.42

    if body_lines:
        tb = slide.shapes.add_textbox(Inches(left + 0.22), Inches(y), Inches(w - 0.34), Inches(h - (y - top) - 0.12))
        tf = tb.text_frame
        tf.word_wrap = True
        for i, line in enumerate(body_lines):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
            p.space_after = Pt(5)
            r = p.add_run()
            r.text = line
            r.font.name = "DejaVu Sans"
            r.font.size = Pt(body_size)
            r.font.color.rgb = INK
    return card


def add_kpi(slide, left, top, w, h, val, label, sub="", color=TEAL):
    card = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(left), Inches(top), Inches(w), Inches(h))
    card.fill.solid()
    card.fill.fore_color.rgb = WHITE
    card.line.color.rgb = color
    card.line.width = Pt(1.5)

    tb = slide.shapes.add_textbox(Inches(left + 0.12), Inches(top + 0.14), Inches(w - 0.24), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = val
    r1.font.name = "DejaVu Sans"
    r1.font.size = Pt(26)
    r1.font.bold = True
    r1.font.color.rgb = color

    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = label
    r2.font.name = "DejaVu Sans"
    r2.font.size = Pt(11.5)
    r2.font.bold = True
    r2.font.color.rgb = NAVY

    if sub:
        p3 = tf.add_paragraph()
        p3.alignment = PP_ALIGN.CENTER
        r3 = p3.add_run()
        r3.text = sub
        r3.font.name = "DejaVu Sans"
        r3.font.size = Pt(9.5)
        r3.font.color.rgb = MUTED


def add_table(slide, left, top, w, h, headers, rows, font_size=10.5):
    tbl_shape = slide.shapes.add_table(1 + len(rows), len(headers), Inches(left), Inches(top), Inches(w), Inches(h))
    tbl = tbl_shape.table
    for j, htxt in enumerate(headers):
        c = tbl.cell(0, j)
        c.fill.solid()
        c.fill.fore_color.rgb = NAVY
        p = c.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = htxt
        r.font.name = "DejaVu Sans"
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE
    for i, row in enumerate(rows):
        hi = row[0].startswith("**")
        for j, val in enumerate(row):
            c = tbl.cell(i + 1, j)
            c.fill.solid()
            c.fill.fore_color.rgb = RGBColor(0xE6, 0xFF, 0xFA) if hi else (RGBColor(0xF1, 0xF5, 0xF9) if i % 2 else WHITE)
            p = c.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = val.replace("**", "")
            r.font.name = "DejaVu Sans"
            r.font.size = Pt(font_size)
            r.font.bold = hi
            r.font.color.rgb = NAVY if hi else INK


def add_note(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def main():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    # --- SLIDE 1: Cover ---
    s = prs.slides.add_slide(blank)
    set_bg(s, NAVY)
    band = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0), Inches(5.35), Inches(13.333), Inches(0.1))
    band.fill.solid()
    band.fill.fore_color.rgb = TEAL
    band.line.fill.background()

    tb = s.shapes.add_textbox(Inches(0.9), Inches(1.4), Inches(11.5), Inches(2.2))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = "ASTHMA AIoT"
    r.font.name = "DejaVu Sans"
    r.font.size = Pt(42)
    r.font.bold = True
    r.font.color.rgb = RGBColor(0x5E, 0xEA, 0xD4)

    p2 = tf.add_paragraph()
    p2.space_before = Pt(12)
    r2 = p2.add_run()
    r2.text = "Hệ thống Edge-AI & IoT hỗ trợ theo dõi hen suyễn\nchạy TinyML trên vi điều khiển ESP32-S3"
    r2.font.name = "DejaVu Sans"
    r2.font.size = Pt(24)
    r2.font.bold = True
    r2.font.color.rgb = WHITE

    tb2 = s.shapes.add_textbox(Inches(0.9), Inches(5.75), Inches(11.5), Inches(1.2))
    tf2 = tb2.text_frame
    p3 = tf2.paragraphs[0]
    r3 = p3.add_run()
    r3.text = "Báo cáo bảo vệ Nghiên cứu Khoa học (2026)  •  Model chốt: v14_hflung (175.5 KB, 5-fold AUC 0.7856)"
    r3.font.name = "DejaVu Sans"
    r3.font.size = Pt(14)
    r3.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
    add_note(s, "Giới thiệu ngắn tên đề tài, nhấn mạnh hệ Edge-First chạy trực tiếp trên ESP32-S3 và báo cáo 2 tầng.")

    # --- SLIDE 2: Van de & Muc tieu ---
    s = prs.slides.add_slide(blank)
    add_header(s, "1. Đặt vấn đề & Mục tiêu đề tài", "Vì sao cần giám sát hô hấp liên tục tại biên (Edge AIoT)?", 2)
    add_card(s, 0.55, 1.35, 5.9, 5.4, "Thách thức thực tế", [
        "• Cơn hen cấp thường khởi phát về đêm (2–4 giờ sáng) khi người bệnh/người nhà khó phát hiện sớm.",
        "• Gửi toàn bộ âm thanh lên đám mây tốn băng thông, phụ thuộc Internet và nhạy cảm quyền riêng tư.",
        "• Nhiều nghiên cứu sinh viên chỉ chấm 1 split ngẫu nhiên hoặc chưa kiểm chứng chạy thật trên vi điều khiển.",
        "• Báo động theo từng cửa sổ 5 giây rời rạc dễ gây nhiễu nếu thiếu tổng hợp theo phiên và bối cảnh SpO2/môi trường.",
    ], accent=RED, body_size=13)
    add_card(s, 6.85, 1.35, 5.9, 5.4, "Giải pháp & Mục tiêu Asthma AIoT", [
        "• Chạy TinyML trực tiếp trên ESP32-S3 (INMP441 + MAX30102 + OLED), hoạt động ngay cả khi mất Internet.",
        "• Đánh giá khoa học nghiêm ngặt: 5-fold tách hoàn toàn theo bệnh nhân (118 BN ICBHI, 0 rò rỉ) + 4 A/B test có kiểm soát.",
        "• Truyền tin mã hóa AES-128-GCM qua ESP-NOW tới Gateway môi trường (PM2.5, nhiệt độ, độ ẩm).",
        "• Cảnh báo 2 tầng: Tầng 1 khẩn tức thời + Tầng 2 Báo cáo phiên 15 phút (Wheeze Burden %, biểu đồ, xuất PDF cho bác sĩ).",
    ], accent=TEAL, body_size=13)

    # --- SLIDE 3: Kien truc tong the AIoT ---
    s = prs.slides.add_slide(blank)
    add_header(s, "2. Kiến trúc hệ thống Edge-First AIoT", "4 phân hệ phối hợp khép kín từ cảm biến đến ứng dụng bác sĩ", 3)
    boxes = [
        ("1. Patient Node\nESP32-S3 N8R8", "INMP441 16 kHz\nMAX30102 (HR/SpO2)\nDSP 100–2000 Hz\nTinyML v14_hflung\n(175.5 KB, 0 op mới)\nOLED + Queue 32", NAVY),
        ("2. Gateway\nESP32 / FreeRTOS", "Nhận ESP-NOW\nGiải mã AES-128-GCM\nChống replay (NVS seq)\nCảm biến môi trường\n(PM2.5, Temp, Hum)\nForward MQTT", TEAL),
        ("3. Backend Bridge\nPython Service", "dashboard/store.py\nDedup 1000 khóa\nSessionTracker 15p\n(demo 1p) + Rule EPA\nFirestore + FCM Push\n(38/38 pytest OK)", ACCENT),
        ("4. Web App & Qt6\nNgười dùng / Bác sĩ", "Cảnh báo khẩn Tầng 1\nThẻ phiên 🟢/🟡/🔴\nWheeze Burden %\nBiểu đồ xu hướng SVG\nIn / Xuất PDF & CSV\nAllowlist bảo mật", AMBER),
    ]
    for i, (t, b, col) in enumerate(boxes):
        x = 0.45 + i * 3.15
        add_card(s, x, 1.6, 2.9, 4.7, t, b.split("\n"), accent=col, title_size=13.5, body_size=12)
        if i < 3:
            arr = s.shapes.add_shape(MSO_SHAPE.RIGHT_ARROW, Inches(x + 2.94), Inches(3.75), Inches(0.18), Inches(0.32))
            arr.fill.solid()
            arr.fill.fore_color.rgb = MUTED
            arr.line.fill.background()

    # --- SLIDE 4: Kiem toan du lieu & Chuan hoa 5-fold ---
    s = prs.slides.add_slide(blank)
    add_header(s, "3. Kiểm toán dữ liệu & Chuẩn hóa 5-fold tách bệnh nhân", "Phát hiện lỗi đo lường cũ để xây dựng thước đo chuẩn khoa học", 4)
    add_card(s, 0.55, 1.35, 5.9, 2.6, "2 lỗi phát hiện ở đợt K-fold cũ (AUC 0.628)", [
        "• Tái dùng features.npz chứa mẫu trộn nhiễu 2× -> ~64% bệnh nhân test bị chấm trên âm thanh nhiễu & đếm trùng 2 lần (18.312 mẫu).",
        "• Chia fold không phân tầng -> tỷ lệ wheeze lệch 5.0% vs 48.2%, làm precision nhảy loạn 0.05–0.68.",
    ], accent=RED, body_size=12)
    add_card(s, 0.55, 4.15, 5.9, 2.6, "Thước đo chuẩn sau khi sửa (train_kfold_patient.py)", [
        "• Bắt buộc lọc cờ is_noisy == False -> đúng 11.196 cửa sổ ICBHI sạch 1×.",
        "• Phân tầng 118 bệnh nhân vào 5 fold: 23–24 BN/fold, 2.238–2.241 mẫu/fold, tỷ lệ wheeze đều 27.0%–27.2%, 0 overlap.",
    ], accent=TEAL, body_size=12)
    add_table(s, 6.75, 1.35, 6.0, 5.4,
              ["Chỉ số (Baseline 5-fold)", "K-fold cũ (lỗi)", "K-fold sạch mới"],
              [
                  ["Số mẫu ICBHI", "18.312 (trùng 2×)", "11.196 (sạch 1×)"],
                  ["Tỷ lệ wheeze/fold", "5.0% – 48.2%", "27.0% – 27.2%"],
                  ["Wheeze AUC", "0.6283 ± 0.0898", "**0.6932 ± 0.0781**"],
                  ["Recall @0.1665", "0.681 ± 0.377", "**0.819 ± 0.091**"],
                  ["Precision @0.1665", "0.369 ± 0.261", "**0.335 ± 0.055**"],
                  ["Precision @0.3132", "0.260 ± 0.253", "**0.481 ± 0.089**"],
              ], font_size=11)

    # --- SLIDE 5: 4 A/B co kiem soat ---
    s = prs.slides.add_slide(blank)
    add_header(s, "4. Bốn thực nghiệm A/B có kiểm soát", "Mọi quyết định loại bỏ/giữ cấu hình đều có đối chứng định lượng", 5)
    s.shapes.add_picture(os.path.join(FIGS, "fig2_ab_experiments.png"), Inches(0.45), Inches(1.4), width=Inches(7.3))
    add_card(s, 7.95, 1.4, 4.9, 5.3, "Kết luận từ 4 thí nghiệm A/B", [
        "1. SPRSound (8 kHz nhi khoa): ΔAUC = −0.0018 → Bỏ để gọn pipeline.",
        "2. BOARD_REPEAT = 8: Tụt mạnh −0.0855 AUC & giảm board normal (73.5% → 67.7%) → Giữ repeat 2.",
        "3. Tắt noise_pool: AUC không đổi (−0.0029), lệch 2 head tăng 8 → 249 → Giữ trộn nhiễu train.",
        "4. DSP C4 (40 Mel, FFT 2048, pre=0): Student TinyML tụt −0.0501 AUC & −8.2% Recall@.3132 vì 40 Mel qua 4 MaxPool chỉ còn 2 hàng tần số → Giữ DSP F0 (64 Mel, FFT 1024, pre=0.97).",
    ], accent=NAVY, body_size=11.5)

    # --- SLIDE 6: Kien truc v14_hflung + KD ---
    s = prs.slides.add_slide(blank)
    add_header(s, "5. Kiến trúc TinyML tối ưu cho khò khè & Knowledge Distillation", "175.5 KB float32 — chỉ dùng 9 op TFLM chuẩn, 0 op mới trên ESP32-S3", 6)
    add_card(s, 0.55, 1.35, 6.0, 5.4, "Cải tiến kiến trúc & công thức học (v12 → v14)", [
        "• Kernel dọc trục thời gian (3×5): bắt đúng hình thái vạch ngang kéo dài của tiếng khò khè (100–1600 Hz).",
        "• Squeeze-and-Excitation (Conv2D 1×1, không Reshape) + Residual Skip ở tầng 3 & 4.",
        "• Dual Pooling (Avg + MaxPool2D → GAP): tránh cơn khò khè ngắn 0.5–1s bị pha loãng trong cửa sổ 5s.",
        "• Cân bằng theo bệnh nhân (1/√n_pat) + Joint Checkpoint (0.7·AUC + 0.3·bal_acc) + Focal BCE + Mixup.",
        "• Knowledge Distillation: Teacher MobileNetV2 (~9 MB, 3 kênh [mel, Δt, Δf], train riêng từng fold) dạy Student 175.5 KB.",
    ], accent=TEAL, body_size=12)
    add_card(s, 6.85, 1.35, 5.9, 5.4, "Mở rộng dữ liệu người lớn bằng HF_Lung_V1", [
        "• Nguồn mở CC BY 4.0 (279 bệnh nhân người lớn, ống nghe Littmann 3200 + patch đeo HF_Type-1).",
        "• Lọc 5.000 cửa sổ 5 giây sạch (2.500 wheeze thuần + 2.500 normal thuần, bỏ crackle/stridor/rhonchi).",
        "• Quy tắc chống rò rỉ tuyệt đối: HF_Lung_V1 CHỈ đưa vào tập TRAIN; tập TEST vẫn là đúng 5 fold ICBHI sạch (118 bệnh nhân).",
        "• Hiệu quả thực chứng: Teacher vượt 0.8056, Student 175 KB đạt 0.7856 và kéo Normal Recall lên 90.1% (mọi fold ≥ 80%).",
    ], accent=ACCENT, body_size=12)

    # --- SLIDE 7: Bieu do tien hoa 5-fold ---
    s = prs.slides.add_slide(blank)
    add_header(s, "6. Kết quả tiến hóa trên 5-fold ICBHI sạch (+9.24 điểm AUC)", "Đánh giá công bằng trên cùng 118 bệnh nhân (27.1% wheeze/fold)", 7)
    s.shapes.add_picture(os.path.join(FIGS, "fig1_5fold_progression.png"), Inches(0.55), Inches(1.3), width=Inches(12.2))

    # --- SLIDE 8: So sanh toan dien ---
    s = prs.slides.add_slide(blank)
    add_header(s, "7. So sánh chi tiết Baseline vs v14_hflung", "Cải thiện đồng đều cả AUC, độ đặc hiệu (Normal Recall) lẫn Precision", 8)
    s.shapes.add_picture(os.path.join(FIGS, "fig3_metrics_v14_vs_base.png"), Inches(0.45), Inches(1.4), width=Inches(7.3))
    add_kpi(s, 8.0, 1.45, 2.35, 1.55, "0.7856", "Wheeze AUC", "+9.24 điểm", TEAL)
    add_kpi(s, 10.5, 1.45, 2.35, 1.55, "90.1%", "Normal Recall", "Mọi fold ≥ 80%", ACCENT)
    add_kpi(s, 8.0, 3.2, 2.35, 1.55, "61.6%", "Precision @.31", "+13.5 điểm", NAVY)
    add_kpi(s, 10.5, 3.2, 2.35, 1.55, "90.9%", "Board Cough", "INMP441 thật", AMBER)
    add_card(s, 8.0, 4.95, 4.85, 1.8, "Bản deploy (80/20, Platt 2.199/-0.471)", [
        "• Val ICBHI (2.241 mẫu): AUC 0.8804, Prec@.31 = 77.1%.",
        "• Board ESP32 (69 mẫu): Cough 88.6%, head_mismatch = 0.",
    ], accent=TEAL, title_size=12, body_size=11)

    # --- SLIDE 9: Kiem chung phan cung ESP32-S3 ---
    s = prs.slides.add_slide(blank)
    add_header(s, "8. Kiểm chứng thực tế trên phần cứng ESP32-S3", "Đo trực tiếp trên mạch Patient Node (MAC 80:B5:4E:E8:0B:CC)", 9)
    add_kpi(s, 0.55, 1.4, 2.85, 1.5, "175.5 KB", "Model Float32", "9 op chuẩn, 0 op mới", TEAL)
    add_kpi(s, 3.65, 1.4, 2.85, 1.5, "1.02 MB", "PSRAM Arena", "1,067,964 / 1,400 KB", ACCENT)
    add_kpi(s, 6.75, 1.4, 2.85, 1.5, "49.8% / 32.6%", "RAM / Flash", "Còn rất dư tài nguyên", NAVY)
    add_kpi(s, 9.85, 1.4, 2.9, 1.5, "1.8%", "p_wheeze yên tĩnh", "<< Ngưỡng 16.65%", AMBER)
    add_card(s, 0.55, 3.2, 12.2, 3.6, "Trích lục log chạy thật từ /dev/ttyACM0 (20/11/2026)", [
        "ASTHMA AIoT - Patient Node v3.1 (model 175500 bytes, Platt 2.1993/-0.4706, T 0.1665/0.3132)",
        "[DSP] OK: buffer PSRAM   |   [TFLM] OK: model 175500 bytes, arena 1067964 bytes   |   [Ready] ping 35ms",
        "[MIC] RMS=0.009 PEAK=601 OVR=0 RATE=16000 (VAD>=0.035 — chống tự kích hoạt phòng yên tĩnh)",
        "[DSP] pcm+pad=12ms | gate=67ms | norm+sos+pre=92ms | mel129frames=673ms (tổng DSP ~844 ms)",
        "[GATEWHY] p: normal=0.759  cough=0.097  wheeze=0.018  (last CHECK, Platt) — 0 báo động giả, 0 crash/OOM",
    ], accent=NAVY, title_size=13, body_size=11.5)

    # --- SLIDE 10: Bao cao phien 2 tang & Web App ---
    s = prs.slides.add_slide(blank)
    add_header(s, "9. Báo cáo phiên 2 tầng & Ngữ cảnh môi trường (PM2.5/Độ ẩm)", "Lọc nhiễu đơn lẻ bằng Wheeze Burden % & kiến trúc lai TinyML + Rule-based", 10)
    add_card(s, 0.55, 1.4, 5.9, 2.55, "Tầng 1 — Cảnh báo khẩn tức thời (15–30s)", [
        "• Không chờ đủ 15 phút khi có dấu hiệu nguy hiểm.",
        "• Push FCM ngay khi WHEEZE xác nhận (debounce 2/3) hoặc SpO2 < 92%.",
    ], accent=RED, body_size=12.5)
    add_card(s, 0.55, 4.15, 5.9, 2.65, "Tầng 2 — Báo cáo phiên 15 phút (demo 1 phút)", [
        "• Tính Wheeze Burden %, chất lượng âm thanh (loại BAD_AUDIO), HR/SpO2.",
        "• Đèn 3 mức: 🟢 Ổn định | 🟡 Cần theo dõi | 🔴 Cảnh báo cao (Audio + SpO2 < 94%).",
        "• Gắn ngữ cảnh PM2.5 (≥35/55 µg/m³) & độ ẩm (≤30% / ≥80%) theo chuẩn EPA/WHO.",
    ], accent=TEAL, body_size=12)
    add_card(s, 6.8, 1.4, 5.95, 5.4, "Tính năng trên Web App & Kiểm thử tự động", [
        "• Thẻ Báo cáo phiên mới nhất + lịch sử 10 phiên trên Firestore (/sessions).",
        "• Biểu đồ cột SVG xu hướng Wheeze Burden % (có đường mốc đỏ 15%).",
        "• Nút 'In / Xuất PDF báo cáo' (CSS @media print gọn sạch mang đi khám bác sĩ) và 'Tải CSV phiên'.",
        "• Bảo mật: Đăng nhập Firebase Auth + Firestore allowlist + AES-128-GCM trên ESP-NOW.",
        "• Kiểm thử tự động: 38/38 unit test pytest PASSED (store, service, firebase_sink, session_tracker).",
    ], accent=ACCENT, body_size=12.5)

    # --- SLIDE 11: Kich ban Demo ---
    s = prs.slides.add_slide(blank)
    add_header(s, "10. Kịch bản Demo trực tiếp (5 phút)", "Chế độ demo nhanh SESSION_WINDOW_SEC=60 trên phần cứng thật", 11)
    steps = [
        ("Bước 1 (30s)", "Giới thiệu chuỗi phần cứng: Patient Node ESP32-S3 (v14_hflung) → Gateway môi trường → Web App.", NAVY),
        ("Bước 2 (2p)", "Test 3 trạng thái với nút CHECK: (a) Yên tĩnh + MAX30102 → NORMAL; (b) Ho thật → COUGH; (c) Phát clip ICBHI replay_clips/ → WHEEZE + bật Cảnh báo Tầng 1.", TEAL),
        ("Bước 3 (1p)", "Hết 60 giây demo → Web App tự hiện Thẻ Báo cáo phiên + Biểu đồ SVG + PM2.5 → bấm Xuất PDF cho bác sĩ.", ACCENT),
        ("Bước 4 (30s)", "Mở Defense_Package/Evidence_Index.csv truy vết số liệu 5-fold (0.693 → 0.786) & trả lời phản biện.", AMBER),
    ]
    for i, (st, desc, col) in enumerate(steps):
        add_card(s, 0.6, 1.4 + i * 1.35, 12.1, 1.15, st, [desc], accent=col, title_size=13.5, body_size=12.5)

    # --- SLIDE 12: Gioi han & Huong phat trien ---
    s = prs.slides.add_slide(blank)
    add_header(s, "11. Giới hạn khoa học & Hướng phát triển", "Trung thực phạm vi nghiên cứu và lộ trình hướng tới ứng dụng thực tế", 12)
    add_card(s, 0.55, 1.45, 5.9, 5.2, "Giới hạn hiện tại (ghi nhận minh bạch)", [
        "• Đánh giá khò khè dựa trên tập bệnh viện công khai (ICBHI + HF_Lung_V1) và phát lại qua phần cứng; chưa thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng INMP441.",
        "• Mic để trần trong phòng đông/ban đêm có thể bị ảnh hưởng bởi tiếng nói chuyện hoặc tiếng ngáy.",
        "• Thời gian 1 lượt CHECK (3 phiếu float32) ~10 giây.",
        "• Định vị đúng: Nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ, KHÔNG thay thế chẩn đoán y khoa.",
    ], accent=AMBER, body_size=12.5)
    add_card(s, 6.85, 1.45, 5.9, 5.2, "Hướng phát triển tiếp theo", [
        "1. Cơ khí âm học: Thiết kế vỏ in 3D + màng chụp kiểu ống nghe để lọc tiếng phòng & thu thêm lớp tiếng ngáy/tiếng nói.",
        "2. Lâm sàng: Hợp tác phòng khám/bệnh viện (có chấp thuận y đức) thu dữ liệu thật qua đúng vỏ mic để hiệu chuẩn ngưỡng Platt.",
        "3. Tối ưu tốc độ & Pin: Dùng SIMD esp-dsp (kéo Mel từ 673 ms → <50 ms) và đánh giá lượng tử hóa INT8 cho bản đeo dùng pin.",
        "4. Cá nhân hóa: Học trọng số nhạy cảm môi trường (PM2.5/ẩm/nhiệt) riêng theo từng bệnh nhân từ nhật ký dài ngày.",
    ], accent=TEAL, body_size=12.5)

    prs.save(OUT)
    print(f"Saved PowerPoint deck: {OUT} ({os.path.getsize(OUT)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
