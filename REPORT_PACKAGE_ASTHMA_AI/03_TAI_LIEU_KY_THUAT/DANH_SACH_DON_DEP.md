# Danh sách dọn dẹp — rà ngày 2026-11-06

Tổng dung lượng: **8,2 GB**. **Chưa xóa gì.** Mỗi mục ghi rõ: đường dẫn, kích thước,
lý do, mức an toàn, và cách tái tạo nếu xóa.

Quy ước an toàn:

| Mức | Nghĩa |
|---|---|
| 🟢 **An toàn** | Xóa không mất gì, tái tạo được bằng lệnh có sẵn |
| 🟡 **Cân nhắc** | Là bản cũ/trùng, xóa được nếu không cần đối chiếu lịch sử |
| 🔴 **Đừng xóa** | Còn dùng, hoặc là bằng chứng cho báo cáo |

---

## 1. 🟢 AN TOÀN — rác hệ thống, tái tạo tự động

### 1.1 `report_build/.venv/` — **2,4 GB** (mục lớn nhất toàn workspace)

```
report_build/.venv/
```

Môi trường Python ảo cài TensorFlow (chỉ riêng `libtensorflow_cc.so.2` đã 788 MB).
Đây **không phải mã nguồn** — đã có trong `.gitignore` (`report_build/*`).

**Tái tạo:** `python -m venv report_build/.venv && pip install -r ...` nếu cần sinh lại
báo cáo. Hiện bạn dùng `/home/nht/.venv-ai` cho mọi việc nên venv này thừa.

**Lưu ý:** có 3 file trong `report_build/` vẫn cần: `ci_v8.py`, `chart.py`,
`KET_QUA_KIEM_CHUNG_v9.md`, `RA_SOAT_v9.md`, thư mục `ascws4my9/` (1,5 MB).
Chỉ xóa `.venv`, không xóa cả thư mục.

### 1.2 `__pycache__` — 11.088 file `.pyc`

Rải khắp nơi (trừ `.git`). Phần lớn nằm trong `report_build/.venv` nên xóa venv là hết
gần hết. Số còn lại ở `bin/`, `tools/`, `tests/`, `Final_Project_NCKH/dashboard/`,
`ASTHMA_AIOT/tools/` — khoảng vài MB.

**Tái tạo:** tự sinh lại khi chạy Python. Đã có trong `.gitignore`.

### 1.3 `Final_Project_NCKH/Patient_Node/.pio/` — **247 MB**

`ASTHMA_AIOT/firmware/.pio/` — **247 MB**

Thư mục build PlatformIO (thư viện TFLite Micro đã biên dịch 87 MB, `firmware.elf`
27 MB mỗi bản). Đã có trong `.gitignore`.

**Tái tạo:** `pio run` (mất 3–6 phút lần đầu vì phải biên dịch lại tflite-micro).

**Chỉ nên xóa bản `ASTHMA_AIOT/firmware/.pio`** — đó là project cũ, không còn flash.
Giữ `Final_Project_NCKH/Patient_Node/.pio` để lần flash sau nhanh.

### 1.4 `__pycache__` trong `.venv` cộng thêm `.codegraph/codegraph.db` — **43 MB**

```
.codegraph/codegraph.db   (44,7 MB)
```

Database chỉ mục code của công cụ phụ. Đã trong `.gitignore`. Xóa rồi công cụ tự dựng lại.

### 1.5 File tạm tôi tạo khi làm việc: `/tmp/*.bak` — nhỏ

```
/tmp/so.bak  /tmp/so2.bak  /tmp/tz.bak
```

Bản sao lưu tạm. **Nhưng lưu ý:** các backup docx quan trọng tôi ghi ở `/tmp` cũng sẽ
mất khi khởi động lại máy:
- `/tmp/Bao_cao_Asthma_AI_v8.0.docx.bak`
- `/tmp/Bao_cao_huan_luyen.bak.docx`
- `/tmp/TinyML.bak.docx`

