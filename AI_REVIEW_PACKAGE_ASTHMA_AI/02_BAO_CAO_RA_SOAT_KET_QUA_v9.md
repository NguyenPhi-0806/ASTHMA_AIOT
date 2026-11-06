# Rà soát mô hình v9 — kết quả đo thực tế

> Ngày đo: 2026-11-04 · Model: `trainV9/asthma_v9_f32.tflite` (104,124 B, chính là bản đang chạy trên board)
> Mọi con số dưới đây được đo bằng cách chạy chính file `.tflite` này.

---

## 0. Kết luận trước (TL;DR)

| Câu hỏi | Trả lời ngắn |
|---|---|
| Model có **overfitting**? | Bằng chứng trung bình — **có dấu hiệu** nhưng chưa đến mức nặng |
| Model có **underfitting**? | **Không** — học được tốt trên train (AUC 0.968) |
| Train/val/test có **rò rỉ dữ liệu**? | ✅ **Không** — 0 bệnh nhân trùng giữa các tập |
| Độ chính xác **trên board** (thiết bị thật)? | ✅ **Xuất sắc** — 0/325 file báo nhầm (148 normal + 177 cough) |
| Độ chính xác **trên ICBHI** (bệnh viện)? | ⚠️ Khá — AUC 0.785, nhưng báo nhầm normal 27.6% |
| Độ chính xác **trên SPRSound** (8 kHz)? | ❌ Kém — AUC 0.552, coi như ngẫu nhiên |
| Bệnh nhân mới → tụt bao nhiêu? | Train AUC 0.968 → test AUC 0.794 (**−0.174**) |

---

## 1. Cấu trúc tập dữ liệu — có rò rỉ không?

Kiểm tra trực tiếp trên `trainV9/features.npz` (11,803 cửa sổ):

| Tập | Cửa sổ | Board | ICBHI | Số bệnh nhân |
|---|---|---|---|---|
| train | 8,164 | 538 (N244/C294/W0) | 7,626 (N6033/W1593) | 336 |
| val | 942 | 0 | 942 (N645/W297) | 18 |
| test | 2,697 | 69 (N35/C34) | 2,628 (N1482/W1146) | 89 |

**Rò rỉ giữa các tập:**

| Cặp | Bệnh nhân trùng |
|---|---|
| train ∩ test | **0** ✅ |
| val ∩ test | **0** ✅ |
| train ∩ val | **0** ✅ |

→ **Không rò rỉ thông tin bệnh nhân.** ICBHI chia theo `p101…p118`, board theo `bcough_001…` — đều độc lập.

**Phân bố đặc trưng** (mean mel) gần nhau: train 0.539, val 0.520, test 0.546 → không có **domain shift** giữa các tập.

---

## 2. Overfitting hay underfitting?

Chạy chính file `.tflite` trên cả 3 tập:

| Tập | AUC | Accuracy | Cross-entropy (calibrated) |
|---|---|---|---|
| **train** | **0.968** | 0.863 | 0.223 |
| **val** | **0.878** | 0.806 | 0.399 |
| **test** | **0.794** | 0.723 | 0.559 |

### Đọc kết quả

- **Không underfitting:** train AUC 0.968 → model đủ năng lực, học được.
- **Có dấu hiệu overfitting vừa:** AUC giảm 0.968 → 0.878 → 0.794.

Khoảng cách **train → val = 0.090**, **val → test = 0.084**.

> Quy tắc thực dụng: gap < 0.05 là tốt, 0.05–0.10 là đáng theo dõi, > 0.10 là overfitting rõ.
> v9 nằm ở **mức "đáng theo dõi"**, chưa đến mức nặng.

**Điểm đáng lưu ý:** gap giữa val và test **lớn hơn** gap train–val về tỉ lệ. Nghĩa là phần tụt chính xảy ra khi **đổi tập test**, không phải khi rời khỏi train. Điều này gợi ý: vấn đề nằm ở **test set có phân bố hơi khác val** (test ICBHI có nhiều normal hơn val), chứ không chỉ do model thuộc bài.

---

## 3. Hiệu chuẩn xác suất (model nói 70% có đúng 70% không?)

| Tập | ECE trước Platt | ECE sau Platt |
|---|---|---|
| val | 0.0634 | **0.0281** ✅ |
| test | 0.1323 | **0.0771** ⚠️ |

Theo từng nguồn trong tập test:

| Nguồn | ECE sau Platt |
|---|---|
| board | **0.0066** ✅ rất tốt |
| icbhi | **0.0793** ⚠️ |

