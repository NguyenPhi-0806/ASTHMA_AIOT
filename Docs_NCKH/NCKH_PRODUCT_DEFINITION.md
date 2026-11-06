# NCKH Product Definition — Edge AI + IoT hỗ trợ theo dõi hen suyễn

## Goal

Hệ thống edge-first: Patient Node thu + suy luận âm thanh hô hấp ngay trên
ESP32-S3; Gateway bổ sung môi trường + uplink; Dashboard hiển thị phiên đo,
sự kiện, lịch sử. Suy luận cốt lõi không phụ thuộc Internet; raw audio không
rời Node. Nguyên mẫu nghiên cứu hỗ trợ sàng lọc kỹ thuật — KHÔNG phải thiết
bị chẩn đoán y khoa.

## Blocks and ownership

- **Patient Node** (ESP32-S3): INMP441, MAX30102 (HR), OLED, 3 nút
  CHECK/MONITOR/SLEEP, DSP Mel 64x129, DS-CNN float32 (TFLM), AES-128-GCM/ESP-NOW,
  hàng đợi offline. Không làm MQTT/LTE/GPS/môi trường.
- **Gateway** (ESP32): ESP-NOW RX + verify/giải mã + ACK, DHT22/BMP280/SGP30,
  GPS NEO-M8N, LTE A7680C (stub v1), TFT, MQTT WiFi chính/LTE dự phòng.
  Không chạy lại model âm thanh.
- **Dashboard** (Qt6/QML): phiên đo, lịch sử, trạng thái, cảnh báo. Nhãn
  `ASTHMA_LIKE` / `NON_ASTHMA` là gợi ý mẫu âm thanh, không phải chẩn đoán.

## Use cases

1. Theo dõi tại nhà (Node→Gateway→WiFi→MQTT).
2. Mang theo độc lập (đo + hiển thị cục bộ, packet chờ đồng bộ).
3. Mang theo cả Gateway (LTE uplink + GPS tùy chọn).

## Ba lớp và quy tắc cảnh báo

Model phân loại 3 lớp trên mỗi cửa sổ 5 giây: `NORMAL` (thở bình thường),
`COUGH` (ho), `WHEEZE` (khò khè). Dashboard gộp lại thành 2 mức cảnh báo:

| Event | Nhãn hiển thị | Cảnh báo |
|---|---|---|
| 1 NORMAL | `NON_ASTHMA` | không |
| 2 COUGH | `ASTHMA_LIKE` | `watch` |
| 3 SUSPECTED_WHEEZE | `ASTHMA_LIKE` | `watch` |
| 4 WHEEZE | `ASTHMA_LIKE` | `high` |
| 5 UNCERTAIN, 6 BAD_AUDIO | hiện màu xám | không |

Cảnh báo chỉ được ghi khi độ tin cậy ≥ 30% và cách lần báo trước ≥ 30 giây.

## Acceptance numbers (measured 10/2026 — model v8 float32)

Ba bộ số dưới đây khác nhau, **không được trộn**:

| Bộ đo | n | v5 (cũ) | **v8 (đang chạy)** |
|---|---|---|---|
| Test nội bộ, **5-fold GroupKFold** (theo bệnh nhân/file) | 5 × ~2.586 | — | acc **72.1% ± 10.9%**, AUC **0.855 ± 0.022**, wheeze P/R **35.0% / 83.9%** |
| Test nội bộ, một lần chia (seed 42) — **chỉ tham khảo, không dùng nghiệm thu** | 1.134 | acc 82.3%, AUC 0.907 | acc 88.5%, AUC 0.969 (nằm ngoài khoảng 5 fold) |
| External SPRSound Detection — toàn bộ | 664 | AUC 0.892 (bị thổi phồng: 351/664 file trùng byte, 180/266 bệnh nhân trùng train) | — (bỏ, không dùng) |
| External SPRSound Detection — **sạch** (bệnh nhân không có trong train) | 232 (38 wheeze) | AUC 0.865; @T=0.40 **92.1 / 64.4 / F1 0.758** | AUC **0.883**; @T=0.40 **97.4 / 71.6 / F1 0.826** |