→ **Nên chuyển 3 file này vào `Docs_NCKH/backup/` trước khi dọn**, vì bản gốc docx đã
bị ghi đè và đây là bản duy nhất khôi phục được.

---

## 2. 🟡 CÂN NHẮC — bản trùng / bản cũ

### 2.1 Bộ dữ liệu giải nén trùng với file zip — **1,6 GB**

| Thư mục đã giải nén | Zip tương ứng |
|---|---|
| `AI_Train_data_v10/` — **1,4 GB** | `AI_Train_data_v10.zip` — 948 MB |
| `AI_Train-20261031T121552Z-1-001/` — **170 MB** | `AI_Train-20261031T121552Z-1-001.zip` — 155 MB |

**Đã kiểm tra nội dung:** 400/400 file đầu của `AI_Train_data_v10` trùng kích thước
với zip; 34/34 file của bộ kia trùng hoàn toàn. Tức là **giải nén không lỗi**.

**Chọn một trong hai:**
- Xóa thư mục đã giải nén → tiết kiệm 1,4 GB, cần giải nén lại khi dùng (khoảng 1 phút)
- Xóa file zip → tiết kiệm 948 MB, giữ thư mục dùng ngay

**Khuyến nghị:** giữ **thư mục** (dùng ngay, không phải chờ giải nén), xóa **file zip**
→ tiết kiệm 1,1 GB (948 MB + 155 MB). Nhưng nếu muốn bản gốc bất biến để đối chứng thì
làm ngược lại.

Lưu ý: `AI_Train_data_v10/AI_Train/data` là dữ liệu cho **v10 đã thất bại**. Nếu không
còn ý định thử v10 lần nữa, xóa cả hai đều được.

### 2.2 `.colab_local/Asthma_AI_Workspace/` — **1,2 GB**

Thư mục mô phỏng môi trường Colab chạy cục bộ. Bên trong:

| Mục | Kích thước | Giữ? |
|---|---|---|
| `Processed_Dataset/` | 945 MB | **CÓ** — đây là dataset gốc đã qua xử lý (`0_Normal` 2720 file, `2_Wheeze`…) |
| `Features/X_data_mel.npy` | 188 MB | Không — tái sinh bằng `tools/build_features_*.py` |
| `Features/Y_labels_mel.npy` | 24 KB | Nhỏ, giữ |
| `Model_Output/` | 1,5 MB | Giữ |
| Các file `.png`, `.csv` | ~1,7 MB | Giữ |

**Cách an toàn:** chỉ xóa `Features/X_data_mel.npy` → tiết kiệm 188 MB.
Không xóa `Processed_Dataset` — script `bin/label_audit_index.json` và audit nhãn dùng nó.

### 2.3 `trainV8/` — **853 MB** (5 file `features_*.npz`)

```
features_v8.npz            160 MB
features_v82.npz           172 MB
features_v8_indomain.npz   175 MB
features_v83_indomain.npz  186 MB
features_v84_indomain.npz  187 MB
```

Đây là đặc trưng của các bản **v8, v8.2, v8.3, v8.4** — đều đã bị v9 thay thế.

**Giữ lại:** `INDOMAIN.md`, `folds_session*.json`, `error_analysis_v81.json` (nhỏ, có
giá trị tài liệu).

**Xóa được:** 5 file `.npz`. Nhưng lưu ý — chúng là **bằng chứng cho chương so sánh
phiên bản** trong báo cáo. Nếu báo cáo có mục so v8 vs v9, nên giữ `features_v83_indomain.npz`
và xóa 4 file còn lại → tiết kiệm 694 MB.

### 2.4 `trainV10/features.npz` — **235 MB**

V10 đã thất bại (5 cấu hình, recall 0,435/0,000/0,745/0,613). Số liệu đã ghi trong
`v10_metrics.json` (1,8 KB).

**Xóa `features.npz` được**, giữ `v10_metrics.json` + `split.json` + `asthma_v10_f32.tflite`
(104 KB) làm bằng chứng đã thử.

