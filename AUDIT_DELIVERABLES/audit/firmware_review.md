# Duyệt firmware (firmware_review) — Patient Node v3.1

Ngày: 2026-11-06. Phạm vi: `Final_Project_NCKH/Patient_Node/main/*` + `Train_last/esp32_headers/ai_config.h`
+ `platformio.ini`. Phân loại theo pack 04: **STATIC_VERIFIED** (đọc mã, kiểm chứng bằng suy luận
chặt), **HOST_TESTED** (biên dịch + chạy unit test trên PC), **BOARD_TESTED** (đo trên thiết bị),
**BLOCKED** (không thể chứng minh trong đợt này).

## 0. Tổng quan phán quyết

| Hạng mục | Kết quả | Bằng chứng |
|---|---|---|
| DSP trên thiết bị khớp pipeline huấn luyện | **HOST_TESTED + VERIFIED độc lập** | 40/40 clip, sai khác mean 2.7e-5…5.6e-3 dB, max ≤ 0.2475 dB, corr 1.000000 |
| Logic quyết định (debounce, cooldown, vote, gate) | **HOST_TESTED** (8/8) | `tests/host_logic_test.c`, `evidence/host_logic_before.log` |
| Mô hình trong firmware = mô hình đã đo | **VERIFIED** | header ↔ .tflite byte-identical, CRC32 `0xb45f9136` |
| Suy luận chạy được trên board | **BLOCKED** (đợt này không có board) | không có log `[AI] EV=` mới; chỉ đọc CSV 2026-11-05 |
| Phát hiện wheeze thật trên board (end-to-end) | **BLOCKED** | board không có mẫu wheeze; replay qua loa 0/76 |
| Bộ nhớ arena 1 400 KB | STATIC_VERIFIED (khai báo) | xem `latency_memory.md` |

## 1. Những gì firmware thực sự làm (theo thứ tự)

`ai_session_run()` (`ai_infer.h`) trên một khung 5 s (80 000 mẫu PCM16):

1. **Cổng chất lượng** `ai_quality_gate()` — chạy trên **tín hiệu thô, trước** chuẩn hoá đỉnh:
   - CLIPPING: ≥ 0.5 % mẫu có |x| ≥ 0.99 → `AI_Q_CLIPPING` (1)
   - TOO_QUIET: max RMS trên các khối 0.5 s < `AI_Q_MIN_RMS` = 0.006 (−44.4 dBFS) → `AI_Q_TOO_QUIET` (2)
   - Nếu khác OK → trả `AI_EV_BAD_AUDIO` (6) **và không chạy DSP/TFLM**.
     ⚠ Trong đường này `last_prob` vẫn là `1/3` khởi tạo ⇒ dòng `PW=0.3333` trong log/CSV **không phải**
     đầu ra mô hình. Đã có dòng `q` để phân biệt nhưng người đọc dễ nhầm.
2. **DSP**: chuẩn hoá đỉnh → lọc band 100–2000 Hz (SOS bậc 5) → pre-emphasis 0.97 → STFT Hann
   periodic n_fft 1024 hop 625 → mel Slaney 64 băng 100–2000 Hz → dB tương đối so với đỉnh của
   chính khung, sàn −80 dB.
3. **TFLM float32**: input [1,64,129,1]; lấy 2 đầu ra: softmax(3) và sigmoid(1).
   `ai_tflm_f32_real()` trộn: `rest = 1 − pw`, `prob = [rest·sm0, rest·sm1, pw]` với
   `pw = sigmoid(0.7010·logit(p_sigmoid) + 0.2379)`.
4. **Quyết định** `ai_decide(p, T_ALERT, T_CONFIRM)`: đẩy `p[2] ≥ T_ALERT` vào vòng 3; đủ 3 và ≥2
   true → `p[2] ≥ T_CONFIRM` ? WHEEZE : SUSPECTED; nếu max(p) < 0.10 → UNCERTAIN; còn lại argmax
   của **vectơ đã trộn**, và nếu argmax là wheeze thì hạ cấp thành SUSPECTED trừ khi ≥ T_CONFIRM.
5. **Cooldown** 30 s cho WHEEZE, 15 s cho SUSPECTED (NORMAL/COUGH không cooldown).

Trong `CHECK` (`app_state.h`): ghi 50 khối × 100 ms = 5 s, rồi gọi `ai_session_run()` **3 lần trên
cùng bộ đệm** với `now_ms` giả lập +31 s / +62 s.

## 2. Phát hiện (kèm mức độ)

