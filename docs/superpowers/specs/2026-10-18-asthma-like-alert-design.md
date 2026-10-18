# Cảnh báo "giống hen" — Ho hoặc Khò khè → ASTHMA_LIKE

Ngày: 2026-10-18
Trạng thái: **chờ bạn duyệt** (chưa code gì)

## 1. Vì sao

Ba thứ đang lệch nhau:

| Nguồn | Nói gì |
|---|---|
| Mô tả đề tài (bạn viết) | "Phát hiện âm thanh **ho và khò khè**"; nhận diện **Thở bình thường / Ho / Khò khè**; "cảnh báo khi phát hiện điều kiện bất thường" |
| Repo tham chiếu | Model **2 lớp** Asthma / Non-Asthma; lớp "hen" = các file `*Wheezing*` (xem `P5_Kiem_Tra_Raw_Qua_Micro/Danh_Sach_Mau_Phat_Loa.csv`) |
| `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` dòng 20 | Nhãn hiển thị là `ASTHMA_LIKE` / `NON_ASTHMA` |

Nhưng dashboard đang không làm vậy:
- `dashboard/store.py:7` — nhãn `COUGH` đứng riêng, và **`ALERT_EVENTS = {3, 4}`** tức **ho không hề gây cảnh báo**.
- `Final_Project_NCKH/Dashboard_Qt6/store.py:7` — thậm chí `COUGH` bị xếp vào `NON_ASTHMA`.

Và báo cáo đang lấy "Wheeze F1 0.58" làm số chính, khiến dự án trông như thất bại trong khi yêu cầu thật chỉ là **cảnh báo khi có âm thanh hô hấp bất thường**.

## 2. Quyết định (chặng 1)

- **Giữ model 3 lớp** Normal / Ho / Khò khè. **Không train lại.** Model đã đúng 3 lớp như mô tả đề tài.
- **Tầng cảnh báo là 2 mức**, tách khỏi tầng nhãn:
  - Event `1 NORMAL` → `NON_ASTHMA`
  - Event `2 COUGH`, `3 SUSPECTED_WHEEZE`, `4 WHEEZE` → `ASTHMA_LIKE` **và có cảnh báo**
  - Event `5 UNCERTAIN`, `6 BAD_AUDIO` → hiện nhưng **không cảnh báo**
- Nhãn phụ (Ho / Khò khè) vẫn hiện trên từng dòng sự kiện, để không mất thông tin 3 lớp.
- **Nghiệm thu theo đúng cách repo gốc**: phát file WAV qua loa, cách mic 10–20 cm.

## 3. Việc phải sửa (chặng 1)

| # | File | Sửa gì |
|---|---|---|
| 1 | `dashboard/store.py` | `EVENT_LABELS[2] = "ASTHMA_LIKE"` + thêm nhãn phụ; `ALERT_EVENTS` thêm `2` |
| 2 | `tests/test_dashboard_store.py` | kỳ vọng mới: event 2 → `ASTHMA_LIKE`, có alert |
| 3 | `tests/test_docs.py` | token `"60.3"`/`ASTHMA_LIKE` — cập nhật theo tài liệu mới |
| 4 | `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md` | mục *Acceptance numbers*: bỏ "Wheeze recall 60.3%" đứng một mình, thay bằng quy tắc cảnh báo + số 3 lớp |
| 5 | `generate_v2.js` + `Bao_cao_Asthma_AI_v2.0.docx` | số chính của báo cáo: mô tả bài toán 3 lớp + quy tắc cảnh báo, không lấy F1 thở rít làm đầu đề |
| 6 | `Final_Project_NCKH/Dashboard_Qt6/store.py` | **đồng bộ đầy đủ** theo `dashboard/store.py`: đổi nhãn + mang sang dedup, cooldown, cổng tin cậy `ALERT_MIN_CONF`, lưu lịch sử (bản đóng gói đang thiếu hết) |

**Firmware và Gateway không phải sửa.** `main.ino:71` đã gửi packet cho cả `COUGH` và `WHEEZE`; Gateway chỉ chuyển tiếp event. Model, header, ngưỡng VAD, input 16 kHz/5 s/FFT 1024/hop 625/Mel 64×129 — **không đụng tới**.