### 2.5 `AI_Train-20261031T121552Z-1-001/` — 170 MB

Bản sao lưu tự động ngày 31/10, gồm 34 file `.npz`/`.npy` kết quả thí nghiệm Exp1
(domain split). Đã có `features_v8.npz` **trùng byte** với bản trong `trainV8/`.

**Xóa được** nếu không cần lại kết quả Exp1 domain split.

### 2.6 `Train_stale_QUARANTINE/` — 20 MB

Đặt tên "quarantine" từ 22/09, gồm `maybe87_sep21.zip` (1 MB) + `root_bundle_aug28.zip`
(7,6 MB) + bản giải nén. Đây là bản cũ đã bị loại.

**Xóa được** — but đây nhỏ, không ảnh hưởng dung lượng.

### 2.7 `AI-TRAIN-202610312038/` (3,7 MB) và `AI-TRAIN-202610312238/` (1,5 MB)

Kết quả KFold v8.2 (`kfold_v82_fold*_probs.npz`) và bản v8.1
(`Asthma_Model_v81_f32.h`, `model_v81_final.keras`). Đều là **phiên bản cũ**.

**Xóa được** — nhưng nhỏ, giữ làm lịch sử cũng không sao.

### 2.8 `bin/arduino-cli` (37 MB) và `ASTHMA_AIOT/bin/arduino-cli` (55 MB)

Hai bản sao của cùng công cụ nạp firmware. Việc nạp firmware hiện dùng PlatformIO
(`~/.platformio/penv/bin/pio`), không dùng arduino-cli.

**Xóa được cả hai** → tiết kiệm 92 MB. Tái tạo: tải lại từ arduino.github.io.

### 2.9 `audit_blind.zip` — 8,9 MB (tôi mới tạo lúc 10:12)

Bản nén của thư mục `audit_blind/` để gửi thành viên. **Giữ** nếu còn định gửi;
xóa sau khi gửi xong.

---

## 3. 🔴 ĐỪNG XÓA

| Đường dẫn | Vì sao |
|---|---|
| `.colab_local/.../Processed_Dataset/` | Dataset gốc 945 MB — audit nhãn cần đọc từ đây |
| `trainV9/features.npz` | 137 MB — mọi số liệu trong báo cáo tái lập từ file này |
| `trainV9/asthma_v9_f32.tflite` | Model đang chạy trên chip |
| `replay_clips/` | 40 clip — DSP parity và audit replay dùng |
| `Docs_NCKH/` | Tài liệu đang viết |
| `bin/*.json` | Số liệu nguồn của `BANG_SO_LIEU_CHUAN.md` |
| `Final_Project_NCKH/Patient_Node/main/` | Firmware đang build |
| `Train_last/esp32_headers/` | Header model v9 + ngưỡng đang dùng |
| `audit_blind/` | 60 file đang chờ nghe |
| `report_build/{ci_v8.py,chart.py,*.md,ascws4my9/}` | Script + bằng chứng nguồn của báo cáo |
| `docs/release/model_manifest.json` | Chân lý duy nhất về model/ngưỡng |

---

## 4. Báo cáo Word — bản nào là bản chính?

Có 8 file, dễ chọn nhầm khi nộp. Đề xuất:

| File | Trạng thái | Hành động |
|---|---|---|
| `Bao_cao_Asthma_AI_v2.0.docx` | 18/10, bản cũ | Lưu trữ / xóa |
| `Bao_cao_Asthma_AI_v8.0.docx` | 03/11, **đã bị thay** bởi `_fixed` | Lưu trữ / xóa |
| `Bao_cao_Asthma_AI_v8.0_fixed.docx` | 06/11, đã sửa precision | Giữ |
| **`Bao_cao_Asthma_AI_v9_update.docx`** | 06/11, **đầy đủ nhất** | **✅ BẢN NỘP** |
| `Bao_cao_chi_tiet_Asthma_AI_TinyML.docx` | 12/09, đã bị thay bởi `_capnhat` | Lưu trữ / xóa |
| `Bao_cao_chi_tiet_Asthma_AI_TinyML_capnhat.docx` | 06/11, có mục 7 nối tiếp | Giữ |
| `Bao_cao_huan_luyen_AI_Asthma_ESP32.docx` | 30/08, đã bị thay bởi `_fixed` | Lưu trữ / xóa |
| `Bao_cao_huan_luyen_AI_Asthma_ESP32_fixed.docx` | 06/11, 21 chỗ sửa | Giữ |

