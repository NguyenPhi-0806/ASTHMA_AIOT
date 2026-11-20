# A/B `V11_NOISE_ICBHI` — bật (1) vs tắt (0) trộn nhiễu board trên ICBHI

Chạy ngày 19–20/11/2026 trên Colab T4 (`noisekf2`), cùng split `795886c19817c241`
(24 bệnh nhân / 2.028 mẫu test ICBHI), cùng `V11_DROP_SPR=1`, `V10_BOARD_REPEAT=2`,
seed 42, 40 epoch / patience 8.

- **Arm A (`noise1` = `v11same`):** `V11_NOISE_ICBHI=1` (14.232 cửa sổ train ICBHI = 7.116 sạch + 7.116 trộn nhiễu board SNR 5–20 dB).
- **Arm B (`noise0`):** `V11_NOISE_ICBHI=0` (7.116 cửa sổ train ICBHI sạch 1×, khớp cách build v9/v10 cũ).

## Kết quả test ICBHI

| Chỉ số | `noise1` (có trộn nhiễu) | `noise0` (sạch 1×) | Δ (`noise0 − noise1`) |
|---|---|---|---|
| Wheeze AUC | 0.6461 | 0.6432 | −0.0029 |
| Recall @T0.1665 | 0.4359 | 0.5201 | +0.0842 |
| Precision @T0.1665 | 0.2164 | 0.1972 | −0.0192 |
| Recall @T0.3132 | 0.2454 | 0.2161 | −0.0293 |
| Precision @T0.3132 | 0.3252 | 0.1715 | −0.1537 |
| Wheeze recall (softmax) | 0.2454 | 0.1245 | −0.1209 |
| Normal recall | 0.9162 | 0.9487 | +0.0325 |
| Head mismatch | 8 | 249 | +241 |
| Board normal recall | 0.7353 | 0.7059 | −0.0294 |
| Board false wheeze (`n_flag @T0.1665`) | 4 | 0 | −4 |

## Kết luận

**Giả thuyết bị bác bỏ.** Tắt trộn nhiễu board trên ICBHI **không kéo AUC lên**
(`0.6461` vs `0.6432`), thậm chí làm giảm `wheeze_recall` của head softmax và
tăng lệch 2 head (`head_mismatch` 8 → 249). Cú chênh AUC giữa v9 (`0.785`) và
v11 (`0.646`) **không phải do `noise_pool`**, mà là do **phương sai giữa các
split bệnh nhân** (xem `../colab_kfold_clean_result/KFOLD_CLEAN_REPORT.md`).