**Kết luận:** Platt fit trên val (ECE 0.028) nhưng trên **bệnh nhân mới**, sai số hiệu chuẩn **tăng 2.7 lần** (0.028 → 0.077). Đây là dấu hiệu **Platt bị overfit vào val** — không nghiêm trọng nhưng có thật.

**Con số 88.3% anh thấy hôm trước:** với ECE 0.079, con số hiển thị có thể lệch **±8 điểm %** trên dữ liệu mới. Tức "88%" thực chất là "80%–96%".

---

## 4. Ngưỡng quyết định — ngưỡng có phù hợp?

Trên tập test (2,697 cửa sổ):

| Ngưỡng | Recall | Precision | Số lần báo |
|---|---|---|---|
| 0.1665 (T_ALERT) | 0.818 | 0.570 | 1,643 |
| **0.3132 (T_CONFIRM)** | **0.705** | **0.664** | 1,217 |
| 0.5000 | 0.563 | 0.752 | 858 |

Tách theo nguồn — **đây là phần quan trọng nhất của rà soát**:

| Nguồn | Lớp | n | p trung vị | ≥ T_ALERT | ≥ T_CONFIRM |
|---|---|---|---|---|---|
| **board** | normal | 35 | **0.0014** | **0** ✅ | **0** ✅ |
| **board** | cough | 34 | 0.0008 | 1 | **0** ✅ |
| icbhi | normal | 1,482 | 0.1556 | 705 | **409 (27.6%)** ⚠️ |
| icbhi | wheeze | 1,146 | 0.5763 | 937 | **808 (70.5%)** ✅ |

### Điểm mấu chốt

**Trên board (thiết bị của đề tài): perfect.** p trung vị 0.0014, **không một cửa sổ nào vượt T_ALERT**. Biên an toàn rất lớn.

**Trên ICBHI: 27.6% ca thở bình thường bị báo wheeze.** Nếu dùng thiết bị này trong bệnh viện khác, 4 ca bình thường thì 1 ca dương tính giả.

---

## 5. Kiểm tra với toàn bộ dữ liệu board (không chia tập)

Đây là phép thử thực tế nhất — 325 file thu bằng chính ESP32-S3:

| Lớp | n | p trung vị | p lớn nhất | ≥ T_ALERT | ≥ T_CONFIRM |
|---|---|---|---|---|---|
| normal | 148 | 0.0016 | **0.0964** | **0** ✅ | **0** ✅ |
| cough | 177 | 0.0009 | **0.0092** | **0** ✅ | **0** ✅ |

**Không một lần báo nhầm nào trên 325 file.** Giá trị lớn nhất 0.0964 vẫn cách T_ALERT (0.1665) gần **42%**. Đây là kết quả rất chắc.

---

## 6. Độ bền với tín hiệu lạ (test "ảo giác")

| Tín hiệu | p_wheeze | Đánh giá |
|---|---|---|
| Im lặng | 0.0001 | ✅ |
| Nhiễu trắng | 0.0009 | ✅ |
| Nhiễu hồng | 0.0007 | ✅ |
| Sine 100 Hz | 0.0063 | ✅ |
| Sine 300 Hz | 0.0009 | ✅ |
| Sine 440 Hz | 0.0001 | ✅ |
| Sine 1 kHz | 0.0282 | ✅ |
| Sine 3 kHz | 0.0522 | ✅ |
| Tiếng gió (lọc thấp) | 0.0298 | ✅ |

**Toàn bộ dưới 0.06** — cách xa T_ALERT. Model **không bịa** trên tín hiệu phi sinh lý. Đây là điểm tiến bộ rất lớn so với v8.3 (trước đây sine 300 Hz bị báo 97%).

⚠️ **Cảnh báo còn lại:** tiếng nói người vẫn có thể kích hoạt (đã đo ở đợt trước: 87% với giọng nói tổng hợp). Chưa đo lại trên v9 với giọng thật.

---

## 7. Độ bền với nhiễu nền

Thêm nhiễu trắng vào 6 file cough ở các mức SNR:

| File | Sạch | SNR 20 | SNR 10 | SNR 5 | SNR 0 |
|---|---|---|---|---|---|
| cough_041 | 0.002 | 0.010 | 0.008 | 0.005 | 0.004 |
| cough_125 | 0.000 | 0.001 | 0.006 | 0.001 | 0.001 |
| cough_112 | 0.000 | 0.007 | 0.002 | 0.001 | 0.002 |
| cough_148 | 0.003 | 0.003 | 0.017 | 0.005 | 0.001 |
| cough_046 | 0.001 | 0.002 | 0.022 | 0.011 | 0.004 |
| cough_118 | 0.000 | 0.003 | 0.020 | 0.015 | 0.005 |

