# Tóm tắt kiểm toán số liệu

Ngày: 2026-11-06 · Model: `asthma_v9_f32.tflite` (104 124 B, sha256 `b6da6ff7…`)
· `metrics_registry.csv`: 30 métric (M01–M30), 17 cột.

## 1. Đếm theo trạng thái

| Trạng thái | Số lượng | Métric |
|---|---|---|
| VERIFIED | 21 | M01–M09, M14, M15, M17–M22, M26–M29 |
| NEW (đo mới trong đợt này) | 3 | M11, M12, M13 (hành vi firmware) |
| PARTIAL | 2 | M10 (0.892 chỉ cho softmax thuần), M25 (23 709 → ~23 408) |
| UNVERIFIED | 1 | M24 (3.133 dB "trước sửa") |
| CONTRADICTED | 2 | M23 (12 khung bị cắt), M30 (quy tắc ngưỡng) |
| NOT MEASURED | 1 | M16 (recall wheeze trên board) |

## 2. Danh sách tái lập (chạy lại được ngay)

```bash
cd /home/nht/Downloads/AI_Train
/home/nht/.venv-ai/bin/python bin/replay_v9_metrics.py            # AUROC/recall/precision/FPR
/home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py               # CI theo cụm (đã sửa)
/home/nht/.venv-ai/bin/python bin/firmware_equiv_metrics.py       # hành vi firmware trên offline
/home/nht/.venv-ai/bin/python bin/fit_thresholds.py               # quy tắc sinh ngưỡng
/home/nht/.venv-ai/bin/python bin/audit/fpr_by_recording.py       # FP theo hồ sơ, leave-one-out
/home/nht/.venv-ai/bin/python bin/audit/baselines.py              # baseline B0/B2/B3
/home/nht/.venv-ai/bin/python bin/audit/head_correlation.py       # hai đầu có độc lập?
/home/nht/.venv-ai/bin/python bin/audit/offline_vs_board.py       # offline vs replay qua loa
bash tools/dsp_parity/run_all.sh replay_clips                     # parity DSP (dự án)
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/dsp_independent_check.py --clips 40
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_audit_scripts.py
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_metrics.py
gcc -O1 -I Final_Project_NCKH/Patient_Node/main -I Train_last/esp32_headers \
    AUDIT_DELIVERABLES/audit/tests/host_logic_test.c -lm -o /tmp/hlt && /tmp/hlt
```

Tất cả đều **chạy được trên máy này** (không cần board, không cần TensorFlow). Kết quả lưu trong
`AUDIT_DELIVERABLES/evidence/`.

## 3. Ba con số quan trọng nhất nên dùng trong báo cáo

| Nội dung | Số đúng | Không dùng số cũ nào khác |
|---|---|---|
| AUROC test ICBHI (2628 cửa sổ, 1482 normal / 1146 wheeze) | **0.7849** | |
| Recall wheeze @0.465 (Platt) | **0.5969** (684/1146), KTC cụm [0.4018, 0.7920] | |
| FPR @0.465 | **0.1646** (244/1482), KTC cụm [0.0764, 0.2904] | |
| Normal được giữ đúng **trong firmware** | **0.7368** | không dùng 0.892 |
| Kênh âm replay | **0/38** board vs **31/38** offline cùng clip | |

## 4. Vì sao KTC rộng

Đơn vị độc lập thật là **hồ sơ ghi âm**: test chỉ có 22 hồ sơ normal + 12 hồ sơ wheeze (118 hồ sơ
trong toàn ICBHI tải về). KTC naive theo cửa sổ (mỗi cửa sổ = 1 mẫu) cho khoảng hẹp giả tạo
[0.2263, 0.2703]. Vì vậy mọi con số dùng trong báo cáo **phải** kèm KTC theo cụm.

## 5. Những gì không tính lại được (và tại sao)

1. **Ngưỡng 0.3400/0.4650** — không có script; quy tắc trong config cho 0.1432/0.4619 (M30).
2. **"3.133 dB trước sửa"** — không có build cũ trong repo (M24).
3. **Số liệu board** — không có file log board; chỉ có CSV replay (0 sự kiện).
4. **Nghe mù** — `audit_blind/answers.csv` trống hoàn toàn.
5. **~23 709 tham số** — phương pháp đếm không rõ; từ interpreter được ~23 408 (M25).
6. **Tái tạo `features.npz`** — script dùng `os.urandom` để chọn offset im lặng (không tất định)
   và đường dẫn tuyệt đối `/home/nht/...` + dữ liệu ngoài repo (SPRSound, CoughVID).

## 6. Đã sửa trong đợt kiểm toán (có test trước/sau)

| Mã | Tệp | Lỗi | Trước → sau |
|---|---|---|---|
| FIX-1 | `bin/fpr_patient_ci.py` | CI tính độ chính xác thay vì FPR | FPR@0.465 CI [0.0724,0.2959] → [0.0764,0.2904] (đúng đại lượng) |
| FIX-2 | `bin/firmware_equiv_metrics.py` (mới) | Báo cáo dùng số softmax thuần cho hành vi firmware | 0.892 → 0.7368 |
| FIX-3 | `bin/replay_board.py` | Không chờ cooldown giữa các clip ⇒ bỏ sót cảnh báo | Mô phỏng: 30 clip bị chặn → 0 |
| FIX-4 | `bin/audit_crosscheck.py` | Báo "rate 1.0" khi chưa nghe | Nay từ chối (`refused`), exit 1 |
| FIX-5 | `bin/fit_thresholds.py` (mới) | Không có script sinh ngưỡng | Có, và chứng minh 0.34 sai quy tắc |
| FIX-6 | `bin/audit/offline_vs_board.py` (mới) | Thiếu bằng chứng định lượng cho kênh âm | 31/38 vs 0/38, chênh 0.638 |
| FIX-7 | `AUDIT_DELIVERABLES/audit/tests/*` | Không có test cho metric/logic | 8 host test + 6 metric test + 12 script test, tất cả PASS |
