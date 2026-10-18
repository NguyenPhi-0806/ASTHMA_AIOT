# AUDIT CONTEXT — Asthma AI TinyML (ESP32-S3), model v2.0 FROZEN

> Mục đích file này: cung cấp toàn bộ ngữ cảnh trung thực (kể cả thất bại
> và điểm yếu đã biết) để một AI độc lập rà soát dự án: kết quả, quá trình,
> dữ liệu train, code, firmware. Người viết đã cố trung thực; nhiệm vụ của
> auditor là tìm chỗ sai, thiếu, hoặc tự lừa mình mà người viết không thấy.

## 1. Đề tài và tuyên bố chính (cần kiểm chứng)

- Hệ thống AIoT phát hiện âm thanh hô hấp (TinyML on-device ESP32-S3).
- Model v2.0 FROZEN: DS-CNN 4-block, 3 lớp (0 Normal / 1 Cough / 2 Wheeze).
- Số nghiệm thu: **Overall Accuracy 91.0% (test 566 mẫu, 100% dữ liệu thật)**,
  Balanced Accuracy 83.1%, macroF1 82.9%, Brier 0.164.
- Per-class (test): Normal P=91.5/R=90.6 (n=286); Cough P=99.1/R=100 (n=222);
  Wheeze P=57.6/R=58.6/F1=0.581 (n=58). PR-AUC: N=0.938, C=1.0, W=0.415.
- Deploy: **float32 .tflite 102.104 bytes**, Delta 0% (PTQ INT8 thất bại, xem §7).
- Ngưỡng (chốt trên VAL): t_alert=0.05, t_confirm=0.45, temperature T=0.783.
- Luật firmware: argmax mặc định; p≥t_confirm+debounce→WHEEZE; debounce 2/3
  p≥t_alert + vote3 + cooldown 30s→SUSPECTED; max<0.4→UNCERTAIN; quality
  fail→BAD_AUDIO. Output là "mẫu âm thanh gợi ý", không phải chẩn đoán.

## 2. Dữ liệu (nguồn nhiễu lớn nhất — audit kỹ phần này)

- Nguồn: ICBHI 2017 (Wheeze + Normal, ống nghe lâm sàng) + Coswara
  `sarabhian/coswara-dataset-heavy-cough` (điện thoại crowdsource).
- Bản v2.0: Normal 2720 / Cough 2312 / Wheeze 1012 (100% thật, không synthetic).
- Cắt cửa sổ 5s stride 2.5s + **mask nghiêm ngặt**: nhận khi ≥80% mẫu mang nhãn
  mục tiêu và 0% dính nhãn đối nghịch; loại 6410 cửa sổ lẫn nhãn.
- Dedup SHA-256 (loại 84 file trùng), group-split theo patient 80/10/10
  (assert không trùng group), augmentation chỉ train in-memory (Wheeze x8,
  noise/gain/time-shift/pitch/time-stretch, không np.roll) + SpecAugment online.
- **Nhiễu nhãn đã chứng minh**: audit nghe lại phát hiện bệnh nhân 110/151
  (ICBHI) nhãn Normal nhưng chứa tiếng rít rõ (model báo Wheeze 90–99%).
  Nhiễm cả train lẫn test, sai số không đo được. File mẫu:
  `Train_last/audit_wavs_patient110/` (8 file).
- **Nghi ngờ chưa chứng minh**: Cough 99–100% qua nhiều lần chạy có thể một
  phần là "nhận ra mic điện thoại" (Coswara) thay vì tiếng ho (ICBHI = ống nghe).

## 3. DSP (hợp đồng Python ↔ C++)

- 16kHz/5s/80000 mẫu → peak-normalize → Butterworth BP 100–2000Hz bậc 5
  (dạng SOS, hệ số tự tính + self-check -3.01dB đúng 2 biên, script
  `ASTHMA_AIOT/tools/dsp_parity/gen_sos.py`) → pre-emphasis 0.97 →
  Mel 64×129 (N_FFT 1024, hop 625, Hann periodic, Slaney, top_db 80,
  center=True reflect-pad) → Global Min-Max [-80,0]→[0,1] (thống kê TRAIN).
- C++ (`firmware/main/ai_dsp.h`) đã smoke-test host (sine 440Hz: peak 0dB,
  đáy -60dB) nhưng **chưa chạy parity số học với vector Python**
  (tool có sẵn: `dump_parity.py` + `test_parity.cpp`, tiêu chí mean<0.5dB).
- Quality gate RMS 0.03 hiệu chuẩn từ phòng thật (nền ~0.01, burst ho 0.14–0.25).

## 4. Huấn luyện (kể cả thí nghiệm thất bại)

- Kiến trúc: SeparableConv 16/32/64/96 + BN + MaxPool + SpatialDropout 0.15,
  GAP (thay Flatten), Dense 128 + Dropout 0.25, softmax. Adam 1e-3, batch 32,
  40 epoch (early stop val_loss p=18), checkpoint chính val_macroF1.
