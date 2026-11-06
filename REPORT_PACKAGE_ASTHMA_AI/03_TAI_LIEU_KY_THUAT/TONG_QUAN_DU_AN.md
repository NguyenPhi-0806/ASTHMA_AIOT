# TỔNG QUAN DỰ ÁN — đọc file này trước

Cập nhật: 2026-11-06.
Dự án: **Asthma AIoT — phát hiện âm thanh hô hấp bất thường (wheeze / cough) trên ESP32-S3 + INMP441**

> File này tóm tắt toàn bộ: đã làm gì, phát hiện gì, đang vướng gì, còn gì chưa làm.
> Mọi con số ở đây lấy từ `02_SO_LIEU/BANG_SO_LIEU_CHUAN.md` — chỉ tin file đó.

---

## 1. Tóm tắt trong 10 dòng

1. Hệ thống chạy được thật trên chip: model v9 float32 **104.124 byte**, 23.709 tham số, CRC32
   `b45f9136` xác nhận qua boot log.
2. Trên ICBHI test (n=2.628, 1.146 wheeze): **AUC 0,7849**; ở ngưỡng triển khai
   T_CONFIRM = 0,4650: **recall 59,69% / precision 73,71% / FPR 16,46%**.
3. Khoảng tin cậy **theo bệnh nhân** rộng gấp **5,9 lần** CI theo cửa sổ — con số cũ đã lạc quan
   quá mức.
4. **Đóng góp kỹ thuật rõ nhất**: tìm ra lỗi DSP thật — firmware cũ tạo **12/129 khung im lặng
   giả** (9,3% tensor). Sau khi sửa: sai khác so với Python giảm **3,13 dB → 0,00014 dB**, 40/40 PASS.
5. **325 mẫu board không báo nhầm — nhưng không có ca wheeze nào** → không chứng minh được
   độ nhạy. Đây là hiểu nhầm lớn nhất cần tránh.
6. **Replay qua loa không đo được độ nhạy** — đường truyền loa→mic làm mất dải 100–500 Hz,
   nơi chứa 99,1% năng lượng wheeze.
7. **Kiểm chứng nhãn p104 bằng tai: không dùng được** — bản ghi Litt3200 mất thông tin wheeze
   (1–2 kHz chỉ 0,84% so với 12,3% ở wheeze thật). Không phải lỗi người nghe (3/3 wheeze chuẩn
   được nhận ra).
8. **Wheeze tổng hợp bằng sin: model không nhận (0/3)** — vì wheeze ICBHI thật tập trung
   100–350 Hz, không phải sin sạch. Kết quả này KHÔNG được dùng để kết luận về model.
9. **Vướng lớn nhất còn lại**: chưa có **wheeze thật thu bằng INMP441**. Mọi kết quả hiện tại
   đều trên ICBHI (ghi bằng ống nghe áp thành ngực) — khác hẳn miền dữ liệu của thiết bị.
10. Đã sửa **6 file báo cáo/JSON sai số** (precision 100% giả, 1698 mẫu sai, INT8 lỗi thời,
    ngưỡng cũ) và ghi rõ chúng trong `model_manifest.json`.

---

## 2. Hệ thống hiện tại — số liệu chốt

| Hạng mục | Giá trị |
|---|---|
| Model | v9 DS-CNN 4 khối 16/32/64/96 + GAP + Dense128 |
| Kích thước | 104.124 byte (float32), 23.709 tham số |
| sha256 | `b6da6ff70c4d5fccc0a483a1419f178b29755f57535eb32ac2b5c4e56b2f6d44` |
| CRC32 | `b45f9136` (firmware tự tính và in khi boot) |
| Platt | a = 0,7010, b = 0,2379 (fit lại 2026-11-04) |
| Ngưỡng | T_ALERT = 0,3400, T_CONFIRM = 0,4650 |
| DSP | 16 kHz, 5 s, peak-norm → Butterworth 100–2000 Hz bậc 5 → pre-emph 0,97 → Hann 1024, hop 625 → mel Slaney 64 bin → dB sàn −80 → [0,1] |
| Arena RAM | 1.063.016 byte |
| Chu kỳ đo | 10 s thu → 3 cửa sổ 5 s → median → debounce 2/3 |

