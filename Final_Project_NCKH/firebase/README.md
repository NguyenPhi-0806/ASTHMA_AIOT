# Firebase backend — Asthma AIoT

Thư mục này chứa toàn bộ phần Firebase của hệ thống mới (thay cho Supabase):
**Firestore security rules**, **index**, **Cloud Function gửi thông báo đẩy (FCM)** và **bộ test**.

> Thư mục `Final_Project_NCKH/web/` (PWA cũ + `firestore.rules` cũ) chỉ còn để tham khảo.
> **Đừng chạy `firebase deploy` trong `web/` nữa**: rules deploy sau cùng sẽ ghi đè rules của thư mục này.

---

## 1. Các file

| File | Vai trò |
|---|---|
| `firebase.json` | Cấu hình Firebase CLI: đường dẫn rules + indexes, mã nguồn Functions (`functions/`), cổng emulator (Auth 9099, Firestore 8080, Functions 5001, UI 4000). |
| `.firebaserc` | Project mặc định. Hiện là chỗ giữ chỗ `replace-with-project-id` (phải viết thường, nếu không CLI báo "Invalid project id"), đổi bằng `firebase use --add`. |
| `firestore.rules` | Luật bảo mật Firestore, cài đặt đúng data contract ở mục 2. Mọi đường dẫn khác đều bị chặn. |
| `firestore.indexes.json` | Index cho các truy vấn của app: collection-group `events` (`ownerUid` ASC, `createdAt` DESC) cho "mọi sự kiện của tôi"; collection-group (`ownerUid`, `severity`, `createdAt` DESC) cho màn Cảnh báo (`severity in [high, watch]`); collection `devices/{d}/events` (`ownerUid`, `createdAt` DESC) cho dòng thời gian từng thiết bị; field override để lọc `ownerUid` không kèm `orderBy`. |
| `functions/index.js` | Khai báo Cloud Function `notifyOnDeviceEvent` (2nd gen, vùng `asia-southeast1`). |
| `functions/src/handler.js` | Logic của function: kiểm tra liên kết, `notifyEnabled`, lấy token, gửi FCM, xoá token hỏng. Firestore/Messaging được truyền vào nên test được bằng fake. |
| `functions/src/alert.js` | Hàm thuần (không phụ thuộc Firebase): dựng nội dung thông báo tiếng Việt, gom/khử trùng token, lọc token cần xoá, chia lô 500 token. |
| `functions/package.json` | Node 22 (`engines`), `firebase-functions` v6 (API v2), `firebase-admin` v13. |
| `package.json` | Script test cho cả thư mục (`test`, `test:unit`, `test:rules`, `test:all`) và devDependencies (`@firebase/rules-unit-testing`, `firebase`). |
| `test/unit/*.test.js` | Unit test cho bộ dựng thông báo và handler (chạy bằng `node --test`, không cần emulator/mạng). |
| `test/rules/firestore.rules.test.js` | Test rules với `@firebase/rules-unit-testing` trên Firestore emulator, gồm cả các truy vấn thật của app Flutter và JSON `documents:commit` giống hệt firmware (`fb_payload.h`) gửi qua REST. |

## 2. Data contract (dùng chung cho app Flutter, firmware ESP32-S3 và Cloud Function)

| Đường dẫn | Ai ghi | Ai đọc | Trường |
|---|---|---|---|
| `users/{uid}` | chính user (`auth.uid == uid`), tạo + sửa, **không xoá** | chính user | `displayName` (string, bắt buộc, 1–200 ký tự), `email` (string), `phone` (string/null), `birthYear` (int 1900–2100/null), `emergencyContact` (string, map hoặc null), `notifyEnabled` (bool), `createdAt` (timestamp) |
| `users/{uid}/fcmTokens/{token}` | chính user | chính user | tuỳ app (không kiểm tra), id document = FCM token |
| `users/{uid}/devices/{deviceUid}` | chính user, **chỉ khi** `devices/{deviceUid}.ownerUid == uid` | chính user (đọc + xoá) | `name` (string), `mac` (string), `linkedAt` (timestamp) |
| `devices/{deviceUid}` | **chỉ thiết bị**: đăng nhập *ẩn danh* và `auth.uid == deviceUid`; **không xoá** | thiết bị đó, hoặc user có `uid == ownerUid` | `ownerUid` (string, bắt buộc), `mac`, `name`, `fw`, `modelId` (string), `mode` (`IDLE`/`CHECK`/`MONITOR`/`SLEEP`), `lastSeen` (timestamp), `rssi` (int), `lastEvent` (map `{type, at, pWheeze}`), `env` (map `{t, rh, p, at}`: nhiệt độ °C −40..85, độ ẩm % 0..100, áp suất hPa 300..1100 từ BME280, `at` = thời điểm server nhận) |
| `devices/{deviceUid}/events/{eventId}` | **chỉ thiết bị** (như trên), chỉ **tạo mới**; `ownerUid` phải bằng `devices/{deviceUid}.ownerUid`; **không sửa, không xoá** | user có `uid == ownerUid` (qua rule collection-group) | xem bên dưới |

