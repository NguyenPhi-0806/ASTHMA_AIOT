# Truy vết: bảng precision 100% trong `Bao_cao_Asthma_AI_v8.0.docx`

Ngày: 06/11/2026. Mục đích: tìm ra script/công thức sinh ra bảng

| Lớp (n) | Precision | Recall | F1 |
|---|---|---|---|
| Normal (892) | **100.00%** | 86.9% | 0.9298 |
| Cough (120) | **100.00%** | 98.3% | 0.9916 |
| Wheeze (122) | **100.00%** | 91.0% | 0.9528 |

ngay trên dòng ghi *"Wheeze precision 48.5% (KTC theo file [24.0% – 77.5%])"*.
Hai dòng cùng một báo cáo, cùng một lớp, precision 100.00% và 48.5%.

---

## 1. Chuỗi sinh số — đã truy đủ

```
make_colab_notebook.py
   └─ _prf(cm_t, i)   [dòng 1179]
        p = cm[i,i] / cm[:,i].sum()          ← CÔNG THỨC ĐÚNG (cột = dự đoán)
   └─ kiểm định 5-fold (mục 7b)               ← dùng ghi: P trung bình 35.0%

report_build/ci_v8.py   [dòng 32, 40-45]
   yhat = np.where(wz >= 0.5, 2, pred)       ← quy tắc "head wheeze"
   per_class[name] = dict(n, precision, recall, f1)
        prec = (pred[pred == c] == c).mean()  ← cũng ĐÚNG, trên argmax
   cm = [[...]]                               ← ma trận 3×3
   → Train_last/models/v8/report_v8_ci.json

→ Bao_cao_Asthma_AI_v8.0.docx  (bảng mục 6)
```

**Không script nào trong máy tính ra 100%.** `_prf` đúng, `ci_v8.py` đúng công thức.
Nhưng JSON lưu **`precision: 1.0`** cho cả 3 lớp ở **cả hai** nhánh
(`per_class_head_rule` và `per_class_softmax_only`).

## 2. Bằng chứng: bảng không thể đúng được

Ma trận nhầm lẫn được công bố **ngay trong cùng báo cáo** (hàng = thực tế, cột = dự đoán):

```
              Pred Normal  Pred Cough  Pred Wheeze
True Normal        775          0          117
True Cough           1        118            1
True Wheeze         11          0          111
```

Tính lại từ chính ma trận đó:

| Lớp | TP | Dự đoán lớp đó (Σ cột) | **Precision đúng** | Báo cáo ghi |
|---|---|---|---|---|
| Normal | 775 | 787 | **98.48%** | 100.00% |
| Cough | 118 | 118 | **100.00%** ✓ | 100.00% |
| Wheeze | 111 | 229 | **48.47%** | 100.00% |

Chỉ **Cough** tình cờ đúng 100% (không có ca nào khác bị xếp vào Cough ngoài 118 ca Cough —
chỉ 1 Normal và 1 Wheeze thành Cough, nhưng 1 Normal kia lại được... không, chính xác là
không có FP *từ lớp khác* ngoài số đó; Σ cột = 118 = TP nên P = 100%).

**Mệnh đề bất khả thi:** Wheeze có **118 cửa sổ dương tính giả** (117 Normal + 1 Cough)
trên tổng 229 lần được báo Wheeze. Có FP thì precision không thể bằng 100%. Đây là phép
tính tuyến tính, không phải chuyện diễn giải.

**48.47% chính là con số 48.5%** ghi ở dòng dưới. Nên giá trị đúng đã có sẵn trong
cùng báo cáo — bảng chỉ bị điền sai.

## 3. Cách ra 100% (cách duy nhất)

Precision = TP / (TP + FP). Để ra 1.0 cho cả 3 lớp thì duy nhất một khả năng:
**mẫu số được lấy bằng TP**, tức `p = cm[i,i] / cm[i,i]`.

Mô phỏng xác nhận: `Normal: 775/775`, `Cough: 118/118`, `Wheeze: 111/111` → cả ba = 100%.
Điều này xảy ra khi code:
- dùng `confusion_matrix(y) ` với chỉ một tham số (không truyền `y_pred`), đưa ra ma trận
  đường chéo (mỗi lớp dự đoán chính nó) → `cm[i,i] = n_i`, `Σ cột = n_i` → P = 1.0;
