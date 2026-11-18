# Thiết kế: đẩy dữ liệu lên Firebase + cảnh báo push cho ASTHMA_AIOT

Ngày: 2026-11-18
Trạng thái: chờ duyệt

## 1. Mục tiêu và lý do

Thiết bị đã đo và hiển thị tại chỗ (OLED) và đẩy lên MQTT trong LAN. Người bệnh/người nhà cần
**nhận thông báo đẩy trên điện thoại** khi SpO₂ thấp hoặc phát hiện khò khè, và xem lại lịch sử
khi cần — không phải ngồi cạnh màn hình dashboard.

## 2. Mục tiêu / ngoài mục tiêu

Mục tiêu:
- Cảnh báo push tới điện thoại khi: khò khè (event 3/4, conf ≥ 30) hoặc SpO₂ < 92.00%.
- Xem trên điện thoại: chỉ số mới nhất, danh sách sự kiện, danh sách cảnh báo.
- Không phải nạp lại firmware để đổi ngưỡng/URL.

Ngoài mục tiêu:
- Không thay MQTT LAN, không sửa firmware Node/Gateway.
- Không chẩn đoán bệnh; nhãn vẫn là "gợi ý" như dashboard hiện tại.
- Không push cho tiếng ho (event 2): ho chỉ hiện trong danh sách sự kiện. Push chỉ dành cho
  khò khè và SpO₂ thấp (người dùng đã chốt), tránh điện thoại rung cả ngày.
- Không đồng bộ trạng thái gateway (counter `asthma/status`) lên Firestore: gói tin đó không
  mang `node_id` và các counter là của gateway, không phải của node. "Thiết bị còn sống" suy ra
  từ `devices/{node_id}.last_seen`.
- Không quản lý nhiều bệnh nhân, không có vai trò bác sĩ.
- Không có app native (Flutter/Android) ở giai đoạn này.

Anti-goals:
- Không đưa service-account key hay bí mật Firebase vào firmware.
- Không làm mất dữ liệu tại chỗ khi mất mạng: dashboard local vẫn phải chạy y như hiện tại
  nếu không có Internet.
- Không để lỗi Firebase làm treo luồng MQTT (một lần Firebase chết không được làm rơi record).

## 3. Ràng buộc

- Firmware hiện **chưa đo SpO₂**: `ASTHMA_AIOT/firmware/main/main.ino:270` đặt
  `p.spo2 = 0xFFFF` ("driver hiện tại chỉ có HR"). Luật SpO₂ được cài đặt và kiểm thử, nhưng
  chỉ chạy thật khi driver MAX30102 trả SpO₂. Đây là giới hạn đã biết, không thuộc phạm vi này.
- Thang SpO₂ trong gói tin là ×100 (`ASTHMA_AIOT/firmware/main/secure_link.h:25`: 9800 = 98.00%).
- Gateway publish JSON lên `asthma/events` và `asthma/status` (MQTT không TLS, LAN).
- `dashboard/store.py` đã có parse/validate/dedup/cooldown và luật cảnh báo khò khè
  (`ALERT_EVENTS = {2: watch, 3: watch, 4: high}`, `ALERT_MIN_CONF = 30`,
  `ALERT_COOLDOWN_MS = 30000`). Thiết kế này tái dùng, không viết lại.
- Chỗ lắp thiết bị có một máy luôn bật (laptop/PC/Pi) — người dùng đã xác nhận.

## 4. Các phương án đã cân nhắc

**A. Bridge trên PC → Firestore → FCM (đã chọn).** Gateway giữ nguyên MQTT; tiến trình Python
trên PC ghi Firestore và gửi FCM bằng Admin SDK. Không đụng firmware. Đổi lại: phụ thuộc một
máy bật thường xuyên.

**B. Gateway ghi thẳng Firestore bằng REST.** Thiết bị độc lập, nhưng cần TLS + NTP + OAuth
token trên ESP32, hoặc security rules mở (ai có URL cũng ghi được). Phức tạp và dễ vỡ.

**C. Gateway MQTT-over-TLS → relay Cloud Run → Firestore.** Sạch cho triển khai nhiều thiết bị,
nhưng thêm service phải deploy/bảo trì và gateway chưa có TLS.

Chọn A vì: nhỏ nhất, không rủi ro cho firmware đang chạy được, bí mật nằm ngoài thiết bị.

## 5. Kiến trúc

```
Node ESP32-S3 ──ESP-NOW──> Gateway ESP32 ──MQTT (LAN, giữ nguyên)──> Bridge Python (PC)
                                                                     ├─> Firestore (lịch sử)
                                                                     └─> FCM  ──push──> PWA trên điện thoại
PWA ──đọc Firestore (realtime)──> hiển thị chỉ số / sự kiện / cảnh báo
```

Quyết định: **không dùng Cloud Functions**. Bridge đã là tiến trình luôn chạy và đã có sẵn luật
cảnh báo; thêm Cloud Function chỉ thêm một chỗ phải deploy, thêm độ trễ và thêm bậc tính phí.
Bridge gọi trực tiếp FCM HTTP v1 qua `firebase-admin`.

