# Điểm chặn (blockers) — những việc KHÔNG thể hoàn thành trong môi trường hiện tại

Ngày: 2026-11-06. Mỗi mục ghi: **chặn cái gì**, **thiếu gì**, **cách gỡ**, **đã làm gì thay thế**.
Toàn bộ mục ở đây đều ở trạng thái **BLOCKED / NOT MEASURED**, không mục nào được tính là PASS.

## B1. Không có board ⇒ không build, không chạy firmware, không đo độ trễ/bộ nhớ
- **Chặn**: mọi kết luận về hành vi trên thiết bị (độ trễ, arena, sự kiện thật).
- **Thiếu**: board ESP32-S3 + PlatformIO + `sebastianregelmann/tflite-micro` + esp-idf; và/hoặc log đã ghi.
- **Gỡ**: chạy `protocols/TEST_BOARD_END_TO_END.md` mục B1–B3 (≈1 giờ).
- **Đã thay thế**: host test biên dịch nguyên văn `ai_decision.h`/`ai_vad.h`/`ai_config.h` (8/8 PASS) và
  mô phỏng chuỗi quyết định trên dữ liệu offline (`firmware_equiv_metrics.json`). Đây là
  HOST_TESTED, **không phải** BOARD_TESTED.

## B2. Không có mẫu wheeze thu bằng thiết bị ⇒ không đo được độ nhạy của nguyên mẫu
- **Chặn**: câu trả lời cho "nguyên mẫu phát hiện wheeze tốt đến đâu?" (M16 = NOT MEASURED).
- **Thiếu**: ≥10 bệnh nhân có wheeze xác nhận (bác sĩ) + ≥10 người khoẻ; đồng ý tham gia.
- **Gỡ**: `protocols/THU_AM_WHEEZE_THUC.md`.
- **Đã thay thế**: replay ICBHI qua loa — **đã chạy, kết quả âm** (0/38), và cùng clip offline phát
  hiện 31/38 ⇒ vấn đề ở kênh âm. Không được dùng để suy ra recall thiết bị.

## B3. Không có log board thật nào trong repo
- **Chặn**: xác minh dòng `[TFLM] OK: model 104124 bytes crc32=b45f9136 arena …` mà nhiều tài liệu
  trích như "boot log"; và mọi số `Lat=`.
- **Thiếu**: tệp log thô (thường `.log`/`.txt` từ Serial Monitor).
- **Đã kiểm tra**: `grep` toàn repo → không có tệp nào chứa `[AI] EV=`/`Lat=`/`ARENA=`.
  Phiên bản `main.ino` ở HEAD **không in crc32/không có dòng như đã trích** — dòng đó chỉ có trong
  working tree (chưa commit) ⇒ `C-22` = UNVERIFIED.

## B4. Kiểm chứng nhãn bằng người nghe chưa từng hoàn thành
- **Chặn**: mọi hiệu chỉnh FPR dựa trên nghe; và tính hợp lệ của nhãn ICBHI (đặc biệt p104).
- **Thiếu**: câu trả lời cho `audit_blind/answers.csv` (0/60), `audit_sets/p185` (0/37), `p136` (0/7),
  và `audit_sets/calib2` (0/6 — **bộ dữ liệu có thật**: 6 wav 5.0 s + `_dapan.json` 3 wheeze / 3 normal,
  kiểm bằng `bin/audit/calib2_check.py` → `evidence/calib2_check.json`; chỉ thiếu file câu trả lời).
- **Sai thêm**: `audit_sets/p104/answers.csv` dùng mã chẩn đoán `n/w/c/u` thay vì chứng thực nhãn.
- **Đã thay thế**: `bin/audit_crosscheck.py` nay **từ chối** chạy khi < 30 câu hoặc < 50 % số file
  (trước đây báo `rate 1.0` với 2 ô dữ liệu) → `bin/audit_crosscheck_refused.json`.
  Kết luận p104 vì thế chỉ dựa trên **model** (FPR 59/90 = 0.656), không dựa trên nghe.

## B5. Không thể tái tạo `features.npz` hay huấn luyện lại
- **Chặn**: tái lập từ dữ liệu gốc → model; xác minh 23 709 tham số; mtime cho thấy `features.npz`
  và `.tflite` **cũ hơn** script huấn luyện.
- **Nguyên nhân** (đọc `tools/train_v9_clean.py`): `context_stems()` seed bằng `os.urandom(2)`;
  đường dẫn tuyệt đối `/home/nht/...`; cần SPRSound + CoughVID không có trong repo; cần TensorFlow
  (môi trường này không có).
- **Đã thay thế**: mọi số liệu **tái lập được từ `features.npz`** (đó là điều thực sự được kiểm tra
  ở đây). Báo cáo phải ghi rõ mức tái lập này, không ghi "tái lập toàn bộ pipeline".

## B6. Không đo được độ trễ/kích thước arena thực tế
- **Chặn**: dòng "độ trễ" và "bộ nhớ" của báo cáo. `lat_ms` trống 38/38 ở cả 2 CSV replay.
- **Số tham khảo duy nhất**: 0.374 ms/cửa sổ khi chạy mô hình trên **PC** (ai-edge-litert, XNNPACK,
  20 lần) — không phải số của thiết bị.

## B7. Chưa kiểm tra giọng nói tiếng Việt/nhiễu
- **Chặn**: câu "hệ không báo nhầm khi có người nói". Hoàn toàn chưa đo.
- **Gỡ**: `protocols/TEST_GIONG_NOI_TV_NHIEU.md` (120 lần CHECK).

## B8. Không xác minh được nguồn gốc dữ liệu ngoài repo
- ICBHI lấy từ `.colab_local/Asthma_AI_Workspace/Processed_Dataset` (118 hồ sơ, 2 lớp normal/wheeze);
  4 lớp crackle/rhonchi không dùng được vì nhãn đã rút gọn.
- SPRSound, CoughVID tham chiếu đường dẫn ngoài `/home/nht/retrain_work` — **không có trong repo**.

## B9. Số liệu "trước khi sửa" không tái tạo được
- "3.133 dB / corr 0.95978" (M24 = UNVERIFIED): không có bản build cũ; `golden_old` cũng cho
  7.75e-05 dB. Chỉ có thể trích **số hiện tại**, hoặc trích từ `git show a536172:...` nếu build lại.

## B10. Hạn chế riêng của môi trường kiểm toán
- Không có TF; không có PlatformIO; không có thiết bị âm thanh (không thể thu/phát audio).
- `librosa`/`scipy` phiên bản mới hơn lúc huấn luyện (1.0.0 / 1.18.1) → sai khác số học nhỏ
  (≤ 2.5e-1 dB trong DSP parity); không ảnh hưởng kết luận, nhưng phải ghi.
- Python 3.14.4, numpy 2.5.4 — khác môi trường Colab huấn luyện.

## Bảng ánh xạ blocker → dòng trong `end_to_end_acceptance.md`

| Blocker | Dòng bị chặn |
|---|---|
| B1 | 5, 6, 8, 10 |
| B2 | 10 |
| B3 | 6, 8 |
| B4 | 12 |
| B5 | (không thuộc bảng nghiệm thu; ảnh hưởng model_identity) |
| B6 | 7, 8 |
| B7 | 11 |