Boot log thật (đã flash, xác minh):
```
[TFLM] OK: model 104124 bytes crc32=b45f9136 arena 1063016 bytes
ASTHMA AIoT - Patient Node v3.1 (Platt 0.7010/0.2379, T_ALERT 0.3400 T_CONFIRM 0.4650)
```

---

## 3. Kết quả kiểm trên dữ liệu công khai

### 3.1 ICBHI test (n = 2.628: 1.146 wheeze / 1.482 normal)

| Ngưỡng | Recall | Precision | FPR | Số cửa sổ bị báo |
|---|---|---|---|---|
| 0,1665 (cũ) | 81,76% | 57,06% | 47,57% | 1.642 |
| 0,3132 (cũ) | 70,51% | 66,39% | 27,60% | 1.217 |
| 0,3400 (T_ALERT) | 67,71% | 67,83% | 24,83% | 1.144 |
| **0,4650 (T_CONFIRM)** | **59,69%** | **73,71%** | **16,46%** | 928 |

Khoảng tin cậy theo bệnh nhân ở T_CONFIRM: recall **[39,18% – 79,84%]**, FPR **[7,24% – 29,59%]**.

### 3.2 Lỗi báo nhầm tập trung vào 5 bệnh nhân

| Bệnh nhân | n Normal | Số báo nhầm | FPR riêng |
|---|---|---|---|
| p104 | 90 | 59 | **65,6%** |
| p185 | 111 | 40 | 36,0% |
| p151 | 150 | 39 | 26,0% |
| p157 | 186 | 26 | 14,0% |
| p136 | 21 | 19 | **90,5%** |

5 bệnh nhân này chiếm **75%** toàn bộ lỗi báo nhầm. Bỏ 1 bệnh nhân bất kỳ chỉ giảm FPR
xuống 13,3–16,8% → không phải do một ca cá biệt.

### 3.3 Board ESP32-S3 (n = 69 cửa sổ, 0 wheeze)

FPR = 0 ở mọi ngưỡng từ 0,3400 trở lên. **Recall không tính được (N/A)** — đây không phải
"thành công", đây là "chưa kiểm được".

---

## 4. Đã làm gì (theo thứ tự thời gian)

| # | Việc | Kết quả |
|---|---|---|
| 1 | Chốt một nguồn chân lý cho số liệu | `model_manifest.json` + danh sách 5 nguồn số cũ phải bỏ |
| 2 | Sửa lỗi fail-soft của firmware | Trước: lỗi suy luận × ⅓ lặng lẽ; sau: trả `AI_EV_INFER_FAIL` |
| 3 | Kiểm chứng DSP từng tầng | Tìm ra lỗi padding STFT; sửa; 40/40 PASS |
| 4 | Replay qua loa trên board | **Không đo được độ nhạy** + phát hiện 3 lỗi thí nghiệm (E1/E2/E3) |
| 5 | Báo cáo FPR kèm CI theo bệnh nhân | CI rộng 5,9× CI naive |
| 6 | Audit nhãn bằng nghe | Không dùng được; phát hiện giới hạn bản ghi Litt3200 |
| 7 | Truy vết số "precision 100%" | Là lỗi gán giá trị; đã sửa 3 báo cáo Word |
| 8 | Đồng bộ toàn bộ báo cáo về v9 | 3 bản nộp mới thay 4 bản cũ |
| 9 | Thử wheeze tổng hợp | 0/3 — nhưng do tín hiệu tổng hợp sai, không kết luận được |

---

## 5. Vấn đề đang gặp — xếp theo mức độ

### 🔴 Chặn khẳng định "dùng được trong thực tế"
1. **Chưa có wheeze thật thu bằng INMP441.** Toàn bộ kết quả trên ICBHI ghi bằng ống nghe
   áp thành ngực — miền dữ liệu khác hẳn.
2. **Không biết model phản ứng thế nào với wheeze ngoài không khí** — replay qua loa chứng
   minh đường truyền âm mất dải 100–500 Hz, nên không đo được.

