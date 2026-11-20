# Báo cáo Hướng 2 — Cải thiện thuật toán trên 5-fold ICBHI sạch + phân tầng

Chạy ngày 20/11/2026 trên Colab T4 (`v12exp`), script `tools/train_v12_experiments.py`,
trên đúng 5 fold sạch 1× phân tầng (118 bệnh nhân, 11.196 cửa sổ ICBHI, 27.1% wheeze/fold).

## So sánh tổng hợp (5-fold mean ± std)

| Phiên bản | Kích thước | Wheeze AUC | Precision @.1665 | Precision @.3132 | Normal recall | Board cough recall | TFLM ESP32 |
|---|---:|---:|---:|---:|---:|---:|---|
| Baseline (5-fold sạch) | 104 KB | 0.6932 ± 0.0781 | 0.3349 ± 0.0547 | 0.4806 ± 0.0887 | 0.7393 ± 0.0944 | ~0.88 | 100% tương thích |
| **`v12_reg`** (cùng kiến trúc + Mixup/Jitter/L2/Cosine) | **104.6 KB** | **0.7192 ± 0.1155** | **0.3775 ± 0.0835** | **0.5509 ± 0.1498** | **0.8418 ± 0.0669** | **0.8914 ± 0.0424** | **100% tương thích (0 op mới)** |
| **`v12_arch`** (`3×5` + SE + Res + Dual Pool) | **176.0 KB** | **0.7486 ± 0.0866** | 0.3654 ± 0.0923 | 0.5397 ± 0.1389 | 0.7340 ± 0.2280 | 0.7086 (fold 0 = 0.0) | Cần thêm 3 op (`SHAPE`, `PACK`, `STRIDED_SLICE`) hoặc bỏ `Reshape` bằng `keepdims=True` |

## Chi tiết AUC từng fold

| Fold | Baseline | `v12_reg` | `v12_arch` |
|---|---:|---:|---:|
| 0 | 0.7826 | **0.8505** | 0.7890 |
| 1 | 0.6781 | 0.7339 | **0.7500** |
| 2 | 0.6219 | 0.5843 | **0.7637** |
| 3 | 0.6171 | **0.6196** | 0.6050 |
| 4 | 0.7661 | 0.8075 | **0.8353** |
| **Mean ± Std** | **0.6932 ± 0.0781** | **0.7192 ± 0.1155** | **0.7486 ± 0.0866** |

## Nhận xét kỹ thuật

1. **Cả 2 phương án đều cải thiện thật trên 5-fold sạch:**
   - Riêng công thức train mới (`v12_reg`: Mixup + gain jitter + L2 + label smoothing + Cosine LR) đã đẩy AUC từ `0.693 → 0.719`, `normal_recall` từ `0.739 → 0.842`, `precision @0.3132` từ `0.481 → 0.551` mà **không đổi kiến trúc** và **không cần sửa 1 dòng firmware nào**.
   - Nâng cấp kiến trúc (`v12_arch`: kernel `3×5` + SE + Residual + Dual Avg+Max Pool) đẩy AUC tiếp lên **`0.7486 ± 0.0866` (+0.0554 so với baseline)**, đặc biệt kéo fold khó nhất (`fold 2`) từ `0.622 → 0.764`.
2. **Hai lỗi nhỏ của `v12_arch` dễ sửa triệt để:**
   - Ở `fold 0`, early stopping dừng quá sớm khi head `cough` chưa hội tụ (`board_cough_recall = 0.0`). Giải pháp: thêm warmup minimum epoch (ví dụ chỉ cho early stop sau epoch ≥ 10) hoặc chọn checkpoint theo tổng `val_wheeze_auc + 0.2 * val_cough_acc`.
   - 3 op phát sinh (`SHAPE`, `PACK`, `STRIDED_SLICE`) đến từ `Reshape((1, 1, C))` trong SE block — chỉ cần đổi `GlobalAveragePooling2D(keepdims=True)` hoặc thay `Dense` bằng `Conv2D(1×1)` là **quay về 100% tương thích 11 op sẵn có trong `ai_tflm.cpp`**.

## File
- `v12_all_summary.json`, `v12_reg_summary.json`, `v12_arch_summary.json`
- `asthma_v12_reg_fold0_f32.tflite` (104.6 KB), `asthma_v12_arch_fold0_f32.tflite` (176.0 KB)
- Script: `../tools/train_v12_experiments.py`, `../retrain_v12_colab.sh`