### F-P0-A — "3 lần bỏ phiếu" không phải bỏ phiếu độc lập (P1 về mặt mô tả, P0 về mặt công bố)
Ba lần chạy cùng một bộ đệm ⇒ 3 kết quả **giống hệt**. Vai trò duy nhất là "khởi động" vòng
debounce 3 ô. Đo được (T3): `ai_vote3(3,3,3) = 3`. Tài liệu và tên hàm (`ai_vote3`, "3 lần bỏ
phiếu") gây hiểu nhầm rằng có 3 phép đo độc lập. **Phải sửa mô tả** trong báo cáo; mã không sai.
*Chưa sửa mã* vì việc này sẽ thay đổi hành vi quyết định và cần board để đánh giá lại.

### F-P0-B — Debounce 2/3 vô hiệu với wheeze
Có `T_ALERT = 0.34`, `T_CONFIRM = 0.465` và vòng 3 ô với ngưỡng TOÀN BỘ. Một cửa sổ p[2] = 0.80
làm cả 3 ô true ngay lần chạy đầu tiên → WHEEZE ngay (T1). Muốn debounce thật thì phải chạy trên 3
**khung thời gian khác nhau**. Hiện tượng này không thể hiện trên board vì board chưa từng có p
cao (max 0.2593).

### F-P0-C — Hai đầu ra không độc lập
Trên test ICBHI, Pearson(sigmoid, softmax-wheeze) = 0.9993 (`head_correlation.json`). Cơ chế trộn
`rest·sm` còn làm `p_normal/p_cough` phụ thuộc `pw`. Hệ quả: `argmax` thực hiện trên vectơ trộn
cho kết quả **khác** với argmax thuần softmax (normal-recall 0.7368 vs 0.892; M10/M11). Báo cáo cũ
trích 0.892 (thuần softmax) như là hành vi hệ thống — **sai**.

### F-P0-D — Ngưỡng không có nguồn gốc tái lập
Comment trong `ai_config.h` nói `T_ALERT` chọn theo "precision ≥ 0.50 trên val"; `bin/fit_thresholds.py`
áp lại quy tắc đó trên val cho **0.1432**, không phải 0.3400 (M30 = CONTRADICTED).
Với `T_CONFIRM`, quy tắc "precision ≥ 0.70" cho 0.4619 — rất gần 0.4650 nhưng không khớp.

### F-P1-A — Hai bản `ai_config.h`
Bản build: `Train_last/esp32_headers/ai_config.h` (v9). Bản còn sót:
`Final_Project_NCKH/AI_Model/ai_config.h` (v8.3, Platt 0.6587/−1.3435, T 0.1665/0.3132). Nếu trỏ
nhầm include, firmware chạy ngưỡng cũ **và boot log in ngưỡng cũ** nên không ai phát hiện. Đề nghị:
thêm `#error` khi `AI_PLATT_A == 0.6587` hoặc xoá bản cũ. **Chưa sửa** (thay đổi build, cần board
để xác nhận).

### F-P1-B — Cổng chất lượng chạy trước chuẩn hoá đỉnh, VAD là ràng buộc thật
`AI_VAD_THRESH` 0.020 (−34 dBFS) cao hơn `AI_Q_MIN_RMS` 0.006 (−44 dBFS) ⇒ trên thực tế **VAD**
quyết định khung nào được đưa vào AI, không phải cổng chất lượng. Tài liệu mô tả `AI_Q_MIN_RMS` như
"chốt chặn cuối" — không đúng thứ tự.

### F-P1-C — Lỗi cooldown trong `bin/replay_board.py` (ĐÃ SỬA 06/11/2026)
Script gửi lệnh CHECK cho từng clip cách nhau ~0.5 s, trong khi firmware giữ cooldown 30 s. Kết
quả: nếu clip đầu ra WHEEZE thì mọi clip trong 30 s bị ghi `ev=NONE` — recall bị hạ giả. Mô phỏng
(`cooldown_sim.json`): chỉ 8/38 cảnh báo được ghi. Đã sửa: chờ hết cooldown trước clip kế tiếp.
Bằng chứng: `evidence/before_fix/replay_board.py` vs `bin/replay_board.py`.
*(Trong 2 đợt đo đã có 0 sự kiện nên **số liệu cũ không bị ảnh hưởng**; đây là lỗi sẽ cắn nếu
một lần đo tương lai có cảnh báo thật.)*

### F-P2-A — `AI_PAD` / frame buffer đã đổi trong working tree nhưng CHƯA commit
`ai_dsp.h` hiện có `AI_PAD 0` + `ai_frame_buf` (thêm 512 mẫu 0 hai đầu) — đây là bản **đúng**, khớp
`librosa center=True`. Bản này mới chỉ nằm ở working tree; `git HEAD` (9efdca7) vẫn có `AI_PAD 512`
với offset sai. **Rủi ro**: ai clone repo sẽ build bản sai. Đề nghị commit ngay với thông điệp
mô tả `AI_PAD` và coverage của parity.

### F-P2-B — `AI_EV_BAD_AUDIO` vẫn in `PW=0.3333`
Đã fail-loud ở tầng "TFLM không chạy", nhưng khi quality gate chặn thì `last_prob` không được
reset về NaN/0 và được in ra như một xác suất. Đề nghị in `PW=NA` khi q ≠ 0.

## 3. Kiểm thử host (8/8 PASS)

| Test | Kỳ vọng | Kết quả |
|---|---|---|
| T1 một cửa sổ cao | WHEEZE ngay | PASS (chứng minh debounce vô hiệu) |
| T2 cooldown 30 s | sự kiện thứ 2 bị chặn | PASS |
| T3 ai_vote3(3,3,3) | = 3 | PASS |
| T4 thứ tự gate/VAD | VAD ràng buộc (0.02 > 0.006) | PASS |
| T5 trộn Platt-softmax | p=[0.63,0.04,0.30] → NORMAL | PASS |
| T6 q≠OK | EV=6, prob vẫn 1/3 | PASS |
| T7/T8 | như trên | PASS |

Build: `gcc -O1 -I Final_Project_NCKH/Patient_Node/main -I Train_last/esp32_headers tests/host_logic_test.c -lm`
(không sửa một dòng nào trong mã firmware).

## 4. Không xác minh được (BLOCKED)
- Build nguyên firmware (cần ESP32 toolchain / PlatformIO + thư viện TFLM):
  `platformio.ini` khai `sebastianregelmann/tflite-micro`, chưa có trong môi trường này.
- Chạy suy luận trên thiết bị, đo độ trễ và bộ nhớ thực (xem `latency_memory.md`).
- Hành vi khi arena thiếu hoặc khi model lỗi trên phần cứng.