### 🟠 Ảnh hưởng trung thực của số liệu
3. **FPR 16,46% với CI rộng [7,24 – 29,59]** — chưa đủ để nói "dùng được" cho sàng lọc.
4. **Recall 59,69% nghĩa là bỏ sót 40% ca wheeze** — chưa đạt mức 85% đặt ra ban đầu.
5. **Overfitting vào đặc trưng ICBHI**: wheeze tổng hợp đơn giản bị bỏ qua hoàn toàn.
6. **Chất lượng bản ghi Litt3200** làm p104 không kiểm chứng được — và p104 chiếm 65,6% lỗi.
7. **Không tái lập được quá trình huấn luyện**: `train_v9_clean.py:118` dùng
   `os.urandom` thay vì seed → mỗi lần chạy cắt cửa sổ khác nhau. `features.npz` là một lần
   chạy cố định, không dựng lại được.

### 🟡 Hạn chế kỹ thuật đã biết
8. Chưa có lớp "tiếng nói" → speech gây báo nhầm cao ở bản v8.3 (36%); v9 chưa đo lại đầy đủ.
9. INT8 đã thử và **loại** (sụt 11–17%) — nhưng vẫn còn 3 chỗ nhắc INT8 trong báo cáo cũ.
10. Quá trình thử replay chịu ba nguồn sai thực nghiệm (tai nghe Bluetooth chiếm loa, lỗi
    `peakValue` bị ghi đè 0, âm lượng bị nâng giữa lúc chạy) — đã sửa hết, chi tiết trong
    `03_TAI_LIEU_KY_THUAT/REPLAY_BOARD_KET_QUA.md`.

### ⚪ Tài liệu
11. Nhiều bảng số liệu trong báo cáo cũ dùng ngưỡng 0,1665/0,3132 — đã sửa nhưng nếu hội
    đồng hỏi theo bản in cũ thì cần biết mà trả lời.

---

## 6. Ba hiểu nhầm phải tránh

| Hiểu nhầm | Sự thật |
|---|---|
| "325 mẫu không báo nhầm → model nhận wheeze tốt" | 325 mẫu đó **không có wheeze nào**. Đo được 0 ca đúng, không đo được ca sai. |
| "Đã kiểm chứng nhãn, nhiều ca Normal thực ra có wheeze" | Không dùng được — bản ghi Litt3200 mất thông tin wheeze (thấp hơn 14,5 lần). |
| "Replay board 0/38 → model không nhận wheeze" | Đường truyền loa→mic mất dải 100–500 Hz. Cùng clip chạy trên PC vẫn ra p = 0,954. |

---

## 7. Cần làm tiếp — xếp theo giá trị/công sức

| Ưu tiên | Việc | Vì sao |
|---|---|---|
| **1** | **Thu wheeze thật bằng INMP441** (20–30 cửa sổ, người có hen/COPD đồng thuận) | Việc duy nhất trả lời "thiết bị có dùng được không" |
| 2 | Sửa seed `os.urandom` → seed cố định, rồi train lại khi có thêm dữ liệu | Để kết quả tái lập được |
| 3 | Đo đáp tuyến loa (quét 1/3 octave 100 Hz – 4 kHz) trước mọi replay sau này | Tránh lặp lại lỗi E1–E3 |
| 4 | Thêm lớp "tiếng nói/tiếng ho" nếu có dữ liệu sạch | Giảm báo nhầm ngoài phòng khám |
| 5 | Đóng gói `release_v11/` với manifest đầy đủ | Để người khác tái lập được |

**Không nên làm**: train lại v11 ngay (chưa có wheeze thật, kết quả sẽ không tái lập được);
thêm lọc DSP mới (đã thử spectral gating / band ratio / flatness, đều chặn nhầm ho 30–90%);
tổng hợp wheeze bằng sin để test (đã chứng minh không dùng được).

---

## 8. Cấu trúc zip này

| Thư mục | Nội dung |
|---|---|
| `01_BAO_CAO_NOP/` | 3 báo cáo Word **để nộp** (bản đã sửa, khớp v9) |
| `02_SO_LIEU/` | Bảng số liệu chuẩn, JSON kết quả, CSV replay, hình |
| `03_TAI_LIEU_KY_THUAT/` | 16 tài liệu Markdown: vấn đề tồn đọng, kiểm chứng, replay, truy vết, hạn chế… |
| `04_MA_NGUON/` | Script tái lập, firmware đã sửa, công cụ kiểm DSP, manifest |
| `05_DU_LIEU_THU/` | Bộ audit mù + đáp án + wheeze tổng hợp + kết quả nghe |

Chi tiết từng file: xem `MUC_LUC.md`.
