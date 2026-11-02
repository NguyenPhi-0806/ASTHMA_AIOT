# In-domain data (phòng khách, INMP441) — v8.3

Sinh bởi `tools/build_features_indomain.py` từ:
- `ASTHMA_AIOT/tools/wav_receiver/dataset/{normal,cough}/*.wav` (thu bằng mạch)
- `.colab_local/Asthma_AI_Workspace/Processed_Dataset/2_Wheeze/*.wav` (ICBHI)

Kết quả **hiện hành**: `trainV8/features_v83_indomain.npz` (187 MB), dựa trên `features_v82.npz`.

| Nguồn | Cửa sổ | Nhãn | Group |
|---|---|---|---|
| base (giữ nguyên) | 13864 | 0..3 | theo bệnh nhân/file gốc |
| `normal` thu tại phòng (34 file) | 92 | 0 | `IND_normal_XXX` (mỗi file 1 group) |
| `cough` thu tại phòng (75 file) | 162 | 1 | `IND_cough_XXX` |
| wheeze ICBHI + nhiễu phòng, SNR 5–15 dB | 1012 | 2 | `ICBHI_<bệnh nhân>` (trùng group gốc, chống rò rỉ k-fold) |

Tổng 15130 cửa sổ, phân bố nhãn `[9924, 1268, 3002, 936]`.

> `features_v82_indomain.npz` (bản cũ, 186 MB) đã lỗi thời: build lúc chỉ có 25/75 clip cough.
> Xoá đi để khỏi upload nhầm.

## Chạy trên Colab

Upload **chỉ một** file `features_v83_indomain.npz` lên Drive `MyDrive/AI_Train/trainV8/`, rồi mở
`KFold_v83_Colab.ipynb` → Runtime T4 → Run all. Khoảng 40 phút.

Notebook chạy **2 arm trên cùng một file và cùng một phép chia fold**:

| arm | tập train | tập test |
|---|---|---|
| `base` | chỉ dữ liệu base (bỏ hết cửa sổ in-domain) | base **+** in-domain |
| `ind` | base + normal/cough thu tại phòng, normal được nhân bản `IND_REPEAT` lần | base **+** in-domain |

Vì tập test giống hệt nhau nên đây là so sánh **paired**, không phải hai lần chạy rời rạc.

### Vì sao không dùng lại `KFold_v82_Colab.ipynb`

1. Cell tìm file trong notebook v8.2 luôn gán lại `os.environ["KFOLD_FEATURES"]` về `features_v82.npz`
   → dòng `%env` không có tác dụng, chạy ra đúng v8.2 và ghi đè `kfold_v82_summary.json`.
2. `GroupKFold` chia lại khi thêm 109 group mới → 79% cửa sổ base đổi fold. Không so sánh được với v8.2.
   (Bản sklearn trên Colab khác bản local, cùng file vẫn ra phép chia khác — nên fold được **đọc lại từ
   chính `kfold_v82_fold*_probs.npz`**, không tính lại.)
3. `CAP_NORMAL` + oversample bốc ngẫu nhiên 3000 normal từ pool → 92 cửa sổ thu tại phòng chỉ còn ~1%
   lớp normal. Gần như không thể ảnh hưởng tới tỉ lệ false positive, tức là thí nghiệm không có power.

## Fold đóng băng

`trainV8/folds_v82.json` (922 group) do `tools/make_folds.py` sinh ra, đọc fold của 813 group base từ
`kfold_v82_fold*_probs.npz` và gán 109 group `IND_*` vào fold đang ít cửa sổ nhất.

Sinh lại sau khi thêm dữ liệu in-domain:

```bash
~/.venv-ai/bin/python tools/make_folds.py \
    --base trainV8/features_v82.npz \
    --indomain trainV8/features_v83_indomain.npz \
    --out trainV8/folds_v82.json
```

Không cần chạy lại nếu chỉ thêm file `.wav` rồi build lại — tên group `IND_*` giữ nguyên.

