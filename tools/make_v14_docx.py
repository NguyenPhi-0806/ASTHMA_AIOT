#!/usr/bin/env python3
"""Tao Bao cao Word cap nhat chuan NCKH: Bao_cao_Asthma_AIoT_v14_CapNhat.docx.
Dong bo 100% voi Defense_Package/Evidence_Index.csv (E01-E14)."""
import os
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "Defense_Package", "figures")
OUT = os.path.join(ROOT, "Bao_cao_Asthma_AIoT_v14_CapNhat.docx")

NAVY = RGBColor(0x0F, 0x2B, 0x46)
TEAL = RGBColor(0x0F, 0x76, 0x6E)
MUTED = RGBColor(0x47, 0x55, 0x69)


def set_cell_bg(cell, hex_color):
    shading = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{hex_color}"/>')
    cell._tc.get_or_add_tcPr().append(shading)


def add_table(doc, headers, rows, col_widths=None):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.style = "Table Grid"
    for j, h in enumerate(headers):
        c = tbl.rows[0].cells[j]
        set_cell_bg(c, "0F2B46")
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p.add_run(h)
        r.bold = True
        r.font.size = Pt(9.5)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, row in enumerate(rows):
        bg = "F1F5F9" if i % 2 == 1 else "FFFFFF"
        is_last_bold = row[0].startswith("**")
        for j, val in enumerate(row):
            c = tbl.rows[i + 1].cells[j]
            set_cell_bg(c, "E6FFFA" if is_last_bold else bg)
            p = c.paragraphs[0]
            clean = val.replace("**", "")
            r = p.add_run(clean)
            r.bold = is_last_bold or (j == 0 and is_last_bold)
            r.font.size = Pt(9.2)
    if col_widths:
        for row in tbl.rows:
            for j, w in enumerate(col_widths):
                row.cells[j].width = Inches(w)
    doc.add_paragraph()


def add_h1(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(14)
    r.font.color.rgb = NAVY
    pBdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "2")
    bottom.set(qn("w:color"), "0F766E")
    pBdr.append(bottom)
    p._p.get_or_add_pPr().append(pBdr)
    return p


