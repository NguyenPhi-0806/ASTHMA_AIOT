# Cảnh báo "giống hen" (Ho hoặc Khò khè → ASTHMA_LIKE) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dashboard báo `ASTHMA_LIKE` cho cả tiếng ho và tiếng khò khè (không chỉ khò khè), và bản dashboard đóng gói nộp NCKH chạy đúng bằng bản đang demo.

**Architecture:** Không đụng model, firmware, gateway. Chỉ đổi **tầng nhãn/cảnh báo của dashboard**: event 2/3/4 → `ASTHMA_LIKE` và có cảnh báo (2 mức watch/high), event 1 → `NON_ASTHMA`, event 5/6 hiện nhưng không cảnh báo. Nhãn phụ Ho/Khò khè dùng lại ô `session.sub` đã có sẵn trong QML, không phải sửa QML. Sau đó đồng bộ `store.py`, `app.py`, `mqtt_bridge.py`, `qml/Main.qml` sang bản đóng gói (bản này chậm 4 ngày, thiếu dedup/cooldown/cổng tin cậy/lưu lịch sử).

**Tech Stack:** Python 3.11 + pytest; Qt6/QML (chỉ đọc, không sửa); Node.js + `docx` cho báo cáo; PlatformIO (chỉ để chạy lại kiểm tra, không sửa gì).

**Spec:** `docs/superpowers/specs/2026-10-18-asthma-like-alert-design.md`

## Global Constraints

Các giá trị dưới đây lấy nguyên văn từ spec. Mọi task đều phải tôn trọng:

- Input model **không được đổi**: 16 kHz / 5 s / 80.000 mẫu / FFT 1024 / hop 625 / Mel 64×129 / `top_db` 80.
- **Không sửa** `Train_last/esp32_headers/*`, `ASTHMA_AIOT/firmware/**`, `ASTHMA_AIOT/gateway/**`.
- **Không train lại**, không chỉnh `t_alert`, `t_confirm`, `temperature`.
- Nhãn `ASTHMA_LIKE` = **mẫu âm thanh gợi ý**, không phải chẩn đoán y khoa.
- Cổng tin cậy: `ALERT_MIN_CONF = 30`. Cooldown: `ALERT_COOLDOWN_MS = 30000`.
- Mức cảnh báo: Ho = `"watch"`, Khò khè = `"high"`.
- Số cho tài liệu/báo cáo lấy từ **bản float32 đang chạy trên mạch** (`-DAI_USE_FLOAT_MODEL=1`): accuracy 91,0; macro F1 0,829; Normal F1 0,910; Ho F1 0,996; Khò khè F1 0,581; Wheeze PR-AUC 0,415; test n=58 cửa sổ Wheeze. Số QAT int8 (89,4 / delta 0,71) chỉ giữ thành **một dòng phụ**.
- Trước khi kết thúc: `pytest` xanh, 4 host test (`STATE`/`SESSION`/`SECURE`/`GW_LINK`) xanh, `pio run -e esp32dev` và `pio run -e esp32gw` SUCCESS.

## Review Focus

Năm chỗ dễ vỡ nhất khi người dùng thật đụng vào, kèm test đã giao cho task tương ứng:

1. **Ho yếu (conf < 30) mà vẫn lên danh sách cảnh báo** → spam. Phải: ghi sự kiện, không cảnh báo. (Task 1)
2. **Hai cơn ho trong 30 giây** → phải ghi đủ sự kiện nhưng chỉ một cảnh báo. (Task 1)
3. **Bản ghi thiếu `node_id`** (GW cũ) → dedup/cooldown không được crash, và hai node khác nhau không được chặn cooldown của nhau. (Task 1 — đã có test cũ giữ nguyên)
4. **Event 5/6 (UNCERTAIN/BAD_AUDIO)** không được biến thành `ASTHMA_LIKE` chỉ vì nằm cạnh 2/3/4 trong bảng nhãn. (Task 1 — đã có test cũ giữ nguyên)
5. **Dashboard đóng gói nộp NCKH hiển thị khác bản demo** (vì chậm 4 ngày) → hội đồng thấy một đằng, demo một nẻo. (Task 3)

---

### Task 1: Event 2 (Ho) → ASTHMA_LIKE và có cảnh báo