Trường của **event** (không bao giờ có audio):

- Luôn bắt buộc: `ownerUid` (string), `type` (`WHEEZE`, `SUSPECTED`, `NORMAL`, `COUGH`, `UNCERTAIN`, `BAD_AUDIO`, `MONITOR_SUMMARY`), `severity` (`high`, `watch`, `info`), `source` (`CHECK`, `MONITOR`), `seq` (int), `createdAt` (timestamp).
- Bắt buộc với `WHEEZE`/`SUSPECTED`/`NORMAL`/`COUGH`/`UNCERTAIN`: `pWheeze`, `pNormal`, `pCough` (số 0..1), `conf` (int 0..100). Với `BAD_AUDIO` và `MONITOR_SUMMARY` các trường này là tuỳ chọn.
- Bắt buộc với `MONITOR_SUMMARY` (và chỉ được có ở loại này): `durationSec` (số ≥ 0), `nNormal`, `nCough`, `nSuspected`, `nWheeze`, `nBad` (int ≥ 0).
- Tuỳ chọn: `hr`, `spo2` (số hoặc null), `test` (bool), `badReason` (string), `fw` (string, phiên bản firmware; firmware hiện gửi kèm mỗi event nên rules cho phép thêm trường này).
- Tuỳ chọn: `env` (map `{t, rh, p}`, cùng miền đo như `devices/{deviceUid}.env`): môi trường trong phòng lúc xảy ra sự kiện (firmware 3.3+, khi có BME280).
- Trường lạ (không có trong danh sách) đều bị từ chối.

### Luồng ghép nối

1. App (user đã đăng nhập Email/Password) gửi WiFi + `uid` của chủ sang ESP32-S3 qua BLE.
2. ESP32-S3 đăng nhập **ẩn danh** qua REST, lấy `localId` làm `deviceUid`, ghi `devices/{deviceUid}` với `ownerUid = uid`.
3. App ghi `users/{uid}/devices/{deviceUid}`. Rule chỉ cho phép khi bước 2 đã xong (`ownerUid` khớp). Nếu bị `permission-denied`, app chờ vài giây rồi thử lại.
4. Từ đó thiết bị ghi sự kiện vào `devices/{deviceUid}/events/e<seq>`; app đọc bằng
   `collectionGroup('events').where('ownerUid', '==', uid).orderBy('createdAt', 'desc')`.

### Ghi chú cho firmware (REST)

- Kiểu dữ liệu phải đúng: `seq`, `conf`, `rssi`, `n*` gửi `integerValue`; xác suất gửi `doubleValue`; `createdAt`, `lastSeen`, `lastEvent.at` gửi `timestampValue` (RFC 3339). Chuỗi ngày tháng sẽ bị từ chối.
- Event chỉ được **tạo**. Firmware dùng `documents:commit` với `currentDocument.exists=false` (+ cập nhật `lastEvent` trong cùng commit); gửi lại cùng id sau khi lần trước đã thành công sẽ nhận **409 `ALREADY_EXISTS`** (đã kiểm tra trên emulator), coi như thành công. `PATCH` thường lên event đã tồn tại là *update* nên bị 403.
- Nếu `ownerUid` của event khác `devices/{deviceUid}.ownerUid` thì **cả commit** bị từ chối (403), `lastEvent` không bị ghi.
- `devices/{deviceUid}` lần đầu phải có `ownerUid` (ghi lúc ghép nối); heartbeat sau đó có thể chỉ gửi `mode`/`rssi`/`fw`... qua `updateMask`.
- Token ẩn danh (ID token) hết hạn sau 1 giờ, cần làm mới bằng refresh token.

### Ghi chú cho app Flutter

- Tạo Android notification channel id **`asthma_alerts`** (độ ưu tiên cao). Payload `data` có `deviceId`, `eventId`, `type` để mở đúng màn hình chi tiết.
- Lưu token vào `users/{uid}/fcmTokens/{token}` (id document chính là token). Function tự xoá token báo `unregistered`/`invalid-argument`.
- **Chỉ hiển thị sự kiện/thiết bị có `deviceId` nằm trong `users/{uid}/devices`.** Rule chỉ kiểm tra `ownerUid`, mà bất kỳ ai cũng tạo được tài khoản ẩn danh rồi tự khai `ownerUid` là uid của người khác. Thông báo đẩy thì đã an toàn vì function bắt buộc có liên kết `users/{owner}/devices/{deviceId}`.