def add_h2(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(text)
    r.bold = True
    r.font.size = Pt(11.5)
    r.font.color.rgb = TEAL
    return p


def add_bullet(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.size = Pt(10.5)
    rt = p.add_run(text)
    rt.font.size = Pt(10.5)
    return p


def add_fig(doc, filename, caption, width=6.2):
    path = os.path.join(FIGS, filename)
    if os.path.exists(path):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(path, width=Inches(width))
        cp = doc.add_paragraph()
        cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = cp.add_run(caption)
        r.italic = True
        r.font.size = Pt(9.2)
        r.font.color.rgb = MUTED


def main():
    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "DejaVu Sans"
    style.font.size = Pt(10.5)
    for sec in doc.sections:
        sec.top_margin = Inches(0.8)
        sec.bottom_margin = Inches(0.8)
        sec.left_margin = Inches(0.9)
        sec.right_margin = Inches(0.9)

    # --- Title block ---
    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = tp.add_run("BÁO CÁO KỸ THUẬT & THỰC NGHIỆM CẬP NHẬT (BẢN CHỐT v14_hflung)\n")
    r.bold = True
    r.font.size = Pt(15)
    r.font.color.rgb = NAVY
    r2 = tp.add_run("HỆ THỐNG AIoT HỖ TRỢ THEO DÕI HEN SUYỄN CHẠY TINYML TRÊN ESP32-S3")
    r2.bold = True
    r2.font.size = Pt(12.5)
    r2.font.color.rgb = TEAL

    mp = doc.add_paragraph()
    mp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rm = mp.add_run(
        "Ngày cập nhật: 20/11/2026 | Model triển khai: v14_hflung (175,500 bytes float32) | "
        "Nguồn truy vết: Defense_Package/Evidence_Index.csv (E01–E14)"
    )
    rm.font.size = Pt(9.2)
    rm.font.color.rgb = MUTED

    # --- 1. Tom tat ---
    add_h1(doc, "1. Tóm tắt kết quả nổi bật")
    p = doc.add_paragraph(
        "Báo cáo này tổng hợp toàn bộ quá trình kiểm toán dữ liệu, chuẩn hóa đánh giá 5-fold tách hoàn toàn theo "
        "bệnh nhân, thực nghiệm A/B có kiểm soát, tối ưu hóa mô hình TinyML (v12 → v13 → v14_hflung), kiểm chứng "
        "trực tiếp trên phần cứng ESP32-S3, và xây dựng hệ thống báo cáo phiên 2 tầng kết hợp dữ liệu sinh hiệu "
        "(SpO2/HR) cùng môi trường (PM2.5, nhiệt độ, độ ẩm)."
    )
    add_bullet(doc, "Hiệu năng AI thật trên 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, 0 rò rỉ): ",
               "Wheeze ROC-AUC tăng đều từ 0.6932 ± 0.0781 (Baseline) lên 0.7856 ± 0.0924 (+9.24 điểm AUC); "
               "Normal Recall đạt 90.1% ± 6.9% (mọi fold ≥ 80%); Precision @0.3132 đạt 61.6% ± 12.8% (+13.5 điểm); "
               "Board Cough Recall đạt 90.9%.")
    add_bullet(doc, "Tương thích 100% ESP32-S3 (0 phép toán TFLM mới): ",
               "Kích thước 175,500 bytes float32 (9 op chuẩn), dùng 1.02 MB / 1.40 MB PSRAM arena, "
               "RAM nội 49.8%, Flash 32.6%, DSP ~844 ms, chống báo động giả lúc yên tĩnh (p_wheeze = 1.8% << 16.65%).")
    add_bullet(doc, "Hệ thống AIoT báo cáo phiên 2 tầng: ",
               "Tầng 1 cảnh báo khẩn tức thời (wheeze / SpO2 < 92%); Tầng 2 tự động tổng hợp phiên 15 phút "
               "(có chế độ 1 phút khi demo), tính Wheeze Burden %, kết hợp ngữ cảnh PM2.5/độ ẩm, đẩy Firestore/FCM "
               "và hiển thị biểu đồ xu hướng + xuất PDF/CSV trên Web App (38/38 unit test passed).")

    # --- 2. Kiem toan & chuan hoa 5-fold ---
    add_h1(doc, "2. Kiểm toán dữ liệu & chuẩn hóa thước đo 5-fold sạch")
    doc.add_paragraph(
        "Trong quá trình rà soát các thí nghiệm lịch sử (v9 = 0.785, v10 = 0.832, k-fold cũ = 0.628), nhóm phát hiện "
        "hai sai lệch đo lường quan trọng ở script k-fold cũ: (1) tái sử dụng features.npz có sẵn bản trộn nhiễu 2× "
        "từ tập train cũ làm tập test/val của các fold sau bị chấm trên 50% âm thanh trộn nhiễu và đếm gấp đôi "
        "(tổng 18.312 cửa sổ thay vì 11.196); (2) chia fold ngẫu nhiên không phân tầng khiến tỷ lệ wheeze dao động "
        "từ 5.0% đến 48.2%, gây méo precision (0.05–0.68)."
    )
    doc.add_paragraph(
        "Sau khi khắc phục triệt để trong tools/train_kfold_patient.py (bắt buộc cờ is_noisy == False, chỉ giữ "
        "11.196 cửa sổ ICBHI sạch 1× và phân tầng 118 bệnh nhân thành 5 fold cân bằng 23–24 bệnh nhân/fold, "
        "2.238–2.241 mẫu/fold, tỷ lệ wheeze 27.0%–27.2%, 0 overlap), hiệu năng nền thực sự của mô hình cũ được "
        "xác định chính xác là AUC = 0.6932 ± 0.0781 và Precision ổn định hơn 4.8 lần."
    )

    # --- 3. 4 A/B co kiem soat ---
    add_h1(doc, "3. Bốn thực nghiệm A/B có kiểm soát (bác bỏ các giả thuyết sai)")
    add_table(
        doc,
        ["ID", "Thực nghiệm A/B", "Cấu hình đối chứng", "Kết quả đo được", "Quyết định chốt"],
        [
            ["E01", "Bỏ SPRSound (8 kHz nhi khoa)", "Cùng split 795886c19817c241 (2028 mẫu)", "AUC 0.6479 → 0.6461 (Δ = −0.0018)", "Bỏ SPRSound để gọn pipeline"],
            ["E02", "BOARD_REPEAT 2 vs 8", "Cùng split 795886c19817c241", "AUC 0.6461 → 0.5606; board normal 73.5% → 67.7%", "Bác bỏ repeat 8; giữ repeat 2"],
            ["E03", "Tắt trộn nhiễu board (noise_pool)", "V11_NOISE_ICBHI 1 vs 0", "AUC 0.6461 → 0.6432; head_mismatch 8 → 249", "Giữ trộn nhiễu train nhẹ"],
            ["E14", "DSP C4 (40 Mel, FFT 2048, pre=0)", "5-fold sạch cùng công thức v13_kd", "Student AUC 0.7723 → 0.7222 (Δ = −0.0501); Recall@.3132 −8.2%", "Giữ DSP F0 (64 Mel, FFT 1024, pre=0.97)"],
        ],
        [0.45, 1.45, 1.5, 1.85, 1.45],
    )
    add_fig(doc, "fig2_ab_experiments.png", "Hình 1. Tóm tắt 4 thực nghiệm A/B có kiểm soát (ΔAUC so với cấu hình chuẩn).", 5.8)

    # --- 4. Tien hoa mo hinh ---
    add_h1(doc, "4. Tiến hóa thuật toán & dữ liệu (v12 → v13 → v14_hflung)")
    doc.add_paragraph(
        "Toàn bộ các phiên bản bên dưới được đánh giá trên cùng một bộ 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, "
        "0 rò rỉ). Bộ dữ liệu mở rộng người lớn HF_Lung_V1 (CC BY 4.0, 279 bệnh nhân, 5.000 cửa sổ 5 giây thuần "
        "wheeze/normal) chỉ được bổ sung vào tập TRAIN của từng fold."
    )
    add_table(
        doc,
        ["Phiên bản", "Kích thước", "Wheeze AUC (5-fold)", "Normal Recall", "Precision @.3132", "Board Cough"],
        [
            ["Baseline (v9/v11)", "104 KB", "0.6932 ± 0.0781", "73.9% ± 9.4%", "48.1% ± 8.9%", "~88.0%"],
            ["v12_reg (+Mixup/Jitter/L2/Cosine)", "104.6 KB", "0.7192 ± 0.1155", "84.2% ± 6.7%", "55.1% ± 15.0%", "89.1%"],
            ["v12_arch_final (3×5+SE+Res+DualPool)", "175.5 KB", "0.7545 ± 0.0836", "66.4% ± 27.8%", "57.5% ± 15.8%", "88.0%"],
            ["v13_m1 (+PatBal+JointCkpt+Focal)", "175.5 KB", "0.7650 ± 0.0870", "81.6% ± 13.7%", "56.6% ± 13.1%", "90.3%"],
            ["v13_kd (+MobileNetV2 KD, chỉ ICBHI)", "175.5 KB", "0.7723 ± 0.0803", "86.3% ± 12.8%", "56.8% ± 9.3%", "90.9%"],
            ["Teacher MobileNetV2 (+HF_Lung_V1)", "~9 MB (Colab)", "0.8056 ± 0.0763", "—", "—", "—"],
            ["**v14_hflung (+HF_Lung_V1 + KD)**", "**175.5 KB**", "**0.7856 ± 0.0924**", "**90.1% ± 6.9%**", "**61.6% ± 12.8%**", "**90.9%**"],
        ],
        [2.05, 0.85, 1.25, 0.95, 0.95, 0.65],
    )
    add_fig(doc, "fig1_5fold_progression.png", "Hình 2. Tiến hóa Wheeze ROC-AUC qua 6 bước cải tiến trên 5-fold ICBHI sạch (+9.24 điểm AUC).", 6.3)
    add_fig(doc, "fig3_metrics_v14_vs_base.png", "Hình 3. So sánh toàn diện giữa Baseline và bản chốt v14_hflung (175.5 KB ESP32-S3).", 5.8)

    # --- 5. Kiem chung phan cung ESP32-S3 ---
    add_h1(doc, "5. Kiểm chứng thực tế trên phần cứng ESP32-S3")
    add_bullet(doc, "Cấu hình triển khai: ",
               "ESP32-S3 N8R8 (240 MHz, 8 MB PSRAM), mic INMP441 (16 kHz, 5s), cảm biến MAX30102, OLED SSD1306.")
    add_bullet(doc, "Tài nguyên biên dịch (PlatformIO): ",
               "RAM nội 49.8% (163,300 / 327,680 B), Flash 32.6% (1,088,329 / 3,342,336 B), "
               "Model 175,500 bytes (SHA-256 c86d9612...), TFLM dùng đúng 9 op chuẩn (0 op mới), "
               "Tensor Arena PSRAM: 1,067,964 B / 1,400 KB.")
    add_bullet(doc, "Thông số hiệu chuẩn & VAD: ",
               "Platt a = 2.1993, b = -0.4706; T_ALERT = 0.1665, T_CONFIRM = 0.3132; "
               "AI_VAD_THRESH = 0.035 (đã nâng từ 0.020 sau khi đo nền phòng yên tĩnh thực tế 0.009–0.026).")
    add_bullet(doc, "Đo thực tế trên mạch: ",
               "Chuỗi DSP ~844 ms (pcm+pad 12ms, gate 67ms, norm+sos+pre 92ms, mel 673ms); "
               "test yên tĩnh cho normal = 75.9%, cough = 9.7%, wheeze = 1.8% (thấp hơn ngưỡng cảnh báo ~10 lần, 0 crash/OOM).")

    # --- 6. He thong bao cao phien 2 tang ---
    add_h1(doc, "6. Kiến trúc AIoT & Hệ thống báo cáo phiên 2 tầng")
    add_bullet(doc, "Luồng dữ liệu đầu cuối: ",
               "Patient Node (ESP32-S3 + TinyML) --AES-128-GCM / ESP-NOW--> Gateway (ESP32 + PM2.5/Temp/Hum) "
               "--MQTT--> Backend Bridge (dashboard/service.py + session_tracker.py) --> Firestore + FCM --> Web App (web/).")
    add_bullet(doc, "Tầng 1 (Cảnh báo khẩn tức thời): ",
               "Gửi Push Notification ngay khi có wheeze xác nhận (sau debounce 2/3, cooldown 30s) hoặc SpO2 < 92%.")
    add_bullet(doc, "Tầng 2 (Báo cáo phiên 15 phút / 1 phút khi demo): ",
               "Gom toàn bộ sự kiện hợp lệ (loại BAD_AUDIO/UNCERTAIN), tính Wheeze Burden %, phân 3 mức rủi ro "
               "🟢 Ổn định / 🟡 Cần theo dõi / 🔴 Cảnh báo cao (kết hợp đa cảm biến Audio + SpO2 < 94%), "
               "tự động đính kèm ngữ cảnh kích phát môi trường theo chuẩn EPA/WHO (PM2.5 ≥ 35/55 µg/m³, độ ẩm ≥ 80% hoặc ≤ 30%).")
    add_bullet(doc, "Trực quan hóa cho người bệnh & bác sĩ: ",
               "Web App hiển thị biểu đồ xu hướng SVG (mốc cảnh báo 15%), thẻ tóm tắt phiên kèm khuyến nghị, "
               "nút In/Xuất PDF báo cáo và tải CSV. Toàn bộ 38/38 unit test tự động (pytest) đều đạt.")

    # --- 7. Gioi han & Huong phat trien ---
    add_h1(doc, "7. Giới hạn khoa học & Hướng phát triển")
    add_bullet(doc, "Giới hạn hiện tại: ",
               "Đánh giá khò khè dựa trên tập bệnh viện công khai (ICBHI + HF_Lung_V1) và kiểm thử phát lại qua phần cứng; "
               "chưa thực hiện thử nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng mic INMP441. Hệ thống được định vị "
               "là nguyên mẫu hỗ trợ theo dõi/sàng lọc sơ bộ, không thay thế chẩn đoán bác sĩ.")
    add_bullet(doc, "Hướng phát triển tiếp theo: ",
               "(1) Thiết kế vỏ in 3D có chụp âm học cách âm phòng và thu bổ sung lớp tiếng ngáy/tiếng nói qua INMP441; "
               "(2) Thử nghiệm lâm sàng có hội đồng y đức để hiệu chuẩn ngưỡng Platt thực địa; "
               "(3) Tối ưu Mel FFT bằng SIMD esp-dsp (<50 ms) và đánh giá lượng tử hóa INT8 cho bản đeo dùng pin.")

    doc.save(OUT)
    print(f"Saved Word report: {OUT} ({os.path.getsize(OUT)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
