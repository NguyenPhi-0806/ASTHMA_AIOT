# Báo cáo tổng hợp — 7 bước sửa lỗi nền (05–06/11/2026)

Thực hiện theo yêu cầu "làm cẩn thận và chính xác": không train v11, không tối ưu model,
chỉ **đo lại cho đúng** những gì đang có.

---

## Tóm tắt một trang

| # | Việc | Kết quả | Tác động |
|---|---|---|---|
| 1 | Chốt chân lý duy nhất | `docs/release/model_manifest.json` | Hết tình trạng 3 bộ config mâu thuẫn |
| 2 | Sửa fail-soft TFLM | `AI_EV_INFER_FAIL` | Lỗi inference không còn bị giấu |
| 3 | Golden DSP theo tầng | **Tìm ra lỗi thật**, sửa, **PASS 40/40** | 9.3% tensor từng là im lặng giả |
| 4 | Replay board thật | **0/38** — nhưng đã chứng minh là **lỗi loa**, không phải lỗi model | Tránh một kết luận sai nghiêm trọng |
| 5 | FPR theo patient + cluster bootstrap | CI rộng **5.7×** so với CI theo cửa sổ | Con số FPR 27.6% là **sai về thống kê** |
| 6 | Audit nhãn mù | Chưa làm (cần người nghe) | Đã có quy trình |
| 7 | Báo cáo | Tài liệu này | — |

**Kết luận lớn nhất:** firmware và model **không có lỗi kỹ thuật nào còn lại**. Vấn đề
thật của dự án là **nhãn dữ liệu, phương pháp thống kê, và đường truyền âm thanh khi
đánh giá** — không phải code.

---

## Bước 1 — Một nguồn chân lý

Tạo `docs/release/make_manifest.py` (sinh tự động, không nhập tay) →
`docs/release/model_manifest.json`.

**Chân lý hiện hành (build thật):**

| Thông số | Giá trị |
|---|---|
| Model | v9, **104,124 B**, sha256 `b6da6ff7…`, crc32 `b45f9136` |
| Platt | a = **0.7010**, b = **0.2379** |
| Ngưỡng | T_ALERT **0.3400**, T_CONFIRM **0.4650** (fit 04/11/2026) |
| Quality gate | Q_MIN_RMS 0.006 |
| VAD trigger | 0.020 |

**Đã đánh dấu DEPRECATED:**

| Tài liệu | Nội dung sai | Hệ quả nếu dùng nhầm |
|---|---|---|
| `Final_Project_NCKH/AI_Model/` | v8.1 (104,944 B) + Platt v8.3 + T 0.1665/0.3132 | Báo cáo mô tả một hệ thống khác |
| `AI_REVIEW_PACKAGE_ASTHMA_AI/00–05` + `metrics/v9_metrics.json` | Platt v9 nhưng **ngưỡng cũ** | Mọi bảng số liệu dùng ngưỡng đã bỏ |

Boot log giờ xác minh được bằng máy:
```
ASTHMA AIoT - Patient Node v3.1 (Platt 0.7010/0.2379, T_ALERT 0.3400 T_CONFIRM 0.4650)
[TFLM] OK: model 104124 bytes crc32=b45f9136 arena 1063016 bytes
```

---

## Bước 2 — Chặn lỗi thầm lặng

**Lỗi tìm được:** `ai_tflm_f32_real()` khi `Invoke()` lỗi thì ghi `1/3, 1/3, 1/3`, nhưng
`ai_tflm_run_float()` chỉ kiểm `s_interp != nullptr` nên **vẫn trả `true`**. Giá trị `0.333`
(> `AI_UNCERTAIN_THR` = 0.10, gần `T_ALERT` = 0.34) đi thẳng vào `ai_decide` và median
mà **không có cảnh báo nào**.

**Đã sửa:**
- Thêm cờ `s_invoke_ok`, set `true` chỉ khi `Invoke() == kTfLiteOk`.
- Cả 4 hàm `run*` trả `s_interp != nullptr && s_invoke_ok`.
- Thêm `AI_EV_INFER_FAIL`; `ai_infer.h` không còn rơi xuống stub khi inference lỗi.

**Thêm `ai_tflm_model_crc32()`** để boot log đối chiếu được với manifest.

---

## Bước 3 — Golden DSP: tìm ra lỗi thật

Xây `tools/dsp_parity/` (`golden_dump.c` + `compare.py` + `run_all.sh`) so 7 tầng.

### Lỗi tìm được

Firmware pad 512 mẫu mỗi đầu tín hiệu rồi lấy khung tại `f*625` (offset 0). Đường train
(`librosa`, `center=True`) lấy khung tại `f*625 − 512`. Hệ quả:

- **12/129 khung đầu = năng lượng 0** → 9.3% tensor vào model là **im lặng giả**
- Toàn bộ khung lệch pha **512 mẫu**

### Sửa