**Files:**
- Modify: `dashboard/store.py:7-10`
- Test: `tests/test_dashboard_store.py:48-57` (sửa) + test mới trong cùng file

**Interfaces:**
- Consumes: không (task đầu).
- Produces: `EVENT_LABELS[2] == "ASTHMA_LIKE"`; `ALERT_EVENTS == {2: "watch", 3: "watch", 4: "high"}`. Các task sau (2, 3, 5) dựa vào đúng hai giá trị này. Bản ghi `parse_record` giữ nguyên khoá `event` (số 0..6) — Task 2 cần nó.

- [ ] **Step 1: Sửa test cũ cho khớp luật mới (đây là test đỏ)**

Trong `tests/test_dashboard_store.py`, hàm `test_alert_levels_cover_all_events`:

```python
def test_alert_levels_cover_all_events():
    s = Store()
    for ev in (0, 1, 5, 6):            # bo 2 ra: ho gio CO canh bao
        s.add(parse_record(('{"seq":%d,"node":{"event":%d,"conf":50},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}' % (ev, ev)).encode()))
    assert len(s.alerts) == 0          # chi 2/3/4 bao dong
    s.add(parse_record(b'{"seq":10,"node":{"event":3,"conf":50},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}'))
    assert len(s.alerts) == 1 and s.alerts[0]["level"] == "watch"
    assert s.events[0]["label"] == "ASTHMA_LIKE"
    assert parse_record(b'{"seq":11,"node":{"event":5,"conf":50},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":1}')["label"] == "UNCERTAIN"
    assert parse_record(b'{"seq":12,"node":{"event":2,"conf":55},"valid_mask":0,"rssi_dbm":-70,"gw_ts_ms":2}')["label"] == "ASTHMA_LIKE"
```

Và thêm test mới ngay dưới `test_alert_conf_threshold_and_cooldown`:

```python
def test_cough_alerts_asthma_like():
    from dashboard.store import Store, parse_record
    s = Store()
    assert s.add(parse_record(_rec(1, 2, 20, 0))) is True    # ho, conf 20 < 30
    assert len(s.alerts) == 0                                 # khong bao, nhung co event
    assert s.events[0]["label"] == "ASTHMA_LIKE"
    assert s.add(parse_record(_rec(2, 2, 70, 0))) is True
    assert len(s.alerts) == 1 and s.alerts[0]["level"] == "watch"
    assert s.add(parse_record(_rec(3, 2, 70, 5000))) is True  # trong cooldown 30s
    assert len(s.alerts) == 1                                 # khong bao lap
```

- [ ] **Step 2: Chạy test để thấy nó đỏ**

Run: `report_build/.venv/bin/python -m pytest tests/test_dashboard_store.py -q`
Expected: FAIL — `test_alert_levels_cover_all_events` (event 2 vẫn ra `COUGH`, và vẫn không cảnh báo) và `test_cough_alerts_asthma_like` (0 cảnh báo thay vì 1).

- [ ] **Step 3: Sửa `dashboard/store.py` hai dòng**

Dòng 7-9 — event 2 chuyển sang nhãn cảnh báo, và ghi rõ nó là lớp phụ:

```python
EVENT_LABELS = {0: "NON_ASTHMA", 1: "NON_ASTHMA", 2: "ASTHMA_LIKE",
                3: "ASTHMA_LIKE", 4: "ASTHMA_LIKE",
                5: "UNCERTAIN", 6: "BAD_AUDIO"}
```

Dòng 10 — thêm mức cảnh báo cho ho:

```python
ALERT_EVENTS = {2: "watch", 3: "watch", 4: "high"}
```

Cập nhật comment dòng 9 cho đúng thực tế mới: Ho (2), SUSPECTED (3) = `watch`; WHEEZE (4) = `high`; 5/6 hiện màu xám, không cảnh báo.

- [ ] **Step 4: Chạy lại toàn bộ pytest**

Run: `report_build/.venv/bin/python -m pytest tests/ -q`
Expected: PASS toàn bộ (các test khác không đổi hành vi; `test_e2e.py` vẫn xanh vì event 2 trong đó bị cooldown 30 s chặn — nếu nó đỏ thì dừng lại báo, đừng sửa test_e2e).

