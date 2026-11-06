# Báo cáo rò rỉ dữ liệu (leakage report) — Asthma AIoT v9

Ngày kiểm toán: 2026-11-06. Mọi con số dưới đây được **đo lại trực tiếp** bằng script
`bin/audit/leakage_check.py` (chạy được, xem `audit/commands_run.md`), không lấy lại từ báo
cáo cũ.

## 1. Kết luận nhanh

| Hạng mục rò rỉ | Trạng thái | Bằng chứng |
|---|---|---|
| Trùng bệnh nhân giữa train/val/test (ICBHI) | **KHÔNG** | nhãn ICBHI: train 76, val 18, test 24 (tổng 118 = đúng số số hiệu hồ sơ trong `Processed_Dataset`); giao = ∅ cho cả 3 cặp |
| Nhãn `pNNN` có bị gộp nhầm hai người? | **KHÔNG (đã kiểm)** | 118 nhãn ↔ 118 số hiệu `rec_NNN` duy nhất trong dữ liệu nguồn; 1 nhãn = 1 số hiệu hồ sơ ICBHI |
| Trùng cửa sổ đặc trưng giữa các split | **KHÔNG** | 1 cặp trùng duy nhất, cả hai cùng split train |
| Trùng file WAV board giữa train và test | **KHÔNG** | 260 file train, 65 file test, giao = 0 |
| Rò rỉ khi chọn ngưỡng / hiệu chuẩn | **Không xảy ra trong quy trình v9**, nhưng **lịch sử dự án có nhìn test** | xem §2.4 và §2.5 |
| Nguồn gốc ngưỡng 0.3400/0.4650 | **Không tái lập** | metric M30 = CONTRADICTED |
| Nhãn bệnh nhân ICBHi không phải "bệnh nhân" theo nghĩa lâm sàng | **Có, mức thấp** | mỗi số hiệu `rec_NNN` là một phiên ghi 1 người × 1 ngày; một người có thể quay nhiều lần với số hiệu khác nhau ⇒ số "bệnh nhân độc lập" ≤ 118 |

## 2. Chi tiết

### 2.1 Chia theo bệnh nhân (patient-first split)
`trainV9/features.npz`, 11 803 cửa sổ:

| split | nguồn | n cửa sổ | normal | cough | wheeze | nhãn bệnh nhân |
|---|---|---|---|---|---|---|
| train | icbhi | 7 626 | 6 033 | 0 | 1 593 | 76 |
| val | icbhi | 942 | 645 | 0 | 297 | 18 |
| test | icbhi | 2 628 | 1 482 | 0 | 1 146 | 24 |
| train | board | 538 | 244 | 294 | 0 | 260 file |
| test | board | 69 | 35 | 34 | 0 | 65 file |

Nhãn bệnh nhân được sinh bởi `patient_of()` trong `tools/train_v9_clean.py` từ `rec_<NNN>`.
Kiểm tra chéo với thư mục dữ liệu gốc (`Processed_Dataset/0_Normal`, `2_Wheeze`): có 118 số hiệu
`rec_NNN` duy nhất và 118 nhãn — **khớp 1-1**, không có va chạm số hiệu giữa hai nguồn thiết bị.

### 2.2 Trùng lặp cửa sổ
Băm nội dung từng cửa sổ float16 (64×129): **1 cặp trùng**, cả hai thuộc split train. Không có
cửa sổ nào xuất hiện ở hai split khác nhau.

### 2.3 Board — hạn chế của thiết kế ngoài miền
File board train ∩ test = ∅. Nhưng nhãn `patient` của board là **mã file**
(`bcough_003`…), không phải người; 538 cửa sổ đến từ 260 file. Toàn bộ board được ghi bằng cùng
một điện thoại, cùng phòng ⇒ board test là kiểm tra **khớp thiết bị**, không phải kiểm tra
bệnh nhân độc lập. Ngoài ra board **không có mẫu wheeze** (0 cửa sổ).

### 2.4 Ngưỡng và hiệu chuẩn
Platt (A = 0.7010, B = 0.2379) và ngưỡng 0.3400/0.4650 chỉ dùng tập val ở lần chọn cuối.
**Nhưng không có script nào trong repo sinh ra 0.3400/0.4650**. Đã viết `bin/fit_thresholds.py` để
áp lại đúng quy tắc ghi trong `ai_config.h` trên val:
- "precision ≥ 0.50" → **T = 0.1432** (recall 0.9293, precision 0.5000, FPR 0.4279), trong khi
  firmware dùng 0.3400 (precision 0.6548). Bước nhảy precision 0.50 → 0.6548 (không có điểm nào
  0.50–0.65) cho thấy ngưỡng **không** sinh theo quy tắc này ⇒ M30 = CONTRADICTED.
- "precision ≥ 0.70" → **T = 0.4619** (precision 0.7003), firmware dùng 0.4650 (precision 0.7028):
  rất gần nhưng **không khớp**, nên không chứng minh được quy trình.
⇒ Ngưỡng hiện tại **không có quy trình sinh lại được** (bằng chứng: `evidence/threshold_fit.json`).

### 2.5 Ô nhiễm lịch sử phát triển
Các bản v8.x công bố ngưỡng 0.1665/0.3132 và "FPR 0.083" **đo trên chính test**. v9 đổi mô hình
*đồng thời* đổi ngưỡng, nên phần "cải thiện do mô hình" và phần "do xem test" không tách được.
Tập test hiện tại **không còn là tập một-lần-chạm** đối với lịch sử dự án — phải nêu trong hạn
chế của báo cáo khoa học. Khắc phục: khoá test, hoặc thu bộ test mới chưa từng xem.

### 2.6 Khác biệt miền (domain shift)
| | ICBHI (test) | Board (test) |
|---|---|---|
| trung bình ảnh mel | 0.5527 | 0.2911 |
| điểm ảnh = 0 | 4.5 % | 58.7 % |
| độ lệch chuẩn | 0.198 | 0.358 |

Do mọi cửa sổ được chuẩn hoá biên độ và dB tương đối so với đỉnh (`ref=max`, sàn −80 dB), phần
khác biệt **mức tuyệt đối** bị xoá; phần còn lại là khác biệt nền nhiễu/phổ. Board vì thế là
bài kiểm tra chuyển miền thật nhưng có mẫu rất nhỏ và thiếu lớp wheeze.

## 3. Kết luận

Không có rò rỉ trực tiếp (cùng hồ sơ, cùng cửa sổ, cùng file). Ba rủi ro phương pháp luận cần
ghi trong phần hạn chế: (i) lịch sử chọn ngưỡng đã nhìn vào test ở v8.x; (ii) ngưỡng hiện tại
không có script sinh lại; (iii) "bệnh nhân" ICBHI thực chất là số hiệu phiên ghi ⇒ số người độc
lập ≤ 118, và CI theo cụm có thể lạc quan hơn thực tế.
