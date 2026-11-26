# Đối chiếu bản rà soát m00136 với mã nguồn thực tế

Ngày: 05/11/2026. Mọi kết luận dưới đây được kiểm tay trên repo đang chạy
(`/home/nht/Downloads/AI_Train`), không dựa vào mô tả trong gói ZIP.
Script tái lập: `bin/replay_v9_metrics.py` (số liệu v9 ở cả hai bộ ngưỡng),
`bin/replay_board.py` (replay qua board).

---

## A. Các khuyến nghị của bản rà soát đã ĐÚNG và nên giữ

| # | Nhận định | Trạng thái trên repo |
|---|---|---|
| A1 | Không train v11 trước khi sửa lỗi nền | Đúng. `trainV10/` có 5 cấu hình đều tệ hơn v9 (AUC 0.496–0.704 so với 0.7849). |
| A2 | Không mặc định thêm lớp `Speech` | Đúng. `kfold_v82_summary.json`: `normal_rec_new` 0.358–0.524 (v9: 0.892). |
| A3 | Không dùng 0/325 để tuyên bố nhận wheeze | Đúng. Board test có **0** cửa sổ wheeze. |
| A4 | Recall 0/0 phải là N/A | Đúng. `train_v9_clean.py:462` dùng `tp / max(tp + fn, 1)`. |
| A5 | DSP parity (Python ↔ C++) là ưu tiên 1 | Đúng, nhưng **phạm vi lệch hẹp hơn** bản rà soát giả định — xem B6. |
| A6 | Replay phải tách theo patient | Đúng, và **điều kiện đã thỏa**: 40 clip = 40 patient khác nhau. |
| A7 | Không sửa nhãn vì model báo 99% | Đúng nguyên tắc. |
| A8 | Phân tích FP theo patient trước khi đổ cho domain shift | Đúng, và tôi **đã làm**: xem B5b — kết quả đảo ngược kết luận cũ. |
| A9 | Firmware có thể đang dùng sai phiên bản model | Đúng hướng, nhưng **kết luận thực tế khác** — xem B1. |

---

## B. Các kết luận của bản rà soát cần SỬA vì lệch so với repo

### B1. "Firmware và model có nguy cơ không đồng nhất" — thực tế lệch **có chủ đích**, nhưng **tài liệu thì lệch thật**

Bản rà soát vẽ ra tình huống "firmware dùng v8 + Platt v9". Trên repo **không xảy ra**, vì:

| Artifact | Nội dung | Nguồn |
|---|---|---|
| `Train_last/esp32_headers/Asthma_Model.h` | **v9, 104,124 B**, 03/11 20:07 | build thật (`platformio.ini`: `-I ../../Train_last/esp32_headers`) |
| `Train_last/esp32_headers/ai_config.h` | Platt v9 `0.7010/0.2379` + **T_ALERT 0.3400 / T_CONFIRM 0.4650** (fit lại 04/11) → **khớp model v9** | build thật |
| `Final_Project_NCKH/AI_Model/ai_config.h` | **Platt v8.3** `0.6587/-1.3435`, T `0.1665/0.3132` | bản sao 31/10, **chưa đồng bộ** |
| `Final_Project_NCKH/AI_Model/Asthma_Model.h` | **v8.1, 104,944 B** | chưa đồng bộ |
| `AI_REVIEW_PACKAGE_.../00–05` + `metrics/v9_metrics.json` | Platt v9 + **T 0.1665/0.3132** (ngưỡng cũ) | gói gửi AI review |

Chân lý hiện hành là **cột 1**. Điều phải sửa là **ba tài liệu còn lại**, không phải firmware. Bản rà soát đúng khi đòi manifest; chỉ sai khi gán vấn đề cho code.

### B2. Fallback trả xác suất đều: đúng cơ chế, nhưng **tầng bảo vệ đã có** và còn một **lỗ trống chưa ai thấy (fail-soft)**

`ai_tflm.cpp` thật:
- `ai_tflm_init()` kiểm IO type (float32, 2 đầu ra) và dims; sai → `s_interp = nullptr` → `g_ai_ok = false` → "AI OFFLINE". Tầng này **tốt hơn** mô tả trong ZIP.
- `ai_tflm_run_float()` return `s_interp != nullptr` — **không xét kết quả `Invoke()`**.
- `ai_tflm_f32_real()`: nếu `Invoke() != kTfLiteOk` thì **ghi `1/3,1/3,1/3` vào `prob_out` và return** (không báo lỗi lên trên).

