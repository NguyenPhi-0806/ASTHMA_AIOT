# Thiết kế: dữ liệu môi trường lên điện thoại (BME280 + PM2.5)

Ngày: 2026-11-19
Trạng thái: đã triển khai (code + test xanh; chờ flash phần cứng xác nhận log)

## Ý định và lý do

Người dùng đã có BME280 và cảm biến PM2.5 nhưng chuỗi hiện tại không mang dữ liệu
môi trường: gói tin node chỉ 16 byte (`ASTHMA_AIOT/firmware/main/secure_link.h:17-33`),
driver gateway đang là DHT22 + BMP280 + SGP30 (`ASTHMA_AIOT/gateway/src/env_sensors.cpp`),
record JSON có `temp_c/hum_rh/press_hpa` nhưng không có PM2.5, và PWA chỉ hiện
nhiệt độ của từng sự kiện.

Mục tiêu: mở app điện thoại là thấy nhiệt độ, độ ẩm, áp suất, PM2.5 cập nhật
mỗi 2 phút, kèm cảnh báo khi hệ thống ngừng gửi.

## Mục tiêu

- Gateway đọc BME280 thật (nhiệt độ, độ ẩm, áp suất) và PM2.5.
- Gateway publish bản tin môi trường mỗi 120 s, kể cả khi không có sự kiện ho/khò khè.
- Bản tin đi MQTT → bridge → Firestore; PWA hiện giá trị mới nhất.
- PWA báo "mất kết nối" khi bản tin môi trường mới nhất cũ hơn 10 phút.
- Giữ nguyên gói tin node, firmware node, và luồng cảnh báo hiện có.

## Không làm (non-goals)

- Không bật cảnh báo SpO2 (xem "Quyết định" bên dưới).
- Không vẽ biểu đồ lịch sử; chỉ hiện giá trị mới nhất và thời điểm.
- Không hỗ trợ nhiều thiết bị/nhiều nhà.
- Không mã hoá MQTT, không đổi xác thực broker trong đợt này.
- Không thêm TTL/retention cho Firestore.

## Ràng buộc

- `ASTHMA_AIOT/` là git repo riêng (bị ignore bởi repo ngoài, `.gitignore:7`), đang có
  thay đổi chưa commit của người dùng. Chỉ stage đúng file của đợt này.
- `dashboard/store.py`, `mqtt_bridge.py`, `app.py`, `qml/Main.qml` phải giống byte
  với bản trong `Final_Project_NCKH/dashboard/` (`tests/test_dashboard_packaged.py`).
- Test host của gateway chạy không cần Arduino (`GW_ENV_TEST_HOST`), phải giữ xanh.
- Không có phần cứng trong môi trường phát triển: mọi thay đổi driver chỉ được
  kiểm tra bằng biên dịch + test host; người dùng flash và xác nhận log.

## Cách tiếp cận

### A. Môi trường ở gateway, topic riêng, collection `env` (chọn)

Gateway tự đọc cảm biến và publish `asthma/env`; bridge chuyển thẳng vào Firestore
`env/{autoId}`; PWA nghe collection này. Không đụng gói tin node, không đụng
firmware node, tận dụng khung env/record sẵn có. Nhược điểm: dữ liệu môi trường
gắn với gateway chứ không gắn với node.

### B. Đưa cảm biến lên node, mở rộng gói tin

Đúng mô tả "ESP32-S3 đọc cảm biến" ban đầu nhưng phải đổi `Node_Payload_t` 16 B,
sửa cả hai firmware, làm lại test crypto/dedup, và vẫn không đủ chỗ cho cả BME280
lẫn PM2.5 nếu không tăng kích thước gói. Bị loại vì rủi ro cao, lợi ích không rõ.

### C. Nhét môi trường vào bản tin `asthma/status`

Không cần topic mới nhưng status là số liệu vận hành gateway (uptime, queue), không
phải dữ liệu người dùng, và bridge đang lọc allow-list key. Trộn hai loại sẽ làm
hỏng ngữ nghĩa. Bị loại.