## 4. Non-goals chặng 1

- Không train lại, không đổi model, không đổi ngưỡng.
- Không sửa firmware/gateway.
- **Chưa làm tiếng ho ngoài đời của bạn** — đó là chặng 2.

## 5. Anti-goals (làm sai nếu vi phạm)

- Gọi `ASTHMA_LIKE` là "chẩn đoán". Nhãn = mẫu âm thanh gợi ý.
- Để `UNCERTAIN` gây cảnh báo (spam).
- Đổi input model để "cho dễ".

## 6. Tiêu chí nghiệm thu chặng 1

**Định nghĩa "một lần thử"** (nếu không chốt thì 8/10 và 2/10 không đo được):
một lần thử = **một lần bấm CHECK cho một file**, đếm **dòng sự kiện** trong Dashboard. Khoảng cách giữa hai lần ≥ 35 s (cooldown firmware 30 s cho WHEEZE, cooldown dashboard 30 s). Một lần bị cooldown chặn **không tính là một lần thử** — phải bấm lại sau khi hết cooldown.

Thiết bị đeo/cố định đúng vị trí dùng thật (~30 cm), loa cách mic 15 cm, âm lượng loa cố định trong suốt phép đo:

1. Phát 10 file `*Wheezing*` **chưa từng có trong tập luyện** → **≥ 8/10** lần Dashboard hiện `ASTHMA_LIKE`, đúng device, seq tăng dần, không trùng.
2. Phát 10 file không-hen cùng điều kiện → **≤ 2/10** lần hiện `ASTHMA_LIKE`.
3. **Ánh xạ cảnh báo**: event `COUGH` (2) và `WHEEZE` (4) đều đi tới `ASTHMA_LIKE` có cảnh báo; event `NORMAL` (1) không cảnh báo; `UNCERTAIN` (5) không cảnh báo. Kiểm bằng cách **bơm thẳng một bản ghi event=2 và event=4 vào đường chạy thật** (gateway → dashboard), **không** dựa vào việc máy tự nhận ra tiếng ho của bạn — vì §8 đã nói nó đang nhận sai. Nhận dạng ho thật là tiêu chí của **chặng 2**, không phải chặng này.
4. Cảnh báo vẫn chịu cổng tin cậy `ALERT_MIN_CONF = 30`: event 2/3/4 có conf < 30 thì **ghi sự kiện nhưng không lên danh sách cảnh báo**. Đây là chủ ý, không phải lỗi.
5. pytest xanh, 4 host test xanh, cả 2 `pio run` SUCCESS.
6. Báo cáo/tài liệu không còn lấy F1 thở rít làm số chính.

*Ngưỡng 8/10 và 2/10 là mục tiêu, chưa đo được.* Cảnh báo trước: `MODEL_v2.0_FREEZE.txt` ghi `t_alert = 0.05` với **precision VAL chỉ 52,3%**, nên tiêu chí 2 (báo nhầm trên file không-hen) **có khả năng trượt**. Chặng 1 **đo lần đầu và ghi lại số thật**, không chỉnh ngưỡng trong cùng lần chạy. Nếu trượt thì đó là dữ liệu để bạn quyết bước sau (xem §10).

## 7. Việc bạn phải cung cấp

- **10 file `*Wheezing*` chưa từng được luyện.** Có hai cách, thử cách rẻ trước:
  1. **Phục hồi tập test cũ.** Máy tính đã có sẵn toàn bộ dữ liệu tại `.colab_local/Asthma_AI_Workspace/Processed_Dataset/` — Normal 2720, Ho 2312, Wheeze 1012 file — và `Train_last/reports/manifest.csv` (5961 dòng) có cột `group` = tên bệnh nhân. Tập test cũ có **58 cửa sổ Wheeze** (confusion `[[259,2,25],[0,222,0],[24,0,34]]`, tổng 1698 mẫu), chia theo bệnh nhân (`group-split patient`) nên có thể dựng lại được **nếu tìm ra code chia**. Việc đầu tiên của chặng 1 là đi tìm code chia đó (Colab notebook / script). Nếu dựng lại được thì **không phải tải gì cả** — và đây đúng là cách repo gốc làm: `Danh_Sach_Mau_Phat_Loa.csv` trỏ vào `Dataset_Chia\Asthma\test\...`, tức họ cũng phát loa bằng chính file test của họ.
  2. Nếu không dựng lại được: tải 10 file `*Wheezing*` **mới, thuộc bệnh nhân không có trong manifest** từ ICBHI (Kaggle — bạn có key).