→ `run_float` vẫn trả `true` → `ai_infer.h` **không** gọi stub, không có cảnh báo; giá trị `1/3` đi thẳng vào `app_state.c` (CHECK median) / `ai_decide` (MONITOR). `1/3 = 0.333` vượt `AI_UNCERTAIN_THR = 0.10` và nằm trên `T_ALERT` cũ (0.1665), **dưới** `T_ALERT` mới (0.3400) — sát ngưỡng. Đây là **fail-soft thầm lặng**, khác với "stub trả đều" mà bản rà soát mô tả.

Cách sửa: cho `ai_tflm_run_float` trả **kết quả `Invoke()`**, hoặc đặt cờ `s_last_invoke_ok` và cho `ai_infer.h` map thành `AI_EV_INFER_FAIL`.

### B3. "Lỗi tài liệu về ngưỡng Platt" — không phải lỗi trình bày, mà là **ngưỡng đã bị thay đổi và mọi bảng số liệu còn dùng ngưỡng cũ**

Kiểm bằng `bin/replay_v9_metrics.py` (chạy TFLite thật trên `trainV9/features.npz`):

| Tập | n | AUC | recall / precision / FPR @ **0.3132 (cũ)** | @ **0.4650 (hiện hành)** |
|---|---|---|---|---|
| val ICBHI | 942 | 0.8784 | 0.8384 / 0.6484 / 0.2093 | 0.6768 / 0.7028 / 0.1318 |
| **test ICBHI** | 2628 | 0.7849 | 0.7051 / 0.6639 / **0.2760** | **0.5969 / 0.7371 / 0.1646** |
| test board | 69 | — | FPR 0 | FPR 0 |

Kiểm chéo: giá trị **val @0.3400 = 0.8047 / 0.6548 / 0.1953** và **@0.4650 = 0.6768 / 0.7028** khớp gần tuyệt đối với comment trong `ai_config.h` (0.805/0.655 và 0.677/0.703). Vậy comment 04/11 **tính đúng**. Nhưng hai con số comment ghi cho test thì **chênh**:

| Comment `ai_config.h` 04/11 | Đo lại được |
|---|---|
| ICBHI @CONFIRM recall 0.761 / FPR 0.083 | **0.5969 / 0.1646** |
| board báo nhầm 0/70 | **0/69** (=0, khớp) |

→ Comment "0.761 / 0.083" **không tái lập được** trên `features.npz` v9 hiện tại. Đây là thứ phải chốt trước khi đưa vào báo cáo: nếu báo cáo ghi "recall 76%, FPR 8%" theo comment thì đó là **số không kiểm chứng**. Số kiểm chứng được là **recall 0.597 / FPR 0.165**.

Ngoài ra file 03 ghi `0.1665 ⇔ p_raw 0.40`. Đó là **anchor v8.3 chép sai phiên bản**; quy đổi đúng theo Platt v9 là `0.1665 ⇔ p_raw 0.0668`, `0.3400 ⇔ 0.2166`, `0.4650 ⇔ 0.3683` (tôi tự tính, khớp comment).

### B4. "Không nên dùng 0.88 … trên test v9" — đúng, và **bản rà soát cũng đang trích số đã hết hiệu lực**

Bản rà soát trích `recall 0.7051 @0.3132` cho test v9. Con số này **đúng ở ngưỡng cũ**, nhưng firmware đang chạy ngưỡng mới → số phải nêu là **0.5969 @0.4650**. Bảng §VII của bản rà soát do đó đang dùng thang số của một hệ thống không còn tồn tại.

### B5. "Báo cáo cả kết quả giữ nguyên annotation và phân tích nhạy cảm" — làm được, và **kết quả đảo ngược kết luận cũ**

**B5a. Patient 110/151 nằm ở đâu — đã xác định được, bằng `trainV9/features.npz`:**