- **Kiểm định 5-fold (2026-10-29, Colab T4)**: accuracy từng fold 58.4 / 75.5 / 79.7 / 83.8 / 63.0 %; ICBHI acc ≈42% (specificity Normal ≈19%), SPRSound acc ≈84%. Con số 88.5% của lần chia đơn là trường hợp thuận lợi → mọi trích dẫn hiệu năng dùng khoảng 5-fold. Nguồn: `trainV8/kfold_v8_colab_summary.json`.
- **v8.1 (kiểm định 5-fold 2026-10-31, Colab T4, cùng protocol + seed)** — train 100
  epochs (patience 20) + thêm chính sách chọn ngưỡng `T_new` (max F-beta β=1.5,
  val recall≥0.85 & precision≥0.55; nguồn `trainV8/kfold_v81_summary.json`):
  acc **75.5% ± 6.5%** (v8: 72.1 ± 10.9 — hẹp hơn rõ), macro F1 **77.1% ± 3.5%**
  (74.7 ± 4.9), val wheeze-AUC **88.2% ± 4.8%** (85.5 ± 2.2), wheeze P/R dưới T_new
  **37.5% / 85.6%** (T_old: 35.2 / 88.3). ICBHI acc 44.8% (42.2%). Đổi ngưỡng chỉ
  +2.3 điểm precision (đúng như dự đoán của quét ngưỡng 31/10 — precision phải xử
  lý bằng data). Chưa chính thức thay v8 trong firmware; chờ v8.2 (hard negative
  crackle/rhonchi + head other_abnormal). KTC cluster-bootstrap (10k, seed
  20261029, T_new): precision wheeze 37.1% [21.8–53.5], recall 85.7% [68.1–95.3].
- **v8.2 (kiểm định 5-fold 2026-10-31)** — 4 lớp + 936 cửa sổ other_abnormal
  (crackle/rhonchi/stridor SPRSound; `trainV8/kfold_v82_summary.json`):
  **KHÔNG thay v8.1 trong firmware.** Head wheeze không đổi ở mức hữu dụng
  (precision@recall trên test: 0.383→0.389 @R0.75, nhỉnh hơn chỉ dưới R0.78);
  val wheeze-AUC 89.8% (+1.6). Khái niệm other hoạt động ở phía wheeze: chỉ
  **10.3%** cửa sổ crackle/rhonchi bị keu WHEEZE, 59.9% nhận đúng other.
  Nhưng biên Normal↔Other xấu: **80% ô bị goi other thực ra là Normal**
  (31.7% cửa sổ Normal bị đẩy sang other, normal recall chỉ 44.1%) — lớp 3
  đang là bãi chứa cửa sổ Normal nhiễu. v8.3 (nếu làm) cần: thêm cửa sổ
  crackle ICBHI (annotation cột crackle — dữ liệu nhiều hơn SPRSound nhiều),
  hard negative "Normal nhiễu" đối đầu lớp 3, giảm oversample lớp 3, cân bằng
  loss. Đầu vào wheeze-head không đổi = khuynh hướng chính vẫn là dữ liệu
  miền (FP 65% từ ICBHI/SPRSound), không phải kiến trúc.
