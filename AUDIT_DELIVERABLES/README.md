# AUDIT_DELIVERABLES — Bộ bàn giao kiểm toán Asthma AIoT

**Ngày kiểm toán:** 2026-11-06 · **Phạm vi:** mã nguồn, dữ liệu, mô hình, firmware, tài liệu báo cáo
**Mã được kiểm:** `git 9efdca7` (`feat/model-v8-wheeze`) + working tree · **Model:** `asthma_v9_f32.tflite` sha256 `b6da6ff7…`

> Nguyên mẫu nghiên cứu hỗ trợ phân tích âm thanh hô hấp. Không chẩn đoán, không dự báo cơn hen,
> không thay thế bác sĩ.

---

## Đọc theo thứ tự này

| Bước | File | Dùng để |
|---|---|---|
| 1 | **`FINAL_SUMMARY.md`** | Kết luận trong 1 trang: số tin được, số phải bỏ, 10 rủi ro, lộ trình 1/2/4 tuần |
| 2 | `report/BAO_CAO_NCKH_CHINH.md` | Báo cáo khoa học đầy đủ (canonical, dùng để nộp) |
| 3 | `report/THAY_DOI_SO_VOI_BAO_CAO_CU.md` | Sửa gì trong tài liệu cũ, số nào thay bằng số nào |
| 4 | `audit/metrics_registry.csv` | 30 chỉ số với nguồn, lệnh sinh, trạng thái, KTC |
| 5 | `audit/blockers.md` | Những gì **không thể** kết luận và cách gỡ |
| 6 | `report/PHU_LUC_BANG_CHUNG.md` | Truy vết từng con số → file bằng chứng |

## Cấu trúc

```
AUDIT_DELIVERABLES/
├── README.md                     ← file này
├── FINAL_SUMMARY.md              ← tóm tắt cuối, cổng nghiệm thu G0–G6
├── audit/
│   ├── inventory.csv             danh mục 34 artifact + sha256
│   ├── environment.md            môi trường chạy kiểm toán
│   ├── evidence_index.csv        chỉ mục 30 file bằng chứng + cách sinh
│   ├── issues.csv                24 vấn đề (P0/P1/P2) kèm trạng thái sửa
│   ├── metrics_registry.csv      30 chỉ số M01–M30
│   ├── metrics_audit_summary.md  tóm tắt số liệu + vì sao KTC rộng
│   ├── reconcile_claims.md       40 tuyên bố C-01…C-40 + phán quyết
│   ├── data_lineage.csv          phân bố cửa sổ theo tập/nguồn
│   ├── leakage_report.md         rò rỉ dữ liệu: kết luận + rủi ro còn lại
│   ├── model_identity.md         nhận diện mô hình + ma trận tái lập
│   ├── domain_shift_report.md    dịch chuyển miền ICBHI ↔ board
│   ├── calibration_report.md     hiệu chuẩn + bảng reliability
│   ├── baselines.md              so sánh với baseline tối giản
│   ├── missing_data_plan.md      dữ liệu còn thiếu + thứ tự ưu tiên
│   ├── dsp_parity.md             đối chiếu DSP firmware ↔ huấn luyện (2 phép kiểm)
│   ├── firmware_review.md        soát firmware, 6 phát hiện P0 về logic
│   ├── latency_memory.md         độ trễ/bộ nhớ: cái gì đo được, cái gì BLOCKED
│   ├── board_test_protocol.md    giao thức chạy trên board (bảng kết quả để trống)
│   ├── end_to_end_acceptance.md  nghiệm thu đầu-cuối theo 5 tầng bằng chứng
│   ├── defense_qa.md             22 câu hỏi phản biện + câu trả lời 30 giây + xếp loại
│   ├── patch_log.md              8 bản sửa (before/after) + danh sách "không sửa, có lý do"
│   ├── blockers.md               B1–B10
│   ├── commands_run.md           mọi lệnh đã chạy + lệnh KHÔNG chạy được
│   └── tests/
│       ├── test_metrics.py           6 test số liệu/KTC/model identity
│       ├── test_audit_scripts.py     12 test script kiểm toán
│       ├── test_controls.py          7 đối chứng âm (chứng minh test có thể FAIL)
│       ├── host_logic_test.c         8 test logic firmware, biên dịch nguồn nguyên văn
│       └── dsp_independent_check.py  40 clip, dùng librosa/dsp_utils thật
├── report/
│   ├── BAO_CAO_NCKH_CHINH.md
│   ├── PHU_LUC_BANG_CHUNG.md
│   └── THAY_DOI_SO_VOI_BAO_CAO_CU.md
├── protocols/
│   ├── THU_AM_WHEEZE_THUC.md         thu wheeze thật có xác nhận lâm sàng
│   ├── TEST_GIONG_NOI_TV_NHIEU.md    thử giọng nói/tiếng ồn tiếng Việt
│   ├── TEST_REPLAY_QUA_LOA.md        replay qua loa (đã chạy, kết quả âm)
│   └── TEST_BOARD_END_TO_END.md      chạy trên board thật
└── evidence/                     bằng chứng thô (JSON/log/npz/diff) — 30 file + before_fix/
```

## Cách chạy lại toàn bộ bằng chứng