- [ ] **Step 5: Commit**

```bash
git add dashboard/store.py tests/test_dashboard_store.py
git commit -m "feat(dashboard): ho va kho khe deu bao ASTHMA_LIKE"
```

---

### Task 2: Nhãn phụ Ho / Khò khè trên dashboard

**Files:**
- Modify: `dashboard/app.py:38-52`
- Test: `tests/test_dashboard_view.py` (tạo mới)

**Interfaces:**
- Consumes: từ Task 1 — bản ghi có khoá `event` (0..6) và `label` (`ASTHMA_LIKE` cho 2/3/4).
- Produces: `_view_session(events)["sub"]` là `"Ho"`, `"Khò khè"`, `"Kiem tra mic / do lai"`, `"Do tin cay thap"` hoặc `""`. Không task nào khác dùng, nhưng QML `Main.qml:38` hiển thị thẳng chuỗi này.

- [ ] **Step 1: Viết test mới (đỏ)**

Tạo `tests/test_dashboard_view.py`:

```python
"""Nhan phu tren dashboard: phan biet ho va kho khe nhung cung la ASTHMA_LIKE."""
from dashboard.app import _view_session


def _e(event, label, conf=60):
    return {"event": event, "label": label, "conf": conf, "seq": 1}


def test_sub_tach_ho_va_kho_khe():
    assert _view_session([_e(2, "ASTHMA_LIKE")])["sub"] == "Ho"
    assert _view_session([_e(4, "ASTHMA_LIKE")])["sub"] == "Khò khè"
    assert _view_session([_e(3, "ASTHMA_LIKE")])["sub"] == "Khò khè"


def test_sub_khong_de_lenh_nhan_khac():
    assert _view_session([_e(5, "UNCERTAIN")])["sub"] == "Kiem tra mic / do lai"
    assert _view_session([_e(1, "NON_ASTHMA", conf=10)])["sub"] == "Do tin cay thap"
    assert _view_session([_e(1, "NON_ASTHMA", conf=90)])["sub"] == ""
    assert _view_session([])["sub"] == ""
```

(`dashboard/app.py` chỉ import `json`/`os`/`sys` ở cấp module — PySide6 nằm trong `try/except` — nên test import được trong venv không có PySide6.)

- [ ] **Step 2: Chạy test để thấy nó đỏ**

Run: `report_build/.venv/bin/python -m pytest tests/test_dashboard_view.py -q`
Expected: FAIL — `assert '' == 'Ho'` (nhánh `sub` hiện chỉ xử lý UNCERTAIN/BAD_AUDIO và conf thấp).

- [ ] **Step 3: Sửa `_view_session` trong `dashboard/app.py:41-49`**

Chèn nhánh theo `event` **trước** nhánh `conf < 30`, để một cơn ho yếu vẫn nói được là "Ho" chứ không chỉ "Độ tin cậy thấp":

```python
    e = events[0]
    label = e.get("label", "-")
    conf = e.get("conf", 0)
    if label in ("UNCERTAIN", "BAD_AUDIO"):
        sub = "Kiem tra mic / do lai"
    elif e.get("event") == 2:
        sub = "Ho"
    elif e.get("event") in (3, 4):
        sub = "Khò khè"
    elif conf < 30:
        sub = "Do tin cay thap"
    else:
        sub = ""
```

- [ ] **Step 4: Chạy lại toàn bộ pytest**

Run: `report_build/.venv/bin/python -m pytest tests/ -q`
Expected: PASS toàn bộ.

- [ ] **Step 5: Commit**

```bash
git add dashboard/app.py tests/test_dashboard_view.py
git commit -m "feat(dashboard): hien nhan phu Ho / Kho khe"
```

---

### Task 3: Đồng bộ bản dashboard đóng gói nộp NCKH

**Files:**
- Modify: `Final_Project_NCKH/Dashboard_Qt6/store.py`, `Final_Project_NCKH/Dashboard_Qt6/app.py`, `Final_Project_NCKH/Dashboard_Qt6/mqtt_bridge.py`, `Final_Project_NCKH/Dashboard_Qt6/qml/Main.qml`
- Test: `tests/test_dashboard_packaged.py` (tạo mới)

