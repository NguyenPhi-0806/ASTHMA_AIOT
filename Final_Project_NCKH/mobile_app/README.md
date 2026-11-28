# Asthma AIoT — Ứng dụng di động (Flutter, Android)

Ứng dụng cho người dùng thiết bị **Asthma AIoT Patient Node (ESP32-S3)**:

- Đăng ký / đăng nhập bằng email + mật khẩu (Firebase Auth), hồ sơ lưu ở Firestore.
- **Thêm thiết bị qua Bluetooth (BLE provisioning)**: gửi WiFi + tài khoản chủ sở hữu cho thiết bị.
- Xem trạng thái thiết bị (Online/Offline, chế độ, sự kiện gần nhất) theo thời gian thực.
- Lịch sử sự kiện, tab **Cảnh báo** (mức `high`/`watch`), chi tiết sự kiện (pWheeze, HR, SpO2…).
- Nhận **thông báo đẩy (FCM)** khi Cloud Function phát hiện cảnh báo; chạm thông báo mở đúng sự kiện.

> Kết quả chỉ mang tính tham khảo, không thay thế chẩn đoán y khoa.

Hiện chỉ hỗ trợ **Android** (iOS sẽ bổ sung sau — thư mục `ios/` đã có sẵn khung).

---

## 1. Yêu cầu

| Công cụ | Phiên bản đã kiểm tra |
|---|---|
| Flutter | 3.41.5 (Dart 3.11) |
| JDK | 17 hoặc 21 |
| Android SDK | platform 36, build-tools mới nhất |
| Điện thoại | Android 7.0 (API 24) trở lên, có Bluetooth LE |

> `minSdk = 24` (không phải 23) vì `firebase_core 5.x` / `firebase_messaging 17.x`
> (Firebase BoM 35) yêu cầu tối thiểu API 24.

## 2. Cấu hình Firebase (bắt buộc trước khi chạy)

File `lib/firebase_options.dart` hiện là **placeholder** (giá trị `TODO`). Khi còn
placeholder, app vẫn build được nhưng chỉ hiện màn hình *"Chưa cấu hình Firebase"*.

1. Cài FlutterFire CLI và đăng nhập đúng tài khoản Google sở hữu project Firebase:

   ```bash
   dart pub global activate flutterfire_cli
   firebase login
   ```

2. Trong thư mục `mobile_app/`, chạy:

   ```bash
   flutterfire configure --project <firebase-project-id> --platforms android
   ```

   Lệnh này ghi đè `lib/firebase_options.dart`, tạo `android/app/google-services.json`
   và (nếu được hỏi) thêm plugin `com.google.gms.google-services` vào Gradle.
   Package name Android: `vn.asthmaaiot.asthma_app`.

3. Trên Firebase Console:
   - **Authentication → Sign-in method**: bật *Email/Password* (cho app) và *Anonymous* (cho thiết bị).
   - **Firestore**: deploy rules + indexes từ `Final_Project_NCKH/firebase/`
     (`firebase deploy --only firestore`). App cần 2 chỉ mục:
     - `events` (collection): `ownerUid ASC, createdAt DESC` — lịch sử của một thiết bị.
     - `events` (collection group): `ownerUid ASC, severity ASC, createdAt DESC` — tab Cảnh báo.
   - **Cloud Messaging**: Cloud Function gửi tới token trong `users/{uid}/fcmTokens/{token}`,
     kênh Android `asthma_alerts`, data `{deviceId, eventId, type}`.

## 3. Build & chạy

```bash
cd Final_Project_NCKH/mobile_app
flutter pub get
flutter analyze
flutter test
flutter run                 # cắm điện thoại Android (bật USB debugging)
flutter build apk --debug   # APK: build/app/outputs/flutter-apk/app-debug.apk
```

## 4. Thêm thiết bị (BLE provisioning)

1. Bật thiết bị, **giữ nút SLEEP 3 giây** đến khi màn hình hiện **KET NOI APP**.
2. Trong app: *Thêm thiết bị* → cấp quyền Bluetooth (Android ≤ 11: quyền Vị trí + bật GPS).
3. Chọn thiết bị `ASTHMA-XXXX` → app kết nối, yêu cầu MTU 247, đọc INFO.
4. Nhập WiFi (**chỉ WiFi 2.4 GHz**), mật khẩu, tên thiết bị; mục *Nâng cao*: Blynk token (tuỳ chọn).
   Nếu thiết bị đã lưu WiFi, có thể để trống tên WiFi để giữ WiFi cũ.
5. App ghi CONFIG và theo dõi STATUS: *Đang kết nối WiFi → Đăng ký thiết bị → Liên kết tài khoản → Hoàn tất*
   (tối đa 60 giây, có nút *Thử lại* / *Sửa thông tin WiFi*).
