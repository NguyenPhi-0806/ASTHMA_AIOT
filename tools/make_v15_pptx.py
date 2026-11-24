#!/usr/bin/env python3
"""Tao bo 12 Slide PowerPoint bao ve NCKH chuyen nghiep (16:9):
Slide_Bao_Ve_Asthma_AIoT_v15.pptx — dong bo 100% Evidence_Index.csv (E01-E21) va v15_qfriendly INT8."""
import os
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "Defense_Package", "figures")
OUT = os.path.join(ROOT, "Slide_Bao_Ve_Asthma_AIoT_v15.pptx")

NAVY = RGBColor(0x0F, 0x2B, 0x46)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
EMERALD = RGBColor(0x04, 0x78, 0x57)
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

    tb = slide.shapes.add_textbox(Inches(0.55), Inches(0.14), Inches(11.8), Inches(0.5))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = title
    r.font.name = "DejaVu Sans"
    r.font.size = Pt(21.5)
    r.font.bold = True
    r.font.color.rgb = WHITE

    if subtitle:
        tb2 = slide.shapes.add_textbox(Inches(0.55), Inches(0.62), Inches(11.8), Inches(0.35))
        p2 = tb2.text_frame.paragraphs[0]
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.name = "DejaVu Sans"
        r2.font.size = Pt(11.8)
        r2.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)

    if page_num is not None:
        ft = slide.shapes.add_textbox(Inches(0.55), Inches(7.12), Inches(12.2), Inches(0.3))
        pf = ft.text_frame.paragraphs[0]
        pf.alignment = PP_ALIGN.RIGHT
        rf = pf.add_run()
        rf.text = f"Asthma AIoT — NCKH 2026  |  v15_qfriendly INT8  |  Trang {page_num}/12"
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

    tb = slide.shapes.add_textbox(Inches(left + 0.10), Inches(top + 0.14), Inches(w - 0.20), Inches(h - 0.24))
    tf = tb.text_frame
    tf.word_wrap = True
    p1 = tf.paragraphs[0]
    p1.alignment = PP_ALIGN.CENTER
    r1 = p1.add_run()
    r1.text = val
    r1.font.name = "DejaVu Sans"
    r1.font.size = Pt(25)
    r1.font.bold = True
    r1.font.color.rgb = color

    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = label
    r2.font.name = "DejaVu Sans"
    r2.font.size = Pt(11.2)
    r2.font.bold = True
    r2.font.color.rgb = NAVY

    if sub:
        p3 = tf.add_paragraph()
        p3.alignment = PP_ALIGN.CENTER
        r3 = p3.add_run()
        r3.text = sub
        r3.font.name = "DejaVu Sans"
        r3.font.size = Pt(9.3)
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
    r2.text = "Hệ thống Edge-AI & IoT hỗ trợ theo dõi hen suyễn\nchạy TinyML INT8 (ESP-NN SIMD) trên ESP32-S3"
    r2.font.name = "DejaVu Sans"
    r2.font.size = Pt(24)
    r2.font.bold = True
    r2.font.color.rgb = WHITE

    tb2 = s.shapes.add_textbox(Inches(0.9), Inches(5.75), Inches(11.8), Inches(1.2))
    tf2 = tb2.text_frame
    p3 = tf2.paragraphs[0]
    r3 = p3.add_run()
    r3.text = "Bảo vệ NCKH 2026  •  Bản chốt: v15_qfriendly INT8 (78.3 KB | 5-fold AUC 0.8188 | 302 ms | CHECK 3.79 s)"
    r3.font.name = "DejaVu Sans"
    r3.font.size = Pt(13.8)
    r3.font.color.rgb = RGBColor(0xCB, 0xD5, 0xE1)
    add_note(s, "Nhấn mạnh hệ Edge-First chạy TinyML INT8 78.3 KB, suy luận 302 ms (CHECK 3.79 s) trên ESP32-S3, 5-fold AUC 0.8188 và báo cáo 2 tầng.")

    # --- SLIDE 2: Van de & Muc tieu ---
    s = prs.slides.add_slide(blank)
    add_header(s, "1. Đặt vấn đề & Mục tiêu đề tài", "Vì sao cần giám sát hô hấp liên tục tại biên (Edge AIoT)?", 2)
    add_card(s, 0.55, 1.35, 5.9, 5.4, "Thách thức thực tế", [
        "• Cơn hen cấp thường khởi phát về đêm (2–4 giờ sáng) khi người bệnh/người nhà khó phát hiện sớm.",
        "• Gửi toàn bộ âm thanh lên đám mây tốn băng thông, phụ thuộc Internet và nhạy cảm quyền riêng tư.",
        "• Nhiều nghiên cứu chỉ chấm 1 split ngẫu nhiên hoặc giữ model FP32 chậm (>3.8 giây/cửa sổ) trên MCU.",
        "• Báo động theo từng cửa sổ 5 giây rời rạc dễ gây nhiễu nếu thiếu tổng hợp phiên và ngữ cảnh SpO2/môi trường.",
    ], accent=RED, body_size=13)
    add_card(s, 6.85, 1.35, 5.9, 5.4, "Giải pháp & Mục tiêu Asthma AIoT", [
        "• Chạy TinyML INT8 (78.3 KB, 302 ms nhờ ESP-NN SIMD) trực tiếp trên ESP32-S3, chạy độc lập không cần Internet.",
        "• Đánh giá khoa học chặt: 5-fold tách hoàn toàn theo bệnh nhân (118 BN ICBHI, 0 rò rỉ) + 4 A/B test có kiểm soát.",
        "• Truyền tin mã hóa AES-128-GCM qua ESP-NOW tới Gateway môi trường (PM2.5, nhiệt độ, độ ẩm).",
        "• Cảnh báo 2 tầng: Tầng 1 khẩn tức thời + Tầng 2 Báo cáo phiên 15 phút (Wheeze Burden %, biểu đồ, xuất PDF).",
    ], accent=TEAL, body_size=13)

    # --- SLIDE 3: Kien truc tong the AIoT ---
    s = prs.slides.add_slide(blank)
    add_header(s, "2. Kiến trúc hệ thống Edge-First AIoT", "4 phân hệ phối hợp khép kín từ cảm biến đến ứng dụng bác sĩ", 3)
    boxes = [
        ("1. Patient Node\nESP32-S3 N8R8", "INMP441 16 kHz\nMAX30102 (HR/SpO2)\nDSP 100–2000 Hz\nv15_qf QAT INT8\n(78.3 KB, 302 ms)\nArena 218 KB + OLED", NAVY),
        ("2. Gateway\nESP32 / FreeRTOS", "Nhận ESP-NOW\nGiải mã AES-128-GCM\nChống replay (NVS seq)\nCảm biến môi trường\n(PM2.5, Temp, Hum)\nForward MQTT", TEAL),
        ("3. Backend Bridge\nPython Service", "SQLite WAL HistoryDB\nDedup 1000 khóa\nSessionTracker 15p\n(demo 1p) + Rule EPA\nFCM + Telegram Push\n(80 pytest passed)", ACCENT),
        ("4. Qt6 & Web/Cloud\nNgười dùng / Bác sĩ", "Qt6 4 trang Việt hóa\nThẻ phiên 🟢/🟡/🔴\nWheeze Burden %\nBiểu đồ xu hướng SVG\nXuất PDF / CSV / JSON\nFirebase + Supabase", AMBER),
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

    # --- SLIDE 6: Kien truc v15_qfriendly + BN-fold + ReLU6 + QAT ---
    s = prs.slides.add_slide(blank)
    add_header(s, "5. Kiến trúc v15_qfriendly INT8: BN-Folded + ReLU6 + QAT", "Trị dứt điểm lỗi sụt INT8 đa miền (0.809 → 0.916) và giảm 8 op thừa", 6)
    add_card(s, 0.55, 1.35, 6.0, 5.4, "Chẩn đoán lỗi INT8 cũ & Thiết kế v15_qfriendly", [
        "• Lỗi ở v14 cũ: đặt activation='relu' TRƯỚC BatchNorm -> không fold được 8 op MUL/ADD và kích hoạt bùng lên 47.1 (scale = 0.1914) trên dữ liệu đa miền ICBHI + HF_Lung_V1.",
        "• Giải pháp v15_qf: SeparableConv2D(use_bias=False) → BN → ReLU6 (kernel 3×5 + SE Conv1×1 + Res + Dual Avg/Max Pool).",
        "• Analytical BN Folding chính xác (sai số < 5e-7) + ReLU6 fuse 100% -> 11 loại op chuẩn / 38 graph ops (0 op lạ), scale mịn hơn 8× (0.0235).",
        "• Per-Channel Weight + Activation STE QAT (chọn bằng tf.lite.Interpreter INT8 thật): 5-fold PTQ đạt 0 suy hao ngay ep 0; Final 80/20 QAT ep 8 nâng Normal R 92.2%→94.2%, Prec 70.4%→72.4%.",
    ], accent=EMERALD, body_size=11.8)
    add_card(s, 6.85, 1.35, 5.9, 5.4, "Dữ liệu HF_Lung_V1 & Knowledge Distillation", [
        "• Mở rộng train bằng 5.000 cửa sổ người lớn sạch từ HF_Lung_V1 (CC BY 4.0, 279 BN; chỉ đưa vào TRAIN, 0% rò rỉ).",
        "• Teacher MobileNetV2 (~9.4 MB, 3 kênh [mel, Δt, Δf]) chưng cất tri thức sang Student 78.3 KB.",
        "• Kết quả 5-fold ICBHI sạch (118 BN): v15_qf INT8 đạt 0.8188 ± 0.0811 — tăng +3.32 điểm so với v14 FP32 (0.7856) và vượt cả Teacher MobileNetV2 (v15: 0.7989 / v14: 0.8056)!",
        "• Suy hao lượng tử hóa trên đủ 5 fold: ΔAUC = +0.0002 ± 0.0004 (0% suy hao).",
    ], accent=ACCENT, body_size=11.8)

    # --- SLIDE 7: Bieu do tien hoa 5-fold ---
    s = prs.slides.add_slide(blank)
    add_header(s, "6. Kết quả tiến hóa trên 5-fold ICBHI sạch (+12.56 điểm AUC)", "v15_qf INT8 (78.3 KB) đạt 0.8188 ± 0.0811 — vượt cả Teacher MobileNetV2 (~9.4 MB)", 7)
    s.shapes.add_picture(os.path.join(FIGS, "fig1_5fold_progression.png"), Inches(0.45), Inches(1.28), width=Inches(12.4))

    # --- SLIDE 8: So sanh toan dien ---
    s = prs.slides.add_slide(blank)
    add_header(s, "7. So sánh Baseline vs v14 FP32 vs v15_qf INT8 (Chốt)", "Đạt đồng thời độ chính xác cao nhất, dung lượng nhỏ nhất và tốc độ nhanh nhất", 8)
    s.shapes.add_picture(os.path.join(FIGS, "fig3_metrics_v14_vs_base.png"), Inches(0.40), Inches(1.45), width=Inches(7.35))
    add_kpi(s, 8.0, 1.45, 2.35, 1.55, "0.8188", "5-fold AUC", "+12.56 điểm", EMERALD)
    add_kpi(s, 10.5, 1.45, 2.35, 1.55, "+0.0002", "ΔAUC INT8", "0% suy hao 5-fold", ACCENT)
    add_kpi(s, 8.0, 3.2, 2.35, 1.55, "65.7%", "Precision @.31", "+17.6 điểm", NAVY)
    add_kpi(s, 10.5, 3.2, 2.35, 1.55, "78.3 KB", "QAT INT8", "Giảm 2.24×", AMBER)
    add_card(s, 8.0, 4.95, 4.85, 1.8, "Đối chứng Baseline kinh điển & Thống kê (E20)", [
        "• 3 baseline MFCC/phổ (141 chiều, 5-fold ICBHI): LogReg 0.6716 | SVM 0.6750 | HistGBT 0.6967.",
        "• v15_qf vượt HistGBT +12.21 điểm AUC (5/5 fold, t-test p=0.0079, Cohen d_z=2.20).",
    ], accent=TEAL, title_size=12, body_size=10.6)

    # --- SLIDE 9: Kiem chung phan cung ESP32-S3 ---
    s = prs.slides.add_slide(blank)
    add_header(s, "8. Đo thực tế trên ESP32-S3 + Vá lỗi per-channel FC & DSP dedup", "Suy luận 302 ms (12.8×), CHECK rút 16.78 s → 3.79 s (4.43×), Tier-1 Parity PASS", 9)
    s.shapes.add_picture(os.path.join(FIGS, "fig4_esp32_hw_speedup.png"), Inches(0.45), Inches(1.30), width=Inches(8.2))
    add_kpi(s, 8.85, 1.35, 1.95, 1.45, "302 ms", "Lat AI", "Nhanh 12.8×", EMERALD)
    add_kpi(s, 10.95, 1.35, 1.95, 1.45, "218 KB", "Arena", "Giảm 4.89×", ACCENT)
    add_kpi(s, 8.85, 2.95, 1.95, 1.45, "3.79 s", "blk_cham", "3 cửa sổ (-4.43×)", NAVY)
    add_kpi(s, 10.95, 2.95, 1.95, 1.45, "PASS", "Tier-1 Parity", "Vá FC per-ch", AMBER)
    add_card(s, 0.45, 5.10, 12.45, 1.90, "Kiểm chứng phần cứng ESP32-S3 (/dev/ttyACM0, ESP_TF 2.1.2 + ai_fc_per_channel.h + gate 3 nhánh) — E17/E18/E19", [
        "• Tier-1 Parity ([env:esp32s3_parity]): bắt lỗi ESP_TF 2.1.2 dùng scalar scales[0] cho Dense(128)/Dense(3) (lệch 16.4%) → vá ai_fc_per_channel.h → PASS (<0.012, 6/6 argmax).",
        "• Tier-3 mic thật (8 CHECK / 24 cửa sổ): 8/8 NORMAL, p_normal 88.0% ± 2.7% (min 83.7%), p_wheeze 0.73% ± 0.32% (max 1.3% << 16.65%, biên 12.8×), 0 I2S overrun.",
        "• Khóa triển khai E18: SHA-256 1dc20039... khớp 100% Asthma_Model.h == .tflite == deployment_manifest.json + Quality Gate 3 nhánh (CLIPPING/INACTIVE/TOO_QUIET).",
    ], accent=NAVY, title_size=11.5, body_size=10.3)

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
        "• Đẩy cảnh báo điện thoại 2 kênh song song: Firebase FCM (đã vá Message SDK) + Telegram Bot tức thời (<1s) gồm cảnh báo mất kết nối Gateway.",
        "• Gia cố Gateway: WDT 30s, I2C re-probe 5s, warm-up SGP30 15s, TTL dữ liệu; UI tách null vs 0 & giữ sinh hiệu/GPS hợp lệ gần nhất.",
        "• Kiểm thử tự động: 80 unit test pytest PASSED (store, history_db SQLite WAL, service, Qt6 view, firebase/telegram sink, session_tracker, manifest/parity/baseline guards).",
    ], accent=ACCENT, body_size=12.5)

    # --- SLIDE 11: Kich ban Demo ---
    s = prs.slides.add_slide(blank)
    add_header(s, "10. Kịch bản Demo trực tiếp (5 phút)", "Chế độ demo nhanh SESSION_WINDOW_SEC=60 trên phần cứng thật", 11)
    steps = [
        ("Bước 1 (30s)", "Giới thiệu chuỗi phần cứng: Patient Node ESP32-S3 (v15_qf INT8 78.3 KB, 302 ms) → Gateway môi trường → Qt6 / Web App.", NAVY),
        ("Bước 2 (2p)", "Test 3 trạng thái với nút CHECK (~3.8s chấm xong 3 cửa sổ): (a) Yên tĩnh + MAX30102 → NORMAL; (b) Ho thật → COUGH; (c) Phát clip replay_clips/ → WHEEZE + bật Cảnh báo Tầng 1.", TEAL),
        ("Bước 3 (1p)", "Hết 60 giây demo → Web App tự hiện Thẻ Báo cáo phiên + Biểu đồ SVG + PM2.5 → bấm Xuất PDF cho bác sĩ.", ACCENT),
        ("Bước 4 (30s)", "Mở Defense_Package/Evidence_Index.csv truy vết tiến hóa 5-fold (0.693 → 0.819) & tăng tốc 12.8× trên ESP32-S3.", AMBER),
    ]
    for i, (st, desc, col) in enumerate(steps):
        add_card(s, 0.6, 1.4 + i * 1.35, 12.1, 1.15, st, [desc], accent=col, title_size=13.5, body_size=12.5)

    # --- SLIDE 12: Gioi han & Huong phat trien ---
    s = prs.slides.add_slide(blank)
    add_header(s, "11. Giới hạn khoa học & Hướng phát triển", "Trung thực phạm vi nghiên cứu và lộ trình hướng tới ứng dụng thực tế", 12)
    add_card(s, 0.55, 1.45, 5.9, 5.2, "Giới hạn hiện tại (ghi nhận minh bạch)", [
        "• Đánh giá khò khè dựa trên tập bệnh viện công khai (ICBHI + HF_Lung_V1) và phát lại qua phần cứng; chưa thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng INMP441.",
        "• Kiểm thử tầng 3 hiện tại (E17) mới là yên tĩnh ngắn (8 lượt CHECK / 24 cửa sổ, 0 I2S overrun) & nền phòng ngắn (room_noise 4 CHECK), chưa có thống kê dài hạn FPR/giờ & recall 3 lớp qua loa.",
        "• Phần DSP Mel trên CPU tốn 673 ms/cửa sổ (nay chiếm phần lớn thời gian CHECK vì AI INT8 chỉ còn 302 ms).",
        "• Định vị đúng: Nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ, KHÔNG thay thế chẩn đoán y khoa.",
    ], accent=AMBER, body_size=12.0)
    add_card(s, 6.85, 1.45, 5.9, 5.2, "Hướng phát triển tiếp theo", [
        "1. Mở rộng tầng 3 dài hạn: Đo thống kê FPR/giờ đa phòng, recall 3 lớp qua loa theo khoảng cách, xử lý I2S DMA overrun và đo thời lượng pin thực tế.",
        "2. Tối ưu DSP: Dùng SIMD esp-dsp kéo Mel từ 673 ms → <50 ms, đưa toàn bộ 1 cửa sổ (DSP + AI INT8) xuống ~0.4 giây.",
        "3. Cơ khí âm học: Vỏ in 3D + chụp ống nghe lọc tiếng phòng & bổ sung lớp tiếng ngáy/tiếng nói.",
        "4. Lâm sàng & Cá nhân hóa: Hợp tác bệnh viện hiệu chuẩn Platt thực địa và học trọng số môi trường riêng từng người bệnh.",
    ], accent=TEAL, body_size=12.0)

    prs.save(OUT)
    print(f"Saved PowerPoint deck: {OUT} ({os.path.getsize(OUT)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