## Đánh giá

Chạy sau khi có đủ probs của 2 arm (notebook tự gọi ở cell cuối):

```bash
~/.venv-ai/bin/python tools/eval_v83_paired.py \
    --base <dir>/kfold_v83_base --indomain <dir>/kfold_v83_ind \
    --out <dir>/eval_v83_results
```

In ra bảng pooled (mỗi cửa sổ test đúng 1 lần, Wilson 95%) và bảng delta theo từng fold. Ba số chính:

1. **wheeze recall trên `source == "icbhi"`** — thêm dữ liệu phòng có làm hỏng ICBHI sạch không
2. **false positive trên `indomain` normal** — máy lạnh, nói chuyện (mục tiêu thật của sản phẩm)
3. **wheeze recall trên `indomain_wz`** — ICBHI + nhiễu phòng

## Giới hạn — phải ghi rõ trong báo cáo

- **Chưa có wheeze thật thu bằng INMP441.** `indomain_wz` chỉ là ICBHI + nhiễu, không chứng minh được
  khả năng bắt wheeze ngoài đời.
- **Chỉ có 92 cửa sổ normal in-domain (34 clip)**. Khoảng tin cậy của tỉ lệ false positive vẫn rộng
  khoảng ±10 điểm phần trăm — đây là smoke test, không phải bằng chứng.
- **Rò rỉ theo buổi thu**: group theo file, các clip cùng buổi thu vẫn có thể rơi vào train và test khác
  fold. Model có thể nhận ra "phòng" thay vì học bỏ nhiễu → điểm in-domain lạc quan hơn thực tế. Khi có
  nhiều buổi thu, đổi group sang `session`.
- **Nhiễu phòng chỉ trộn vào wheeze**, còn normal/cough chỉ có `augment` (nhiễu trắng SNR 15–30 dB).
  Model có thể học shortcut "ồn ⇒ wheeze" và tăng false positive trên clip normal ồn. Nếu kết quả đi
  ngược chiều, đây là nghi phạm đầu tiên.
- Clip 3s được pad lên 5s khi trích mel.

## Trộn nhiễu cho mọi lớp (`--noise-all`)

Mặc định script chỉ trộn nhiễu phòng vào **wheeze**. Hệ quả: model có thể học shortcut
"ồn ⇒ wheeze", và khi gặp normal ồn thật trong phòng thì lại thành "ồn ⇒ không phải wheeze" → recall sụp
trong khi FP trông đẹp.

`--noise-all` sinh thêm bản nhiễu cho **normal và cough** ở cùng dải SNR 5–15 dB, để nhiễu không còn mang
thông tin về nhãn:

```bash
~/.venv-ai/bin/python tools/build_features_indomain.py \
    --out trainV8/features_v83b_indomain.npz --noise-all --noisy-per-win 2
```

Các bản này mang `source = "indomain_noisy"` để **không trộn vào tỉ lệ false positive thật** khi đánh giá:

- `indomain_fp` — chỉ 92/254 cửa sổ thu thật (sạch)
- `indomain_noisy_fp` — bản trộn nhiễu, là augmentation, không phải mẫu thật

Khi train, bản sạch được nhân bản `IND_REPEAT` lần còn bản nhiễu giữ 1 lần (không nhân bản), để
augmentation không lấn át dữ liệu thật.

Không cần chạy lại `make_folds.py`: group `IND_*` giữ nguyên tên.

## Kiểm chất lượng bản ghi (quan trọng)

Buổi thu **2026-10-11** bị ghi quá gain: tiếng rùm dưới 100 Hz chiếm 97–99,6 % năng lượng và đẩy peak
lên 0,77–0,97. Sau khi lọc bỏ dải đó, phần 100–2000 Hz mà model dùng chỉ còn **0,4–2,9 %** — tức là
nhiễu nền của mạch, không phải âm thanh phòng.

