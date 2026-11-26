# PHA 5 — HỢP ĐỒNG ĐẦU RA & TIÊU CHÍ NGHIỆM THU

## Cấu trúc bàn giao yêu cầu
```
AUDIT_DELIVERABLES/
  README.md
  audit/
    inventory.csv
    environment.md
    evidence_index.csv
    issues.csv
    metrics_registry.csv
    reconcile_claims.md
    metrics_audit_summary.md
    leakage_report.md
    data_lineage.csv
    model_identity.md
    domain_shift_report.md
    calibration_report.md
    dsp_parity.md
    firmware_review.md
    latency_memory.md
    patch_log.md
    blockers.md
    commands_run.md
    tests/
  report/
    BAO_CAO_NCKH_CHINH.md
    PHU_LUC_BANG_CHUNG.md
    THAY_DOI_SO_VOI_BAO_CAO_CU.md
  protocols/
    THU_AM_WHEEZE_THUC.md
    TEST_GIONG_NOI_TV_NHIEU.md
    TEST_REPLAY_QUA_LOA.md
    TEST_BOARD_END_TO_END.md
  FINAL_SUMMARY.md
```

## Bằng chứng tối thiểu mỗi kết luận
`claim_id | statement | evidence file:line or artifact path | exact command | run environment | commit/model hash | date | status VERIFIED/PARTIAL/UNVERIFIED/CONTRADICTED | limitations`.

## Bảng trạng thái cuối
Bắt buộc có: (1) PASS — chạy thật, (2) FAIL — chạy thật không đạt, (3) BLOCKED — không có input/hardware, (4) NOT RUN — có khả năng nhưng chưa chạy; **không** biến BLOCKED thành PASS.

## Gate kiểm toán
- G0: file inventory, baseline SHA256, git clean/dirty, environment.
- G1: bảng metrics đủ units/denominators, không tồn tại claim vô nguồn.
- G2: leakage/split/calibration/domain shift audit được viết có bằng chứng.
- G3: DSP native tests và firmware static review; test board nếu có thiết bị.
- G4: script reproducibility có thể chạy hoặc fail rõ ràng và đầy đủ dependencies.
- G5: một báo cáo chính không lẫn v8-v9/INT8-float32, không claim lâm sàng sai.
- G6: risk register + bản đồ điều chưa thể xác minh + bước thu thập dữ liệu hợp pháp.

## Mẫu bảng ưu tiên
`P0 blocker` = ảnh hưởng trực tiếp sự đúng đắn kết luận; `P1 high` = ảnh hưởng tái lập/khái quát; `P2 medium` = chất lượng/diễn đạt; `P3 low` = trình bày. Với mỗi việc: effort S/M/L, dependency, owner, objective acceptance test.

## Điều cấm
- Không đánh dấu 'đã kiểm chứng' khi chỉ đọc một tài liệu khẳng định.
- Không đưa kết quả synthetic/replay vào bảng clinical validation.
- Không gộp cửa sổ tương quan thành bệnh nhân độc lập.
- Không tự tạo commit/push remote hoặc xóa branch quan trọng khi chưa có quyền; local commits an toàn được phép nếu môi trường dự án cho phép.
- Không nhúng dữ liệu sức khỏe nhận dạng được trong báo cáo, log hay repository.

## Trả lời cho chủ dự án
Xuất `FINAL_SUMMARY.md` gồm: kết luận có thể bảo vệ, 10 vấn đề quan trọng, danh sách files đã thay, các lệnh đã chạy và kết quả, 5 số liệu chắc chắn nhất, số liệu mâu thuẫn/chưa kiểm, các bước cần thiết bị/người thực hiện, đề xuất phạm vi đề tài và lộ trình 1–2–4 tuần. Không viết 'xong' nếu G0–G6 chưa qua.
