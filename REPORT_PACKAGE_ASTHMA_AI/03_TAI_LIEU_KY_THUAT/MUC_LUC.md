# MỤC LỤC — từng file trong zip này

Cập nhật: 2026-11-06. Đọc `TONG_QUAN_DU_AN.md` trước, rồi tra ở đây.

---

## 01_BAO_CAO_NOP/ — 3 file Word ĐỂ NỘP

| File | Kích thước | Nội dung |
|---|---|---|
| `Bao_cao_Asthma_AI_v9_update.docx` | 23 KB | Báo cáo chính. Đã sửa cột precision (100% giả → 98,48/100/48,47%) và thêm mục V9.1–V9.6 |
| `Bao_cao_huan_luyen_AI_Asthma_ESP32_fixed.docx` | 514 KB | Báo cáo huấn luyện. 21 chỗ đã sửa: 69.910→23.709 tham số, INT8→float32, bảng sản phẩm |
| `Bao_cao_chi_tiet_Asthma_AI_TinyML_capnhat.docx` | 396 KB | Báo cáo chi tiết. Giữ nguyên gốc + mục 7 "Trạng thái hiện tại" |

Kèm `De_cuong_AI_IoT_Hen_Suyen_nang_cap.docx` (đề cương, 17 KB).

> **Vì sao chỉ 3 báo cáo?** Bốn bản cũ (`v2.0`, `v8.0`, `TinyML`, `huan_luyen` gốc) ghi số
> mâu thuẫn với v9 — đã chuyển vào `05_DU_LIEU_THU/luu_tru_bao_cao_cu/`.

---

## 02_SO_LIEU/ — số liệu chân lý

| File | Nội dung |
|---|---|
| **`BANG_SO_LIEU_CHUAN.md`** | **Bảng số liệu duy nhất đáng tin.** Mọi con số trong báo cáo lấy từ đây |
| `replay_v9_metrics.json` | Kết quả đo lại v9 trên `features.npz` ở 4 ngưỡng × 3 tập |
| `fpr_patient_ci.json` | Bootstrap theo bệnh nhân (20.000 lần), bảng FP từng bệnh nhân |
| `consistency_scan.json` | Kết quả quét 83 file JSON tìm số mâu thuẫn (chỉ 1 file bị) |
| `model_manifest.json` | Chân lý build + danh sách 5 nguồn số cũ phải bỏ |
| `replay_results_D20.csv` | 38 clip replay khoảng cách 20 cm (KHÔNG DÙNG — lần chạy nhiễm lỗi E1) |
| `replay_results_D5_vol15.csv` | 38 clip replay 5 cm, âm lượng 15%, phòng yên (38/38, 0/35 vượt ngưỡng) |
| `hinh/fig1_nguong.png/.svg` | Recall – Precision – FPR theo ngưỡng |
| `hinh/fig2_khoang_tin_cay.png/.svg` | So sánh CI theo cửa sổ vs theo bệnh nhân |
| `hinh/fig3_fp_benh_nhan.png/.svg` | Phân bố lỗi báo nhầm theo bệnh nhân |

---

## 03_TAI_LIEU_KY_THUAT/ — 17 tài liệu Markdown

### Đọc đầu tiên
| File | Đọc khi |
|---|---|
| `TONG_QUAN_DU_AN.md` | Luôn đọc trước |
| `BANG_SO_LIEU_CHUAN.md` | Khi cần tra một con số |
| `HO_SO_NOP.md` | Trước khi nộp — nộp file nào, ba câu không được nói |

### Vấn đề và hạn chế
| File | Nội dung |
|---|---|
| `VAN_DE_TON_DONG_VA_KHO_KHAN.md` | **~30 vấn đề** xếp 4 mức (chặn / cao / TB / tài liệu) |
| `HAN_CHE_VA_HUONG_PHAT_TRIEN.md` | Hạn chế theo 4 nhóm + 8 hướng phát triển xếp theo giá trị/công sức |
| `TRA_LOI_HOI_DONG.md` | 24 câu hỏi hội đồng + câu trả lời đã kiểm với nguồn |

### Kiểm chứng và thực nghiệm
| File | Nội dung |
|---|---|
| `KIEM_CHUNG_NHAN_P104.md` | Audit nhãn mù p104 + hiệu chuẩn tai nghe → **không kiểm nhãn được** vì Litt3200 |
| `REPLAY_BOARD_KET_QUA.md` | Replay 38 clip qua board + 3 lỗi thực nghiệm E1/E2/E3 + vì sao không đo được độ nhạy |
| `THU_NGHIEM_WHEEZE_TONG_HOP.md` | Thử wheeze sin 420–690 Hz → **0/3 phát hiện**; giải thích và giới hạn kết luận |
| `BAO_CAO_TONG_HOP_7_BUOC.md` | Báo cáo tổng hợp 7 bước sửa lỗi nền |
| `DOI_CHIEU_RA_SOAT_M00136_VS_REPO.md` | Đối chiếu bản rà soát độc lập với source thật: đúng/sai/bỏ sót |

### Truy vết sai sót
| File | Nội dung |
|---|---|
| `TRUY_VET_PRECISION_100.md` | Truy ra nguồn gốc bảng precision 100% và cách sửa |
| `DONG_BO_BAO_CAO_07_11.md` | 7 việc đồng bộ báo cáo — **tất cả đã đóng** |

