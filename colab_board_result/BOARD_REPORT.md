# A/B `V10_BOARD_REPEAT` — 2 vs 8

Chạy 19/11/2026 trên Colab T4 (`boardab`), script `retrain_board_ab.sh`.
Cùng tarball `retrain_ab.tar.gz`, cùng seed 42, cùng bỏ SPRsound
(`V11_DROP_SPR=1`), 40 epoch / patience 8. Chỉ khác `V10_BOARD_REPEAT`.

| Nhánh | Tag | `V10_BOARD_REPEAT` |
|---|---|---|
| A | `br2same` | 2 (baseline, trùng cấu hình v11same) |
| B | `br8same` | 8 (v9 từng dùng) |

## Cùng split

```
SPLIT_HASH br2same 795886c19817c241 n_patient=24 n_sample=2028
SPLIT_HASH br8same 795886c19817c241 n_patient=24 n_sample=2028
```

Trùng cả hash của đợt A/B SPRsound trước → mọi kết quả so sánh được trực tiếp.

## Kết quả test

| Chỉ số | repeat 2 | repeat 8 | Δ |
|---|---|---|---|
| ICBHI wheeze AUC | 0.6461 | 0.5606 | **−0.0855** |
| ICBHI wheeze recall | 0.2454 | 0.1648 | −0.0806 |
| ICBHI precision @T0.3132 | 0.3252 | 0.2024 | −0.1228 |
| ICBHI normal recall | 0.9162 | 0.8929 | −0.0233 |
| board normal recall | 0.7353 | 0.6765 | −0.0588 |
| board cough recall | 0.8857 | 0.8857 | 0 |
| CoughVID cough recall | 0.8889 | 0.9394 | +0.0505 |

Platt: repeat2 `[0.6322, −0.8023]`, repeat8 `[2.0468, −0.3141]` (dốc hơn nhiều).

## Kết luận

**Giả thuyết bị bác bỏ.** Tăng trọng số board lên 8 không những không cải
thiện `board normal_recall` mà còn làm nó tệ hơn (0.735 → 0.677), đồng thời
kéo AUC ICBHI giảm mạnh (0.646 → 0.561). Mô hình quá khớp board và mất khả
năng tổng quát trên bệnh viện. Chỉ có CoughVID cough recall tăng nhẹ.

→ **Giữ `V10_BOARD_REPEAT=2`.** Vấn đề board không giải quyết được bằng cách
cho board thêm trọng số; cần dữ liệu board đa dạng hơn (đặc biệt là wheeze
phát lại qua thiết bị — xem `replay_clips/`, `phone_test/`) hoặc chuẩn hoá
miền thiết bị, không phải lặp mẫu cũ nhiều lần.

## File

- `br2same_metrics.json`, `br8same_metrics.json`, 2 tflite, `split_hash.txt`
- Script: `../retrain_board_ab.sh`, so sánh: `../bin/compare_ab_metrics.py A.json B.json "repeat2" "repeat8"`