**Interfaces:**
- Consumes: `dashboard/store.py`, `dashboard/app.py`, `dashboard/mqtt_bridge.py`, `dashboard/qml/Main.qml` sau Task 1 và 2.
- Produces: không có API mới. Hợp đồng là **4 file đóng gói phải giống byte-for-byte bản chạy**.

- [ ] **Step 1: Viết test mới (đỏ)**

Tạo `tests/test_dashboard_packaged.py`:

```python
"""Ban dong goi nop NCKH phai chay dung bang ban demo (truoc day cham 4 ngay)."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "Final_Project_NCKH", "Dashboard_Qt6")
LIVE = os.path.join(ROOT, "dashboard")
FILES = ["store.py", "app.py", "mqtt_bridge.py", "qml/Main.qml"]


def test_dong_goi_giong_ban_chay():
    for f in FILES:
        a = open(os.path.join(PKG, f), "rb").read()
        b = open(os.path.join(LIVE, f), "rb").read()
        assert a == b, f


def test_dong_goi_bao_duoc_ca_ho():
    spec = importlib.util.spec_from_file_location("pkg_store", os.path.join(PKG, "store.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    assert m.EVENT_LABELS[2] == "ASTHMA_LIKE"
    assert m.ALERT_EVENTS[2] == "watch"
```

- [ ] **Step 2: Chạy test để thấy nó đỏ**

Run: `report_build/.venv/bin/python -m pytest tests/test_dashboard_packaged.py -q`
Expected: FAIL 2 test — `AssertionError: store.py` (file đóng gói còn cũ) và `assert 'NON_ASTHMA' == 'ASTHMA_LIKE'`.

- [ ] **Step 3: Chép 4 file từ bản chạy sang bản đóng gói**

```bash
cp dashboard/store.py dashboard/app.py dashboard/mqtt_bridge.py Final_Project_NCKH/Dashboard_Qt6/
cp dashboard/qml/Main.qml Final_Project_NCKH/Dashboard_Qt6/qml/Main.qml
```

Không sửa gì thêm. Bản chạy đã có dedup, cooldown, cổng tin cậy, lưu lịch sử (`Store(path=...)`), hiển thị `drops`, nhãn xám cho UNCERTAIN/BAD_AUDIO, và ô `session.sub` — QML đóng gói cũ chưa có `session.sub` nên phải chép cả QML.

- [ ] **Step 4: Kiểm tra app đóng gói import được và chạy self-test**

Run:
```bash
cd Final_Project_NCKH/Dashboard_Qt6 && python3 -c "import ast,sys; [ast.parse(open(f).read()) for f in ('store.py','app.py','mqtt_bridge.py')]; print('parse OK')"
```
Expected: `parse OK` (không cần PySide6 — chỉ kiểm cú pháp; nếu máy có PySide6 thì chạy thêm `python3 app.py --selftest`).

- [ ] **Step 5: Chạy lại toàn bộ pytest**

Run: `report_build/.venv/bin/python -m pytest tests/ -q`
Expected: PASS toàn bộ, gồm `tests/test_dashboard_packaged.py`.

- [ ] **Step 6: Commit**

```bash
git add Final_Project_NCKH/Dashboard_Qt6 tests/test_dashboard_packaged.py
git commit -m "chore(nckh): dong bo dashboard dong goi theo ban dang chay"
```

---

### Task 4: Tài liệu sản phẩm — số chính và quy tắc cảnh báo

**Files:**
- Modify: `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md:19-34`
- Test: `tests/test_docs.py:22-24`

**Interfaces:**
- Consumes: `EVENT_LABELS`/`ALERT_EVENTS` từ Task 1 (để mô tả đúng luật).
- Produces: không có API. Hợp đồng là **chuỗi token** mà `tests/test_docs.py` kiểm tra.

- [ ] **Step 1: Sửa test token (đỏ)**

Thay `test_product_numbers` trong `tests/test_docs.py`:

```python
def test_product_numbers():
    s = open(_p("Docs_NCKH/NCKH_PRODUCT_DEFINITION.md")).read()
    for token in ["91.0", "0.829", "0.581", "ASTHMA_LIKE", "NON_ASTHMA", "89.4"]:
        assert token in s, token
```

