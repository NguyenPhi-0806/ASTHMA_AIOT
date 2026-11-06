# Lệnh đã chạy trong đợt kiểm toán

Máy: Linux 7.0.0-42-generic · Python `/home/nht/.venv-ai/bin/python` 3.14.4 · gcc 15.2.0
Thư mục làm việc: `/home/nht/Downloads/AI_Train`

## 1. Nhận diện model
```bash
sha256sum trainV9/asthma_v9_f32.tflite
md5sum trainV9/asthma_v9_f32.tflite Train_last/esp32_headers/Asthma_Model.h Train_last/esp32_headers/ai_config.h
# trích payload C header -> .tflite so byte-by-byte (script trong evidence/model_identity_check.*)
/home/nht/.venv-ai/bin/python bin/audit/model_header.py           # -> evidence/model_identity.json (assert payload==tflite)
```
Kết quả: 104 124 B, sha256 `b6da6ff7…`, md5 `f666f860…`, header md5 `77014179…`,
CRC32 `0xb45f9136`; payload header **byte-identical** với `.tflite`.

## 2. Chạy lại các script số liệu của dự án (rồi diff với JSON gốc)
```bash
/home/nht/.venv-ai/bin/python bin/replay_v9_metrics.py            # ~6.4 s
diff <(python -m json.tool bin/replay_v9_metrics.json) \
     <(python -m json.tool REPORT_PACKAGE_ASTHMA_AI/02_SO_LIEU/replay_v9_metrics.json)   # 0 diff
/home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py               # 20000 bootstrap
```

## 3. Tính lại xác suất cho TOÀN BỘ 11 803 cửa sổ (dùng cho hầu hết phân tích sau)
```bash
/home/nht/.venv-ai/bin/python bin/audit/probs.py                 # -> AUDIT_DELIVERABLES/evidence/probs.npz
# keys: pw (sigmoid thô), pc (Platt), P3 (softmax 3 lớp), y, split, source, patient
```

## 4. Audit dữ liệu / rò rỉ / dịch chuyển miền / hiệu chuẩn
```bash
/home/nht/.venv-ai/bin/python bin/audit/leakage_check.py          # LEAKAGE CHECK: PASS
/home/nht/.venv-ai/bin/python bin/audit/data_lineage.py           # -> audit/data_lineage.csv
/home/nht/.venv-ai/bin/python bin/audit/fpr_by_recording.py       # -> evidence/fpr_by_recording*.json
/home/nht/.venv-ai/bin/python bin/audit/baselines.py              # -> evidence/baselines.json
/home/nht/.venv-ai/bin/python bin/audit/head_correlation.py       # -> evidence/head_correlation.json
/home/nht/.venv-ai/bin/python bin/audit/cooldown_sim.py           # -> evidence/cooldown_sim.json
/home/nht/.venv-ai/bin/python bin/audit/inband_energy.py          # -> evidence/inband_energy.json
/home/nht/.venv-ai/bin/python bin/audit/offline_vs_board.py       # -> evidence/offline_vs_board.json
/home/nht/.venv-ai/bin/python bin/audit/mtime_crosscheck.py       # -> evidence/mtime_crosscheck.json
/home/nht/.venv-ai/bin/python bin/audit/replay_board_summary.py   # -> evidence/replay_board_summary.json
/home/nht/.venv-ai/bin/python bin/audit/inventory.py             # -> evidence/inventory.json
/home/nht/.venv-ai/bin/python bin/audit/make_inventory_csv.py    # -> audit/inventory.csv
/home/nht/.venv-ai/bin/python bin/audit/evidence_index.py        # -> audit/evidence_index.csv
/home/nht/.venv-ai/bin/python bin/audit/make_metrics_registry.py # OK 30 metrics (validate)
/home/nht/.venv-ai/bin/python bin/fit_thresholds.py              # -> evidence/threshold_fit.json
/home/nht/.venv-ai/bin/python bin/firmware_equiv_metrics.py      # -> bin/firmware_equiv_metrics.json
/home/nht/.venv-ai/bin/python bin/audit_crosscheck.py; echo $?   # -> TỪ CHỐI, exit=1
```

## 5. DSP parity (hai hướng)
```bash
bash tools/dsp_parity/run_all.sh replay_clips                 # PASS 40 / FAIL 0
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/dsp_independent_check.py --clips 40
```

