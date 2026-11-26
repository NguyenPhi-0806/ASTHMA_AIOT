# DANH MỤC VẤN ĐỀ & KHÓ KHĂN TỒN ĐỌNG — Đề tài NCKH Asthma AIoT (ESP32-S3 + INMP441)

> Ngày lập: 2026-11-05
> Phạm vi: rà soát từ `AI_REVIEW_PACKAGE_ASTHMA_AI/` (01–05), `audit_context.md`, `trainV10/v10_metrics.json`, `metrics/v9_metrics.json`, `replay_clips/manifest.csv`, `03_KET_QUA_KIEM_CHUNG_VA_V10.md`, `README.md`.
> Mục đích: liệt kê **toàn bộ** vấn đề đang gặp phải để làm cơ sở chọn hướng xử lý và viết phần Giới hạn / Hướng phát triển của báo cáo.
> Quy ước mức độ: 🔴 **Chặn** (không có nó thì kết luận đề tài không đứng vững) · 🟠 **Cao** (thành tích bị nghi ngờ, phải xử lý trước khi bảo vệ) · 🟡 **Trung bình** (cần ghi nhận / sửa khi có thời gian) · ⚪ **Hành chính / tài liệu**.

---

## 0. TÓM TẮT MỘT TRANG (đọc trước khi vào chi tiết)

Đề tài có **ba lỗ hổng chặn**, mọi lỗi khác đều quy về chúng:

| # | Lỗ hổng chặn | Hậu quả nếu không xử lý |
|---|---|---|
| **A** | **Không có một mẫu wheeze thật nào thu bằng INMP441** (0/325 file board là normal+cough) | Mọi chỉ số wheeze trên board đều là *không đo được*. 0/325 báo nhầm chỉ chứng minh "model đã bị kẹt ở nhánh Normal/Cough trên mic này", không chứng minh độ nhạy. |
| **B** | **Wheeze + Normal đến từ ICBHI (ống nghe), Cough chỉ có từ board/điện thoại → miền và nhãn trùng nhau 100%** | Mô hình có thể và **đã có dấu hiệu** học "chữ ký thiết bị" thay vì bệnh lý. ICBHI normal bị báo wheeze 27.6%, SPRSound AUC 0.552, Cough recall 99–100% ("quá đẹp"). |
| **C** | **Tiếng nói người kích hoạt wheeze ~87.4%** | Sản phẩm dùng tại nhà gần như không dùng được: người nói chuyện → cảnh báo hen. Chưa đo lại trên v9 bằng giọng thật. |

Mọi kết quả đang làm điểm mạnh của đề tài đều **phụ thuộc vào 3 điểm trên**: `0/325 báo nhầm`, `ICBHI AUC 0.785`, `Wheeze recall 70.5%`. Nếu hội đồng hỏi đúng chỗ, cả ba đều trả lời được nhưng phải kèm giới hạn.

---

## 1. NHÓM VẤN ĐỀ DỮ LIỆU (nguồn gốc của mọi vấn đề khác)

### 1.1. Không có wheeze thật thu bằng INMP441 🔴
- Tập board: 260 file train + 69 cửa sổ test, **chỉ có Normal (244/35) và Cough (294/34), Wheeze = 0** (04_PHAN_TICH section 1.1).
- Hệ quả 1: **không thể đo recall phụ thuộc board**. Trong `v9_metrics.json`, `test_board.recall = 0.0` là *chia cho 0*, không phải "kém".
- Hệ quả 2: kết quả `0/325 báo nhầm` có **rủi ro xác nhận lệch** (confirmation bias): cả hai lớp board đều *không wheeze*, mô hình chỉ cần "không bao giờ bật wheeze trên mic này" là đạt điểm tối đa.
- Hệ quả 3: latency, VAD, debounce, quality gate **chưa từng được thử với input wheeze thật trên board**.

