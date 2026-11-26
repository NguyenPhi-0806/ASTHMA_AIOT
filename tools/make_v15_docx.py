#!/usr/bin/env python3
"""Tao Bao cao Word cap nhat chuan NCKH: Bao_cao_Asthma_AIoT_v15_CapNhat.docx.
Dong bo 100% voi Defense_Package/Evidence_Index.csv (E01-E21) va ban chot v15_qfriendly INT8."""
import os
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIGS = os.path.join(ROOT, "Defense_Package", "figures")
OUT = os.path.join(ROOT, "Bao_cao_Asthma_AIoT_v15_CapNhat.docx")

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
        r.font.size = Pt(9.2)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
    for i, row in enumerate(rows):
        bg = "F1F5F9" if i % 2 == 1 else "FFFFFF"
        is_hi = row[0].startswith("**")
        for j, val in enumerate(row):
            c = tbl.rows[i + 1].cells[j]
            set_cell_bg(c, "E6FFFA" if is_hi else bg)
            p = c.paragraphs[0]
            clean = val.replace("**", "")
            r = p.add_run(clean)
            r.bold = is_hi
            r.font.size = Pt(9.0)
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
    r.font.size = Pt(13.8)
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


def add_bullet(doc, bold_prefix, text):
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    if bold_prefix:
        rb = p.add_run(bold_prefix)
        rb.bold = True
        rb.font.size = Pt(10.3)
    rt = p.add_run(text)
    rt.font.size = Pt(10.3)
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
    style.font.size = Pt(10.3)
    for sec in doc.sections:
        sec.top_margin = Inches(0.8)
        sec.bottom_margin = Inches(0.8)
        sec.left_margin = Inches(0.85)
        sec.right_margin = Inches(0.85)

    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = tp.add_run("BÁO CÁO KỸ THUẬT & THỰC NGHIỆM CẬP NHẬT (BẢN CHỐT v15_qfriendly INT8)\n")
    r.bold = True
    r.font.size = Pt(14.5)
    r.font.color.rgb = NAVY
    r2 = tp.add_run("HỆ THỐNG AIoT HỖ TRỢ THEO DÕI HEN SUYỄN CHẠY TINYML TRÊN ESP32-S3")
    r2.bold = True
    r2.font.size = Pt(12.2)
    r2.font.color.rgb = TEAL

    mp = doc.add_paragraph()
    mp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    rm = mp.add_run(
        "Ngày cập nhật: 24/11/2026 | Model triển khai mặc định: v15_qfriendly QAT INT8 (78,312 bytes, ESP-NN SIMD + per-channel FC) | "
        "Nguồn truy vết: Defense_Package/Evidence_Index.csv (E01–E21)"
    )
    rm.font.size = Pt(9.0)
    rm.font.color.rgb = MUTED

    # --- 1. Tom tat ---
    add_h1(doc, "1. Tóm tắt kết quả nổi bật")
    doc.add_paragraph(
        "Báo cáo tổng hợp quá trình kiểm toán dữ liệu, chuẩn hóa đánh giá 5-fold tách hoàn toàn theo bệnh nhân, "
        "4 thực nghiệm A/B có kiểm soát, tiến hóa kiến trúc TinyML (v12 → v13 → v14_hflung → v15_qfriendly INT8), "
        "lượng tử hóa INT8 không suy hao với tối ưu hóa phần cứng ESP-NN trên ESP32-S3, và hệ thống báo cáo phiên 2 tầng "
        "kết hợp sinh hiệu (SpO2/HR) cùng môi trường (PM2.5, nhiệt độ, độ ẩm)."
    )
    add_bullet(doc, "Hiệu năng AI chuẩn 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, 0 rò rỉ): ",
               "Wheeze ROC-AUC tăng từ 0.6932 ± 0.0781 (Baseline) lên 0.7856 ± 0.0924 (v14 FP32) và đạt "
               "0.8188 ± 0.0811 ở bản chốt v15_qfriendly INT8 (+12.56 điểm AUC, vượt cả Teacher MobileNetV2 9.4 MB "
               "0.7989 ± 0.0805 ở lượt v15 và 0.8056 ± 0.0763 ở lượt v14); suy hao lượng tử hóa ΔAUC = +0.0002 ± 0.0004 "
               "(0% suy hao trên đủ 5 fold); Precision @0.3132 đạt 65.7% (+17.6 điểm), Normal Recall 87.6%, "
               "Board Cough Recall 88.6%.")
    add_bullet(doc, "Tối ưu phần cứng ESP32-S3 + Vá lỗi per-channel FC (E16–E19): ",
               "Dung lượng giảm 2.24× (175,500 B → 78,312 B, 11 loại op chuẩn / 38 graph ops, 0 op TFLM lạ); "
               "RAM Arena giảm 4.89× (1,067,964 B → 218,232 B); độ trễ suy luận 1 cửa sổ giảm 12.8× (3,865 ms → 301.8 ± 0.5 ms); "
               "nhờ bỏ gọi trùng DSP trong CHECK (ai_session_run_mel), tổng thời gian chấm 3 cửa sổ (blk_cham) giảm 4.43× "
               "(16.78 s → 3.79 s / 3,785.7 ± 0.5 ms); Flash 30.2%, RAM nội 49.9%. Đặc biệt, kiểm thử Tầng 1 on-chip "
               "([env:esp32s3_parity]) phát hiện lỗi ESP_TF 2.1.2 chỉ đọc scales[0] cho Dense(128)/Dense(3) gây lệch 16.4% "
               "(max_err = 0.1641) và đã vá triệt để bằng ai_fc_per_channel.h → PASS trên chip thật. Đo Tầng 3 mic thật "
               "(8 lượt CHECK / 24 cửa sổ): 8/8 NORMAL, p_normal = 88.0% ± 2.7%, p_wheeze = 0.73% ± 0.32% (max 1.3% << 16.65%, "
               "biên an toàn 12.8×), 0 I2S overrun.")
    add_bullet(doc, "Đối chứng baseline kinh điển & kiểm định thống kê 5-fold (E20): ",
               "Trên đúng 5-fold ICBHI sạch (118 BN / 11.196 cửa sổ, 141 đặc trưng MFCC-DCT/phổ), 3 baseline kinh điển "
               "(LogReg 0.6716, LinearSVM 0.6750, HistGBT 0.6967) đều thấp hơn sâu so với v15_qfriendly INT8 (+12.21 điểm AUC "
               "so với HistGBT, thắng 5/5 fold, paired t-test p = 0.0079, Cohen's d_z = 2.20; kèm DeLong & exact McNemar OOF).")
    add_bullet(doc, "Gia cố hệ thống AIoT & thông báo điện thoại 2 kênh (E13, E21): ",
               "Quality Gate 3 nhánh trên Node (CLIPPING/INACTIVE/TOO_QUIET + phản hồi OLED); Gateway bổ sung Task WDT 30s, "
               "I2C re-probe 5s, warm-up SGP30 15s và TTL dữ liệu (30s env / 15s GPS); Dashboard Qt6/QML 4 trang Việt hóa "
               "kèm SQLite WAL HistoryDB (xuất CSV/JSON offline), Web/Supabase viewer phân tách null vs 0, loại GPS (0,0) "
               "và giữ giá trị hợp lệ gần nhất kèm nhãn cũ; đẩy cảnh báo song song qua Firestore/FCM (đã vá wrapper Message SDK) "
               "và Telegram Bot (80 unit test pytest passed).")

    # --- 2. Kiem toan & chuan hoa 5-fold ---
    add_h1(doc, "2. Kiểm toán dữ liệu & chuẩn hóa thước đo 5-fold sạch")
    doc.add_paragraph(
        "Rà soát các thử nghiệm cũ (v9 = 0.785, v10 = 0.832, k-fold cũ = 0.628) phát hiện hai lỗi đo lường: "
        "(1) tái sử dụng features.npz có sẵn bản trộn nhiễu 2× làm test/val bị chấm trên 50% âm thanh nhiễu và đếm trùng "
        "(18.312 cửa sổ thay vì 11.196); (2) chia fold ngẫu nhiên không phân tầng làm tỷ lệ wheeze dao động 5.0%–48.2%."
    )
    doc.add_paragraph(
        "Sau khi chuẩn hóa trong tools/train_kfold_patient.py (bắt buộc is_noisy == False, đúng 11.196 cửa sổ sạch 1×, "
        "chia 118 bệnh nhân thành 5 fold phân tầng 23–24 BN/fold, 2.238–2.241 mẫu/fold, wheeze 27.0%–27.2%, 0 overlap), "
        "hiệu năng nền thực sự của mô hình cũ là AUC = 0.6932 ± 0.0781."
    )

    # --- 3. 4 A/B co kiem soat ---
    add_h1(doc, "3. Bốn thực nghiệm A/B có kiểm soát")
    add_table(
        doc,
        ["ID", "Thực nghiệm A/B", "Cấu hình đối chứng", "Kết quả đo được", "Quyết định chốt"],
        [
            ["E01", "Bỏ SPRSound (8 kHz nhi khoa)", "Cùng split 795886c19817c241 (2028 mẫu)", "AUC 0.6479 → 0.6461 (Δ = −0.0018)", "Bỏ SPRSound"],
            ["E02", "BOARD_REPEAT 2 vs 8", "Cùng split 795886c19817c241", "AUC 0.6461 → 0.5606; board normal 73.5% → 67.7%", "Giữ repeat 2"],
            ["E03", "Tắt trộn nhiễu board (noise_pool)", "V11_NOISE_ICBHI 1 vs 0", "AUC 0.6461 → 0.6432; head_mismatch 8 → 249", "Giữ trộn nhiễu train nhẹ"],
            ["E14", "DSP C4 (40 Mel, FFT 2048, pre=0)", "5-fold sạch cùng công thức v13_kd", "Student AUC 0.7723 → 0.7222 (−0.0501); Rec@.31 −8.2%", "Giữ DSP F0 (64 Mel, FFT 1024, pre=0.97)"],
        ],
        [0.45, 1.45, 1.5, 1.85, 1.45],
    )
    add_fig(doc, "fig2_ab_experiments.png", "Hình 1. Tóm tắt 4 thực nghiệm A/B có kiểm soát (ΔAUC so với cấu hình gốc).", 5.8)

    # --- 4. Tien hoa mo hinh & Dot pha v15_qfriendly INT8 ---
    add_h1(doc, "4. Tiến hóa mô hình & Đột phá lượng tử hóa v15_qfriendly INT8")
    doc.add_paragraph(
        "Tất cả phiên bản được đánh giá trên đúng 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, 0 rò rỉ); bộ người lớn "
        "HF_Lung_V1 (5.000 cửa sổ 5s thuần wheeze/normal) chỉ đưa vào tập TRAIN. Ở v14_hflung cũ, trong đợt khảo sát "
        "lượng tử hóa đa miền (v14_hflung_int8_metrics.json, bản FP32 đối chứng Val AUC = 0.8984; bản chốt E10 "
        "v14_final_metrics.json train độc lập khác seed đạt 0.8804), PTQ INT8 bị tụt mạnh (0.8984 → 0.8093, Normal Recall "
        "92.4% → 52.0%) do đặt activation='relu' trước BatchNorm (không fold được 8 op MUL/ADD và kích hoạt bùng lên 47.1, "
        "scale = 0.1914)."
    )
    doc.add_paragraph(
        "Bản v15_qfriendly sửa triệt để bằng chuỗi SeparableConv2D(use_bias=False) → BatchNormalization → ReLU6 "
        "(fold chính xác 6 tầng BN với sai số < 5×10⁻⁷, mọi ReLU6 fuse 100% vào CONV_2D/ADD/FC nên xóa sạch 8 op thừa, "
        "khóa kích hoạt [0, 6] với scale mịn hơn 8×) kết hợp Per-Channel Weight & Activation STE QAT và fit lại Platt. "
        "Lưu ý: trên cả 5 fold CV, PTQ INT8 đã đạt 0 suy hao ngay epoch 0 (nên checkpoint QAT giữ nguyên epoch 0 và cho "
        "số liệu 5-fold trùng PTQ INT8); trên bản Final 80/20 lớn hơn (v15_final_metrics.json, Val AUC = 0.9155), QAT "
        "fine-tune ở epoch 8 giúp nâng độ cân bằng rõ rệt (Normal Recall 92.2% → 94.2%, Prec @.3132 70.4% → 72.4%, "
        "CoughVID 95.0% → 97.0%)."
    )
    add_table(
        doc,
        ["Phiên bản", "Kích thước", "Wheeze AUC (5-fold)", "Normal Recall", "Precision @.3132", "Board Cough"],
        [
            ["LogReg (141 MFCC/phổ, Classical)", "~1.7 KB", "0.6716 ± 0.0819", "65.8%", "—", "92.0%"],
            ["LinearSVM (141 MFCC/phổ, Classical)", "~1.7 KB", "0.6750 ± 0.0756", "77.8%", "—", "90.3%"],
            ["HistGBT (141 MFCC/phổ, Classical)", "~180 KB", "0.6967 ± 0.1049", "87.1%", "—", "86.9%"],
            ["Baseline (v9/v11)", "104 KB", "0.6932 ± 0.0781", "73.9% ± 9.4%", "48.1% ± 8.9%", "88.6%"],
            ["v12_reg (+Mixup/Jitter/L2/Cosine)", "104.6 KB", "0.7192 ± 0.1155", "84.2% ± 6.7%", "55.1% ± 15.0%", "89.1%"],
            ["v12_arch_final (3×5+SE+Res+DualPool)", "175.5 KB", "0.7545 ± 0.0836", "66.4% ± 27.8%", "57.5% ± 15.8%", "88.0%"],
            ["v13_m1 (+PatBal+JointCkpt+Focal)", "175.5 KB", "0.7650 ± 0.0870", "81.6% ± 13.7%", "56.6% ± 13.1%", "90.3%"],
            ["v13_kd (+MobileNetV2 KD, chỉ ICBHI)", "175.5 KB", "0.7723 ± 0.0803", "86.3% ± 12.8%", "56.8% ± 9.3%", "90.9%"],
            ["v14_hflung (+HF_Lung_V1 + KD, FP32)", "175.5 KB", "0.7856 ± 0.0924", "90.1% ± 6.9%", "61.6% ± 12.8%", "90.9%"],
            ["Teacher MobileNetV2 (v15 / v14)", "~9.4 MB", "0.7989 / 0.8056", "—", "—", "—"],
            ["v15_qf FP32 (BN-fold + ReLU6)", "170.4 KB", "0.8186 ± 0.0811", "87.7% ± 7.2%", "65.8% ± 15.7%", "88.0%"],
            ["**v15_qf INT8 (BN-fold+ReLU6+QAT — Chốt)**", "**78.3 KB**", "**0.8188 ± 0.0811**", "**87.6% ± 7.0%**", "**65.7% ± 15.6%**", "**88.6%**"],
        ],
        [2.15, 0.80, 1.25, 0.92, 0.95, 0.68],
    )
    add_fig(doc, "fig1_5fold_progression.png", "Hình 2. Tiến hóa Wheeze ROC-AUC trên 5-fold ICBHI sạch (+12.56 điểm, vượt Teacher MobileNetV2).", 6.4)
    add_fig(doc, "fig3_metrics_v14_vs_base.png", "Hình 3. So sánh 5-fold sạch: Baseline vs v14_hflung FP32 vs v15_qf INT8 (78.3 KB).", 5.9)

    # --- 5. Kiem chung phan cung ESP32-S3 ---
    add_h1(doc, "5. Kiểm chứng thực tế trên phần cứng ESP32-S3 & Tăng tốc ESP-NN")
    add_table(
        doc,
        ["Cấu hình trên ESP32-S3 240 MHz", "Model", "Flash", "PSRAM Arena", "Lat (1 cửa sổ)", "blk_cham (3 cửa sổ)", "Tăng tốc"],
        [
            ["v14_hflung FP32 (tflite-micro)", "175.5 KB", "32.6% (1,088 KB)", "1,067,964 B", "3,865 ms", "16.78 s", "1.00×"],
            ["v14 PTQ INT8 + ESP-NN (sụt đa miền)", "82.6 KB", "30.3% (1,012 KB)", "275,644 B", "784 ms", "7.54 s", "4.93×"],
            ["**v15_qf QAT INT8 + ESP-NN + FC-fix + DSP-dedup (Chốt)**", "**78.3 KB**", "**30.2% (1,009 KB)**", "**218,232 B**", "**302 ms**", "**3.79 s**", "**12.8×**"],
        ],
        [1.85, 0.72, 0.98, 0.88, 0.82, 0.85, 0.65],
    )
    add_fig(doc, "fig4_esp32_hw_speedup.png", "Hình 4. So sánh tốc độ suy luận và RAM Arena đo trực tiếp trên ESP32-S3 (/dev/ttyACM0).", 6.2)
    add_bullet(doc, "Thông số triển khai mặc định ([env:esp32dev], E18): ",
               "ESP32-S3 N8R8 (240 MHz, 8 MB PSRAM), thư viện ESP_TF 2.1.2 (-DESP_NN=1 -DCONFIG_NN_OPTIMIZED=1 "
               "-DARCH_ESP32_S3=1), model Train_last/esp32_headers/Asthma_Model.h (78,312 B, SHA-256 1dc20039... khớp "
               "100% .tflite và Defense_Package/deployment_manifest.json, 11 loại op chuẩn / 38 graph ops, 0 op lạ), "
               "Platt a = 2.2071, b = -0.0797, T_ALERT = 0.1665, T_CONFIRM = 0.3132, AI_VAD_THRESH = 0.035, "
               "AI_Q_MIN_RMS = 0.006 (khóa trong Defense_Package/frozen_thresholds/*.json, 3/3 guard test passed).")
    add_bullet(doc, "Kiểm thử tầng 1 on-chip & tầng 3 mic thật sau vá (E17, E19 — tier3_hardware_eval.json): ",
               "Tier-1 ([env:esp32s3_parity], 6 spectrogram thật): phát hiện lỗi scalar FC của ESP_TF 2.1.2 (max_err 0.1641) "
               "và vá bằng ai_fc_per_channel.h → PASS (<0.012, 6/6 argmax). Tier-3 mic thật INMP441 (8 lượt CHECK / 24 cửa sổ): "
               "8/8 NORMAL (0/8 báo giả, p_normal = 88.0% ± 2.7% min 83.7%, p_wheeze = 0.73% ± 0.32% max 1.3% << T_ALERT 16.65%), "
               "Lat = 301.8 ± 0.5 ms, ARENA = 218,232 B, blk_cham = 3,785.7 ± 0.5 ms (3.79 s), 0 I2S overrun, 0 crash/OOM.")

    # --- 6. He thong bao cao phien 2 tang ---
    add_h1(doc, "6. Kiến trúc AIoT & Hệ thống báo cáo phiên 2 tầng")
    add_bullet(doc, "Luồng dữ liệu đầu cuối: ",
               "Patient Node (ESP32-S3 + v15_qf INT8) --AES-128-GCM / ESP-NOW--> Gateway (ESP32 + PM2.5/Temp/Hum) "
               "--MQTT--> Backend Bridge (dashboard/service.py + session_tracker.py + SQLite WAL HistoryDB) "
               "--> Qt6/QML 4 trang + Firestore/FCM + Telegram Bot + Web/Supabase viewer (web/).")
    add_bullet(doc, "Tầng 1 (Cảnh báo khẩn tức thời): ",
               "Push FCM + Telegram Bot ngay khi có wheeze xác nhận (debounce 2/3, cooldown 30s) hoặc SpO2 < 92%.")
    add_bullet(doc, "Tầng 2 (Báo cáo phiên 15 phút / demo 1 phút): ",
               "Gom sự kiện hợp lệ (loại BAD_AUDIO/UNCERTAIN), tính Wheeze Burden %, phân 3 mức rủi ro 🟢/🟡/🔴 "
               "(kết hợp Audio + SpO2 < 94%), đính kèm ngữ cảnh môi trường chuẩn EPA/WHO (PM2.5 ≥ 35/55 µg/m³, độ ẩm "
               "≥ 80% hoặc ≤ 30%), biểu đồ SVG và nút In/Xuất PDF + CSV/JSON (80 unit test pytest passed, gồm 5/5 "
               "test_session_tracker.py, test_history_db.py, test_deployment_manifest.py, test_static_parity_header.py "
               "và test_baseline_stat_report.py).")

    # --- 7. Gioi han & Huong phat trien ---
    add_h1(doc, "7. Giới hạn khoa học & Hướng phát triển")
    add_bullet(doc, "Giới hạn hiện tại: ",
               "Đánh giá khò khè dựa trên dữ liệu lâm sàng công khai (ICBHI + HF_Lung_V1) và phát lại qua phần cứng; "
               "bài đo tầng 3 hiện tại (E17) mới kiểm chứng yên tĩnh ngắn (8 lượt CHECK / 24 cửa sổ, 0 I2S overrun) và "
               "stress nền phòng ngắn (room_noise 4 CHECK, chưa đo dài hạn FPR/giờ hay recall 3 lớp qua loa); chưa thử "
               "nghiệm lâm sàng trực tiếp trên bệnh nhân hen bằng mic INMP441. Nguyên mẫu chỉ hỗ trợ theo dõi/sàng lọc "
               "sơ bộ, không thay thế chẩn đoán bác sĩ.")
    add_bullet(doc, "Hướng phát triển tiếp theo: ",
               "(1) Mở rộng kiểm thử tầng 3 dài hạn đa kịch bản (FPR/giờ theo từng môi trường phòng, recall 3 lớp qua "
               "loa theo khoảng cách, xử lý I2S DMA overrun và đo thời lượng pin thực tế); "
               "(2) Tối ưu Mel FFT bằng SIMD esp-dsp (kéo DSP từ 673 ms → <50 ms để rút tổng CHECK xuống ~1.5 giây); "
               "(3) Thiết kế vỏ cách âm 3D kiểu ống nghe và hiệu chuẩn Platt thực địa qua thử nghiệm lâm sàng.")

    doc.save(OUT)
    print(f"Saved Word report: {OUT} ({os.path.getsize(OUT)/1024:.1f} KB)")


if __name__ == "__main__":
    main()