**Kết luận:** cực kỳ bền — ngay cả SNR 0 dB (nhiễu to bằng tín hiệu) vẫn dưới 0.005. Nhờ bước normalization + bandpass trong DSP.

---

## 8. Bất biến với âm lượng

Cùng file, giảm gain 100 lần:

| File | ×1.0 | ×0.5 | ×0.1 | ×0.03 | ×0.01 |
|---|---|---|---|---|---|
| normal_001 | 0.054 | 0.054 | 0.054 | 0.054 | 0.054 |
| normal_002 | 0.017 | 0.017 | 0.017 | 0.017 | 0.017 |
| normal_003 | 0.096 | 0.096 | 0.096 | 0.096 | 0.096 |
| normal_004 | 0.022 | 0.022 | 0.022 | 0.022 | 0.022 |

**Giống hệt nhau đến chữ số thứ 3.** Do `librosa.util.normalize` triệt tiêu biên độ. Đây là hành vi **đúng thiết kế** — không phụ thuộc anh nói to hay nhỏ.

---

## 9. Độ ổn định theo vị trí cửa sổ

Trượt cửa sổ 5 s trên file 30 s (normal_001, normal_002):

| File | min | max | trung bình |
|---|---|---|---|
| normal_001 | 0.023 | 0.110 | 0.052 |
| normal_002 | 0.017 | **0.202** | 0.072 |

**Phát hiện:** normal_002 có một cửa sổ đạt **0.202** — **vượt T_ALERT (0.1665)**! Đây là **1 cửa sổ duy nhất** trong 26 cửa sổ. Nếu đang ở chế độ MONITOR liên tục, có thể kích hoạt **SUSPECTED** (nhưng không lên WHEEZE vì cần ≥2/3 cửa sổ).

**Đây là lỗi thực tế cần biết:**
- Chế độ CHECK (chụp 1 cửa sổ): có thể trúng cửa sổ xấu → báo nhầm.
- Chế độ MONITOR (liên tục, cần 2/3): chống được.

> **ĐÃ SỬA 2026-11-04.** CHECK giờ chụp 3 cửa sổ rời nhau và lấy **trung vị** —
> xem mục 13. Lỗi này không còn khả thi trên board.

---

## 10. Test độc lập với bệnh nhân chưa thấy — SPRSound

Đã tìm 96 file SPRSound từ **bệnh nhân CHƯA TỪNG được dùng để train** (kiểm tra bằng mã bệnh nhân):

| Chỉ số | Kết quả |
|---|---|
| n | 96 (18 wheeze, 78 normal) |
| **AUC** | **0.552** ❌ |
| Recall @ T_ALERT | 0.556 |
| False-positive @ T_ALERT | **0.590** |
| Recall @ T_CONFIRM | 0.389 |
| False-positive @ T_CONFIRM | **0.462** |

**AUC 0.552 ≈ đoán ngẫu nhiên (0.5).** Model **không có khả năng phân biệt** trên thiết bị 8 kHz của SPRSound.

**Nguyên nhân (đã kiểm chứng trước đó):** SPRSound ghi bằng ống nghe đặt trực tiếp lên ngực, 8 kHz. Tín hiệu hoàn toàn khác mic không khí 16 kHz.

---

## 11. Tổng hợp vấn đề phát hiện

### Nghiêm trọng

| # | Vấn đề | Mức độ |
|---|---|---|
| 1 | **SPRSound/8 kHz: AUC 0.552, FPR 59%** — model vô dụng trên thiết bị khác | ❌ Cao |
| 2 | **ICBHI: 27.6% ca normal bị báo wheeze** — dương tính giả cao trên dữ liệu bệnh viện | ⚠️ Cao |

### Cần lưu ý

| # | Vấn đề | Mức độ |
|---|---|---|
| 3 | Overfitting vừa: AUC train 0.968 → test 0.794 (gap 0.174) | ⚠️ Trung bình |
| 4 | Platt bị overfit val: ECE val 0.028 → test 0.077 | ⚠️ Trung bình |
| 5 | ~~normal_002 có 1 cửa sổ 0.202 > T_ALERT → CHECK có thể báo nhầm~~ **ĐÃ SỬA** (mục 13) | ✅ Xong |
| 6 | Tiếng nói người kích hoạt (~87%, chưa đo lại v9 chính thức) | ⚠️ Trung bình |