### 1.2. Bất đối xứng miền ↔ nhãn (confounding) 🔴
Ma trận hiện tại:
```
                       Normal      Cough       Wheeze
INMP441 (board)          có         có           KHÔNG
CoughVID (điện thoại)    -          có            -
SPRSound (ống nghe)      có          -           (có, test)
ICBHI (ống nghe)         có         KHÔNG         có
```
→ **Một mic ↔ một nhãn**. ICBHI không có Cough, board không có Wheeze. Bất kỳ classifier nào cũng có thể đạt điểm cao bằng cách phân biệt "ống nghe vs mic MEMS" thay vì "bệnh vs bình thường".

### 1.3. Nhiễu nhãn ICBHI (đã chứng minh nhưng chưa đo) 🟠
- `audit_context.md` §2: bệnh nhân 110/151 nhãn Normal nhưng nghe lại có wheeze rõ ràng, model báo Wheeze 90–99%. File mẫu `Train_last/audit_wavs_patient110/` (8 file).
- **Nhiễm cả train lẫn test** → recall ICBHI 70.5% và FPR 27.6% **đều bị xê dịch bởi lỗi nhãn**, chưa ai đo độ lớn.
- Trong `replay_clips/manifest.csv` có **cả pat110** (`04_pat110_rec_110_1p1_Al_sc_Meditron_w2-7_w.wav`) → nếu dùng tập replay này để đánh giá thì nhãn wheeze của nó không chắc đúng.

### 1.4. Không có âm thanh tiếng nói tiếng Việt làm hard negative 🔴
- 87.4% là **tiếng nói tổng hợp**; chưa có bộ ghi âm giọng Việt thật (nói chuyện, TV, video, gọi điện) trong môi trường phòng.
- Không có dữ liệu **TV/video/quạt/điều hòa** thật trên board để đánh giá FPR ngoài đời (README chỉ đo nhiễu nền rời rạc).

### 1.5. Dữ liệu ICBHI chỉ có wheeze (và normal); nghèo cặp normal–wheeze trên cùng recording 🟠
- Kết quả là mô hình không học được "cùng một phổi, cùng một ống nghe, khác âm bệnh lý".
- 04_… đếm 409/1482 cửa sổ normal ICBHI bị báo wheeze, trong khi chỉ có ~27.6% cửa sổ bị báo ở T_CONFIRM → sai số này phân tán, **không đều theo bệnh nhân**, nhưng chưa có phân tích theo patient.
- **Chưa kiểm tra cùng file / cùng patient có cảnh báo wheeze trên cửa sổ normal hay không**. Đây là phép thử miễn phí quan trọng với dataset hiện có.

### 1.6. N = 58 (v2.0) / n wheeze nhỏ → khoảng tin cậy rộng; n board test n = 69 (chỉ normal/cough) 🟡
- `audit_context.md` §4: Wheeze test n=58 → KTC 95% của recall ≈ ±13%.
- 04… ghi 1,146 cửa sổ wheeze trên ICBHI test nhưng **đó là cửa sổ, không phải bệnh nhân** (24 patient) → hiệu dụng mẫu nhỏ hơn nhiều.
- Chỉ chia train/val/test **một lần duy nhất** (không k-fold) ở v2.0 → mọi so sánh phiên bản đều phụ thuộc seed.

### 1.7. Chưa có kế hoạch "thu wheeze thật bằng loa phát lại" dù đã có nguyên liệu 🟡
- `replay_clips/`: 40 clip wheeze ICBHI 6 s (manifest rms_band khác nhau từ 0.005 đến ~0.2) — nhưng **chưa có file kết quả replay**, chưa có script phát/chọn mức âm lượng, chưa chia test độc lập trước khi phát.
- Cần ghi rõ: **replay không phải wheeze lâm sàng**, chỉ là “wheeze qua kênh mic”. Báo cáo cần tách độ nhạy ở *hai* nhánh này.

---

## 2. NHÓM VẤN ĐỀ MÔ HÌNH & ĐÁNH GIÁ

