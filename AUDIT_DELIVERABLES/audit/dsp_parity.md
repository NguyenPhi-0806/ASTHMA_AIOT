# Parity DSP: firmware ↔ pipeline huấn luyện

Ngày: 2026-11-06. Hai phép kiểm tra **khác nhau**, phải đọc cùng nhau.

## 1. Kiểm tra A — `tools/dsp_parity/run_all.sh` (của dự án)

- Công cụ: `golden_dump` (C++, dùng **chính** `ai_dsp.h`) vs `compare.py` (Python tính lại **cùng
  công thức**).
- Build lại `golden_dump` từ `golden_dump.c` → **byte-identical** với binary đã commit
  (sha256 f4d5af50…): binary trong repo khớp mã nguồn.
- Kết quả 40 clip (`evidence/dsp_parity_result.json`, log `dsp_parity_run.log`):

| Chỉ số (dB) | Min | Trung vị | Trung bình | Max |
|---|---|---|---|---|
| T6 mean\|Δ\| mỗi clip | 2.68e-05 | 1.66e-04 | **4.36e-04** | 5.64e-03 |
| T6 max\|Δ\| mỗi clip | 3.29e-04 | — | 2.60e-02 | **0.2475** |

T3/T4 (biên độ tín hiệu): max 1.73e-05 / 3.58e-06. Tiêu chí 0.5 dB / 2.0 dB: **40/40 PASS**.

⚠ **Hạn chế phương pháp**: `compare.py` không phải bên độc lập — nó viết lại đúng biểu thức C++
bằng numpy. Nếu công thức C++ sai so với *huấn luyện* thì cả hai bên cùng sai. Vì vậy cần kiểm tra B.

## 2. Kiểm tra B — độc lập với `dsp_utils.py` + librosa (thêm trong đợt kiểm toán)

`AUDIT_DELIVERABLES/audit/tests/dsp_independent_check.py` dùng **đúng hàm đã dùng lúc huấn luyện**:

```
librosa.util.normalize → dsp_utils.apply_bandpass_filter (butter 5, [100,2000]) →
dsp_utils.pre_emphasis(0.97) → librosa.feature.melspectrogram(n_fft=1024, hop=625, n_mels=64,
fmin=100, fmax=2000, htk=False, norm='slaney') → power_to_db(ref=max, top_db=80)
```
rồi so với `s6_mel_db.f32` do `golden_dump` ghi ra (dùng `ai_dsp.h` thật).

Kết quả 40/40 clip (`evidence/dsp_independent_check.json`):

| | Min | Max |
|---|---|---|
| mean\|Δ\| (dB) | 2.4e-05 | 5.12e-03 |
| max\|Δ\| (dB) | 3.0e-04 | 0.2475 |
| corr | 1.000000 (mọi clip) | |
| khung đầu tiên có tín hiệu | train: {13, 15} = fw: {13, 15} | |
| số khung im lặng ở đầu | train: {13, 15} = fw: {13, 15} | |

⇒ Firmware tính mel **đúng pipeline huấn luyện** ở mức sai số 1e-4…2.5e-1 dB.
Mức 0.2475 dB cực đại nằm ở clip `29_pat175…` (có cả mean 5.6e-3 dB) — đây là sai khác do thứ tự
tính FFT/log10 dấu phẩy động, không phải lỗi cấu trúc.

## 3. Về tuyên bố "12/129 khung bị cắt" trong `BANG_SO_LIEU_CHUAN.md §4`

**CONTRADICTED.** Cả librosa (`center=True`, đệm 512 mẫu 0 hai đầu) và firmware (đệm `AI_N_FFT/2`
mẫu 0, khung tại `f*hop`) đều có **13 hoặc 15 khung đầu gần như im lặng** cho 40 clip — hoàn toàn
giống nhau. Không có "khung bị cắt".

Nguyên nhân tuyên bố này: bản firmware **cũ** có `AI_PAD 512` **cộng thêm** đệm của librosa
(đệm 2 lần) → lệch 1 khung và đúng là mất dữ liệu ở đuôi. Bản `AI_PAD 0` + `ai_frame_buf` (hiện ở
working tree, **chưa commit**) mới là bản đúng. Kiểm tra được điều này qua `git log`: `a536172`
(18/10) `AI_PAD 512` + pad reflect; `0fcc904` (02/11) reflect→zeros, vẫn `AI_PAD 512`; bản sửa chỉ
nằm ở working tree.

## 4. Về con số "3.133 dB trước khi sửa"

**UNVERIFIED.** Không có artifact nào trong repo tái tạo được 3.133 dB: `golden_old` (ngày
2026-11-05) cũng cho 7.75e-05 dB như binary hiện tại, tức nó đã mang ngữ nghĩa header mới. Con số
này chỉ có thể đến từ một bản build không còn trong repo → ghi `UNVERIFIED`, không dùng làm "trước/sau".

## 5. Kết luận
- DSP firmware **khớp** pipeline huấn luyện: bằng chứng độc lập, 40 clip, sai số ≤ 0.25 dB.
- Tuyên bố "cắt khung" là **sai** với mã hiện tại; đúng với mã cũ (working tree chưa commit).
- Lỗi thực sự, đáng lo: **bản sửa chưa được commit** ⇒ nếu clone repo và build, DSP sai trở lại.
  Đề nghị commit `ai_dsp.h` (xem `patch_log.md`, mục F-P2-A).
- Chưa kiểm tra được: DSP chạy trên **phần cứng thật** (float32 trên Xtensa, có/không có FPU, khác
  biệt do SPIRAM cache) — `BLOCKED`.