| Patient | Tổng cửa sổ | ICBHI | Board | Split |
|---|---|---|---|---|
| **p110** | 184 | 180 (165 Normal + 15 Wheeze) | 4 | **TRAIN** |
| **p151** | 260 | 258 (150 Normal + 108 Wheeze) | 2 (cough) | **TEST** |

Không trùng patient nào **giữa** split (train∩test = train∩val = val∩test = 0)... **trừ `p151` nằm trọn ở test-ish group `b...`**. Cụ thể: **p151 ở TEST**, **p110 ở TRAIN**. Vậy khẳng định cũ "nhiễm cả train lẫn test" của tôi là **đúng về mặt patient** (110 ảnh hưởng train, 151 ảnh hưởng test) — nhưng chưa đúng về "mức độ ảnh hưởng số liệu":

- **p110 ở train** → nhãn Normal bẩn của nó **dạy** model gọi wheeze là Normal → là nguồn tiềm năng của **missing** wheeze trên test.
- **p151 ở test** → nhãn Normal bẩn của nó **đo** thành FP → là nguồn FP giả trên test.

**B5b. Cụm FP thực sự tập trung ở đâu (phân tích theo patient trên test ICBHI):**

| Ngưỡng | Số FP | Patient có FP | Top-5 chiếm |
|---|---|---|---|
| 0.3132 | 409/1482 (27.6%) | 15 | **68.0%** (p104 69, p157 67, p185 54, p151 52, p177 36) |
| 0.4650 | 244/1482 (16.5%) | 12 | 74.9% (p104 59, p185 40, p151 39, p157 26, p136 19) |

Và ở **val** cụm còn cực đoan hơn: @0.3132, **5/11 patient chiếm 83% FP** (p223 30, p195 25, p205 23, p140 17, p190 17).

→ **Kết luận đảo ngược**: FP **không phải** lỗi phân bố đều do domain shift. Nó là **lỗi tập trung từng bệnh nhân** — mẫu hình của **mic/đặt ống nghe/tiếng nền riêng của bệnh nhân** hoặc **nhãn sai**, không phải "model không tổng quát". Hệ quả: gộp 1482 cửa sổ làm một con số FPR **thổi phồng độ chính xác của ước lượng**; cần báo cáo **khoảng tin cậy theo patient** (cluster bootstrap trên ~22 patient), không phải trên 1482 cửa sổ.

**B5c. Thí nghiệm tích cực bị bỏ sót trong mọi bản tài liệu:** `Train_last/DOMAIN_SHORTCUT_FINDING.txt` — 18/18 cửa sổ phòng thu bằng điện thoại (không ho) → Normal, Cough ≤ 6%. Tức là giả thuyết "mô hình nhận dấu vân mic điện thoại" **đã bị bác bỏ**. Kết quả này **không có** trong gói review, không có trong `VAN_DE_TON_DONG_VA_KHO_KHAN.md` của tôi, không có trong bản rà soát. Đây là kết quả dương tính hiếm hoi — báo cáo NCKH **nên** đưa vào.

### B6. DSP: vấn đề **hẹp hơn** cả hai bản đánh giá. Đính chính **hai** kết luận sai (1 của tôi, 1 của bản rà soát)

Đọc từng bước:

| Bước | Python (`dsp_utils.py` / `train_v9_clean.py`) | C++ (`ai_dsp.h`) | Kết luận |
|---|---|---|---|
| Chuẩn hóa biên độ | `librosa.util.normalize` (÷ max) | `ai_peak_normalize` (÷ max) | **khớp** |
| Bandpass 100–2000 bậc 5 SOS | **`sosfilt`** (một chiều, zero init) — `dsp_utils.py:39` | DF-II-T một chiều, reset state | **khớp về nguyên lý** |
| Pre-emphasis 0.97 | `np.append(x[0], x[1:]-0.97x[:-1])`, vô trạng thái | `ai_pre_emphasis`, `prev=x[0]`, vô trạng thái | **khớp** |
| Hann window | librosa `hann` (periodic, `sym=False`) | `0.5-0.5cos(2πn/N)` | **khớp** |
| dB | `power_to_db(ref=np.max, top_db=80)` → [−80,0] | `10log10(e) − 10log10(peak)`, sàn −80 | **khớp** |
| Chuẩn hóa [0,1] | `(db+80)/80` | `(mel − (−80))/80` | **khớp** |