### 2.1. Domain shift là nguyên nhân chính, và thử nghiệm xác nhận nó *không* sửa được bằng hyperparameter 🟠
- 5 cấu hình v10 đều kém hơn v9, dao động 0.745 → 0.613 → 0.435 → 0.000 khi chỉ đổi một tham số.
- Kết luận trong `03_…` là đúng, **nhưng** nó **chưa chứng minh được** wheeze là thứ model dùng: cần thí nghiệm "tiêm wheeze ICBHI vào nhiễu có signature của board" để tách rời.
- Tham số 8 kHz của SPRSound **không phải giải thích có lý**: pipeline đã lọc 100–2000 Hz, nên năng lượng > 4 kHz (khi resample) gần như bằng 0. Thủ phạm nhiều khả năng là **tiếng tim < 100 Hz + AGC/vang**. Cần ghi đúng nguyên nhân, không ghi "8 kHz" (nhận xét này cũng giống ChatGPT đã nói và tôi đã kiểm tra lại bằng dữ liệu).

### 2.2. 27.6% false positive trên ICBHI normal và 41–59% trên SPRSound 🟠
- Hai con số khác nhau **rất lớn** giữa 03_ (41%) và 02_ (FPR 59% @ T_ALERT) — đây là **hai định nghĩa khác nhau** (báo *một* cửa sổ vs báo ở ngưỡng cảnh báo). Báo cáo phải nêu rõ điều kiện đo, nếu không hội đồng sẽ hỏi "số nào là thật".

### 2.3. Cough recall 99–100% đáng ngờ 🟠
- `audit_context.md`: "Nghi ngờ chưa chứng minh: Cough 99–100% qua nhiều lần chạy có thể một phần là nhận ra mic điện thoại (Coswara) thay vì tiếng ho".
- Trên board test, `cough_recall = 88.2%` (v9) nhưng chỉ 34 cửa sổ (n=69/2) → KTC 95% rất rộng.
- Trên CoughVID, báo nhầm wheeze trên cough **17%** → cougher không phải "không bao giờ nhầm" trên mic lạ.

### 2.4. Hiệu chuẩn Platt overfit val 🟡
- ECE val 0.028 → test 0.077 (gấp 2.7). 03_ ghi test ECE = 0.0771 nhưng bảng v9_metrics có 0.0262 → **hai nguồn, ba số khác nhau**, cần chốt lại trước khi đưa vào báo cáo.
- Ngưỡng `T_ALERT`/`T_CONFIRM` tính từ Platt trên val; nếu Platt test kém 2.7×, ngưỡng tương đương thực cũng bị lệch 2.7×.

### 2.5. Model float32 quá chậm trên ESP32-S3 🟠
- v9 float32 = 104,124 B, **1.6 s/cửa sổ**, CHECK ≈ 26 s (đo theo 00_PROMPT). Yêu cầu < 2 s/cửa sổ khi thu 5 s thì **không đạt** (1.6 s đã sát, chưa kể DSP ~0.8 s).
- Không có số đo INT8 nào đạt: PTQ sụt 11–17% (38/00_PROMPT; `audit_context` §7 nói rõ thất bại). **QAT chưa làm** với kiến trúc multi-head hiện tại.
- Model v10 (101.7 KB) nhỏ hơn nhưng không được chọn.

### 2.6. Kiến trúc DS-CNN 4-block GAP có “đầu chung” cho 3 lớp và nhánh sigmoid wheeze 🟡
- Nhánh sigmoid `output_wheeze` và softmax lớp 3 có thể học hai không gian khác nhau; ngưỡng firmware dùng `p_wheeze` là **xác suất thô hay xác suất softmax?** 00_PROMPT ghi "p ≥ T" dùng p_cal nhưng v9_metrics dùng ngưỡng trên `wz_cal` — **cần nhất quán** giữa inference, calibration, test.