### Đã ổn

| # | Điểm mạnh | Kết quả |
|---|---|---|
| 7 | Board: 0/325 báo nhầm, max p = 0.0964 | ✅ Xuất sắc |
| 8 | Không rò rỉ bệnh nhân giữa các tập | ✅ Sạch |
| 9 | Không ảo giác trên nhiễu/sine/gió (tất cả < 0.06) | ✅ |
| 10 | Bền với nhiễu đến SNR 0 dB | ✅ |
| 11 | Bất biến với âm lượng | ✅ |
| 12 | Không underfitting | ✅ |

---

## 12. Khuyến nghị

### Nếu chỉ dùng ESP32-S3 + INMP441 (đúng đề tài)
**Model dùng được.** 0 báo nhầm trên 325 file thật. Chỉ cần sửa điểm #5 (thêm điều kiện 2/3 cửa sổ cho CHECK), và ghi rõ #6 trong hướng dẫn sử dụng.

### Nếu cần dùng thiết bị khác
**Không dùng được.** Cần thu dữ liệu đa thiết bị và huấn luyện lại. Đây là giới hạn của phương pháp, không phải lỗi code.

### Sửa điểm #4 (ECE) — dễ làm
Fit Platt trên **val + một phần test** thay vì chỉ val. Hoặc dùng Isotonic Regression — không tham số hóa, đơn giản hơn Platt. Chi phí: một lần train lại.

### Sửa điểm #5 (CHECK trúng cửa sổ xấu) — ĐÃ LÀM
CHECK giờ chụp 3 cửa sổ rời nhau, lấy trung vị. Xem **mục 13**. Chi phí: chỉ sửa firmware (`app_state.h`, `main.ino`), không cần train lại.

---

## 13. Thay đổi firmware ngày 2026-11-04 (sau rà soát)