### Dọn dẹp và lộ trình
| File | Nội dung |
|---|---|
| `DANH_SACH_DON_DEP.md` | Danh sách file rác/cũ, đã dọn 8,2 GB → 3,6 GB |
| `KE_HOACH_VIEC_SONG_SONG.md` | Phân công việc cho các thành viên + việc cần người |

### Khác
| File | Nội dung |
|---|---|
| `Encrypt_AES-128-GCM.md` | Ghi chú mã hóa kênh truyền (có sẵn từ trước) |
| `NCKH_PRODUCT_DEFINITION.md` | Định nghĩa sản phẩm (có sẵn từ trước) |

---

## 04_MA_NGUON/ — mã để tái lập

### `firmware/` — firmware đã sửa, đã flash, đã xác minh
| File | Đã sửa gì |
|---|---|
| `ai_tflm.cpp` / `ai_tflm.h` | Sửa fail-soft: cờ `s_invoke_ok`, hàm `ai_tflm_model_crc32()` |
| `ai_infer.h` | Thêm `AI_EV_INFER_FAIL = 7`, bỏ nhánh trả ⅓ thầm lặng |
| `ai_dsp.h` | **Sửa lỗi padding STFT** (`AI_PAD` 512→0 + buffer `ai_frame_buf`) |
| `app_state.h` | Thêm `last_pcm` để lệnh dump xuất đúng buffer |
| `main.ino` | Banner boot in Platt/ngưỡng thật từ macro (trước hard-code v8.1) |
| `sensors/inmp441_sensor.cpp` | Sửa `peakValue` bị ghi đè 0 khi DMA chưa có mẫu |
| `ai_config.h` | Sửa comment ghi số không tái lập (0,761/0,083) |
| `platformio.ini` | Sửa comment v8.1 → v9 |

### `bin/` — script tái lập và đo đạc
| File | Việc |
|---|---|
| **`reproduce_all.sh`** | **Chạy 6 bước tái lập và đối chiếu số công bố — chạy file này là biết mọi số có khớp** |
| `replay_v9_metrics.py` | Đo lại v9 ở 4 ngưỡng trên `features.npz` |
| `fpr_patient_ci.py` | Bootstrap CI theo bệnh nhân |
| `replay_board.py` | Replay clip qua board thật, đọc serial |
| `board_vs_python.py` | Dựng lại DSP firmware bằng numpy rồi so với board trên cùng PCM |
| `consistency_scan.py` | Quét toàn dự án tìm precision mâu thuẫn với ma trận nhầm lẫn |
| `make_manifest.py` / `make_figures.py` | Sinh manifest / hình |
| `make_audit_sets.py` | Sinh bộ nghe mù (seed cố định) |
| `audit_listen.py` / `audit_crosscheck.py` | Nghe theo bó / chấm kết quả |
| `speaker_sweep.py` | Quét đáp tuyến loa |

### `dsp_parity/` — kiểm chứng DSP từng tầng
| File | Việc |
|---|---|
| `golden_dump.c` | Dump 7 tầng DSP ra file `.f32` (dùng `ai_dsp.h` thật) |
| `compare.py` | Tái lập từng tầng bằng Python, in sai khác |
| `run_all.sh` | Chạy toàn bộ clip, in PASS/FAIL — **kenh kết quả: PASS 40 / FAIL 0** |

---

## 05_DU_LIEU_THU/ — dữ liệu thực nghiệm

| Thư mục/File | Nội dung |
|---|---|
| `audit_blind/` | 60 file nghe mù (001–060.wav) + `answers.csv` (trống) + `order.csv` (**đáp án — không mở khi đang nghe**) |
| `audit_sets/p104/` | 36 ca p104 đã nghe + `answers.csv` (đã điền) |
| `audit_sets/p104/_dapan/order_p104.csv` | Đáp án p104 + nguồn gốc từng file |
| `audit_sets/p185/`, `audit_sets/p136/` | 37 + 7 ca (chưa nghe) |
| `audit_sets/calib2/` | **Bộ hiệu chuẩn tai nghe dùng được** (3 wheeze 326–621 Hz + 3 normal) + `_dapan.json` |
| `audit_sets/calib/` | Bản hiệu chuẩn 1 — **CÓ LỖI**, giữ lại làm minh chứng lỗi chọn mẫu đã sửa |
| `synth_wheeze/` | 3 wheeze tổng hợp (420/560/690 Hz) + 3 normal + `_dapan.json` |
| `replay_clips/` | 40 clip wheeze ICBHI 6 s + `manifest.csv` |
| `luu_tru_bao_cao_cu/` | 4 bản báo cáo cũ — giữ để đối chiếu lịch sử, KHÔNG nộp |

---

## Ghi chú về những gì KHÔNG có trong zip

| Không có | Vì sao |
|---|---|
| `features.npz` (131 MB) | Đã xóa cùng 6 file npz khác khi dọn 8,2 GB → 3,6 GB. Muốn chạy lại `replay_v9_metrics.py` cần dựng lại đặc trưng từ `Processed_Dataset` |
| Model `.tflite` bản đầy đủ | Có trong `04_MA_NGUON/firmware/Asthma_Model.h` dưới dạng mảng byte (104.124 B, CRC32 `b45f9136`) |
| Bản ghi âm gốc ICBHI | Dữ liệu công khai; `Processed_Dataset/` còn trong workspace (2720 file Normal) |
| Ảnh chụp màn hình | Phiên này không chụp — hình vẽ sinh bằng matplotlib nằm ở `02_SO_LIEU/hinh/` |