### 2.7. Không có baseline so sánh 🟡
- Không có MFCC+SVM, không có YAMNet/TFLite-KWS, không có DS-CNN chuẩn. Không có baseline thì không chứng minh được "chuyên biệt cho wheeze" mà bất kỳ hội đồng nào cũng sẽ hỏi.

### 2.8. Không có cross-validation thật cho wheeze 🟡
- KFold_* notebooks có, nhưng **v9 là 1 lần chia**: kết luận phiên bản (v9 vs v10) chỉ là một seed. Mọi so sánh "v9 > v10" hiện chỉ dựa 1 lần chia.

---

## 3. NHÓM VẤN ĐỀ TIỀN XỬ LÝ (DSP)

### 3.1. Global Min-Max [−80, 0] dB là chuẩn hóa tuyệt đối, nhạy với thu âm và thiết bị 🟠
- 04_ đã nêu: chuyển sang **PCEN / instance norm** được đề xuất. Nhưng chưa có thí nghiệm.
- Thực shiện đổi chuẩn hóa **kèm fit lại Platt** — chưa ai làm.

### 3.2. Bandpass 100–2000 Hz không triệt được tiếng tim (SPRSound) và không giải thích được sự sụp đổ 🟠
- 04_ tự thừa nhận "độ dốc bộ lọc không triệt tiêu hết sườn năng lượng khổng lồ" — nhưng không có phép đo độ dốc cần thiết (Butterworth bậc 5 tại 100 Hz giảm ~30 dB tại 50 Hz, tiếng tim 1–30 Hz vẫn lọt qua do **peak-normalize toàn cục trước khi lọc**).
- Chưa có thí nghiệm **high-pass 50–80 Hz hoặc 300 Hz** trước peak-normalize.

### 3.3. C++ chưa parity số học với Python 🟠
- `audit_context.md` §3: `ai_dsp.h` mới smoke-test sine 440 Hz; **chưa chạy parity** với vector Python dù tool `dsp_parity` có sẵn. Nếu C++ và Python lệch > 0.5 dB thì mọi con số offline **không đại diện cho kết quả trên board**.

### 3.4. Peak normalization + Global Min-Max bất biến với mức âm lượng nhưng **phá cấu trúc** khi mất hoàn toàn (silent) 🟡
- `03_…` §9: file có 1 cửa sổ 0.202 > T_ALERT — cần cảnh báo cửa sổ im (đã sửa CHECK bằng median 3).

### 3.5. Feature = 64 mel × 129 frame; 100–2000 Hz nhưng Cough (Coswara) thì 44.1 kHz có AGC, khác hoàn toàn 🟡
- Không có bước **kiểm tra nyquist của đầu vào** trước khi resample (file 44.1 kHz → 16 kHz có aliasing nếu resample kém).

---

## 4. NHÓM VẤN ĐỀ FIRMWARE / THIẾT BỊ BIÊN

### 4.1. TFLM chưa link trên ESP32 (stub) 🟠
- `audit_context.md` §6: `ai_dsp/vad/infer/decision.h` chỉ qua host test g++. **Chưa chạy thật thu → DSP → TFLM trên chip**, chưa đo RAM/arena, chưa đo latency thực.
- 00_PROMPT ghi "1.6 s/cửa sổ" nhưng không rõ đo trên board hay trên host/TFLite Python — **phải ghi rõ nguồn số**.

### 4.2. VAD chưa hiệu chuẩn tại chỗ 🟡
- Ngưỡng VAD 0.03 và quality gate 0.015 được đo **ở một phòng cụ thể**. Đổi phòng/quạt/TV là sai.
- 00_PROMPT: VAD RMS 0.006; README: 0.03; `audit_context`: 0.03 dựa trên nền ~0.01. **Ba nguồn, hai số** → cần chốt.

