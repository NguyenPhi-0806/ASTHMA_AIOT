# FINAL_SUMMARY — Kết luận kiểm toán Asthma AIoT

**Ngày:** 2026-11-06 · **Mã:** `git 9efdca7` + working tree · **Mô hình:** `asthma_v9_f32.tflite` sha256 `b6da6ff7…` (104 124 B, CRC32 `b45f9136`)

> Nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp. Không chẩn đoán bệnh, không dự báo cơn
> hen, không thay thế bác sĩ.

---

## 1. Năm câu kết luận

1. **Mô hình là thật và số liệu tái lập được.** Chạy lại toàn bộ trên `features.npz`: AUROC test
   **0.7849**, recall wheeze @0.465 **0.5969**, FPR **0.1646** — khớp gói báo cáo từng chữ số.
   Không có rò rỉ dữ liệu (giao tập theo hồ sơ = ∅).
2. **DSP trên thiết bị khớp pipeline huấn luyện.** Kiểm độc lập bằng librosa trên 40 clip:
   lệch trung bình ≤ 5.1e-3 dB, lớn nhất 0.2475 dB, corr 1.000000, khung im lặng giống hệt.
3. **Logic quyết định trên thiết bị không như tài liệu mô tả.** Debounce 2/3 **vô hiệu** (1 cửa sổ
   cao ⇒ cảnh báo ngay); "3 lần vote" chỉ là **1 phiếu** (cùng một buffer); firmware trộn Platt vào
   softmax nên "normal giữ đúng" là **0.7368**, không phải 0.892 như báo cáo.
4. **Nguyên mẫu đầu-cuối gần như không hoạt động với đường âm hiện tại.** Cùng 38 clip: offline
   31/38 vượt ngưỡng cảnh báo, qua loa trên board **0/38** (trung vị p 0.689 → 0.051). Đã loại trừ
   mức âm của clip, dải tần của clip, sai kênh số, sai DSP ⇒ mất mát ở **loa → không khí → mic**.
