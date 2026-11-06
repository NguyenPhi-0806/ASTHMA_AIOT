# Nhận dạng mô hình v9 (model identity)

Ngày kiểm toán: 2026-11-06. Mọi giá trị **đo trực tiếp** trên file trong repo.

## 1. Chuỗi bằng chứng byte-level

| Vật thể | Đường dẫn | Kích thước | SHA-256 (đầy đủ) | MD5 |
|---|---|---|---|---|
| Model TFLite | `trainV9/asthma_v9_f32.tflite` | 104 124 B | `b6da6ff70c4d5fccc0a483a1419f178b29755f57535eb32ac2b5c4e56b2f6d44` | `f666f8603550773a2499d43c53004fde` |
| Mảng C trong firmware | `Train_last/esp32_headers/Asthma_Model.h` | 104 124 B payload | payload **byte-identical** với file .tflite | `77014179bc83d46ef88a9140229c72b8` |
| Header kiểm tra (CRC) | in ra lúc boot | CRC32 = `0xb45f9136` | — | — |

Kiểm chứng: `audit/tests/test_metrics.py::test_model_identity` trích mảng `Asthma_Model[]` từ header
C và so **từng byte** với `asthma_v9_f32.tflite` → trùng hoàn toàn (104 124 B). Firmware đang
chạy **đúng** mô hình được đo offline. Trạng thái: **VERIFIED**.

## 2. Kiến trúc đọc từ file TFLite (ai-edge-litert 2.3.0)

Input: `serving_default_mel_input:0`, shape `[1, 64, 129, 1]`, float32.
Output: `StatefulPartitionedCall_1:1` → `[1,1]` (sigmoid, wheeze) và `StatefulPartitionedCall_1:0`
→ `[1,3]` (softmax: normal / cough / wheeze).

27 toán tử: 4 khối [DepthwiseConv2D, Conv2D, MUL, ADD, MaxPool2D] · Mean · FullyConnected(96→128)
· FullyConnected(128→3) + Softmax · FullyConnected(128→1) + Logistic.

Tham số: **~23 408** hằng số học được (đếm từ tensor của interpreter).
Con số **23 709** trong `BANG_SO_LIEU_CHUAN.md §1` **không tái lập được** bằng phương pháp nào
trong repo → metric M25 = PARTIAL (xem `metrics_audit_summary.md`).

## 3. Tiền xử lý huấn luyện (đọc `tools/train_v9_clean.py`)

`librosa.util.normalize` → lọc butter bậc 5 [100, 2000] Hz (`sosfilt`) → pre-emphasis 0.97 →
mel 64 băng Slaney 100–2000 Hz, n_fft 1024, hop 625, hann → `power_to_db(ref=max, top_db=80)`,
chuẩn hoá về [0,1] bằng `(dB+80)/80`, lưu float16.

Firmware (`ai_dsp.h`) hiện thực **đúng chuỗi này** (kiểm chứng độc lập: sai khác trung bình
1e-4 … 5e-3 dB, xem `dsp_parity.md`). Trạng thái: **VERIFIED**.

## 4. Hiệu chuẩn và ngưỡng (trong `Train_last/esp32_headers/ai_config.h`)

| Tham số | Giá trị | Trạng thái |
|---|---|---|
| `AI_PLATT_A` | 0.7010 | dùng trong firmware; sinh từ val (không có script sinh lại) |
| `AI_PLATT_B` | 0.2379 | như trên |
| `T_ALERT` | 0.3400 | **không tái lập** từ quy tắc ghi trong comment (M30 CONTRADICTED) |
| `T_CONFIRM` | 0.4650 | gần quy tắc precision ≥ 0.70 (0.462–0.464) nhưng không khớp tuyệt đối |

ECE (15 bins): val thô 0.0643 → Platt 0.0254; test Platt 0.0840. **Lưu ý**: giá trị
0.1486 → 0.0262 trong các báo cáo cũ là của **v8.3** (`trainV8.3/calibration_v83.json`), không
phải v9.

## 5. Cảnh báo về bản sao cấu hình

Có **hai** `ai_config.h`:
- `Train_last/esp32_headers/ai_config.h` — bản build thật (được `platformio.ini` trỏ tới), v9,
  Platt 0.7010/0.2379, T 0.3400/0.4650.
- `Final_Project_NCKH/AI_Model/ai_config.h` — **v8.3 cũ** (Platt 0.6587/−1.3435, T 0.1665/0.3132).

Nếu ai đó trỏ include sang bản thứ hai, model sẽ chạy với ngưỡng cũ **mà boot log vẫn in ra
ngưỡng cũ** — tức không có cảnh báo. Đề nghị (P1): xoá hoặc đổi tên bản cũ, hoặc thêm
`#error` nếu `AI_PLATT_A == 0.6587`.

## 6. Khả năng tái lập

| Việc | Tái lập được? |
|---|---|
| Rerun đánh giá trên `features.npz` | **Có** — `bin/replay_v9_metrics.py` cho đúng từng số |
| Tái tạo `features.npz` | **Không** — `context_stems()` và seed dùng `os.urandom`, tham chiếu đường dẫn `/home/nht/...` và dữ liệu SPRSound/CoughVID ngoài repo |
| Tái huấn luyện tflite | **Không** — không có TensorFlow trong môi trường, không có dữ liệu gốc, không có file random seed cố định |
| Xác minh tham số 23 709 | **Không** |

Ba dòng "Không" phải được nêu trong báo cáo (mục khả năng tái lập).