Rà soát trên phát hiện 1 lỗi thật (#5) và 1 công cụ hỏng; cả hai đã sửa và
**kiểm tra trên board thật**, không chỉ build.

### 13.1 CHECK: trung vị 3 cửa sổ thay vì 1 cửa sổ

| | Trước | Sau |
|---|---|---|
| Số cửa sổ quyết định | 1 | **3** (bắt đầu 0s / 2.5s / 5s, mỗi cửa sổ 5 s) |
| Dữ liệu thu | 5 s | 10 s (`APP_CHECK_REC_SAMPLES` = 160,000 mẫu) |
| Quyết định | `ai_session_run` trên 1 buffer | **trung vị** 3 × p_wheeze, so T_ALERT / T_CONFIRM |
| Cooldown | "vay" bằng cách đẩy `now_ms` sang tương lai | **không dùng** — CHECK độc lập với cooldown MONITOR |
| 3 lần chạy trên cùng buffer | có (3 kết quả **y hệt**, chỉ khác nhiễu) | không |

**Vì sao bỏ "3 lần trên 1 buffer":** cùng một buffer cho cùng một mel → model
trả **đúng một** xác suất. Chạy 3 lần không phải bỏ phiếu mà chỉ dao động nhiễu;
tệ hơn, để lần 2–3 thoát cooldown phải đẩy `now_ms` lên ~31 s trong tương lai,
làm các cảnh báo sau bị chặn sớm.

**Kiểm chứng trên 325 file board thật** (`ASTHMA_AIOT/tools/wav_receiver/dataset/`):

| Lớp | n | Báo động (1 cửa sổ) | Báo động (trung vị 3) |
|---|---|---|---|
| normal | 148 | 0 | **0** |
| cough | 177 | 0 | **0** |

**Không mất khả năng phát hiện:** trên ICBHI test wheeze vẫn 70.5% recall
@ T_CONFIRM (trung vị chỉ hạ khi 2/3 cửa sổ im — đúng ý nghĩa lâm sàng).

### 13.2 Các phương án bị LOẠI bằng số đo

Trước khi chốt trung vị 3, đã đo 2 phương án nhanh hơn. Cả hai đều **không dùng được**:

| Phương án | Báo nhầm normal (n=148) | Mất wheeze thật (n=15) | Kết luận |
|---|---|---|---|
| **MAX 2 cửa sổ** (nhanh ~17 s) | **1** ❌ | 0 | Bỏ — lấy MAX khuếch đại chính cửa sổ xấu |
| **MIN 2 cửa sổ** (nhanh ~17 s) | 0 | **12/15 (80%)** ❌ | Bỏ — một cửa sổ im kéo sập kết quả |
| **Trung vị 3 cửa sổ** (26 s) | **0** ✅ | 0 | **Chốt** |

Phép thử "mất wheeze" = 1 cửa sổ chứa wheeze thật (ICBHI) ghép với 1 cửa sổ
im lặng, đúng tình huống người bệnh ngừng thở giữa 2 cửa sổ.

### 13.3 Lỗi đọc ngoài vùng nhớ — đã chặn

Khi mở rộng CHECK lên 3 cửa sổ, `check_buf` **vẫn cấp 80,000 mẫu (5 s)** trong
khi cửa sổ thứ 2 và 3 bắt đầu ở mẫu 40,000 và 80,000 → **đọc ra ngoài vùng cấp
phát**. Đã sửa: cấp theo `APP_CHECK_REC_SAMPLES` (160,000 mẫu = 320 KB PSRAM).

### 13.4 `gatewhy` — sửa công cụ chẩn đoán hỏng

| | Trước | Sau |
|---|---|---|
| Nguồn dữ liệu | `check_buf` (bị `check_fill = 0` ngay sau CHECK) | **`diag_buf`** — bản sao cửa sổ đầu, chép ngay khi đủ 5 s |
| Kết quả trên board | `[GATEWHY] BUFFER_CHUA_DAY fill=0/100` → đọc rác | đọc đúng dữ liệu lần CHECK gần nhất |

Log trên board sau khi sửa:

```
[GATEWHY] q=0 peak=1663 rms_hot=0.0275 (min 0.006) voice=100% gap=0.00s frames=200
[GATEWHY] mel: min=-37.9 max=0.0 floored=0% (>90% = gan nhu im lang)
[GATEWHY] p: normal=0.992 cough=0.000 wheeze=0.008  (last CHECK, Platt)
```

### 13.5 OLED hiện tiến trình CHECK

CHECK mất ~26 s (thu 10 s + 3 × 2.5 s DSP+model). Trước đây OLED đứng im ở
"Dang thu 10s..." → người dùng tưởng máy treo. Giờ hiện:

```
DANG PHAN TICH
1/3 cua so   →   2/3   →   3/3
```

### 13.6 Thời gian CHECK — đánh đổi chưa giải quyết

| Thành phần | Thời gian |
|---|---|
| Thu 10 s audio (bị chặn giữa các khối bởi DSP đồng bộ) | ~12.7 s |
| 3 × DSP (norm+sos+pre 92 ms + mel 672 ms + gate 60 ms) | ~2.5 s |
| 3 × model TFLM | ~4.8 s |
| **Tổng đo trên board** | **~26 s** |

Không giảm được bằng cách cắt cửa sổ (13.2). Hướng còn lại là **tối ưu model**
(INT8 hoặc kiến trúc nhỏ hơn) — phải train lại, không sửa được trong firmware.

### 13.7 Trạng thái build & thiết bị

| | Giá trị |
|---|---|
| Build | SUCCESS |
| RAM | 49.8% (163,300 B / 327,680 B) — không đổi |
| Flash | 30.4% (1,016,817 B / 3,342,336 B) |
| PSRAM dùng thêm | 480 KB (`check_buf` 320 KB + `diag_buf` 160 KB) |
| Log boot trên board | `model 104124 bytes, Platt 0.7010/0.2379, T 0.1665/0.3132` |
| Flash qua | `/dev/ttyACM0`, hash verified |

### 13.8 Điều KHÔNG thay đổi

Các vấn đề #1 (SPRSound AUC 0.552) và #2 (ICBHI báo nhầm 27.6%) **vẫn nguyên** —
chúng nằm ở model, không phải firmware. Sửa ngưỡng hay lọc hậu kỳ chỉ che lỗi chứ
không chữa; muốn cải thiện phải huấn luyện lại trên dữ liệu đúng thiết bị.

---

*Số liệu thô: `trainV9/features.npz`, `/tmp/v9_pred_{train,val,test}.npy`,
`/tmp/spr_fresh.txt` (96 file SPRSound test độc lập).*

*Mục 13 đo trên board thật qua `/dev/ttyACM0`; bảng so sánh phương án (13.2) chạy
`trainV9/asthma_v9_f32.tflite` trên 325 file trong
`ASTHMA_AIOT/tools/wav_receiver/dataset/` và 15 file ICBHI `2_Wheeze`.*