**Sai của tôi:** tôi nói "Python dùng `sosfiltfilt` zero-phase" → **sai**, đó là `sosfilt`. **Sai của bản rà soát:** bác bỏ lập luận peak-normalize là bác bỏ đúng, nhưng lại loại luôn khả năng lệch ở tầng lọc. Cả hai chúng tôi đều chỉ ra "chỗ không phải nguồn gốc".

Nguồn lệch **còn lại** (chưa đo, là việc của bước 3, phạm vi hẹp):
1. **Padding/đặt khung STFT**: Python `librosa.feature.melspectrogram` (mặc định `center=True`, pad **reflect**); C++ pad **zeros** `AI_PAD` mẫu. Số khung `1+80000//625=129` khớp, nhưng **khung 0 và khung 128** lệch pha.
2. **fmin của mel filterbank**: Python `fmin=100, fmax=2000`. C++ phải xác nhận `ai_mel` dùng cùng fmin/fmax và cùng area-norm Slaney.
3. **Thứ tự trục**: C++ `tin_f[_i*129+_f]` (mels-major). Phải đối chiếu notebook Colab có `.T` trên `mel` trước khi astype hay không — `train_v9_clean.py` gốc **không** có `.T`.

Vì vậy **golden test của bản rà soát rất đúng**, nhưng phải so **theo từng tầng** (sau bandpass / pre-emph / STFT / mel / dB), không phải so tensor cuối. So tensor cuối sẽ báo "fail" mà không biết vì sao.

### B7. Replay 40 clip: điều kiện đã thỏa **hơn** bản rà soát nghĩ, nhưng có rủi ro cụ thể mà cả hai bỏ qua

- `manifest.csv`: **40 clip từ 40 patient khác nhau**, mỗi patient 1 clip → **không cần** "chia replay theo patient".
- Patient 110 và 151 đều có clip trong replay, và **cả hai đều không nên dùng**: p110 ở train (model đã thấy), p151 nhãn nghi sai → script `bin/replay_board.py` đã tự loại.
- **Rủi ro VAD/quality gate bị bỏ sót:** `rms_band` biến thiên **40 lần** (0.005 → 0.202). Clip `00_pat103` có rms 0.005 — **dưới** `AI_Q_MIN_RMS=0.006` và **dưới** `AI_VAD_THRESH=0.02`. Khi phát qua loa, RMS tại mic còn thấp hơn → **có khả năng board trả `BAD_AUDIO` hoặc không trigger VAD**. Báo cáo "recall thấp" mà không tách **"không tới AI"** khỏi **"AI bỏ sót"** là **cố tình che mất một lỗi khác**. Script đã tách 2 cột này.

---

## C. Điểm mà cả bản rà soát và file tôi viết trước đều bỏ qua

| # | Bỏ qua | Tại sao quan trọng |
|---|---|---|
| C1 | **Ngưỡng đã đổi 04/11** (0.3400/0.4650) | Mọi bảng số liệu v9 trong tài liệu dùng ngưỡng cũ → không mô tả firmware thực |
| C2 | **`DOMAIN_SHORTCUT_FINDING.txt`** — shortcut đã bị bác bỏ | Kết quả dương tính hiếm hoi bị bỏ khỏi báo cáo |
| C3 | **Ba bản `ai_config.h` chứa ba bộ chân lý** | Gốc của B1/B3 |
| C4 | **`rms_band` biến thiên 40×** trong replay | Trộn "không tới AI" vào "recall" |
| C5 | **VAD và quality gate là hai cửa khác nhau** | `AI_VAD_THRESH=0.02` = trigger MONITOR; `AI_Q_MIN_RMS=0.006` = gate trong `ai_process_pcm16`. Không phải mâu thuẫn; tài liệu v9 (`00_PROMPT`) trình bày như một giá trị mâu thuẫn. |
| C6 | **Số cửa sổ board test lệch**: `v9_metrics.json` 69, comment 04/11 ghi 70, `dataset_split` 69 | Cùng gốc B1 |
| C7 | **FP tập trung theo bệnh nhân** (B5b) | Đổi hẳn cách diễn giải `ICBHI FPR 27.6%`: đây là lỗi 5–15 case, không phải 1482 case độc lập |
| C8 | **`p110` ở train (165 Normal + 15 Wheeze), `p151` ở test** | Xác định được hướng tác động: p110 gây **missing**, p151 gây **FP** |