Hậu quả khi đánh giá: 42/92 cửa sổ "normal phòng khách" là bản ghi lỗi, và chúng gây ra gần như toàn bộ
tỉ lệ false positive. Tách theo buổi:

| | A — 10-11 (ghi lỗi) | B — 11-02 (đúng) |
|---|---|---|
| số cửa sổ normal | 42 | 50 |
| FP @ T=0,4 | 81 % | **0 %** |
| FP @ T=0,5 | 69 % | **0 %** |
| FP @ T=0,86 | 19 % | **0 %** |

Nên **luôn chạy cổng chất lượng** khi build:

```bash
~/.venv-ai/bin/python tools/build_features_indomain.py \
    --out trainV8/features_v84_indomain.npz --min-inband 0.05
```

Ngưỡng 0,05 tách sạch hai buổi (A: 0,003–0,029 / B: 0,13–0,30) và loại đúng 9 clip normal + 2 clip cough
của buổi 10-11.

**Khi thu clip mới, kiểm ngay:**

- `peak` phải **< 0,3** khi phòng yên tĩnh (A đạt 0,77–0,97 → sai)
- năng lượng 100–2000 Hz phải **≥ 10 %** (A chỉ 0,4–2,9 %)
- ghi đủ dài ≥ 3 s, không đặt máy lên mặt bàn rung

## Đánh giá chéo buổi (leave-one-session-out)

Chia fold theo **file** không trả lời được câu "sang phòng khác còn dùng được không", vì trong mọi fold
model vẫn thấy clip cùng buổi với tập test. Muốn biết phải giữ lại **nguyên một buổi**.

```bash
# 1. chia fold theo buổi thu (mtime của file .wav gốc)
~/.venv-ai/bin/python tools/make_session_folds.py \
    --indomain trainV8/features_v84_indomain.npz \
    --out trainV8/folds_session.json --sessions-out trainV8/sessions.json

# 2. notebook riêng, cùng code, chỉ khác folds
python3 make_colab_kfold_v83.py \
    --folds trainV8/folds_session.json --sessions trainV8/sessions.json \
    --nb-out KSession_Colab.ipynb --name kfold_cs
```

Kết quả đọc y như v8.3, nhưng cột `indomain_fp` theo từng fold giờ là **buổi bị giữ lại**, không phải
"một phần của mọi buổi".

Điều kiện: cần **ít nhất 2 buổi có clip normal**. Hiện mới có 2 buổi (10-11 và 11-02) và buổi 10-11 là
bản ghi lỗi, nên **chưa chạy được** — phải thu buổi C.

File kết quả dùng tiền tố riêng (`kfold_cs_*`) để không lẫn với lượt chia theo file (`kfold_v83_*`).

## Chọn ngưỡng theo ngân sách false-positive

`sweep_val` lúc train chọn `T` để tối đa F-beta trên tập val (gần như toàn ICBHI sạch), nên không trả lời
được câu hỏi triển khai: *"cho phép 5% báo động nhầm trong phòng thì bắt được bao nhiêu wheeze?"*

```bash
~/.venv-ai/bin/python tools/pick_threshold.py \
    --probs <dir>/kfold_v83_ind --target-fpr 0.05
```

In ra: đường đánh đổi `T → FPR / recall / precision`, ngưỡng nhỏ nhất đạt ngân sách FP, và độ ổn định khi
áp cùng một `T` cho cả 5 fold.

## Thu thêm rồi cập nhật

```bash
~/.venv-ai/bin/python tools/build_features_indomain.py --out trainV8/features_v83_indomain.npz
```

Rồi upload lại file lên Drive. `--base` mặc định là `features_v82.npz`; nếu muốn bản 3 lớp (khớp
firmware v8.1) thì truyền `--base trainV8/features_v8.npz --out trainV8/features_v8_indomain.npz`
(khi đó phải sửa `assert NCLS == 4` trong `tools/kfold_v83_train.py`).