## Thiết kế

### Gateway (repo `ASTHMA_AIOT`)

- `src/env_sensors.cpp`: thay DHT22 bit-bang + BMP280 bằng **BME280** (I2C, địa chỉ
  0x76, dùng chung chân SDA/SCL hiện có). Một lần đọc BME cho cả ba giá trị, gọi
  `env_set_dht(temp, hum)` và `env_set_bmp(press)` để giữ nguyên bitmask/API và
  test host. Hàm `env_dht_read`/`env_bmp_read` được thay bằng
  `env_bme_read(float *t, float *h, float *p)`. SGP30 giữ nguyên (vắng mặt thì
  bit không bật). Thêm lib `adafruit/Adafruit BME280 Library` vào
  `gateway/platformio.ini`.
- PM2.5: thêm `SENSOR_PM_BIT4 0x10`, field `uint16_t pm25_ugm3`, setter
  `env_set_pm()` trong `src/gw_env.h`; record JSON thêm `"pm25":%u` trong
  `src/gw_record.h`. Driver `env_pm_read()` đọc UART **PMS5003** (9600 8N1,
  khung 32 byte, checksum) trên **GPIO25** — chân DHT22 cũ nay giải phóng, chỉ cần
  RX nên dùng `Serial2.begin(9600, SERIAL_8N1, GW_PM_RX, -1)`. LCD/LTE/GPS không
  đụng chân. Sai checksum/không có cảm biến thì trả 0, bit không bật. Nếu cảm biến
  thực tế là SDS011/GP2Y, chỉ thay thân hàm này; đường dữ liệu phía sau không đổi.
- `src/gw_config.h`: thêm `GW_ENV_PUB_MS 120000u`, `GW_PM_RX 25`.
- `src/gateway.ino`: mỗi 120 s đóng gói bản tin môi trường và publish topic
  `asthma/env`:
  `{"gw_id":"<6 hex MAC>","temp_c":...,"hum_rh":...,"press_hpa":...,"pm25":...,
  "valid_mask":N,"gw_ts_ms":...,"gw_epoch":...}`
  Chỉ gửi field có bit tương ứng; vẫn gửi khung rỗng (`valid_mask:0`) để làm nhịp
  sống.
- `src/uplink.cpp`: thêm `uplink_publish_env()` **best-effort giống
  `uplink_publish_status`**: publish thẳng topic `asthma/env` khi đang kết nối, trả
  `UPLINK_OFFLINE` khi mất mạng và **không xếp hàng**. Nhờ vậy hàng đợi 32 slot
  không bị heartbeat chiếm chỗ, và không có bản tin cũ được replay với `server_ts`
  mới (PWA dùng `server_ts` làm nhịp sống).

### Bridge và Store (repo ngoài)

- `dashboard/mqtt_bridge.py`: thêm `TOPIC_ENV = "asthma/env"`, `feed()` xử lý topic
  này → `store.set_env(dict)`; JSON hỏng bỏ qua, không raise.
- `dashboard/store.py`: `Store.__init__(..., on_env=None)`; `set_env(env)` validate và
  giữ **giá trị mới nhất** trong `self.env`, phát callback sau khi nhả lock như
  `on_event`/`on_alert`. **Không đổi `snapshot()`** (vẫn trả 3 tuple) để `app.py`
  và bản packaged không phải sửa; Qt không hiển thị env, chỉ sink dùng callback.
  Validate: `temp_c` −40..85, `hum_rh` 0..100, `press_hpa` 300..1100, `pm25` 0..1000;
  field thiếu/sai kiểu thì bỏ field đó, không bỏ cả bản tin. Không lưu lịch sử env
  trong RAM.
- `dashboard/service.py`: truyền `on_env=sink.on_env` khi tạo `Store`; log 60 s giữ
  nguyên.