**Nên tạo thư mục `Docs_NCKH/luu_tru/`** chuyển các bản cũ vào, tránh nộp nhầm.

---

## 5. Notebook Colab — 12 file, nhiều bản trùng chức năng

```
Asthma_AI_Training_Colab.ipynb     11/10   ← bản đầu
Exp1_DomainSplit_Colab.ipynb       30/10
Exp1_v4_DomainSplit_Colab.ipynb    30/10   ← trùng mục đích với trên
KFold_v8_Colab.ipynb               29/10
KFold_v81_Colab.ipynb              31/10
KFold_v82_Colab.ipynb              31/10
KFold_v83_Colab.ipynb              02/11   ← bản thuyết minh đầy đủ
KSession_Colab.ipynb               02/11
KSession_v83_3lop.ipynb            02/11
KSession_v83_3lop_nogwz.ipynb      02/11   ← biến thể
Train_Final_v81_Colab.ipynb        31/10
Train_Final_v83_Colab.ipynb        02/11
Train_v10_Colab.ipynb              03/11
```

Tổng chỉ khoảng 700 KB — **không cần dọn vì dung lượng**. Nhưng nên tạo
`tools/notebooks/` để gom lại, tránh nhầm khi báo cáo.

**Các script sinh notebook** (`make_colab_*.py`, 7 file) đều còn cần nếu muốn sinh lại
notebook có cùng nội dung.

---

## 6. Ba việc nên làm NGAY (trước mọi thao tác xóa)

### 6.1 Cứu 3 file backup docx khỏi `/tmp`

```bash
mkdir -p Docs_NCKH/backup
cp /tmp/Bao_cao_Asthma_AI_v8.0.docx.bak   Docs_NCKH/backup/
cp /tmp/Bao_cao_huan_luyen.bak.docx       Docs_NCKH/backup/
cp /tmp/TinyML.bak.docx                   Docs_NCKH/backup/
```

**Quan trọng:** `/tmp` thường bị xóa khi khởi động máy. Ba bản gốc docx đã bị ghi đè,
đây là bản duy nhất khôi phục lại được.

### 6.2 Tạo thư mục lưu trữ báo cáo cũ

```bash
mkdir -p Docs_NCKH/luu_tru
```

Rồi chuyển 4 file .docx cũ vào (xem §4).

### 6.3 Đảm bảo số liệu an toàn trước khi xóa cache

```bash
bash bin/reproduce_all.sh     # kiểm tra toàn bộ tái lập được
```

Nếu bước này chạy sạch thì xóa cache `.pio`/`__pycache__` không ảnh hưởng gì.

---

## 7. Tổng hợp tiết kiệm

| Nhóm | Có thể tiết kiệm | Ảnh hưởng |
|---|---|---|
| `report_build/.venv` | **2,4 GB** | Không (thừa) |
| `trainV8/*.npz` (giữ 1 file) | **694 MB** | Mất đặc trưng v8 cũ |
| Zip dữ liệu (giữ thư mục) | **1,1 GB** | Giải nén lại nếu cần |
| `.colab_local/Features/X_data_mel.npy` | **188 MB** | Tái sinh bằng script |
| `trainV10/features.npz` | **235 MB** | Mất đặc trưng v10 (đã thất bại) |
| `.pio` của ASTHMA_AIOT | **247 MB** | Build lại 3–6 phút |
| `arduino-cli` × 2 | **92 MB** | Tải lại nếu cần |
| `.codegraph` | **43 MB** | Tự dựng lại |
| `__pycache__`, rác nhỏ | ~20 MB | Tự sinh lại |
| **TỔNG** | **≈ 5,0 GB** | (từ 8,2 GB xuống ≈ 3,2 GB) |