- [ ] **Step 2: Chạy test để thấy nó đỏ**

Run: `report_build/.venv/bin/python -m pytest tests/test_docs.py -q`
Expected: FAIL — thiếu `91.0` (tài liệu còn dùng 89.4 làm số chính).

- [ ] **Step 3: Viết lại mục "Acceptance numbers" và thêm mục quy tắc cảnh báo**

Trong `Docs_NCKH/NCKH_PRODUCT_DEFINITION.md`, thay khối *Acceptance numbers (measured)* (dòng 28-34) bằng:

```markdown
## Ba lớp và quy tắc cảnh báo

Model phân loại 3 lớp trên mỗi cửa sổ 5 giây: `NORMAL` (thở bình thường),
`COUGH` (ho), `WHEEZE` (khò khè). Dashboard gộp lại thành 2 mức cảnh báo:

| Event | Nhãn hiển thị | Cảnh báo |
|---|---|---|
| 1 NORMAL | `NON_ASTHMA` | không |
| 2 COUGH | `ASTHMA_LIKE` | `watch` |
| 3 SUSPECTED_WHEEZE | `ASTHMA_LIKE` | `watch` |
| 4 WHEEZE | `ASTHMA_LIKE` | `high` |
| 5 UNCERTAIN, 6 BAD_AUDIO | hiện màu xám | không |

Cảnh báo chỉ được ghi khi độ tin cậy ≥ 30% và cách lần báo trước ≥ 30 giây.

## Acceptance numbers (measured)

- Bản đang chạy trên mạch: **float32** (`AI_USE_FLOAT_MODEL=1`), accuracy **91.0**%,
  macro F1 **0.829**; Normal F1 0.910 / Ho F1 0.996 / Khò khè F1 **0.581**
  (test n=58 cửa sổ Wheeze, PR-AUC 0.415), 100% dữ liệu thật.
- QAT INT8 (không triển khai): accuracy **89.4**%, delta **0.71**% so với float —
  giữ lại làm ghi nhận mất mát do lượng tử hoá.
- Một lần đo thực địa 10 cửa sổ 5 giây của mic INMP441: Normal đúng 50/60 cửa sổ
  (83.3%), domain-gap ~7 điểm so với test ICBHI.
- DSP parity C++ vs Python: mean < 0.5 dB (tool sẵn, chạy trước nghiệm thu).
- Firmware: TFLM arena + latency in trên Serial mỗi inference (DEV-01).
```

Nếu tài liệu còn sót cụm "Wheeze recall 60.3%" ở chỗ khác, sửa hoặc bỏ — không được để nó đứng như số chính.

- [ ] **Step 4: Chạy lại toàn bộ pytest**

Run: `report_build/.venv/bin/python -m pytest tests/ -q`
Expected: PASS toàn bộ.

- [ ] **Step 5: Commit**

```bash
git add Docs_NCKH/NCKH_PRODUCT_DEFINITION.md tests/test_docs.py
git commit -m "docs: so chinh theo ban float32 dang chay + quy tac canh bao 3 lop"
```

---

### Task 5: Báo cáo `.docx` — đổi số chính

**Files:**
- Modify: `report_build/generate_v2.js` (các dòng 105, 134, 157, 164, 184)
- Regenerate: `Bao_cao_Asthma_AI_v2.0.docx` (backup trước khi ghi đè)
- Verify: chính `.docx` đó

**Interfaces:**
- Consumes: số liệu trong `Train_last/models/Test_Report.txt` (đã có) và quy tắc cảnh báo ở Task 4.
- Produces: không có API.

- [ ] **Step 1: Backup báo cáo đang có**

```bash
cp Bao_cao_Asthma_AI_v2.0.docx /tmp/opencode/Bao_cao_backup_truoc_chang1.docx
```

- [ ] **Step 2: Sửa báo cáo — đổi bản triển khai từ QAT INT8 sang FLOAT32**

Trong `report_build/generate_v2.js`:

- Dòng ~105 (bảng triển khai): đổi thành `["Triển khai", "On-device ESP32-S3", "FLOAT32 103.132 bytes (bản CLEAN, Delta 0%)",]`.
- Dòng ~157 (`Quyết định triển khai: QAT INT8 ...`): đổi thành bản **float32** đang chạy, và giữ QAT thành ghi nhận: `Float32 CLEAN 103.132 bytes (Delta 0%, dự đoán khớp 100% file thật) là bản đang chạy trên mạch; QAT INT8 89.40% (delta 0.71%) giữ làm đối chiếu`.
- Dòng ~164 (Hạn chế 2): sửa "deploy hiện tại dùng bản QAT này" → "deploy hiện tại dùng bản float32".

- [ ] **Step 3: Sửa báo cáo — đổi số chính và thêm quy tắc cảnh báo**

- Dòng ~134 (`Chỉ số chính: Wheeze F1=...`): bỏ chữ "lớp mục tiêu của đề tài". Câu mới phải nói: báo cáo theo **3 lớp** (Normal / Ho / Khò khè); dashboard gộp 2 mức cảnh báo: **Ho hoặc Khò khè → `ASTHMA_LIKE`**, thở bình thường → `NON_ASTHMA`; lớp mục tiêu cảnh báo là **gộp**, không phải riêng Wheeze. Vẫn nêu Wheeze F1 0.581 và n=58 như **một chỉ số chẩn đoán chất lượng lớp**, không phải số chính.
- Dòng ~146 (`6. Ngưỡng cảnh báo Wheeze`): đổi tiêu đề thành `6. Ngưỡng và quy tắc cảnh báo`, thêm câu: event 2/3/4 → `ASTHMA_LIKE`, mức `watch`/`watch`/`high`, conf ≥ 30, cooldown 30 s.
- Dòng ~184 (kết luận): bỏ "Wheeze F1=0.58 ... lớp mục tiêu"; kết luận mới: hệ thống cảnh báo theo 3 lớp với 2 mức cảnh báo; số chính là accuracy 91.0 / macro F1 0.829 trên 100% dữ liệu thật; nêu thẳng hạn chế là lớp Khò khè còn yếu (F1 0.581, n=58) và chưa nghiệm thu tiếng ho thật ngoài đời.

Giữ nguyên mọi phần không liên quan (DSP, dataset, cross-validation, latency).

- [ ] **Step 4: Sinh lại .docx**

Run: `cd report_build && node generate_v2.js`
Expected: chạy xong không exception. Script ghi đè thẳng `/home/nht/Downloads/AI_Train/Bao_cao_Asthma_AI_v2.0.docx` (`generate_v2.js:192`), nên kiểm: `ls -la /home/nht/Downloads/AI_Train/Bao_cao_Asthma_AI_v2.0.docx` — kích thước > 300 KB và mtime vừa xong.

- [ ] **Step 5: Kiểm tra chữ trong .docx đã đổi**

Run:
```bash
cd /home/nht/Downloads/AI_Train && unzip -p Bao_cao_Asthma_AI_v2.0.docx word/document.xml | grep -c "ASTHMA_LIKE"
```
Expected: ≥ 1 (trước khi sửa là 0). Kiểm thêm: `grep -c "lớp mục tiêu"` phải là 0.

- [ ] **Step 6: Commit**

```bash
git add report_build/generate_v2.js Bao_cao_Asthma_AI_v2.0.docx
git commit -m "docs(bao cao): so chinh theo 3 lop + quy tac canh bao ASTHMA_LIKE"
```

---

### Task 6: Chạy lại kiểm tra hệ thống (không đụng code)

**Files:** không sửa file nào.

**Interfaces:**
- Consumes: toàn bộ Task 1-5.
- Produces: bằng chứng để Task 7 nghiệm thu trên mạch.

- [ ] **Step 1: pytest**

Run: `cd /home/nht/Downloads/AI_Train && report_build/.venv/bin/python -m pytest tests/ -q`
Expected: PASS toàn bộ.

- [ ] **Step 2: 4 host test C++**