- **File không-hen tốt hơn 8 file đang có.** 7/8 file local là bệnh nhân 110 — chính `Test_Report.txt` ghi *"audit 49 ca Normal↔Wheeze tập trung BN151/110 (nhãn ICBHI nhiễu)"*. Nghĩa là dùng BN110 làm mốc "không hen" thì tiêu chí 2 có thể trượt vì **nhãn bẩn**, không phải vì model. Ưu tiên: normal của bệnh nhân khác trong tập test cũ, hoặc thu trực tiếp tiếng phòng/thở bình thường bằng chính node.
- Xác nhận danh sách file để tôi không chọn nhầm.

## 8. Chặng 2 (ghi lại, chưa làm)

Tiếng **ho thật của bạn** qua mic của máy hiện vẫn bị nhận là `NORMAL` — lỗi miền dữ liệu, không phải lỗi code. Chặng 2: thu dữ liệu ho thật bằng `auto_on` + `tools/wav_receiver/pc_wav_receiver.py`, fine-tune trên Colab, fit lại T, nghiệm thu lại. **Bắt đầu khi bạn nói chặng 1 xong.**

## 9. Những chỗ tôi tự quyết (bạn kiểm lại khi đọc)

- `COUGH` để mức cảnh báo **"watch"** (nhẹ), `WHEEZE` mức **"high"**. Lý do: ho là dấu hiệu chung, thở rít đặc trưng hen hơn. Muốn ho cũng "high" thì nói một câu là đổi.
- Giữ nhãn phụ Ho/Khò khè trên từng dòng sự kiện thay vì ẩn hẳn đi.
- **Giữ cổng tin cậy `ALERT_MIN_CONF = 30`** cho cả event 2 (ho) — không bỏ, vì bỏ là spam cảnh báo.
- **Số cho báo cáo lấy từ bản float32 đang chạy** (`-DAI_USE_FLOAT_MODEL=1`), không lấy QAT int8: acc 91,0 — Normal F1 0,910 / Ho F1 0,996 / Khò khè F1 0,581, macro F1 0,829. Số QAT (89,4 / delta 0,71) giữ lại thành một dòng phụ nói về mất mát do lượng tử hoá. Lý do: firmware đang chạy float32, lấy số của model không chạy là sai.
- **Không sửa model, không sửa firmware, không sửa gateway** — kể cả khi tiêu chí trượt (xem §10).

## 10. Hai chỗ bạn đã chốt

1. **Tiêu chí 2 trượt → ghi số thật rồi dừng.** Không chỉnh `t_alert`/`t_confirm`/temperature trong chặng 1. Con số trượt được ghi vào báo cáo như hạn chế đã biết của model.
2. **Bản đóng gói `Final_Project_NCKH/Dashboard_Qt6/` được đồng bộ đầy đủ** theo `dashboard/store.py`. Đây là phần diff lớn nhất của chặng 1 — bản đóng gói đang thiếu dedup, cooldown, cổng tin cậy và lưu lịch sử, nên phải mang sang cả bốn thứ đó, không chỉ đổi nhãn.

## 11. Việc chặng 1 không được đụng vào

- Input model: 16 kHz / 5 s / 80000 mẫu / FFT 1024 / hop 625 / Mel 64×129 / `top_db 80`.
- `Train_last/esp32_headers/*` (model, header, ngưỡng, temperature).
- `ASTHMA_AIOT/firmware/**` và `ASTHMA_AIOT/gateway/**`.
- Bất kỳ phép train/lượng tử hoá nào.