## 3. Cloud Function `notifyOnDeviceEvent`

Kích hoạt khi có document mới ở `devices/{deviceId}/events/{eventId}` (vùng `asia-southeast1`, không retry, tối đa 10 instance):

1. Bỏ qua nếu `severity` không phải `high` hoặc `watch`.
2. Chủ = `event.ownerUid`. Bỏ qua nếu `users/{owner}/devices/{deviceId}` chưa tồn tại (chủ chưa xác nhận thiết bị) hoặc `users/{owner}.notifyEnabled === false`.
3. Tên thiết bị lấy từ `users/{owner}/devices/{deviceId}.name`, nếu trống thì `devices/{deviceId}.name`, nếu vẫn trống thì `"Thiết bị"`.
4. Lấy mọi token ở `users/{owner}/fcmTokens`, gửi bằng `sendEachForMulticast`:
   - Tiêu đề: `WHEEZE` → **"⚠️ Phát hiện tiếng khò khè"**, `SUSPECTED` → **"Nghi ngờ khò khè"**, loại khác → "Cảnh báo từ thiết bị hen suyễn". Thêm tiền tố `[TEST] ` nếu `event.test == true`.
   - Nội dung: `<tên thiết bị>: khả năng khò khè <pWheeze%>% — mở app để xem chi tiết` (nếu không có `pWheeze`: "có sự kiện cần chú ý").
   - Android: `priority: high`, `channelId: asthma_alerts`; `data: {deviceId, eventId, type}`.
5. Xoá các token gửi lỗi `registration-token-not-registered`, `invalid-registration-token`, `invalid-argument`.

## 4. Yêu cầu trên Firebase Console

- **Gói Blaze** (trả theo mức dùng): bắt buộc để deploy Cloud Functions 2nd gen.
- **Authentication → Sign-in method**: bật **Email/Password** (cho app) **và Anonymous** (cho ESP32-S3).
- **Firestore**: tạo database (Native mode), nên chọn vùng **`asia-southeast1` (Singapore)**. Nếu database ở vùng khác (ví dụ `nam5`), sửa hằng `REGION` trong `functions/index.js` cho khớp vùng database rồi deploy lại.
- **Cloud Messaging**: thêm app Android vào project, tải `google-services.json` cho app Flutter.

## 5. Deploy

Cần Node 22 (hoặc 18+) và Firebase CLI. Đăng nhập CLI bằng tài khoản **là chủ (Owner) của project**.

```bash
cd Final_Project_NCKH/firebase
```

```bash
npm --prefix functions install
```

```bash
firebase use --add
```

(chọn project, đặt alias `default`; lệnh này thay `replace-with-project-id` trong `.firebaserc`)

```bash
firebase deploy --only firestore,functions
```

Chỉ cập nhật rules/index: `firebase deploy --only firestore`. Chỉ cập nhật function: `firebase deploy --only functions`.
Lần đầu deploy, CLI có thể hỏi bật các API (Cloud Functions, Eventarc, Cloud Run, Artifact Registry): chọn đồng ý.
Index collection-group cần vài phút để build xong, trong lúc đó truy vấn của app sẽ báo lỗi "index is building".

Xem log function: `firebase functions:log --only notifyOnDeviceEvent`.

## 6. Chạy test

Cài phụ thuộc một lần:

```bash
npm install && npm --prefix functions install
```

Unit test (bộ dựng thông báo + handler, không cần mạng):

```bash
npm test
```

Test rules trên Firestore emulator (cần **Java 21**; lần đầu CLI tự tải file `cloud-firestore-emulator-*.jar`). Test dùng project giả `demo-asthma-aiot`, không đụng tới project thật:

```bash
npm run test:rules
```

Chạy thử function cục bộ với emulator (Auth + Firestore + Functions + UI tại http://localhost:4000):

```bash
firebase emulators:start --project demo-asthma-aiot
```

Ghi một event `severity: 'high'` vào emulator để thấy log của function. Trên project `demo-*` việc gửi FCM sẽ báo lỗi credential, đó là bình thường.

## 7. Ghi chú phiên bản

- `firebase-functions` được giữ ở **v6** vì Firebase CLI đang cài trên máy (13.35.1) không chạy được v7 trong emulator (v7 đã bỏ `functions.config()`). Khi nâng CLI lên bản mới thì có thể nâng lên v7, API v2 dùng trong code không đổi.
- Test rules dùng `@firebase/rules-unit-testing` v4 + `firebase` v11 vì chạy được trên Node 18 (bản mới nhất cần Node 22/24).