## 6. Thành phần và tệp

Mới:
- `dashboard/firebase_sink.py` — bộ ghi Firebase, **không** import Qt:
  - `FirebaseSink(store, credentials_path, project_id, dry_run=False)`
  - `on_event(record)`, `on_alert(alert)`, `on_status(status)` chỉ đẩy vào `queue.Queue`;
    một thread worker mới ghi Firestore/gửi FCM. Hàng đợi đầy → bỏ bản ghi + tăng `dropped`
    (giống triết lý `uplink.cpp`: mất bản ghi cloud còn hơn chặn đường dữ liệu).
  - Lỗi mạng/Firebase: log + thử lại 1 lần với backoff; không bao giờ raise ra caller.
  - Token FCM không hợp lệ (`UNREGISTERED`/`INVALID_ARGUMENT`) → xoá doc token.
- `dashboard/service.py` — entrypoint headless: `Bridge` + `Store` + `FirebaseSink`, chạy như
  systemd service. `Store` ở đây **không** ghi file (không truyền `path`), nên không tranh file
  với dashboard Qt. Đây là tiến trình **duy nhất** có sink; `app.py` giữ nguyên, không sink.
  Chạy `service.py` song song `app.py` được: cả hai cùng nghe MQTT, chỉ `service.py` push.
  Không có `credentials_path` → chạy chế độ local (không sink), in cảnh báo.
- `web/index.html`, `web/app.js`, `web/firebase-config.js` — PWA tối giản (ES module, SDK qua CDN).
- `web/firebase-messaging-sw.js` — service worker nhận push khi app đóng.
- `web/firestore.rules` — rules để deploy bằng CLI.

Sửa:
- `dashboard/store.py` — thêm luật SpO₂ (xem §7) và phát alert qua callback/hàng đợi cho sink.
  Giữ nguyên hành vi cũ khi không có sink (`Store()` vẫn dùng được trong test/Qt).
- `tests/` — test mới cho sink và cho luật SpO₂, theo kiểu inject fake client như
  `tests/test_mqtt_bridge.py`.
- `dashboard/requirements.txt` — thêm `firebase-admin`.

Không sửa: mọi thứ trong `ASTHMA_AIOT/firmware/**`, `ASTHMA_AIOT/gateway/**`.

## 7. Luật cảnh báo

Đặt trong `store.py` (một nguồn duy nhất, dùng chung dashboard và sink):

| Nguồn | Điều kiện | Mức | Push? | Cooldown |
|---|---|---|---|---|
| Khò khè | `event in (3,4)` và `conf >= 30` | `high` (event 4) / `watch` (event 3) | có | 30 s / node |
| Ho | `event == 2` và `conf >= 30` | `watch` (chỉ trong danh sách) | **không** | 30 s / node |
| SpO₂ thấp | `spo2 < 9200` (92.00%) và có key `spo2` | `high` | có | 300 s / node |
| SpO₂ hồi phục | `spo2 >= 9200` sau khi đã cảnh báo thấp | — | không | reset trạng thái |

- Luật hồi phục chỉ **xoá trạng thái "đang thấp" trong bộ nhớ** để lần tụt tiếp theo lại báo.
  Không ghi bản ghi `resolved` nào lên Firestore, không bịa record giả để lọt qua `parse_record`
  (mà `parse_record` vốn chỉ nhận `event 0..6`).
- Alert SpO₂ dùng chung collection `alerts/` nhưng có `kind`:
  `{kind: "spo2", spo2: 9100, level: "high", node_id, gw_ts_ms, server_ts}` —
  không có `event`/`conf`. Alert khò khè: `{kind: "wheeze", event, conf, label, level, seq, ...}`.
  PWA phân nhánh theo `kind`.
- Ngưỡng để trong `dashboard/firebase_sink.py`? Không: để hằng số trong `store.py` như các
  ngưỡng hiện có, đổi bằng sửa file + restart service. Đơn giản hơn Firestore config và không
  thêm một đường đọc mạng vào luồng cảnh báo.
- Push chỉ gửi cho alert mới, không gửi lại trong cooldown; dedup theo `(node_id, seq)` đã có.

## 8. Mô hình dữ liệu Firestore

```
devices/{node_id}                     # 1 doc/thiết bị, ghi đè
  last_seen: serverTimestamp

devices/{node_id}/events/{autoId}     # 1 doc/sự kiện
  seq, event, conf, label, valid_mask, rssi_dbm, gw_ts_ms, gw_epoch, utc,
  hr, spo2, temp_c, hum_rh, press_hpa, tvoc_ppb, eco2_ppm, lat, lon,
  server_ts: serverTimestamp
  (chỉ ghi field có mặt trong record — giữ nguyên semantics "key presence = valid")

alerts/{autoId}
  kind: "wheeze" | "spo2"
  node_id, level, gw_ts_ms, server_ts: serverTimestamp
  kind=wheeze: seq, event, conf, label
  kind=spo2: spo2

users/{uid}/tokens/{tokenHash}        # token FCM của từng thiết bị/trình duyệt
  token, platform, created_at, updated_at
```