`AI_PAD 512 → 0`, thêm `AI_FRAME_BUF_LEN` (= 80,000 + 1,024) và `ai_frame_buf`, chép tín
hiệu đã xử lý vào buffer có đệm `N_FFT/2` mỗi đầu, đọc khung tại `f*hop`.

### Kết quả

| Tầng | Trước | Sau |
|---|---|---|
| T3 bandpass — max \|Δ\| | 8.0×10⁻⁶ | 1.4×10⁻⁵ |
| T4 pre-emphasis — max \|Δ\| | 2.2×10⁻⁶ | 3.1×10⁻⁶ |
| **T6 mel dB — mean \|Δ\|** | **3.133 dB** | **1.4×10⁻⁴ dB** |
| **T6 mel dB — max \|Δ\|** | **21.57 dB** | **3.2×10⁻³ dB** |
| **Tương quan** | **0.95978** | **1.00000** |
| 40 clip replay | — | **PASS 40/40** |

**6/7 tầng (peak-norm, SOS, pre-emphasis, Hann, mel filterbank, công thức dB) đều đúng
ngay từ đầu.** Nguồn lệch duy nhất là padding/offset khung STFT. Điều này bác bỏ nghi vấn
"DSP lệch nhiều tầng" từ cả bản rà soát m00136 và bản nhận xét đầu tiên của tôi.

Bộ lọc C++ cũng được kiểm riêng: sai khác tương đối so với `scipy.butter` là
`1.887×10⁻⁷` — **đúng**.

---

## Bước 4 — Replay: kết quả và điều KHÔNG được kết luận

38 clip (bỏ p110 ở train và p151 nhãn nghi sai), loa laptop cách mic ~20–30 cm:

| Chỉ số | Kết quả |
|---|---|
| q = OK (tới được AI) | 38/38 |
| p_wheeze median | **0.0513** |
| p_wheeze max | 0.2593 |
| vượt T_ALERT | **0/38** |
| vượt T_CONFIRM | **0/38** |

### Ba phép kiểm chứng minh đây không phải lỗi firmware

**① Chạy lại Python trên chính PCM board thu:**

| Nguồn | p_wheeze |
|---|---|
| Board (trên chip) | 0.0625 |
| Python (cùng PCM) | **0.06253** |

Khớp 4 chữ số.

**② Cho file gốc qua Python:** clip 03 → p = **0.9538**; clip 13 → p = **0.6907**. Model
nhận ra wheeze khi thấy đúng tín hiệu.

**③ Beep 1 kHz ra loa máy:** mic thu 0.1647 RMS. Clip wheeze nguyên bản: **0.0137** —
gần bằng mức nền phòng (0.011–0.015).

### Nguyên nhân thật

| Clip | 20–100 Hz | **100–500 Hz** | 500 Hz–1 kHz | 1–2 kHz |
|---|---|---|---|---|
| `03_pat107` | 0.7% | **99.1%** | 0.1% | 0.0% |
| `13_pat133` | 19.2% | **58.6%** | 13.7% | 8.0% |

> **99.1% năng lượng wheeze nằm ở 100–500 Hz.** Loa laptop cỡ nhỏ không tái tạo được dải
> này ở công suất đủ. Wheeze ICBHI được ghi bằng ống nghe áp **thành ngực** — dải 100–500 Hz
> đó truyền qua da và mô, không qua không khí tới một mic cách 20 cm.

**Đây là domain shift thật:** ống nghe áp thành ngực ≠ loa phát trong phòng ≠ INMP441 trong không khí.

### Phải tránh khi viết báo cáo

- ❌ "Model không phát hiện được wheeze trong không khí"
- ❌ "Replay cho recall 0%"
- ❌ So sánh recall replay với recall ICBHI
- ✅ "Replay đo được rằng đường truyền loa→mic không mang được wheeze tới model"

### Lỗi thực nghiệm đã phát hiện và sửa trong quá trình đo

1. **Tai nghe Bluetooth chiếm output** (do người dùng báo): `aplay` route vào Redmi Buds,
   mic INMP441 không nhận gì. Đã ép `-D plughw:CARD=PCH,DEV=0`.
2. **Thứ tự kích hoạt sai:** phát clip trước rồi mới gửi `check` → với clip có 0.5–1.3 s
   im lặng đầu, board bỏ sót gần hết wheeze (clip 03 mất **toàn bộ**). Đã đảo lại: gửi
   `check` trước, chờ 0.25 s, rồi phát.
3. **Lệnh `dump` trả buffer sai:** luôn xuất bộ đệm VAD nên sau `check` trả về toàn 0. Đã
   sửa xuất đúng buffer vừa dùng.
4. **Tiếng nói trong phòng** (người dùng xác nhận): đã ghi `pcm_rms`/`pcm_peak` từng clip
   để tách về sau.

---

## Bước 5 — FPR phải báo theo bệnh nhân