Không xóa gì trong danh sách 🔴 ở §3 thì workspace vẫn chạy đủ: build firmware, chạy
audit, tái lập mọi số trong báo cáo.

---

## 8. KẾT QUẢ ĐÃ DỌN (mục an toàn) — 2026-11-06 10:34

Đã xóa/ chuyển, **không xóa mục 🟡 nào**:

| Mục | Hành động | Giải phóng |
|---|---|---|
| `report_build/.venv/` | xóa | **2,4 GB** |
| `ASTHMA_AIOT/firmware/.pio/` | xóa | **247 MB** |
| `.codegraph/` | xóa | **43 MB** |
| `report_build/node_modules/` | xóa | 11 MB |
| `report_build/unzip_tmp/` | xóa | 840 KB |
| 8 thư mục `__pycache__` (ngoài venv) | xóa | ~2 MB |
| `report_build/generate_v8.js.bak_*` (3 file) | **chuyển** vào `Docs_NCKH/backup/` | 0 |

**8,2 GB → 5,5 GB** (giảm 2,7 GB).

### Đã kiểm tra sau khi dọn

- `bash bin/reproduce_all.sh` → chạy sạch, mọi số khớp (`[OK]` toàn bộ)
- `/home/nht/.venv-ai` nguyên vẹn (numpy 2.5.4, scipy 1.18.1, librosa 1.0.0, matplotlib)
- `Final_Project_NCKH/Patient_Node/.pio` **cố ý giữ** (247 MB) để lần flash sau không
  phải biên dịch lại tflite-micro (mất 3–6 phút)
- Không có file nào đang được git theo dõi bị ảnh hưởng (đã kiểm bằng `git ls-files`)

### Còn lại (mục 🟡 chờ quyết định)

Tiềm năng tiết kiệm thêm khoảng **2,3 GB**: zip dữ liệu trùng (1,1 GB), `trainV8/*.npz`
(694 MB), `.colab_local/Features/X_data_mel.npy` (188 MB), `trainV10/features.npz` (235 MB).

### Việc cần làm trước khi dọn tiếp

3 file backup docx trong `/tmp` **đã mất** (tôi đã kiểm tra, `/tmp` bị dọn giữa phiên).
Kiểm tra lại thấy **không mất dữ liệu thật**, vì bản gốc còn trong git:

```bash
git show bc79fc1:Bao_cao_Asthma_AI_v8.0.docx          > Docs_NCKH/backup/v8.0_orig.docx
git show a536172:Bao_cao_huan_luyen_AI_Asthma_ESP32.docx > Docs_NCKH/backup/huan_luyen_orig.docx
git show a536172:Bao_cao_chi_tiet_Asthma_AI_TinyML.docx  > Docs_NCKH/backup/TinyML_orig.docx
```

Nên chạy lệnh này để có bản gốc đối chiếu lâu dài (git không bị mất như `/tmp`).

---

## 9. ĐỢT 2 — dọn mục 🟡 theo yêu cầu — 2026-11-06 10:40

### Đã xóa

| Mục | Giải phóng |
|---|---|
| `AI_Train_data_v10.zip` | 948 MB |
| `AI_Train-20261031T121552Z-1-001.zip` | 155 MB |
| `trainV10/features.npz` | 235 MB |
| `trainV8/features_v8.npz` | 153 MB |
| `trainV8/features_v82.npz` | 165 MB |
| `trainV8/features_v8_indomain.npz` | 167 MB |
| `trainV8/features_v84_indomain.npz` | 178 MB |

**Đợt 2: 5,5 GB → 3,6 GB.** Tổng cả hai đợt: **8,2 GB → 3,6 GB (giảm 4,6 GB, còn 44%).**

### Kiểm tra TRƯỚC khi xóa (quan trọng)