6. Khi STATUS = `linked`, app ghi `users/{uid}/devices/{device_uid}` rồi ngắt BLE và về trang chủ.

### Hợp đồng BLE (phải khớp firmware `Patient_Node/main/network/ble_prov_proto.h`)

| Thành phần | UUID / giá trị |
|---|---|
| Tên quảng bá | `ASTHMA-XXXX` (tên ở scan response, service UUID ở gói quảng bá) |
| Service | `a5e70001-6b1a-4f6e-9c3d-2f8b7e1d4c01` |
| INFO (read) | `a5e70002-…` → `{"mac","fw","model","has_wifi","owner_set","device_uid"}` |
| CONFIG (write, long write) | `a5e70003-…` ← `{"ssid","pass","owner","name","blynk"}` |
| STATUS (read + notify) | `a5e70004-…` → `{"state","device_uid","ip","err"}` |

`state`: `idle | wifi_connecting | wifi_ok | wifi_fail | auth_ok | auth_fail | linking | linked | error`
`err`: `wrong_password | no_ap | timeout | auth | firestore | bad_json | no_owner` (mỗi mã có thông báo tiếng Việt).

Giới hạn độ dài (theo buffer C của firmware): SSID ≤ 32 byte, mật khẩu ≤ 64, tên thiết bị ≤ 47 byte
UTF-8 (chữ có dấu tính 2–3 byte), Blynk token ≤ 47.

Mã giao thức thuần Dart (test được) nằm ở `lib/core/ble_protocol.dart`.

## 5. Dữ liệu Firestore

| Đường dẫn | Ai ghi | Nội dung |
|---|---|---|
| `users/{uid}` | app | `displayName, email, phone, birthYear, emergencyContact, notifyEnabled, createdAt` |
| `users/{uid}/fcmTokens/{token}` | app | `platform, updatedAt` |
| `users/{uid}/devices/{deviceUid}` | app | `name, mac, linkedAt` |
| `devices/{deviceUid}` | thiết bị | `ownerUid, mac, name, fw, modelId, mode, lastSeen, rssi, lastEvent{type,at,pWheeze}` |
| `devices/{deviceUid}/events/{id}` | thiết bị | `ownerUid, type, severity, source, pWheeze, pNormal, pCough, conf, hr, spo2, seq, createdAt, …` |

Thiết bị được coi là **Online** nếu `lastSeen` trong vòng 20 phút.

Màu sự kiện: WHEEZE đỏ · SUSPECTED cam · NORMAL xanh lá · COUGH xanh dương · BAD_AUDIO/UNCERTAIN xám.

## 6. Cấu trúc mã

```
lib/
  main.dart                 khởi tạo Firebase (hoặc màn hình "chưa cấu hình")
  app.dart, router.dart     MaterialApp.router + go_router (redirect theo trạng thái đăng nhập)
  firebase_options.dart     PLACEHOLDER — flutterfire configure sẽ ghi đè
  core/                     ble_protocol.dart (hợp đồng BLE), parse.dart, format.dart
  models/                   AsthmaEvent, DeviceStatus, LinkedDevice, UserProfile (fromMap)
  services/                 auth, firestore, push (FCM + local notifications), ble, platform_info
  ui/                       theme, màu sự kiện, widgets, screens/*
test/                       unit test hợp đồng BLE + model fromMap
```

## 7. Ghi chú kỹ thuật

- **flutter_blue_plus 2.x** bắt buộc khai báo giấy phép khi `connect()`; app dùng
  `License.nonprofit` (đề tài NCKH, mục đích giáo dục). Nếu thương mại hoá cần mua
  giấy phép thương mại của FlutterBluePlus.
- **permission_handler** được giữ ở `^12.0.3`: bản 13.x kéo `permission_handler_android` 14.x
  yêu cầu Android Gradle Plugin 9 + compileSdk 37, không build được với template của Flutter 3.41 (AGP 8.11).
- **FCM token**: `firebase_messaging` 17 đánh dấu `getToken()/onTokenRefresh` là *deprecated*
  (khuyến nghị `register()/onRegistered` dùng Firebase Installation ID). Backend hiện gửi theo
  *registration token* nên app vẫn dùng API token (vẫn hoạt động); khi đổi sang FID cần đổi đồng thời
  Cloud Function.
- Khi đăng xuất, token FCM của máy bị xoá khỏi tài khoản để máy không nhận cảnh báo của người cũ.
- Quyền Android: `BLUETOOTH_SCAN` (neverForLocation), `BLUETOOTH_CONNECT`, `ACCESS_FINE_LOCATION`
  (maxSdk 30), `BLUETOOTH`/`BLUETOOTH_ADMIN` (maxSdk 30), `POST_NOTIFICATIONS`, `INTERNET`.