Run:
```bash
cd /home/nht/Downloads/AI_Train
for f in test_state test_session test_parity; do
  g++ -std=c++11 -Werror -I ASTHMA_AIOT/firmware/main -I Train_last/esp32_headers \
      ASTHMA_AIOT/tools/dsp_parity/$f.cpp -o /tmp/opencode/$f -lm && /tmp/opencode/$f | tail -n 1
done
cd ASTHMA_AIOT && g++ -std=c++11 -Werror -DSECURE_TEST_XOR -I gateway/src gateway/src/secure_link.cpp tools/dsp_parity/test_secure.cpp -o /tmp/opencode/test_secure -lm && /tmp/opencode/test_secure | tail -n 1
g++ -std=c++11 -Werror -DSECURE_TEST_XOR -I gateway/src tools/dsp_parity/test_gw_link.cpp gateway/src/secure_link.cpp -o /tmp/opencode/test_gw_link -lm && /tmp/opencode/test_gw_link | tail -n 1
```
Expected: `STATE PASS`, `SESSION PASS`, `SECURE PASS`, `GW_LINK PASS`.

- [ ] **Step 3: Cả hai môi trường firmware vẫn build**

Run:
```bash
cd /home/nht/Downloads/AI_Train
pio run -e esp32dev --project-dir ASTHMA_AIOT/firmware 2>&1 | tail -n 2
pio run -e esp32gw --project-dir ASTHMA_AIOT/gateway 2>&1 | tail -n 2
```
Expected: cả hai dòng `[SUCCESS]`.

- [ ] **Step 4: Ghi lại kết quả**

Ghi ngắn vào cuối báo cáo tiến độ `.superpowers/sdd/2026-10-18-asthma-like-alert/progress.md` (tạo file nếu chưa có): ngày, các lệnh đã chạy, kết quả thật.

---

### Task 7: Nghiệm thu trên mạch theo cách của repo gốc

**Files:** không sửa file nào. **Cần bạn có mặt** (bấm CHECK, phát loa).

**Interfaces:**
- Consumes: Task 3 (dashboard đóng gói) hoặc dashboard chạy (`dashboard/app.py`), node đang chạy firmware float32.
- Produces: số thật cho tiêu chí 1 và 2 của spec.

- [ ] **Step 1: Chuẩn bị file**

Lấy 10 file `*Wheezing*` **chưa từng luyện**. Thử trước theo spec §7: dựng lại tập test cũ (58 cửa sổ Wheeze) từ `.colab_local/Asthma_AI_Workspace/Processed_Dataset/2_Wheeze/`. Nếu không dựng lại được thì tải 10 file mới từ ICBHI (bệnh nhân không có trong `Train_last/reports/manifest.csv`).

- [ ] **Step 2: Ánh xạ cảnh báo (không cần loa)**

Bơm thẳng 4 bản ghi vào MQTT để kiểm tầng cảnh báo — dùng chính khuôn của `tests/test_e2e.py`, cách nhau > 30 s:
```
event 2 conf 60 -> event ASTHMA_LIKE trong danh sách sự kiện VÀ 1 dòng alert [watch]
event 4 conf 80 -> 1 dòng alert [high]
event 1 conf 90 -> không alert
event 5 conf 50 -> không alert
```
Expected: đúng như trên, không trùng, cooldown tôn trọng.

- [ ] **Step 3: Tiêu chí 1 — 10 file khò khè qua loa**

Node đặt đúng vị trí dùng thật; loa cách mic 15 cm; âm lượng cố định. Mỗi file: bấm CHECK, chờ hết cooldown (≥ 35 s) trước lần sau. Đếm số lần Dashboard hiện `ASTHMA_LIKE`.
Expected (mục tiêu): ≥ 8/10.

- [ ] **Step 4: Tiêu chí 2 — 10 file không-hen**

Làm y hệt với file không-hen (normal của bệnh nhân khác, hoặc tiếng phòng tự thu).
Expected (mục tiêu): ≤ 2/10 lần hiện `ASTHMA_LIKE`.

- [ ] **Step 5: Ghi số thật, kể cả khi trượt**

Ghi 2 con số thật vào `docs/superpowers/specs/2026-10-18-asthma-like-alert-design.md` §6, kèm khoảng cách loa, âm lượng, tên file. **Không** chỉnh `t_alert`/`t_confirm`/`temperature` (đã chốt: ghi số thật rồi dừng). Nếu trượt, viết vào báo cáo như hạn chế đã biết.

- [ ] **Step 6: Commit**

```bash
git add docs/superpowers/specs/2026-10-18-asthma-like-alert-design.md
git commit -m "test: so nghiem thu thuc te tiêu chí 1/2"
```