**Zip:** kiểm TẤT CẢ entry, không chỉ 400 file đầu:
- `AI_Train_data_v10.zip`: **10.717/10.717** entry có trong thư mục, khớp kích thước, 0 thiếu
- `AI_Train-20261031T121552Z-1-001.zip`: **34/34** entry khớp

**Các script tham chiếu file npz sắp xóa** (tìm bằng `grep`):

| Script | Đọc file | Hệ quả |
|---|---|---|
| `tools/make_folds.py` | `features_v82.npz`, `features_v83_indomain.npz` | cần `features_v82` → hết chạy được |
| `tools/make_session_folds.py` | `features_v82.npz`, `features_v84_indomain.npz` | hết chạy được |
| `tools/build_features_indomain.py` | `features_v82.npz` | hết chạy được |
| `tools/error_analysis_v81.py` | `features_v8.npz` | hết chạy được |
| `tools/test_train_final_v83.py` | `features_v8_indomain.npz` | hết chạy được |
| `KFold_v81_Colab.ipynb`, `Train_Final_v81_Colab.ipynb` | `features_v8.npz` | cần upload lại |
| `AI_REVIEW_PACKAGE.../calibration_v83.json` | ghi tên `features_v8_indomain.npz` | chỉ là chuỗi tham chiếu |

**Quyết định:** vẫn xóa, vì
1. Các file này **chỉ cần khi huấn luyện lại v8** — v8 đã bị v9 thay thế hoàn toàn.
2. Số liệu v8.3 trong báo cáo lấy từ `trainV8.3/new_room_1103_eval.json` (5,7 KB, **giữ nguyên**), không phải từ npz.
3. Tái tạo được từ `Processed_Dataset` (945 MB, còn nguyên) qua `tools/build_features_*.py`.

**Cảnh báo:** vì `context_stems()` có lỗi `os.urandom` (xem KE_HOACH_VIEC_SONG_SONG.md §0),
tái tạo lại sẽ ra **file khác về nội dung** — không thể khôi phục đúng bản cũ. Nếu cần huấn
luyện lại v8 phải chấp nhận kết quả khác.

### Đã lưu lại trước khi xóa

`Docs_NCKH/backup/npz_metadata.json` — cấu trúc đầy đủ của 6 file đã xóa:

| File | N | Keys | Nhãn |
|---|---|---|---|
| features_v8.npz | 12.928 | X,y,groups,source | N 9832 / C 1106 / W 1990 |
| features_v82.npz | 13.864 | X,y,groups,source | + label 3 (OTHER_ABNORMAL) 936 |
| features_v8_indomain.npz | 14.432 | X,y,groups,source | N 9994 / C 1436 / W 3002 |
| features_v83_indomain.npz | 15.130 | (giữ nguyên file) | N 9924 / C 1268 / W 3002 / L3 936 |
| features_v84_indomain.npz | 15.346 | X,y,groups,source | N 9972 / C 1436 / W 3002 / L3 936 |
| trainV10/features.npz | 19.642 | X,y,split,source,patient | N 15012 / C 1087 / W 3543, 1013 patient |

### Đã giữ lại

- `trainV8/features_v83_indomain.npz` (178 MB) — **bằng chứng so sánh phiên bản**, theo yêu cầu
- `trainV8/kfold_v8*_probs.npz` + `*_sweep.npy` + `*_summary.json` (~10 MB) — xác suất từng fold,
  bằng chứng cho số K-Fold trong báo cáo
- `trainV8.3/` toàn bộ — chứa `new_room_1103_eval.json` nguồn của số v8.3 trong báo cáo
- `trainV10/{v10_metrics.json,split.json,asthma_v10_f32.tflite}` — bằng chứng đã thử v10

### Kiểm tra sau khi xóa

`bash bin/reproduce_all.sh` → exit 0, **TẤT CẢ KHỚP**
(test recall 0,5969 / precision 0,7371 / FPR 0,1646 / KTC [0,0724, 0,2959])