- **v8.3 (2026-11-02) — ĐÃ THAY v8.1 TRONG FIRMWARE.** Giữ **3 lớp** (không
  dùng other_abnormal vì lý do ở trên) và thêm **dữ liệu thu tại phòng khách bằng
  chính mạch INMP441**: 81 clip normal (162 cửa sổ) + 165 clip cough (330 cửa sổ).
  Kiểm định **chéo buổi** (leave-one-session-out, 2 buổi 11-02 10:47 và 16:22,
  mỗi fold giữ nguyên một buổi khỏi train — `trainV8/folds_session.json`):
  **báo nhầm trên 162 cửa sổ normal của buổi bị giữ: 63.0% → 0% (0/162,
  KTC 95% 0–2.3%)**, giảm giữ nguyên ở cả hai fold (−0.80 và −0.66).
  **Kiểm định ngoài phòng train (2026-11-03 00:45–00:48)**: 23 clip normal
  (3.0 s/clip) thu ở phòng khác; chạy thẳng `asthma_v83_float32.tflite`
  (đúng file đóng trong header) với DSP Python → **23/23 Normal, wheeze sau
  Platt cao nhất 0.0037** so với `T_ALERT` = 0.1665, tức **0 cửa sổ vượt ngưỡng
  cảnh báo (T_ALERT) và 0 vượt T_CONFIRM**. Gộp với 162 cửa sổ chéo buổi: **185 cửa sổ normal chưa từng vào train,
  0 báo nhầm (KTC 95% Wilson 0–2.0%)**. Nguồn: `trainV8.3/new_room_1103_eval.json`.
  *Hạn chế:* 23 clip ≈ 1 phút âm thanh, một buổi ngắn; **chưa có wheeze thật thu
  ở phòng đó** → chứng minh không báo nhầm, chưa chứng minh bắt được wheeze;
  và "phòng khác" là do người thu khai báo (repo chỉ có mtime, không lưu metadata
  phòng). Recall
  wheeze ICBHI sạch **93.6% → 95.3%**; cough trong phòng 96.7% → 89.4%;
  báo nhầm normal ngoài miền 33.4% → 37.7% (hai fold ngược chiều, chưa kết luận).
  Model cuối triển khai: `Train_last/esp32_headers/Asthma_Model.h` (104,944 bytes,
  cùng contract v8.1), Platt a=0.6587 b=−1.3435, `T_ALERT` 0.1665 (⇔ p_raw 0.40,
  val rec 94.7%/spec 69.1%), `T_CONFIRM` 0.3132 (⇔ p_raw 0.70, val rec 81.3%/
  spec 84.4%), val wheeze-AUC **0.917**, ECE 0.149→0.026.
  Nguồn: `Train_last/models/v8.3/` (`cross_session_eval.json`, `calibration_v83.json`,
  `val_v83_probs.npz`).
  **Đã thử và LOẠI — biến thể "A" (bỏ wheeze ICBHI trộn nhiễu khỏi train):**
  recall ICBHI chéo buổi 89.5% (thua cả baseline), SPRSound specificity 62.6%
  (v8.1 ~73%), ICBHI AUC 0.615 (v8.3 thường 0.696). Không dùng.
  **Giới hạn còn lại:** hai buổi kiểm định chéo buổi cùng một phòng và một ngày
  (bản bổ sung 11-03 đã ra ngoài phòng nhưng chỉ 23 clip normal); chưa
  có wheeze thật thu bằng mạch (wheeze in-domain hiện là ICBHI trộn nhiễu phòng).
- **Đóng gói triển khai (31/10/2026)**: `Train_Final_v81_Colab.ipynb` — train model
  cuối theo protocol v8.1 trên toàn bộ dữ liệu (trừ 12.5% group val), fit Platt,
  quy đổi T_ALERT⇔p_raw 0.40 / T_CONFIRM⇔p_raw 0.70, xuất `Asthma_Model_v81_f32.h`
  (cùng contract v8: in [1,64,129,1] f32, out [1,3]+[1,1]) + tflite +
  `calibration_v81.json`. Chạy xong trên Colab thì thay header vào firmware.
- **ĐÃ TRIỂN KHAI v8.1 vào firmware (31/10/2026)**: `Train_last/esp32_headers/Asthma_Model.h`
  = float32 v8.1 (104,944 bytes, cùng contract v8, compile + parity + session test PASS).
  Ngưỡng hiệu chỉnh mới trong `ai_config.h`: `T_ALERT 0.093 → 0.1222` (⇔ p_raw 0.40,
  val rec 92.9%/spec 74.3%), `T_CONFIRM 0.200 → 0.2480` (⇔ p_raw 0.70, val rec
  76.1%/spec 85.4%); Platt a=0.6883 b=−1.6924, ECE val 0.160→0.011 (n=1570),
  val wheeze-AUC 0.903. Bản v8 cũ giữ tại `Asthma_Model_v8_f32.h`, tflite tại
  `Train_last/models/v8.1_*`. Lưu ý: ngưỡng mới vẫn là miền dataset — chốt trên
  mic ESP32 thật khi có clip tự thu. **Đã nạp và xác nhận trên mạch (01/11/2026):
  boot log `[TFLM] OK: model 104944 bytes, arena 1063016 bytes` — model v8.1 chạy
  trên ESP32-S3, DSP/PSRAM OK.**
