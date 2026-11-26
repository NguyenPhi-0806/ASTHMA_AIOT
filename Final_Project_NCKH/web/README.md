# Web theo dõi Asthma AIoT

## 1. Bản Supabase Cloud Live (`supabase.html` — khuyên dùng khi demo)

Nhận sự kiện + clip âm thanh `.wav` 5 giây trực tiếp từ Patient Node ESP32-S3 (`supabase_uploader.cpp`), tự cập nhật mỗi 5 giây, hiển thị `HR`, `SpO2`, xuất CSV và bật cảnh báo trình duyệt + âm bíp khi có `WHEEZE` / `SUSPECTED` / `SpO2 < 92%`.

**Chạy cục bộ (không mở trực tiếp `file://` vì trình duyệt chặn quyền Notification):**
```bash
./web/serve.sh 8080
# Mở http://localhost:8080/supabase.html rồi bấm "Bật thông báo"
```

---

## 2. PWA Firebase xem dữ liệu + nhận push (`index.html`)

Trang tinh, khong build step. Du lieu do `dashboard/service.py` ghi len Firestore.

## Checklist trien khai (lam tay)

1. Tao Firebase project; bat **Firestore** va **Authentication > Email/Password**.
   **Tat self sign-up** (Authentication > Settings > User actions). Tao tai khoan nguoi dung
   bang tay, lay `uid` roi tao doc `allowlist/{uid}` (noi dung rong) trong Firestore.
   Khong co doc allowlist thi rules tu choi moi lan doc.
2. Cloud Messaging > Web Push certificate > tao **VAPID key**.
3. Dien `firebase-config.js` (apiKey, authDomain, projectId, messagingSenderId, appId, vapidKey)
   va lap lai apiKey/projectId/messagingSenderId/appId trong `firebase-messaging-sw.js`.
4. Deploy rules: `firebase deploy --only firestore:rules` (file `firestore.rules` canh
   `firebase.json`), hoac dan noi dung vao Firestore console > Rules.
5. Deploy hosting: `cd web && firebase deploy --only hosting`.
6. Mo URL HTTPS tren dien thoai, dang nhap, **"Them vao man hinh chinh"** (bat buoc tren
   iPhone iOS >= 16.4), bam **"Bat thong bao"** va cho phep quyen.
7. Kiem tra push: tren may chay bridge,
   `mosquitto_pub -t asthma/events -m '{"seq":1,"node":{"event":4,"conf":87},"valid_mask":0,"gw_ts_ms":1}'`
   -> dien thoai nhan thong bao trong vai giay.
8. Kiem tra khong push cho ho: publish record `"event":2,"conf":70` -> **khong** co thong bao,
   chi xuat hien trong danh sach su kien.

## Ghi chu

- `server_ts` la gio server Firebase, dung de sap xep; `gw_ts_ms` chi la uptime gateway.
- Token FCM nam o `users/{uid}/tokens/{sha256(token)}`; bridge tu xoa token khi FCM bao
  `UNREGISTERED`.
- Khong dat service account key trong thu muc nay.