- `dashboard/firebase_sink.py`: `on_env(env)` → queue item `("env", env)`;
  `_handle` ghi `env.add({**env, "server_ts": self._server_ts})`. Không push FCM.
  Env dùng chung `queue_max`, retry/log như sự kiện.

### Firestore và PWA

- `web/firestore.rules`: thêm `match /env/{doc} { allow read: if member(); allow write: if false; }`.
- `web/app.js`: nghe `query(collection(db,"env"), orderBy("server_ts","desc"), limit(20))`
  khi đã đăng nhập; hiện card "Môi trường" với nhiệt độ/độ ẩm/áp suất/PM2.5/thời gian,
  field thiếu hiện `-`. Không có bản tin nào → "Chưa có dữ liệu môi trường".
- Banner mất kết nối: nếu `env` rỗng hoặc `server_ts` mới nhất cũ hơn 10 phút →
  hiện "Thiết bị mất kết nối" màu cảnh báo; có bản tin mới thì tự ẩn. Env 2 phút/lần
  đóng vai trò nhịp tim, nên bridge chết hoặc gateway mất mạng đều bị phát hiện.
- `web/index.html`: thêm section "Môi trường" và chỗ banner.

### Vận hành

- `dashboard/README.md`: thêm sơ đồ đấu dây BME280 (3V3/GND/SDA/SCL, 0x76),
  PMS5003 (5V/GND, TX→GPIO25, không cần nối RX), ghi chú đổi driver nếu model
  khác, và mục kiểm tra: bản tin `env` 2 phút/lần trong MQTT + Firestore.
- Test: gateway host test cho field/JSON `pm25`; Python test cho `set_env`
  (validate + callback), bridge `asthma/env`, sink ghi `env`; test packaged sau khi
  copy file.
- `Final_Project_NCKH/Gateway/` là bản đóng gói (mirror hiện tại của
  `ASTHMA_AIOT/gateway/`). Copy các file đã sửa (`env_sensors.*`, `gw_env.h`,
  `gw_record.h`, `gw_config.h`, `gateway.ino`, `uplink.*`, `platformio.ini`) sang
  bản đóng gói và thêm test drift so từng file trong danh sách này (bỏ qua
  `src/config/` vì chứa secrets).

## Quyết định

- SpO2: **không bật cảnh báo** trong đợt này. MAX30102 chưa hiệu chuẩn thường lệch
  ±3-5%; ngưỡng 92% sẽ báo giả hoặc bỏ sót. Cần đo đối chiếu máy tham chiếu trước.
  Firmware giữ HR như hiện tại, `p.spo2 = 0xFFFF` (`main.ino:270`).
- PM2.5: driver mặc định PMS5003 vì chưa rõ model; phần struct/record/Firestore/PWA
  độc lập với model, đổi driver không phải sửa phía sau.
- Nhịp 120 s: người dùng chọn "2 phút".
- Env là collection riêng, không gắn vào `devices/{node}`: gateway có thể gửi trước
  khi node xuất hiện, và env là dữ liệu của phòng chứ không của riêng bệnh nhân.

## Rủi ro còn lại

- Chưa kiểm tra phần cứng thật: sai chân, sai địa chỉ I2C, cảm biến 5V gây hỏng chân
  3.3V. README phải ghi rõ mức điện áp.
- Model PM2.5 có thể không phải PMS5003 → phải sửa driver.
- Env 2 phút/lần sinh 720 doc/ngày; chấp nhận trong phạm vi đồ án, chưa đặt TTL.
- BME280 và BMP280 cùng địa chỉ 0x76: nếu cắm cả hai sẽ xung đột; chỉ dùng một.
- Thư viện `Adafruit BME280` chưa có trong cache PlatformIO; bước build cần mạng
  để tải. Nếu registry không truy cập được, dừng và báo, không tự viết driver
  thay thế.
- LTE/A7680C hiện là stub (GPIO16/26 khai báo nhưng không dùng). PM2.5 lấy GPIO25
  (chân DHT22 cũ) nên không tranh chấp nếu sau này bật LTE.