```bash
cd /home/nht/Downloads/AI_Train
PY=/home/nht/.venv-ai/bin/python

# 0. Phía dự án trước tiên (nếu không sẽ không có evidence/threshold_fit.json)
$PY bin/fit_thresholds.py

# 1. Số liệu mô hình (dùng features.npz có sẵn)
$PY bin/audit/probs.py                       # → evidence/probs.npz (11 803 cửa sổ)
$PY bin/replay_v9_metrics.py                 # → bin/replay_v9_metrics.json
$PY bin/fpr_patient_ci.py                    # → bin/fpr_patient_ci.json
$PY bin/firmware_equiv_metrics.py            # → bin/firmware_equiv_metrics.json
$PY bin/audit/calibration.py                 # → evidence/calibration_v9.json
$PY bin/audit/baselines.py                   # → evidence/baselines.json
$PY bin/audit/head_correlation.py            # → evidence/head_correlation.json
$PY bin/audit/fpr_by_recording.py            # → evidence/fpr_by_recording.json
$PY bin/audit/calib2_check.py                # → evidence/calib2_check.json (bộ hiệu chuẩn tai nghe)
$PY bin/audit/offline_vs_board.py            # → evidence/offline_vs_board.json

# 2. DSP (hai phép kiểm độc lập)
bash tools/dsp_parity/run_all.sh replay_clips        # → evidence/dsp_parity_run.log
$PY AUDIT_DELIVERABLES/audit/tests/dsp_independent_check.py

# 3. Dữ liệu / độ tươi của artifact
$PY bin/audit/leakage_check.py
$PY bin/audit/data_lineage.py && $PY bin/audit/make_inventory_csv.py
$PY bin/audit/model_header.py
$PY bin/audit/mtime_crosscheck.py

# 4. Test
$PY AUDIT_DELIVERABLES/audit/tests/test_metrics.py
$PY AUDIT_DELIVERABLES/audit/tests/test_audit_scripts.py
$PY AUDIT_DELIVERABLES/audit/tests/test_controls.py
gcc -O1 -I Final_Project_NCKH/Patient_Node/main -I Train_last/esp32_headers \
    -o /tmp/host_logic_test AUDIT_DELIVERABLES/audit/tests/host_logic_test.c -lm && /tmp/host_logic_test

# 5. Chỉ mục bằng chứng + kiểm registry
$PY bin/audit/evidence_index.py && $PY bin/audit/make_metrics_registry.py
```

## Mã đã bị sửa trong đợt kiểm toán (không phải mã firmware)

| File | Loại sửa | Bản sao trước sửa |
|---|---|---|
| `bin/fpr_patient_ci.py` | **P0** — ước lượng tỉ số theo cụm thay cho tỉ lệ được đánh dấu | `evidence/before_fix/fpr_patient_ci.py` |
| `bin/replay_board.py` | **P1** — chờ hết cooldown giữa các clip | `evidence/before_fix/replay_board.py` |
| `bin/audit_crosscheck.py` | **P0** — từ chối kết luận khi chưa đủ câu trả lời nghe | — |
| `bin/firmware_equiv_metrics.py` | mới | — |
| `bin/fit_thresholds.py` | mới | — |
| `bin/audit/{probs,calibration,baselines,head_correlation,fpr_by_recording,offline_vs_board,inband_energy,cooldown_sim,leakage_check,data_lineage,inventory,make_inventory_csv,evidence_index,model_header,mtime_crosscheck,replay_board_summary,make_metrics_registry}.py` | mới (công cụ kiểm toán, chỉ đọc dữ liệu) | — |

**Firmware KHÔNG bị sửa bởi đợt kiểm toán này.** Bản sửa `ai_dsp.h` (AI_PAD 512 → 0 + frame buffer)
là của nhóm phát triển, đang nằm ở working tree chưa commit; xem `issues.csv` P1-07.

## Trạng thái tổng hợp

| Hạng mục | Trạng thái |
|---|---|
| Số liệu mô hình trên `features.npz` | **PASS** — tái lập từng chữ số |
| DSP firmware ↔ huấn luyện | **PASS** — 40/40, kiểm bằng thư viện độc lập ≤ 0.25 dB |
| Rò rỉ dữ liệu | **PASS** — giao tập = ∅ |
| Logic ra quyết định firmware (trên host) | **PASS (có cảnh báo)** — 8/8 test chạy, nhưng debounce vô hiệu |
| Nguyên mẫu đầu-cuối (mic → cảnh báo) | **FAIL** — replay qua loa 0/38 dù offline 31/38 |
| Recall wheeze trên thiết bị | **NOT MEASURED** |
| Build / độ trễ / arena trên board | **BLOCKED** |
| Thử nhiễu & giọng nói | **NOT RUN** |

## Gợi ý commit (không thực hiện tự động)

Đợt kiểm toán **không commit gì** — mọi thay đổi nằm trong working tree để nhóm phát triển rà lại.
Nếu muốn tách bạch, có thể commit theo hai nhóm:

1. **Mã sửa lỗi có bằng chứng**: `bin/fpr_patient_ci.py`, `bin/replay_board.py`,
   `bin/audit_crosscheck.py`, `bin/firmware_equiv_metrics.py`, `bin/fit_thresholds.py`,
   `bin/audit/*.py` (công cụ kiểm toán, chỉ đọc).
2. **Bộ bàn giao**: `AUDIT_DELIVERABLES/` (kèm `AUDIT_DELIVERABLES/evidence/firmware_working_tree.diff`
   làm dấu vết của bản sửa firmware **chưa commit** — bản đó do nhóm phát triển quyết định commit riêng).