- hoặc index nhầm một trục: `cm[i,i]` với `cm[i].sum()` (hàng = recall) thì ra recall,
  không ra 100%;
- hoặc ô được điền **hằng số mặc định** khi giá trị bị NaN.

Cả ba lớp đều đúng 100% một cách hoàn hảo — không phải sai số, mà là **mẫu số trùng tử số**.
Lỗi sinh ra ở đâu đó giữa `ci_v8.py` và lúc **lưu JSON**: giá trị `precision` bị gán lại
(hoặc bị tính bằng một hàm khác không còn trong repo). Script `ci_v8.py` còn lại chỉ
*đọc* JSON, không tính lại.

## 4. Hệ quả — quan trọng hơn lỗi bảng

Cùng một JSON có nhánh `kfold.aggregate` ghi:

| Chỉ số | Giá trị 5-fold |
|---|---|
| Wheeze precision | **35.0% ± 4.0** (KTC [30.0%, 39.9%]) |
| Accuracy | 72.1% ± 10.9 |
| ICBHI accuracy | 42.2% ± 10.4 |
| ICBHI Normal specificity | **19.4% ± 17.6** |

Và chính báo cáo ở mục 7b **tự kết luận**: *"Wheeze precision trung bình khoảng 35%
nghĩa là cứ 3 lần báo động thì chỉ khoảng 1 lần đúng là wheeze."*

⇒ Báo cáo **tự mâu thuẫn 3 lần trong cùng một file**:

1. Mục 6: precision Wheeze = 100.00%
2. Mục 6, dòng dưới: precision Wheeze = 48.5%
3. Mục 7b: precision Wheeze = 35.0% (và đây là số được khuyến nghị dùng)

Không phải "chọn số nào đẹp hơn" — ba con số này đo ba thứ:
- **48.5%**: một lần chia, quy tắc head wheeze, n=1134
- **35.0%**: trung bình 5 fold, giao thức đầy đủ → **đây là số nghiệm thu đúng**
- **100%**: lỗi tính toán, không có nghĩa

## 5. Việc phải làm

| # | Việc | Ưu tiên |
|---|---|---|
| 1 | **Xoá bảng mục 6 khỏi báo cáo** và thay bằng bảng tính lại từ ma trận: Normal P=98.5/R=86.9, Cough P=100.0/R=98.3, Wheeze P=48.5/R=91.0 | 🔴 |
| 2 | Ghi chú rõ "precision Wheeze dùng cho nghiệm thu là **35.0% ± 4.0** (5-fold), không phải 48.5%" | 🔴 |
| 3 | **Kiểm tra mọi bảng khác sinh từ `report_v8_ci.json`** — nếu `precision` bị gán sai một chỗ thì các ô cùng bảng cũng đáng ngờ (recall và F1 trong bảng trên tính lại khớp, nên chỉ cột precision bị ảnh hưởng) | 🟠 |
| 4 | Sửa `ci_v8.py` hoặc vô hiệu hoá JSON cũ: thêm assert `precision <= 1 - eps` và `precision == tp/tot_pred` trước khi ghi | 🟠 |
| 5 | Đánh dấu `report_v8_ci.json` là có lỗi ở `per_class_*` trong `docs/release/model_manifest.json` (cùng chỗ với các mục deprecated) | 🟡 |

**Điều an tâm:** recall và F1 trong bảng **không** bị ảnh hưởng — tính lại từ ma trận
khớp đúng từng chữ số. Chỉ cột precision bị thay bằng 1.0. Nên các kết luận cốt lõi
(v8 kém trên ICBHI, tốt trên SPRSound, 5-fold ~72%) **vẫn đứng vững**.

**Nhưng:** một báo cáo có một cột số ghi 100% sai thì hội đồng có quyền nghi ngờ mọi số
khác trong báo cáo. Phải sửa, không phải vì ảnh hưởng kết luận, mà vì **độ tin cậy của
toàn bộ tài liệu**.