- `tokenHash` = SHA-256 của token (không dùng token làm doc id trực tiếp); nằm dưới `users/{uid}`
  để rules so khớp uid bằng đường dẫn, không cần field phụ.
- `server_ts` là **khoá thời gian hiển thị và sắp xếp**. `gw_ts_ms` là uptime của gateway (reset
  mỗi lần reboot), `utc`/`gw_epoch` chỉ có khi NTP đồng bộ — lưu lại để đối chiếu, không dùng để
  sắp xếp lịch sử.
- Không đặt TTL/xoá tự động ở giai đoạn này; dữ liệu thô ~300 B/sự kiện.

## 9. Bảo mật

- Bridge dùng service account (Admin SDK) — bỏ qua rules. File key đặt ngoài repo,
  đường dẫn qua biến môi trường `GOOGLE_APPLICATION_CREDENTIALS`; `.gitignore` đã chặn `*.json`
  trong `config/`, cần kiểm tra lại và thêm mẫu `*.example`.
- Firestore rules: đọc dữ liệu sức khoẻ chỉ khi uid nằm trong allowlist:
  `allowlist/{uid}` (doc rỗng, tạo tay bằng console) và
  `request.auth.uid` khớp. Ghi từ client bị cấm hoàn toàn, trừ `users/{uid}/tokens/*` của chính
  mình. **Tắt self sign-up** trong Firebase Authentication (chỉ tạo tài khoản bằng tay), nếu
  không bất kỳ ai đăng ký được cũng thành "người dùng hợp lệ" và đọc được dữ liệu.
  PWA đăng nhập bằng email/mật khẩu.
- Không log token/service account ra console.

## 10. Vận hành

- Kèm unit systemd mẫu (Linux) — máy luôn bật hiện tại chạy Linux, đây là đường triển khai
  chính. Nếu sau này chuyển sang Windows: Task Scheduler/NSSM, cùng một lệnh
  `python3 dashboard/service.py`, chỉ khác cơ chế giữ tiến trình sống.
- Biến môi trường: `GW_MQTT_HOST`, `GW_MQTT_PORT`, `FIREBASE_PROJECT_ID`,
  `GOOGLE_APPLICATION_CREDENTIALS`, `FCM_ENABLED=1`.
- Mất Internet: sink bỏ bản ghi cloud (có đếm), dashboard local và thiết bị vẫn chạy.
- Kiểm tra sức khoẻ: log mỗi 60 s `sink: queued/sent/failed`.

## 11. Kiểm thử

- `tests/test_firebase_sink.py`: fake Firestore client + fake messaging; record tốt → 1 doc;
  record thiếu field bắt buộc → không ghi; messaging lỗi `UNREGISTERED` → xoá token; hàng đợi
  đầy → `dropped` tăng, không raise; alert `kind=wheeze` gửi push, alert event 2 **không** push.
- `tests/test_dashboard_store.py` (bổ sung): SpO₂ 9100 → alert `high`; 9500 → không alert;
  thiếu key → không alert; cooldown 300 s; hồi phục rồi tụt lại → báo lần nữa, không ghi record giả.
- Không test PWA bằng test tự động; kiểm thử tay theo checklist trong README.

## 12. Việc còn lại cho người triển khai

- Tạo Firebase project, bật Firestore + Authentication (email/password, **tắt self sign-up**)
  + Cloud Messaging (Web Push, tạo VAPID key), tải service account JSON.
- Tạo tay tài khoản người dùng và doc `allowlist/{uid}` (uid lấy ở Authentication console).
- Điền `web/firebase-config.js` (apiKey, projectId, messagingSenderId, appId, vapidKey).
- Deploy rules bằng `firebase deploy --only firestore:rules`.
- Chọn ngưỡng SpO₂ thật (mặc định 92%) — cần người có chuyên môn xác nhận; đây là gợi ý,
  không phải chỉ định y tế.
- Chứng nhận TLS của điện thoại/trình duyệt: PWA phải chạy trên HTTPS (Firebase Hosting hoặc
  `http://localhost` khi thử) mới xin được quyền push.

## 13. Rủi ro đã biết

- **SpO₂ chưa có dữ liệu thật** (§3) — luật SpO₂ sẽ "câm" cho tới khi driver MAX30102 nâng cấp.
- **iPhone**: web push chỉ hoạt động từ iOS 16.4 và sau khi "Thêm vào màn hình chính"; nếu cần
  chắc chắn 100% trên iOS, phải làm app native (ngoài phạm vi).
- Bridge chết → không có push (dữ liệu tại chỗ vẫn nguyên). Chấp nhận; systemd `Restart=always`.
- MQTT LAN không mã hoá: người trong cùng mạng có thể đọc dữ liệu. Không đổi trong phạm vi này.