- **Error analysis FP wheeze** (`tools/error_analysis_v81.py` →
  `trainV8/error_analysis_v81.json`): cửa sổ FP **không tách được khỏi TP bằng
  đặc trưng âm học đơn giản** — FP to hơn TN rõ (e_mid 0.573 vs 0.375, e_hi 0.567
  vs 0.358) nhưng ngang TP (0.535/0.516); quy tắc lọc tốt nhất (e_hi>0.715) chỉ
  cắt 30.9% FP với giá 20.3% TP — không đáng. FP rate theo source: ICBHI 50.8%,
  SPRSound 8.9%, CoughVID 0.5% cửa sổ → FP chủ yếu là âm bất thường thật
  (crackle/rhonchi) và nhiễu ICBHI 4 kHz, đúng giả thuyết miền dữ liệu. Kết luận:
  không có "bữa trưa miễn phí" bằng lọc tín hiệu; precision window-level ~39% là
  trần của dữ liệu hiện có — sản phẩm phải dựa vào debounce/cửa sổ dài và dữ liệu
  ESP32 tự thu.
- KTC bootstrap trên một tập test hẹp hơn biến thiên giữa các fold; các KTC trong `report_v8_ci.json` (`internal.acc_ci` theo file, `external_clean.file_level`) là cận dưới của độ bất định.
- Quét ngưỡng T trên probs 5-fold (`tools/threshold_sweep_v8.py` → `trainV8/threshold_sweep_v8.json`, 31/10/2026): chỉ đổi T **không** kéo precision wheeze lên đáng kể (T 0.30→0.50: P 31.0→35.0%, R 89.9→83.9%); T > 0.5 vô hiệu vì head-rule theo argmax. Nguồn FP wheeze: ICBHI 65.3% / SPRSound 67.4% (T=0.50) → phải xử lý bằng data (hard negative, nhãn crackle/rhonchi), không phải bằng ngưỡng. Số trên test chỉ indicative — ngưỡng chính thức chọn trên val (kfold v8.1).
- Recall tại cùng specificity (tập sạch): spec 60% → v5 94.7% vs v8 **100%**;
  spec 70% → 84.2% vs **97.4%**; spec 80% → 81.6% vs 81.6%.
- ΔAUC v8−v5 = +0.018 (bootstrap 95% CI −0.023…+0.064, P(v8>v5)=0.79) → AUC chưa
  khác biệt có ý nghĩa, nhưng **điểm làm việc tốt hơn rõ** (cùng spec 70%, recall
  +13 điểm). Đây là lý do chọn v8, không phải AUC.
- Nguyên nhân gốc đã sửa (v8): `wheeze_windows()` so sánh **mili-giây với sample**,
  nên từ v5→v7 cửa sổ "canh theo event" luôn rơi vào ~0.1 s đầu file, không phải
  chỗ có wheeze; nhãn wheeze vì thế phần lớn là nhiễu. v8 lấy đúng đơn vị và dùng
  annotation sự kiện ICBHI (1845 file .txt) để cắt cửa sổ + sinh hard negative ngay
  trong bản ghi có wheeze.
- Spec theo loại âm nền (tập sạch, T=0.40): Normal 73.8% (n=172), crackle 64.7% (n=17),
  rhonchi 20% (n=5) — đều tăng so với v5 (68.0 / 41.2 / 20.0). Điểm yếu còn lại:
  rhonchi và crackle.
- ICBHI trong test nội bộ: Normal spec 16.7% @0.40 (v5: 10.8%) — vẫn kém vì ICBHI
  thu 4 kHz (lệch miền thiết bị). SPRSound nội bộ: 94.2%. Không dùng số ICBHI để
  nghiệm thu; ghi rõ là hạn chế đã biết.
- Calibration: **Platt scaling** fit trên VAL (a=0.7169, b=−1.9913) áp trong firmware;
  ECE trên tập sạch giảm **0.205 → 0.039** (VAL: 0.174 → 0.020). Ngưỡng đã quy đổi
  sang thang đã hiệu chỉnh: `T_ALERT` 0.093 ⇔ p_raw 0.40; `T_CONFIRM` 0.200 ⇔ p_raw 0.70.
  (Temperature-only đã thử và **không** sửa được: ECE 0.174 → 0.190 — lỗi là lệch nền,
  không phải quá tự tin.)
- Quy tắc quyết định: bỏ **vote3 lặp** sau debounce (trước đây 2 lớp 2/3 nối tiếp).
  Đo trên tập sạch với cửa sổ trượt 2.5 s: recall **86.8% → 92.1%**, spec 57.7% → 56.7%.
  Debounce 2/3 giữ nguyên (nó đáng giá: bỏ hẳn debounce thì spec rơi 56.7% → 44.8%).
