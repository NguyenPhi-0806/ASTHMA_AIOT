# Môi trường kiểm toán (environment)

Ghi ngày 2026-11-06, trên chính máy đã tạo ra các con số trong báo cáo cũ.

## Phần cứng / hệ điều hành
```
Linux 7.0.0-42-generic   (x86_64)
git HEAD: 9efdca76011fc65379c808fffdeb3cba6a9d3070
branch:   feat/model-v8-wheeze
working tree: 22 file sửa + 8 file chưa theo dõi (bao gồm docx, firmware/*)
```

## Python
```
/home/nht/.venv-ai/bin/python --version  → Python 3.14.4
numpy      2.5.4
scipy      1.18.1
scikit-learn 1.9.1
librosa    1.0.0
ai-edge-litert 2.3.0
pyserial   (dùng bởi bin/replay_board.py)
```
**Không có TensorFlow** trong môi trường này ⇒ không thể train lại hay tái tạo `features.npz`.
`python3` của hệ thống không có numpy ⇒ mọi script phải chạy bằng `/home/nht/.venv-ai/bin/python`.

## Công cụ C/C++
```
gcc (Ubuntu 15.2.0-16ubuntu1) 15.2.0
```

## Thiết bị
- ESP32-S3 DevKitC-1 + INMP441, board `esp32-s3-devkitc-1`, `memory_type = qio_opi`,
  `src_dir = main`, `-DAI_USE_FLOAT_MODEL=1`, `-I ../../Train_last/esp32_headers`.
- Đợt kiểm toán này **KHÔNG** kết nối board. Mọi kết quả "trên board" là **đọc lại file
  CSV** ghi ngày 2026-11-05 (`bin/replay_results_D20.csv`, `bin/replay_results_D5_vol15.csv`),
  không phải đo mới. Xem `board_test_protocol.md` để biết cách đo lại.

## Các lệnh kiểm toán chính (đầy đủ ở `commands_run.md`)
```bash
/home/nht/.venv-ai/bin/python bin/replay_v9_metrics.py                 # tái lập 0.6771 / 0.5969 / 0.1646
/home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py                    # CI theo cụm (đã sửa)
/home/nht/.venv-ai/bin/python bin/firmware_equiv_metrics.py            # mô phỏng đúng chuỗi firmware
/home/nht/.venv-ai/bin/python bin/audit/baselines.py                   # baseline
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_metrics.py
gcc -O1 -I Final_Project_NCKH/Patient_Node/main -I Train_last/esp32_headers \
    AUDIT_DELIVERABLES/audit/tests/host_logic_test.c -lm -o /tmp/host_logic_test && /tmp/host_logic_test
```

## Khác biệt so với môi trường tạo ra báo cáo cũ (2026-10 / 2026-11-05)
| | Báo cáo cũ | Kiểm toán này |
|---|---|---|
| Python | không ghi | 3.14.4 |
| đánh giá mô hình | Keras / TensorFlow (không rõ phiên bản) | ai-edge-litert 2.3.0 |
| board | có kết nối, đo trực tiếp | không kết nối, đọc lại CSV |
| seed | không ghi (dùng `os.urandom`) | không thể tái tạo hoàn toàn — xem `model_identity.md §6` |

⚠ Vì đánh giá mô hình bây giờ dùng **ai-edge-litert** thay vì TensorFlow, sai khác số thực dấu phẩy
động ở mức 1e-7 có thể có. Kết quả `bin/replay_v9_metrics.py` đã được chạy lại và so **từng con số**
với `REPORT_PACKAGE_ASTHMA_AI/02_SO_LIEU/replay_v9_metrics.json`: **khớp hoàn toàn** ⇒ không ảnh
hưởng đến các số công bố.