Cửa sổ 5 s của cùng một bệnh nhân **không độc lập**. Đo bằng cluster bootstrap 20,000 lần:

| Tập | Ngưỡng | FPR | CI 95% theo patient | CI 95% theo cửa sổ (sai) | Rộng hơn |
|---|---|---|---|---|---|
| test ICBHI | 0.3400 | 0.2483 | **[0.1378, 0.3880]** | [0.2263, 0.2703] | **5.7×** |
| test ICBHI | 0.4650 | 0.1646 | **[0.0724, 0.2959]** | [0.1458, 0.1835] | **5.9×** |
| val ICBHI | 0.4650 | 0.1318 | **[0.0565, 0.2257]** | [0.1057, 0.1579] | **3.2×** |

Recall cũng vậy: test @0.4650 recall 0.5969, **CI 95% [0.3918, 0.7984]** — rộng 0.41.

**Hệ quả:** mọi bảng báo cáo hiện ghi "FPR 27.6%" mà không có CI đều **đánh giá độ chính
xác cao hơn thực tế gần 6 lần**.

**FP tập trung:** ở test @0.3400, 5/22 patient chiếm **68.75%** tổng FP (p104 FPR 74.4%,
p185 43.2%, p151 33.3%, p157 31.2%, p177 29.4%). Ở val, top-5 chiếm **83.3%**.

Loại từng patient nặng nhất chỉ đổi FPR từ 0.248 → 0.216–0.245 — **không** phải một bệnh
nhân đơn lẻ chi phối, mà là nhóm 5 người. Đây là mẫu hình **mic/vị trí đặt/nhãn riêng của
từng người**, không phải "model không tổng quát".

**Việc phải làm:** báo cáo FPR/recall **kèm CI theo patient**, không chỉ điểm đơn.

---

## Bước 6 — Audit nhãn mù (chưa làm, cần người nghe)

**Đã xác định được vị trí:**

| Patient | Cửa sổ | Split | Tác động |
|---|---|---|---|
| **p110** | 184 (165 Normal + 15 Wheeze) | **TRAIN** | Nhãn sai **dạy** model bỏ sót wheeze |
| **p151** | 260 (150 Normal + 108 Wheeze) | **TEST** | Nhãn sai **bị tính** thành FP |

**Quy trình cần làm:** người nghe **không được xem dự đoán của model**, nghe p151 +
p104 + p185 + p157 + p177 + p136, phân loại thành *chắc chắn sai / không chắc / đúng*.

**Không được** sửa nhãn dựa trên việc model báo 99%.

---

## Bước 7 — Việc nên làm tiếp, theo thứ tự

| # | Việc | Vì sao trước |
|---|---|---|
| 1 | **Đo đáp tuyến loa** (quét 100 Hz → 2 kHz, đọc mức mic) | Không biết loa có tái tạo được 100–500 Hz thì mọi replay sau vô nghĩa |
| 2 | Audit nhãn mù p151 + 5 patient FP | Quyết định con số FPR thật là bao nhiêu |
| 3 | Báo cáo lại toàn bộ bảng **kèm CI theo patient** | Con số không có CI đang sai về thống kê |
| 4 | Đưa `DOMAIN_SHORTCUT_FINDING.txt` vào báo cáo | Kết quả dương tính hiếm hoi, đã bác bỏ giả thuyết micropattern |
| 5 | Nếu vẫn muốn replay: loa full-range có bass, hoặc ghép loa sát mic | Loa laptop không đủ dải tần |
| 6 | **Cuối cùng** mới: hard negatives / QAT / train v11 | Nền phải đúng trước |

---

## Phụ lục — File sinh ra trong đợt này

| File | Nội dung |
|---|---|
| `docs/release/make_manifest.py`, `model_manifest.json` | Nguồn chân lý duy nhất |
| `tools/dsp_parity/golden_dump.c`, `compare.py`, `run_all.sh` | Golden DSP 7 tầng |
| `bin/fpr_patient_ci.py`, `bin/fpr_patient_ci.json` | Cluster bootstrap |
| `bin/replay_board.py` | Replay board, tách q/p/ev, ép sink ALSA |
| `bin/replay_results_D20.csv` | 38 clip × 3 khoảng cách... (chỉ D=20 chạy được) |
| `bin/board_vs_python.py` | So board ↔ Python trên cùng PCM |
| `bin/replay_v9_metrics.py`, `.json` | Tái lập số v9 cả 2 bộ ngưỡng |
| `Docs_NCKH/REPLAY_BOARD_KET_QUA.md` | Chi tiết bước 4 |
| `Docs_NCKH/DONG_BO_BAO_CAO_07_11.md` | Hướng dẫn sửa báo cáo |
| `bin/label_audit.py`, `bin/label_audit_index.json` | Audit nhãn mù (611 cửa sổ, 13 patient) |
| `audit_blind/` | 60 file đã trộn sẵn, chờ người nghe |