5. **Một số kết luận cũ không có dữ liệu đứng sau** (nghe mù 60/60 trống, calib2 có dữ liệu nhưng không có câu trả lời,
   "65,6 % lỗi báo nhầm" bị hiểu sai, "12/129 khung bị cắt" sai với mã hiện tại, "3.133 dB trước
   sửa" không tái lập). Đã ghi rõ và đề xuất sửa/bỏ trong `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md`.

---

## 2. Số được phép trích dẫn (đã kiểm)

| Chỉ số | Giá trị | KTC / điều kiện | Trạng thái |
|---|---|---|---|
| AUROC test ICBHI | 0.7849 | 2 628 cửa sổ (1 482 normal / 1 146 wheeze) | VERIFIED |
| AUROC val ICBHI | 0.8784 | 942 cửa sổ | VERIFIED |
| Recall wheeze @T_CONFIRM 0.465 | 0.5969 (684/1146) | cụm 95 % [0.4018, 0.7920] | VERIFIED |
| Precision @0.465 | 0.7371 (684/928) | | VERIFIED |
| FPR @0.465 | 0.1646 (244/1482) | cụm 95 % [0.0764, 0.2904] | VERIFIED |
| Recall / FPR @T_ALERT 0.34 | 0.6771 / 0.2483 | FPR [0.1408, 0.3839] | VERIFIED |
| **Normal giữ đúng — theo đúng chuỗi firmware** | **0.7368** | mô phỏng chính xác `ai_tflm_f32_real` + `ai_decide` | NEW |
| Wheeze "có dấu hiệu" (WHEEZE|SUSPECTED) | 0.7086 | như trên | NEW |
| Board test: cough / normal | 0.8824 / 0.6286 | 69 cửa sổ, 65 file, **0 wheeze** | VERIFIED |
| DSP parity | mean ≤5.1e-3 dB, max ≤0.2475 dB, corr 1.000000 | 40 clip, kiểm độc lập | VERIFIED |
| ECE (Platt) val / test | 0.0254 / 0.0840 | 15 bin; val in-sample | VERIFIED |
| Replay qua loa | 0 sự kiện / 38 clip × 2 đợt | offline cùng clip 31/38 | VERIFIED (âm tính) |
| Tham số mô hình | ~23 408 | đo gián tiếp | PARTIAL |

## 3. Số KHÔNG được trích dẫn (hoặc phải kèm ghi chú)

| Số cũ | Lý do | Ghi chú đúng |
|---|---|---|
| 0.892 argmax normal | softmax thuần, không phải firmware | 0.7368 |
| 65,6 % lỗi báo nhầm p104 | 65.6 % là FPR riêng của p104 | p104 = 24.2 % tổng FP |
| ECE 0.1486 → 0.0262 | của v8.3 | 0.0643 → 0.0254 (val), 0.0840 (test) |
| Ngưỡng 0.1665 / 0.3132 | của v8.1 | 0.3400 / 0.4650, **không sinh theo quy tắc đã ghi** |
| 12/129 khung bị cắt | chỉ đúng với mã cũ AI_PAD 512 | không khung nào bị cắt |
| 23 709 tham số | không tái lập | ~23.4k |
| 3.133 dB trước khi sửa | không có artifact tái tạo | chỉ báo số sau sửa |
| 0/37 cửa sổ báo nhầm (board) | không có file gốc; board không có wheeze | 69 cửa sổ dưới ngưỡng, không suy ra recall |
| calib2 3/3 & 1/3 | dữ liệu có (6 wav + đáp án) nhưng **không có file câu trả lời**; 326 Hz không tái lập (219 Hz) | chỉ nêu "bộ hiệu chuẩn có tồn tại", không trích tỉ lệ |
| "đã nghe mù xác nhận nhãn" | 60/60 câu trả lời trống | chưa làm |
| Arena 1 063 016 B | là bộ nhớ đã dùng, không có log | cấp phát 1 433 600 B; BLOCKED |
| Độ trễ trên board | `lat_ms` trống 38/38 | BLOCKED |
| Recall wheeze trên thiết bị | không có mẫu wheeze thu bằng thiết bị | NOT MEASURED |

---

## 4. Mười rủi ro (xếp theo mức ảnh hưởng)

| # | Rủi ro | Bằng chứng | Hậu quả nếu không xử lý | Mức |
|---|---|---|---|---|
| R1 | **Đường âm loa→mic không truyền được wheeze** | `offline_vs_board.json`: 31/38 → 0/38 | Nguyên mẫu không thể trình diễn phát hiện; mọi tuyên bố "hoạt động" là sai | Rất cao |
| R2 | **Không có mẫu wheeze thu bằng thiết bị** | board 0 wheeze / 607 cửa sổ | Không thể nói "phát hiện wheeze trên thiết bị"; M16 NOT MEASURED | Rất cao |
| R3 | **FPR tập trung ở vài hồ sơ** (p104 0.656, p185 0.43, p136 0.905) | `fpr_by_recording.json` | Một số bệnh nhân bị cảnh báo gần như liên tục; chưa rõ do nhãn hay do âm | Cao |
| R4 | **KTC rất rộng** [0.076, 0.290] cho FPR | 24 hồ sơ test | Người phản biện có thể đòi mẫu lớn hơn; không nên báo số lẻ một chữ số | Cao |
| R5 | **Debounce vô hiệu + 1 cửa sổ quyết định** | `host_logic_test.c` T1 | Báo động giả từ một tiếng bất thường; trải nghiệm người dùng kém | Cao |
| R6 | **Ngưỡng không sinh theo quy tắc công bố** | `threshold_fit.json` (0.1432 vs 0.34) | Mất tính tái lập khoa học; câu hỏi phản biện không trả lời được | Cao |
| R7 | **Bản sửa firmware chưa commit** | `git status`, `firmware_working_tree.diff` | Clone repo mới → DSP sai (AI_PAD 512); kết quả trên không tái lập | Trung bình-cao |
| R8 | **Tuyên bố vượt quá dữ liệu** (nghe mù 0/60, calib2 thiếu câu trả lời, "0/37") | C-11, C-15, C-18… | Rủi ro khiếu nại về tính liêm chính khoa học | Cao |
| R9 | **Không tái lập được dữ liệu/trọng số** (`os.urandom`, dữ liệu ngoài, không có TF) | `train_v9_clean.py:118` | Người khác không huấn luyện lại được; giảm tính khoa học | Trung bình |
| R10 | **Hai bản `ai_config.h`** (v9 đúng và v8.3 cũ) | md5 hai file | Build sai nhầm phiên bản ngưỡng/Platt | Trung bình |

Rủi ro bổ sung (mức thấp nhưng phải ghi): kiến trúc bỏ sót **hai đầu ra trùng nhau** (Pearson
0.9993) — tạo ấn tượng "ensemble" không có thực; và **chưa thử giọng nói/tiếng ồn tiếng Việt**
(NOT RUN) — đây có thể là nguồn báo động giả lớn nhất khi dùng thật.

---

## 5. Cổng nghiệm thu G0–G6

| Cổng | Nội dung | Kết quả | Ghi chú |
|---|---|---|---|
| **G0** | Môi trường + nhận diện mô hình | **PASS** | Hash khớp; header == tflite (`model_identity.json`) |
| **G1** | Số liệu trung tâm tái lập được | **PASS** | Chạy lại khớp từng chữ số (`replay_v9_metrics.json`) |
| **G2** | Không rò rỉ / chia tập hợp lệ | **PASS** | Giao hồ sơ = ∅; 1 cửa sổ trùng trong train |
| **G3** | DSP thiết bị ↔ huấn luyện | **PASS** | 40/40, kiểm độc lập ≤ 0.25 dB |
| **G4** | Hành vi ra quyết định được kiểm | **PASS (cảnh báo)** | 8/8 test chạy được trên host; debounce vô hiệu ⇒ phải ghi rõ |
| **G5** | Chạy được trên board, có log | **BLOCKED** | Không có PlatformIO/board; repo không có log `[AI]` |
| **G6** | Nguyên mẫu đầu-cuối phát hiện wheeze | **FAIL** | Replay qua loa 0/38; không có wheeze thu bằng thiết bị |

| Hạng mục khác | Trạng thái |
|---|---|
| Recall wheeze trên thiết bị | **NOT MEASURED** |
| Độ trễ / arena trên board | **BLOCKED** |
| Thử nhiễu & giọng nói | **NOT RUN** |
| Nghe mù xác nhận nhãn | **BLOCKED** (0/60) |
| Tái tạo `features.npz` / huấn luyện lại | **BLOCKED** |

---

## 6. Lộ trình

### Tuần 1 — làm cho bằng chứng tồn tại
1. **Commit** bản sửa `ai_dsp.h` / `main.ino` / `ai_tflm.*` (R7).
2. Chạy `protocols/TEST_BOARD_END_TO_END.md` mục A + B1 + B2 trên board thật → mở khoá G5, độ trễ, arena.
3. **Thí nghiệm quyết định cho R1**: bơm tín hiệu **bằng dây** vào INMP441 (bỏ loa). Nếu có cảnh
   báo ⇒ lỗi ở loa/không khí; nếu vẫn 0 ⇒ lỗi ở firmware/bộ nhớ đệm. Thời gian ≤ 2 h.
4. Sửa số trong tài liệu nộp theo `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md` (mục 1–6, 9–16, 22–25).

### Tuần 2 — làm cho kết luận có cơ sở
5. Thu wheeze thật có xác nhận bác sĩ: ≥10 bệnh nhân × 5 sự kiện + ≥10 người khỏe × 5
   (`protocols/THU_AM_WHEEZE_THUC.md`) → trả lời M16.
6. Hoàn thành nghe mù ≥30/60 file, hoặc **rút toàn bộ** mọi hiệu chỉnh FPR dựa trên nghe.
7. Đo lại kênh âm sau khi sửa cơ khí (khoảng cách, hướng loa, cách ly rung) và ghi bảng trước/sau.

### Tuần 3–4 — làm cho kết quả tái lập & có giá trị khoa học
8. Sửa `reproduce_all.sh` (so với số đóng băng, không tự xác nhận); cố định seed trong
   `train_v9_clean.py`; ghi lại `features.npz` + tflite mới nếu có thể.
9. Chạy `protocols/TEST_GIONG_NOI_TV_NHIEU.md` (120 lần CHECK) — nguồn báo động giả thực tế nhất.
10. Viết lại báo cáo theo IMRaD, chỉ dùng số trong `metrics_registry.csv`, kèm phần hạn chế trung
    thực (R1, R2, R3, R4, R10).

---

## 7. Các file phải đọc kèm

- `report/BAO_CAO_NCKH_CHINH.md` — báo cáo đầy đủ
- `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md` — bảng sửa số (33 mục)
- `audit/metrics_registry.csv` — 30 chỉ số, nguồn, lệnh sinh
- `audit/blockers.md` — 10 điều kiện chặn và cách gỡ
- `audit/issues.csv` — 24 vấn đề (P0/P1/P2) kèm trạng thái
- `audit/patch_log.md` — 8 bản sửa before/after + danh sách "không sửa, có lý do"
- `audit/defense_qa.md` — 22 câu hỏi phản biện (9 loại A, 6 B, 2 C, 5 D)
- `audit/evidence_index.csv` — 27 dòng chỉ mục (23 bằng chứng thô + 4 bản sao `before_fix/`) + sha256

## 8. Giới hạn của đợt kiểm toán

Không có board, không có TensorFlow, không có PlatformIO ⇒ mọi kết luận phần cứng dừng ở
HOST_TESTED/INFERRED (trừ replay đọc từ CSV cũ). Các con số trên `features.npz` khớp tuyệt đối;
các phép kiểm DSP chạy trên thư viện phiên bản mới hơn lúc huấn luyện (Python 3.14, librosa 1.0.0)
nên sai khác số học nhỏ là có thể — đã đo và ghi rõ.