### 4.3. Ngưỡng phụ thuộc thiết bị/mic và trạng thái pin 🟡
- Không có cơ chế **tự hiệu chỉnh ngưỡng theo phòng** (đề xuất tự định nghĩa ngưỡng theo phân vị nhiễu nền đã có nhưng chưa implement).
- Chưa test trong phòng có người nói chuyện liên tục.

### 4.4. Cooldown 30 s, debounce 2/3, CHECK median 3 cửa sổ 🟡
- Có thể bỏ sót các cơn wheeze **ngắn (< 2.5 s)**. Chưa có thí nghiệm với wheeze ngắn.

### 4.5. Chưa có test E2E (node → gateway → dashboard) 🟡
- `README` có DEV-GW01..03 nhưng chưa có file kết quả kiểm chứng trong gói review. Báo cáo cần có log E2E.

---

## 5. NHÓM VẤN ĐỀ PHƯƠNG PHÁP NGHIÊN CỨU (NCKH)

### 5.1. **Điểm mới chưa được phát biểu rõ** 🔴 (về mặt NCKH)
- AI reviewer của bạn đã nói đúng: "ghép ESP32-S3 + INMP441 + Mel + DS-CNN không phải điểm mới". Repo Foxcy2611 đã có đúng combo này.
- Đề tài chưa có một câu **"Kết quả nào nếu không có đề tài sẽ là ẩn số?"** — nếu không trả lời được thì đó là làm *kỹ thuật*, không phải *nghiên cứu*.

### 5.2. Chưa có RQ — giả thuyết — thí nghiệm — kết luận có kiểm chứng 🟠
- Hiện tài liệu là *báo cáo kỹ thuật*, không phải *báo cáo nghiên cứu*. Cần cấu trúc: RQ1/RQ2/RQ3 (domain shift, speech hard-negative, resource) như 00_PROMPT đã đề xuất. Chưa được tài liệu hóa thành đề cương.

### 5.3. Các con số "0/325", "AUC 0.785", "70.5%" đang **bị dùng mạnh hơn mức bằng chứng cho phép**, tạo *prerogative* cho hội đồng 🟠
- Cần một bảng "Claim ↔ Evidence ↔ Limitation" ở cuối báo cáo.
- Cụ thể:
  - 0/325 báo nhầm → *Trong phòng X, mic Y, miền normal/cough, 1 instance* → **không khái quát**.
  - AUC 0.785 (ICBHI) → *ống nghe, bệnh nhân chưa thấy* → **không phải bài toán board**.
  - Wheeze recall 70.5% (ICBHI test) vs 88% (chat) → **báo cáo phải dùng 70.5%**, không dùng 0.88.

### 5.4. Bản tóm tắt ChatGPT (file text.txt) **không đáng tin về số liệu**
- Bản tóm tắt ghi recall = 0.88 nhiều chỗ nhưng đó là val/in-sample. Không được dẫn lại.
- Bản tóm tắt cũng bỏ **Thách thức 4: QAT/INT8** và chưa ưu tiên speech. Báo cáo phải lấy **dữ liệu gốc** (`metrics/*.json`), không lấy bản tóm tắt chat.

### 5.5. Mục tiêu ngưỡng (≥85% recall, ≥75% precision, AUC ≥0.85) đang như "tiêu chuẩn chấm" 🟡
- Phải diễn đạt thành **giả thuyết** (NH: một pipeline X đạt recall ≥ 85% tại FPR ≤ 10%), không phải "điểm đạt".

### 5.6. Thiếu khung đánh giá "phát hiện bất thường lâm sàng" 🟡
- Chưa có định nghĩa rõ **"một cơn wheeze"** vs **"một cửa sổ wheeze"**, nên mọi so sánh với y văn/game tương đương đều khó.
- Chưa có cơ chế **báo theo episode**: 2/3 cửa sổ là biện pháp tạm.

---

## 6. NHÓM VẤN ĐỀ ĐÁNH ĐỔI & TÀI CHÍNH (thực dụng)