- ICBHI: AUC 0.805 nhưng **lệch thang xác suất** (71% ca âm có p>0.5), không phải lỗi
  xếp hạng. Hiệu chỉnh theo miền (Platt riêng cho ICBHI) → tại T=0.30: recall **76%** /
  spec **75%** / F1 0.755. Firmware chỉ dùng 1 bộ calibration (mic ESP32), nên số ICBHI
  chỉ dùng để kết luận "xếp hạng tổng quát hoá được, thang xác suất thì không".
- Đã loại: augmentation băng hẹp (lowpass 2 kHz) để "chữa" ICBHI — **vô nghĩa** vì mel
  đã giới hạn `fmax = 2000 Hz`; ICBHI 4 kHz sau resample cũng chỉ tới 2 kHz.
- Miền thiết bị khác (mic điện thoại): 2029 clip ho Coswara **chưa dùng khi train** →
  v5 báo nhầm WHEEZE **4.5%**, v8 **0.3%** (15× ít hơn), COUGH 95.6%. Dùng làm bằng
  chứng tổng quát hoá sang thiết bị khác, không dùng để tính recall.
- Test set công khai **không** dùng được: Kaggle "Asthma Detection Dataset v2" gán nhãn
  theo *bệnh* (Asthma/COPD/Pneumonia), không phải wheeze, và 212 mẫu lấy từ ICBHI →
  rò rỉ. Các bộ khác (HF_Lung, KAUH, COVID-19 Sounds) cũng thiếu nhãn wheeze.
- Đã thử và loại: v7a/b/c (thêm hard negative, split theo bệnh nhân, cân bằng lớp
  nhưng **chưa sửa bug đơn vị**) → AUC 0.797 / 0.838 / 0.848, không hơn v5.
- Giới hạn: tập sạch chỉ 38 ca wheeze → bootstrap 10.000 lần (seed 20261029): AUC
  **0.883** (CI 95% 0.837–0.923), recall@T=0.40 **97.4%** (91.4–100), spec **71.6%**
  (65.5–77.9). Cần tự thu thêm clip bằng chính mạch ESP32 để chốt ngưỡng trên mic thật.
- QAT INT8 (không triển khai): giữ lại làm ghi nhận mất mát do lượng tử hoá.
- Ngưỡng đang dùng (thang **đã hiệu chỉnh**): `AI_WHEEZE_T_ALERT` **0.093** ⇔ p_raw 0.40,
  `AI_WHEEZE_T_CONFIRM` **0.200** ⇔ p_raw 0.70. Không còn temperature; xem mục Calibration.
  Báo cáo nộp kèm: `Bao_cao_Asthma_AI_v8.0.docx` (sinh bằng
  `report_build/generate_v8.js`, đọc `report_v8_ci.json`).
- Đo thực địa: `normal_001.wav` (300 s, mic INMP441, chưa qua train) cắt 60 cửa sổ
  5 s → Normal đúng 50/60 (83.3%), domain-gap ~7 điểm so với Normal F1 trên test
  ICBHI (`Train_last/EXTERNAL_VALIDATION_SELFREC.txt`).
- DSP parity C++ vs Python: **ĐẠT 31/10/2026** trên 3 vector chuẩn (Normal/Cough/Wheeze,
  `ASTHMA_AIOT/tools/dsp_parity/vectors/`): mean 0.110 / 0.000 / 0.187 dB (< 0.5),
  max 3.29 / 0.001 / 3.94 dB (< 5.0); session test 15/15 ok. Hai bug đã sửa trong
  `ai_dsp.h`: (1) sàn top_db trộn thang (`min_db = ref_db − 80` so với `db` relative
  → vùng im của cửa sổ có ref cao bị "nâng" lên tới +13.6 dB giả); (2) pad reflect
  khớp sai librosa — librosa ≥0.10 mặc định `pad_mode='constant'` (zeros). Trước khi
  sửa, firmware nạp vào model năng lượng giả −66 dB ở mọi bin của cửa sổ im.
- Firmware: TFLM arena + latency in trên Serial mỗi inference (DEV-01).

## Non-goals (v1)

- Không chứng nhận thực địa LTE/GPS (driver + lab test).
- Không stream raw audio lên cloud.
- Không kết luận y khoa (output = mẫu gợi ý).