## 6. Test
```bash
gcc -O1 -I Final_Project_NCKH/Patient_Node/main -I Train_last/esp32_headers \
    AUDIT_DELIVERABLES/audit/tests/host_logic_test.c -lm -o /tmp/hlt && /tmp/hlt   # 8 PASS
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_metrics.py       # 6 PASS
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_audit_scripts.py # 12 PASS
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/test_controls.py      # 8 PASS
```

## 7. Lệnh KHÔNG chạy được / không có trong môi trường
| Lệnh | Lý do |
|---|---|
| `pio run`, `idf.py build` | không có PlatformIO/esp-idf |
| `python -c "import tensorflow"` | không cài (không retrain được) |
| thu/phát audio thật | không có thiết bị |
| `bin/replay_board.py` | cần board |
| chạy lại `tools/train_v9_clean.py` | cần TF + SPRSound + CoughVID + dữ liệu gốc |

## 8. Lệnh đọc kiểm tra (grep/đếm) quan trọng
```bash
grep -rn "1063016" --include=*.md .        # 9 tài liệu trích "log" không tồn tại
grep -rn "0.1665\|0.3132" --include=*.md . # ngưỡng v8.1/v8.3 còn sót dưới nhãn v9
grep -rn "65,6\|65.6" --include=*.md .     # tuyên bố diễn giải sai p104
grep -c "" bin/replay_results_D20.csv      # 39 dòng (1 header + 38)
git log --oneline -- Final_Project_NCKH/Patient_Node/main/ai_dsp.h   # a536172, 0fcc904
git show HEAD:Final_Project_NCKH/Patient_Node/main/main.ino | grep -n "TFLM"
```

## Phien cuoi (06/11/2026, sau khi viet bao cao)

```bash
# Rerun artefact trung tam de xac nhan khong doi giua cac phien
/home/nht/.venv-ai/bin/python bin/replay_v9_metrics.py          # test @0.465: recall 0.5969 / prec 0.7371 / FPR 0.1646
/home/nht/.venv-ai/bin/python bin/fpr_patient_ci.py             # CI cum [0.4018,0.7920] / [0.0764,0.2904]
/home/nht/.venv-ai/bin/python bin/firmware_equiv_metrics.py     # fw normal_kept 0.7368, wheeze 0.5969, or_suspected 0.7086

# Phat hien & sua them 2 loi trong script MOI cua kiem toan (khong thuoc du an goc)
/home/nht/.venv-ai/bin/python bin/audit/calibration.py
#  - loi 1: probs.npz dung split 'val'/'test' (khong phai 'val_icbhi') -> script bo qua tap
#  - loi 2: bootstrap resample p va y bang 2 chi so khac nhau -> ECE 0.259 (vo nghia); sua con 1 idx -> 0.0437 +- 0.008

# Kiem tra so file board (tuyen bo cu 325 file / 177 cough)
find ASTHMA_AIOT/tools/wav_receiver/dataset -name "*.wav" | wc -l      # 328
# phan theo lop: cough 180, normal 148; 3 file *_partial khong vao features.npz -> 325

# Chay lai toan bo test
for t in test_metrics test_audit_scripts test_controls; do
  /home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/$t.py
done                                                                   # ALL PASS / TAT CA PASS / TONG: PASS
gcc -O1 -I Final_Project_NCKH/Patient_Node/main -I Train_last/esp32_headers     -o /tmp/host_logic_test AUDIT_DELIVERABLES/audit/tests/host_logic_test.c -lm && /tmp/host_logic_test   # 8 PASS / 0 FAIL
/home/nht/.venv-ai/bin/python AUDIT_DELIVERABLES/audit/tests/dsp_independent_check.py                       # pass: true
/home/nht/.venv-ai/bin/python bin/audit/evidence_index.py    # done 30 (them 3 JSON trong bin/)
/home/nht/.venv-ai/bin/python bin/audit/make_metrics_registry.py   # OK 30 metrics
```

Khong chay duoc (va ly do) trong phien cuoi: `pio run`, `import tensorflow`, `aplay`/`arecord`,
`bin/replay_board.py` (can board + loa), `tools/train_v9_clean.py` (can TF + SPRSound/CoughVID).