| Vấn đề | Mức |
|---|---|
| Không có wheeze thật trên board **vì đạo đức y sinh** — đề tài không thể sửa bằng kỹ thuật | 🔴 |
| Replay qua loa **không phải wheeze lâm sàng** → nếu làm sẽ không thể gọi là "phát hiện hen trên mic" mà chỉ là "phát hiện wheeze qua mic" | 🟠 |
| Tiếng nói 87% có thể chỉ cần thêm lớp thứ 4 nhưng đó là **đánh đổi**: Normal recall đã 44% khi thêm lớp thứ 4 (v8.2) → mọi lần thêm lớp đều đã từng hỏng | 🟠 |
| Dữ liệu tiếng Việt cần **thu tập speech** (tốn thời gian + lời thu) — chưa có trong lịch | 🟡 |
| Máy đóng gói (Colab T4 + Kaggle key) chạy lại được không, và bản `trainV10/features.npz` 224 MB đang ở máy → cần kiểm tra khả năng tái lập | 🟡 |

---

## 7. BẢNG KHÓ KHĂN ĐẶC BIỆT (câu miêu tả để dễ dùng trong báo cáo)

1. **Không có wheeze thật qua mic thí nghiệm** (nguyên nhân gốc).
2. **Không có tiếng nói thật để làm hard negative** (lỗi 87%).
3. **Không có wheeze short (< 2.5 s)** để kiểm tra debounce/cooldown.
4. **Không có thí nghiệm replay nào được chạy dù có 40 clip sẵn**.
5. **Không có parity C++ ↔ Python** → chưa biết model trên board có giống model trên máy.
6. **Không có kết quả QAT** → INT8 chưa được thử trên multi-head; vẫn float32 1.6 s.
7. **Không có VAD/quality gate refit theo phòng**; chưa thử với người nói chuyện.
8. **Không có baseline** (DS-CNN chuẩn / MFCC+SVM / YAMNet).
9. **Không có k-fold**; so sánh v9 vs v10 chỉ 1 seed.
10. **Không có phân tích theo bệnh nhân trên ICBHI** (409/1482 windows xuất phát ở số patient nào).
11. **Không có đánh giá tác động của nhãn sai ICBHI** (pat110/151).
12. **Không có định nghĩa "wheeze preset" vs "noise"** để tách vai trò trong bài.
13. **Không có paraphrase/đo lại** với wheeze thật ở v9 (98.5% lần đo trước là chưa).
14. **Thiếu kết quả E2E** node → gateway → dashboard; chưa có log.
15. **Tài liệu có nhiều con số mâu thuẫn** (ECE 0.0262 vs 0.0771; VAD 0.006 vs 0.03; SPRSound FPR 41% vs 59%) → phải chốt lại trước khi bảo vệ.
16. **Bản tóm tắt chat sử dụng số in-sample (0.88)** → không đưa vào báo cáo.
17. **README/audit nói "1.6 s" chưa rõ đo trên máy hay board** → cần đo lại trên board.
18. **Chưa có dữ liệu wheeze ở phòng thật, đa vị trí** (dù là replay).
19. **Chưa có dữ liệu bệnh khác (COPD, bronchial)** để đánh giá đặc hiệu — v2.0 thử trên 1211 file Kaggle, BUT nhãn "bệnh" không tương đương "wheeze".
20. **Thiếu đường “giảm tham vọng”**: nếu không làm được wheeze thật thì đề tài có thể đổi thành "phát hiện ho/normal trên board + phát hiện wheeze qua replay" — nhưng chưa được ghi thành phương án dự phòng.

---

## 8. THỨ TỰ ƯU TIÊN ĐỀ XUẤT (đề xuất, không bắt buộc)

