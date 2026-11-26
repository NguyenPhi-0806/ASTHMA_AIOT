# Bảng số liệu chuẩn — dùng chung cho mọi báo cáo

Tạo 06/11/2026. Mỗi con số dưới đây đều có nguồn khai báo và tái lập được bằng lệnh.
**Bất kỳ báo cáo nào ghi khác bảng này thì báo cáo đó sai.**

---

## 1. Hệ thống đang triển khai

| Hạng mục | Giá trị | Nguồn kiểm chứng |
|---|---|---|
| Model | v9 float32, **104,124 B** | `docs/release/model_manifest.json` |
| SHA-256 | `b6da6ff7c4d5fcc…` | như trên |
| CRC32 | `b45f9136` | in ra ở boot: `[TFLM] OK: model 104124 bytes crc32=b45f9136` |
| Kiến trúc | DS-CNN 4 block 16/32/64/96 + GAP + Dense128 | `trainV9/` |
| Số tham số | **23,709** | đọc từ mô hình Keras/TFLite |
| Lượng tử hoá | **float32** (`-DAI_USE_FLOAT_MODEL=1`) | `Final_Project_NCKH/Patient_Node/platformio.ini` |
| Platt | a = **0.7010**, b = **0.2379** | boot log |
| Ngưỡng | T_ALERT **0.3400**, T_CONFIRM **0.4650** (fit 04/11/2026) | boot log |
| Quality gate | RMS tối thiểu **0.006** | `ai_dsp.h` |
| VAD trigger | **0.020** | `ai_vad.h` |
| Arena TFLM | 1,063,016 B | boot log |

**Chạy một lệnh này để xác minh board đang đúng bản:**

```
ASTHMA AIoT - Patient Node v3.1 (Platt 0.7010/0.2379, T_ALERT 0.3400 T_CONFIRM 0.4650)
[TFLM] OK: model 104124 bytes crc32=b45f9136 arena 1063016 bytes
```

---

## 2. Kết quả trên tập nội bộ ICBHI (tách theo bệnh nhân)

Nguồn: `bin/replay_v9_metrics.py` → `bin/replay_v9_metrics.json`, `bin/fpr_patient_ci.py` → `bin/fpr_patient_ci.json`.

### 2.1 Tập test — n = 2628 (1146 wheeze, 1482 normal, 22 bệnh nhân có Normal)

| Ngưỡng | Recall | Recall KTC95% (theo BN) | Precision | FPR | FPR KTC95% (theo BN) | FPR KTC95% (naive) |
|---|---|---|---|---|---|---|
| **T_ALERT 0.3400** | **0.6771** | 0.4801 – 0.8533 | 0.6783 | **0.2483** | **0.1378 – 0.3880** | 0.2263 – 0.2703 |
| **T_CONFIRM 0.4650** | **0.5969** | 0.3918 – 0.7984 | **0.7371** | **0.1646** | **0.0724 – 0.2959** | 0.1458 – 0.1835 |

AUC wheeze (chưa hiệu chỉnh): **0.7849**.

### 2.2 Tập validation — n = 942 (297 wheeze, 645 normal, 16 bệnh nhân)

| Ngưỡng | Recall | Recall KTC95% (BN) | Precision | FPR | FPR KTC95% (BN) |
|---|---|---|---|---|---|
| T_ALERT 0.3400 | 0.8047 | 0.6173 – 0.9673 | 0.6548 | 0.1953 | 0.0984 – 0.3058 |
| T_CONFIRM 0.4650 | 0.6768 | 0.3737 – 0.8844 | 0.7028 | 0.1318 | 0.0565 – 0.2257 |

AUC wheeze: **0.8784**.

### 2.3 Quy tắc argmax (không dùng ngưỡng)

| Tập | Normal recall | Wheeze recall |
|---|---|---|
| test | 0.892 | 0.5122 |
| val | 0.9163 | 0.5758 |

### 2.4 Tập board tự thu — n = 69 cửa sổ

| Chỉ số | Giá trị |
|---|---|
| Wheeze trong tập | **0** |
| Recall wheeze | **N/A** (không có mẫu dương) |
| FPR @T_ALERT 0.3400 | **0.0000** (0 cờ) |
| FPR @T_CONFIRM 0.4650 | **0.0000** (0 cờ) |
| Normal recall (argmax) | 0.6286 |
| Cough recall (argmax) | 0.8824 |

⚠️ **Tập này không đo được độ nhạy wheeze.** Không được dùng để nói "model nhận tốt wheeze".

---

## 3. Cách đọc KTC — quan trọng

Các cửa sổ 5 giây của cùng một bệnh nhân **không độc lập**. KTC tính theo cửa sổ
hẹp hơn thực tế:

| Chỉ số | KTC theo cửa sổ | KTC theo bệnh nhân | Rộng hơn |
|---|---|---|---|
| FPR test @0.3400 | 0.044 | **0.2502** | **5.7×** |
| FPR test @0.4650 | 0.0378 | **0.2235** | **5.9×** |
| FPR val @0.3400 | 0.0612 | **0.2074** | 3.4× |
| FPR val @0.4650 | 0.0522 | **0.1692** | 3.2× |

**Phải viết dạng:** "FPR 16.5% (KTC 95% theo bệnh nhân 7.2–29.6%)", **không viết** "16.5%" trần.

### Dương tính giả tập trung vào vài bệnh nhân

@Test, T_CONFIRM 0.4650: 244 FP, 12 bệnh nhân có FP, **top-5 chiếm 75%**:

| Bệnh nhân | N Normal | N FP | FPR riêng | FPR toàn tập nếu loại BN này |
|---|---|---|---|---|
| p104 | 90 | 59 | 0.656 | 0.133 |
| p185 | 111 | 40 | 0.360 | 0.149 |
| p151 | 150 | 39 | 0.260 | 0.154 |
| p157 | 186 | 26 | 0.140 | 0.168 |
| p136 | 21 | 19 | 0.905 | 0.154 |

Loại từng bệnh nhân một chỉ đưa FPR về 0.133–0.168 → **không phải một ca cá biệt, mà là một nhóm**.

---

## 4. DSP — độ chính xác so với đường train

Golden test theo 7 tầng, `tools/dsp_parity/run_all.sh`:

| Tầng | Trước sửa | Sau sửa |
|---|---|---|
| Mel dB, mean \|Δ\| | 3.133 dB | **1.4×10⁻⁴ dB** |
| Mel dB, max \|Δ\| | 21.57 dB | **3.2×10⁻³ dB** |
| Tương quan | 0.95978 | **1.00000** |
| Số clip đạt | — | **40/40 PASS** |

Lỗi đã sửa: `AI_PAD = 512` + offset khung `f × hop` → **12/129 khung đầu bị cắt thành 0**
(9.3% tensor là im lặng giả) và lệch pha 512 mẫu so với `librosa` `center=True`.
Sửa: `AI_PAD = 0`, đệm `N_FFT/2` mỗi đầu, đọc khung tại `f × hop`.

Các tầng còn lại đều **đúng ngay từ đầu**: peak-normalize, lọc Butterworth SOS
(sai khác so với `scipy.butter` = 1.9×10⁻⁷), pre-emphasis 0.97, cửa sổ Hann,
mel filterbank Slaney, công thức dB.

---

## 5. Những số KHÔNG được dùng nữa

| Số | Nguồn | Vì sao |
|---|---|---|
| ~~Accuracy 91.0%~~, macro F1 0.83 | v2.0 / v5 | Rò rỉ dữ liệu (351/664 file test trùng train, 180/266 bệnh nhân xuất hiện cả hai phía) |
| ~~Wheeze precision 100%~~ | `report_v8_ci.json` | Lỗi tính; đúng là 48.47%. Xem `TRUY_VET_PRECISION_100.md` |
| ~~Wheeze precision 48.5% dùng làm nghiệm thu~~ | v8 một lần chia | Dùng **35.0% ± 4.0** (5-fold) |
| ~~T 0.1665 / 0.3132~~ | `ai_config.h` v8, gói review 00–05 | Ngưỡng đã fit lại 04/11; firmware chạy 0.3400/0.4650 |
| ~~69,910 tham số~~ | `Bao_cao_huan_luyen_...docx` | Thực tế **23,709** |
| ~~INT8 là hướng chính~~ | như trên | Build thật là float32; INT8 đã thử, sụt 11–17% |
| ~~Recall 0.7051 / 0.88~~ | gói review, bản tóm tắt chat | Ứng với ngưỡng cũ; ở ngưỡng firmware: **0.5969** |
| ~~Replay cho recall 0%~~ | thí nghiệm 05–06/11 | Đường truyền loa→mic không mang được wheeze 100–500 Hz |

---

## 6. Lệnh tái lập

```bash
cd /home/nht/Downloads/AI_Train

# Số liệu theo ngưỡng (cả bộ cũ và bộ mới)
/home/nht/.venv-ai/bin/python bin/replay_v9_metrics.py

# KTC theo bệnh nhân + cụm FP
/home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py

# Golden DSP 7 tầng trên 40 clip
cd tools/dsp_parity && ./golden_dump ../../replay_clips <clip>.wav /tmp/out && \
  /home/nht/.venv-ai/bin/python compare.py /tmp/out /tmp/out

# Quét mâu thuẫn số học toàn dự án
/home/nht/.venv-ai/bin/python bin/consistency_scan.py
```