---

## D. Thứ tự thực hiện sửa lại (thay cho lộ trình 6 tuần của bản rà soát)

| Bước | Việc | Thời gian | Điều kiện xong |
|---|---|---|---|
| 1 | Viết `model_manifest.json` + `RELEASE_LOCK.md`; chọn **ngưỡng 0.340/0.465** làm chân lý; đánh dấu file 00–05 + `Final_Project_NCKH/AI_Model` là **DEPRECATED**. Bắt `main.ino` in thêm `threshold_fit_date` + SHA-256 model lúc boot | 1 buổi | Boot log có `model_sha256`, `platt`, `T_ALERT/T_CONFIRM`, `fit_date`; ba bản config có nhãn CLEAN/DEPRECATED |
| 2 | Sửa `ai_tflm_run_float` → trả `Invoke() == kTfLiteOk`; thêm `AI_EV_INFER_FAIL`; **không** để 1/3 đi vào median | 30 phút | Rút cứng mảng model IO → log `INFER_FAIL`, median vẫn rỗng |
| 3 | **Golden DSP theo tầng** (bandpass / pre-emph / STFT / mel / dB / tensor). So bằng `dump_parity.py` sẵn có | 1–2 ngày | Bảng sai khác 6 tầng; chỉ sửa tầng có sai khác |
| 4 | `bin/replay_board.py` trên board, D=20/50/100 cm, tách `q` | 1 ngày | Bảng 38 dòng × 3 khoảng cách; "không tới AI" tách khỏi "AI bỏ sót" |
| 5 | Phân tích FP **theo patient** (đã có phương pháp ở `bin/replay_v9_metrics.py`): cluster bootstrap ICD95 | 1 ngày | Báo cáo FPR **kèm khoảng tin cậy patient**, không chỉ điểm |
| 6 | Audit annotation p151 + 5 patient FP nặng (p104, p185, p157, p136, p177) **mù** | 2–3 ngày | Danh sách "chắc sai/không chắc/đúng" được chuyên gia nhãn, không dùng dự đoán AI |
| 7 | **Chỉ khi 3–6 xong** mới động vào DSP / hard negatives / QAT | — | — |

Lý do đảo bước 3 lên trước 4, bước 5 lên trước 6: **không thể kết luận "domain shift" từ một pipeline chưa parity và một số FPR gộp patient**. Số FPR gộp patient tự nó là số sai.

---

## E. Những điều tôi đã làm sai ở file trước (rút lại / sửa)

1. "peak-normalize trước bandpass khiến tim lọt qua" — **sai**. Nhân hệ số trước lọc tuyến tính không đổi độ suy giảm bộ lọc. **Rút lại.**
2. "Python dùng `sosfiltfilt` zero-phase" — **sai** (`dsp_utils.py:39` là `sosfilt`). **Rút lại.**
3. "Lỗi nhãn p110/p151 chưa xác định train hay test" — **giờ xác định được**: p110 ở **train**, p151 ở **test**. Sửa: "p110 ở train gây **missing wheeze**; p151 ở test gây **FP**; chưa loại trước khi audit mù."
4. "0/325 chứng minh model kẹt ở nhánh Normal/Cough" — **vẫn là giả thuyết**. Kiểm bằng `replay_board.py` bước 4.
5. "ECE tăng 2.7 lần thì ngưỡng lệch 2.7 lần" — **sai toán**. **Rút lại.**
6. Bỏ sót `DOMAIN_SHORTCUT_FINDING.txt`. **Bổ sung.**
7. Trích `recall 0.7051` cho v9 test như con số hiện hành — **đúng nhưng hết hiệu lực**; số hiện hành là **0.5969 @0.4650**.
8. Hai con số trong comment `ai_config.h` 04/11 (`recall 0.761 / FPR 0.083`) **không tái lập được**; chốt số công bố là **0.597 / 0.165**, hoặc tìm lại quy trình sinh ra 0.761/0.083 trước khi ghi vào báo cáo.