| Thứ tự | Việc | Rẻ | Tác động |
|---|---|---|---|
| 1 | **Chạy replay 40 clip**: phát qua loa → INMP441 → v9, đo recall; tách trước clip test theo patient ICBHI (loại pat110). | 1 ngày | Chứng minh model thật sự phản ứng với wheeze trên mic → cứu được tuyên bố "board wheeze". |
| 2 | **Thu ≥ 100 clip tiếng nói tiếng Việt thật** + TV/quạt → đo FPR thật; có thể chỉ thêm vào eval (không cần train lại). | 1 ngày | Xác định 87% có đúng với giọng thật; nếu đúng, chặn được tuyên bố "dùng được tại nhà". |
| 3 | **Chốt lại mọi con số** trong `metrics/` và ghi "Claim–Evidence–Limitation". | nửa ngày | Bảo vệ không bị bắt lỗi số. |
| 4 | **DSP parity C++ ↔ Python** (tool có sẵn) + đo latency thật trên board. | 1 ngày | Chứng minh số offline đại diện cho board. |
| 5 | **Phân tích ICBHI theo patient** (ai là nguồn 409 FPR, loại pat110/151). | nửa ngày | Giải thích FPR 27.6% là nhãn sai hay model sai. |
| 6 | **QAT cho multi-head** (mục đích INT8 giảm 1.6 s → < 0.5 s). | 3–5 ngày | Đáp ứng ràng buộc thời gian thực. |
| 7 | **Viết đề cương RQ1–RQ3** và khung "Claim ↔ Evidence". | 1–2 ngày | Đủ điều kiện là NCKH, không chỉ đồ án. |

---

## 9. ĐIỀU **KHÔNG** NÊN LÀM (tránh autopilot)

- Không thêm SPRSound/CoughVID vào train lần nữa nếu không có thí nghiệm domain-adversarial — v10 đã thử 5 lần và hỏng hơn.
- Không tuyên bố "phát hiện hen suyễn"; chỉ nên viết "phát hiện mẫu âm thanh wheeze/normal/cough gợi ý".
- Không dùng repo Foxcy2611 làm nguồn "đã kiểm chứng" — đó là README của bên khác, không phải kết quả của bạn.
- Không dùng "0/325 báo nhầm" mà không kèm câu "*trong tập không chứa wheeze thật*".
- Không dùng số 0.88 (train/val) cho wheeze test.

---

## 10. FILE THAM CHIẾU

- `AI_REVIEW_PACKAGE_ASTHMA_AI/00_PROMPT_CHO_AI_REVIEWER.md`
- `AI_REVIEW_PACKAGE_ASTHMA_AI/01_TONG_QUAN_DU_AN_VA_KIEN_TRUC.md`
- `AI_REVIEW_PACKAGE_ASTHMA_AI/02_BAO_CAO_RA_SOAT_KET_QUA_v9.md`
- `AI_REVIEW_PACKAGE_ASTHMA_AI/03_KET_QUA_KIEM_CHUNG_VA_V10.md`
- `AI_REVIEW_PACKAGE_ASTHMA_AI/04_PHAN_TICH_MA_TRAN_DU_LIEU.md`
- `AI_REVIEW_PACKAGE_ASTHMA_AI/05_GOI_Y_CAU_HOI_TRONG_TAM.md`
- `AI_REVIEW_PACKAGE_ASTHMA_AI/metrics/v9_metrics.json`, `v10_metrics.json`, `new_room_1103_eval.json`
- `trainV10/v10_metrics.json`, `trainV10/split.json`
- `replay_clips/manifest.csv` (40 clip)
- `audit_context.md`, `README.md`
- `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md`

---

> **Ghi chú cuối:** mục 1.1 (không có wheeze thật trên board) là **vấn đề không thể sửa bằng code**. Giải pháp hợp lý duy nhất là **replay có kiểm soát** (mục 1.7) + **ghi rõ giới hạn**. Mục 1.4 (tiếng nói) là **có thể sửa phủ định (không sửa được nếu không có dữ liệu)**. Mọi mục khác nên xử lý trước khi chốt phiên bản báo cáo.