- Loss SparseFocalLoss(γ=2.0, custom class serializable) + weight UNIFORM.
- **Thí nghiệm thất bại đã ghi**: focal + class_weight + oversample (triple
  balancing) làm Normal Recall sập 82%→51%; checkpoint theo PR-AUC Wheeze
  (val n≈50, nhiễu) chọn nhầm epoch; thứ tự callback sai từng làm
  ModelCheckpoint không lưu file; closure `_loss` từng gây lỗi load_model.
- Chỉ 1 lần chia train/val/test (KHÔNG k-fold). Wheeze test n=58 → KTC 95%
  của recall ≈ ±13%.

## 5. Ngoại kiểm (bằng chứng độc lập)

- Mic INMP441 nhà, phòng thật, 300s → 60 cửa sổ: Normal đúng 83.3%,
  burst ho thật 71–99% ở cửa sổ chứa ho; cửa sổ im lặng bị normalize khuếch
  đại nền → Wheeze ảo (đã có quality gate). File: `EXTERNAL_VALIDATION_SELFREC.txt`.
- Asthma Detection Dataset v2 (Kaggle, 1211 file, chưa từng train):
  Healthy→Normal 96.9% (n=133); Asthma→Wheeze 62.9% (lưu ý nhãn BỆNH ≠ ÂM THANH);
  COPD/Pneumonia/Bronchial chủ yếu Normal; Cough 0% (tập này không có ho).
  File: `EXTERNAL_VALIDATION_KAGGLE_V2.txt`.

## 6. Firmware (phân biệt rõ thật vs stub)

- THẬT và đã chạy: thu âm INMP441 → gửi WAV qua WiFi về PC
  (`pc_wav_receiver.py`), lệnh serial (record/stream/auto/ping/server),
  OLED/MAX30102/BME280 test lẻ. Đã thu dataset thật trên phần cứng.
- STUB/chưa trên mạch: `ai_dsp/vad/infer/decision.h` mới qua test host g++
  (`test_session.cpp` PASS 2 mode float/int8, `-Werror`); TFLM chưa link;
  chưa đo latency/RAM/arena trên ESP32; VAD threshold chưa hiệu chuẩn tại chỗ.
- `Train_last/esp32_headers/` là bundle build (model header float32 647KB +
  full headers + ai_config v2.0). `Train_last/` = freeze v2.0;
  `archive_v1.0/` = bản 89% cũ; `Train_stale_QUARANTINE/` = rác các bản lỗi.

## 7. Lượng tử hóa (thất bại có bằng chứng)

- PTQ full-INT8 sụt 11–17% trên 4 checkpoint × 2 quantizer (new/old) ×
  calibrate 200→500 mẫu train-only. Kết luận: model focal khó quantize.
- Giải pháp đã chọn: deploy float32 (Delta 0%). Ghi nhận hạn chế, đề xuất QAT.

## 8. Câu hỏi yêu cầu auditor trả lời

1. Số 91% có bị inflated bởi leakage/quirk nào còn sót không (split, dedup,
   mask, resample, seed, 1 lần chia)?
2. Lớp Cough có phải đang học "mic điện thoại" không? Thiết kế thí nghiệm nào
   kiểm được với dữ liệu hiện có?
3. Với Wheeze test n=58, kết luận nào trong báo cáo là quá mạnh?
4. Pipeline mask/dedup/augment còn lỗ hổng methodology nào?
5. DSP C++ còn sai lệch nào so với Python (đọc `ai_dsp.h` kỹ: pad, Hann,
   Slaney, dB, layout int8/float)?
6. Firmware còn thiếu gì để chạy thật trên ESP32 (TFLM, arena, VAD cal)?
7. Báo cáo `Bao_cao_Asthma_AI_v2.0.docx` (sinh bởi `report_build/generate_v2.js`)
   có câu nào quáclaim so với bằng chứng?
8. Xếp hạng 3 việc nên làm tiếp theo theo giá trị thực (không nịnh).

## 9. Bản đồ file

- `make_colab_notebook.py` → sinh `Asthma_AI_Training_Colab.ipynb` (43 cell).
- `Train_last/` (freeze v2.0), `Train_real87_allreal/`, `Train_stale_QUARANTINE/`.
- `test_local.py` (test model trên máy), `test_ai_model.py` (bản Colab/INT8 cũ).
- `ASTHMA_AIOT/firmware/{main,tests}`, `ASTHMA_AIOT/tools/{wav_receiver,dsp_parity}`.
- `report_build/generate_v2.js` → `Bao_cao_Asthma_AI_v2.0.docx`.
- Notebook Colab gần nhất cần Kaggle key (ICBHI + Coswara) để chạy lại đầy đủ.
