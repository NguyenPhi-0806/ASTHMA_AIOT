# Hướng dẫn nối mạch sạc pin và cảm biến bụi PM2.5 cho Patient Node

> **Áp dụng cho:** ESP32-S3-DevKitC-1 N8R8 (PSRAM OPI 8 MB, flash 16 MB), firmware trong `Patient_Node/main`, môi trường PlatformIO `esp32dev`.
> **Ngày đối chiếu chân cắm với code thật:** 29/11/2026 (xem mục 4.8).
> **Lưu ý chung:** mọi con số về dòng điện, thời lượng pin và thời gian sạc trong tài liệu này là **ước lượng** từ datasheet và kinh nghiệm. Bạn phải đo lại trên mạch thật trước khi đưa vào báo cáo.

Tài liệu dành cho người **chưa từng nối** mạch sạc và cảm biến bụi. Hãy làm lần lượt từ mục 1 đến mục 8, đừng bỏ bước đo bằng đồng hồ vạn năng.

---

## Mục lục

0. [Tóm tắt nhanh](#0-tóm-tắt-nhanh)
1. [Chuẩn bị dụng cụ và linh kiện](#1-chuẩn-bị-dụng-cụ-và-linh-kiện)
2. [Nhận ra module bạn đang có](#2-nhận-ra-module-bạn-đang-có)
3. [Kiến trúc nguồn đề xuất](#3-kiến-trúc-nguồn-đề-xuất)
4. [Bảng nối dây theo từng model](#4-bảng-nối-dây-theo-từng-model)
5. [Ước lượng công suất và thời lượng pin](#5-ước-lượng-công-suất-và-thời-lượng-pin)
6. [Lưu ý cơ khí và âm thanh](#6-lưu-ý-cơ-khí-và-âm-thanh)
7. [Kế hoạch firmware và dữ liệu](#7-kế-hoạch-firmware-và-dữ-liệu-chỉ-mô-tả)
8. [Checklist kiểm tra sau khi nối](#8-checklist-kiểm-tra-sau-khi-nối)
9. [Phiếu ghi nhận: bạn tự điền](#9-phiếu-ghi-nhận-bạn-tự-điền)

---

## 0. Tóm tắt nhanh

### 0.1 Bản đồ chân sau khi thêm pin và PM2.5

| GPIO | Dùng cho | Trạng thái |
|---|---|---|
| 0 | Nút BOOT trên board | đang dùng (`main.ino`) |
| 4 / 5 / 6 | Nút CHECK / MONITOR / SLEEP | đang dùng (`main.ino`) |
| 8 / 9 | I2C SDA / SCL: OLED 0x3C, MAX30102 0x57, BME280 0x76 | đang dùng |
| 14 / 15 / 16 | I2S của INMP441: SCK / WS / SD | đang dùng (`sensors/inmp441_sensor.cpp`) |
| **1** | Đo áp pin (ADC1_CH0) qua cầu chia 100 kΩ/100 kΩ | **mới** |
| **2** | Chân CHRG của TP4056 (INPUT_PULLUP, qua diode) | **mới** |
| **10** | Chân STDBY của TP4056 (INPUT_PULLUP, qua diode) | **mới**, chỉ khi hàn được |
| **18** | UART1 RX ← chân TX của cảm biến bụi (PMS, SDS011) | **mới** |
| **17** | SET của PMS (cho ngủ/đánh thức). Nếu dùng Sharp GP2Y1010 thì là chân xung LED | **mới** |
| **21** | UART1 TX → chân RX của cảm biến. **Bắt buộc** với SDS011, tùy chọn với PMS | **mới**, khi cần |
| **7** | Ngõ ra analog Vo của GP2Y1010 (ADC1_CH6) | **mới**, chỉ khi dùng Sharp |

**Kết quả kiểm tra trùng chân:** không chân đề xuất nào trùng với chân đang dùng trong code. Có 3 điểm phải lưu ý, đã xử lý trong tài liệu:

1. **Bẫy UART1 mặc định.** Trong Arduino-ESP32 (core cài sẵn trong `~/.platformio`), nếu gọi UART1 mà **không chỉ định chân** thì ESP32-S3 dùng RX = GPIO15 và TX = GPIO16. Hai chân này đang là **WS và SD của micro INMP441**. Firmware luôn phải ghi rõ RX = 18 (và TX = 21 hoặc "không dùng TX"). Nếu không, micro sẽ mất tín hiệu.
2. **GPIO18 thuộc ADC2.** ADC2 không dùng được ổn định khi WiFi đang bật. Vì vậy ngõ ra analog của GP2Y1010 phải vào **GPIO7 (ADC1)**, không được dùng 18.
3. **SDS011 không có chân SET.** Muốn cho nó ngủ thì phải gửi lệnh qua UART, nên cần thêm dây TX từ ESP (GPIO21).

### 0.2 Năm việc an toàn bắt buộc

1. **Chỉnh boost về 5,1–5,2 V bằng đồng hồ trước khi nối vào ESP32 hoặc cảm biến.** Module MT3608 khi mua về có thể đang ra 12–28 V. Nối vào là cháy board.
2. **Đo cực tính pin bằng đồng hồ trước khi lắp.** TP4056 không có chống ngược cực, lắp ngược là hỏng IC và có thể gây cháy.
3. **Phải có mạch bảo vệ pin**: board TP4056 có DW01A + 8205A, hoặc pin loại có mạch bảo vệ. Không sạc pin trần bằng board TP4056 không bảo vệ.
4. **Lắp diode Schottky giữa boost và chân 5V của ESP32**, để cắm USB nạp code lúc đang chạy pin không bị xung đột nguồn.
5. **Không đưa điện áp trên 3,3 V vào bất kỳ GPIO nào.** ESP32-S3 không chịu được 5 V.

---

## 1. Chuẩn bị dụng cụ và linh kiện

**Dụng cụ:** đồng hồ vạn năng (có thang V DC, Ω và chế độ thông mạch/diode), mỏ hàn và thiếc, kìm tuốt dây, ống co nhiệt hoặc băng keo điện. Nên có thêm một đồng hồ đo dòng USB loại cắm giữa (USB tester) để đo công suất.

**Linh kiện cần mua thêm:**

| Linh kiện | Số lượng | Dùng để | Gợi ý |
|---|---|---|---|
| Đế pin 18650 1 khe, có dây sẵn | 1 | Giữ pin | **Không hàn trực tiếp lên pin**: nhiệt làm hỏng pin |
| Công tắc nguồn chịu ≥ 1 A | 1 | Bật/tắt thiết bị | Công tắc bập bênh mini KCD11 (loại 3 A). Tránh công tắc gạt mini SS12D00 vì nhiều loại chỉ chịu 0,3–0,5 A |
| Module boost MT3608 | 1 | Tăng áp pin 3,0–4,2 V lên 5,1–5,2 V | Bỏ qua nếu mạch sạc của bạn đã có ngõ ra 5 V (mục 2.2) |
| Diode Schottky 1–3 A (1N5819, SS14, SS34, 1N5822) | 1 | Chống xung đột khi cắm USB | Sụt áp khoảng 0,3–0,45 V |
| Diode Schottky tín hiệu nhỏ (BAT54, BAT43) hoặc 1N5819 | 2 | Cách ly chân CHRG/STDBY | Tránh 1N4148 vì sụt áp 0,7 V, sát ngưỡng LOW của ESP |
| Điện trở 100 kΩ, sai số 1 % | 2 | Cầu chia đo áp pin | Sai số 5 % vẫn dùng được nhưng phải hiệu chỉnh |
| Tụ gốm 100 nF | 2–3 | Lọc chân ADC, lọc nguồn | |
| Tụ hóa 470–1000 µF, ≥ 10 V | 1 | Đệm nguồn 5 V khi WiFi phát hoặc quạt khởi động | Chú ý cực tính tụ |
| Cáp đúng đầu nối của cảm biến bụi | 1 | | PMS5003: 8 chân bước 1,25 mm. PMS7003/PMSA003: 10 chân 2 hàng bước 1,27 mm, thường bán kèm "board chuyển" ra chân cắm 2,54 mm |
| *Chỉ khi dùng GP2Y1010 hoặc GP2Y1014:* điện trở 150 Ω, 1 kΩ, 10 kΩ ×2, 20 kΩ (hoặc 2 con 10 kΩ nối tiếp); tụ hóa 220 µF; transistor NPN (2N3904, BC547, S8050, 2SC1815 hoặc 2N2222) | | Mạch LED và cầu chia cho Sharp | Xem mục 4.5 |

---

## 2. Nhận ra module bạn đang có

Bạn chưa chắc model, nên hãy làm mục này trước. Ghi kết quả vào **Phiếu ghi nhận ở mục 9**.

### 2.1 Cảm biến bụi PM2.5

Lật cảm biến lên, tìm nhãn dán hoặc chữ in trên vỏ, rồi so với bảng:

| Dấu hiệu | PMS5003 | PMS7003 | PMSA003 | SDS011 | Sharp GP2Y1010AU0F / GP2Y1014AU0F |
|---|---|---|---|---|---|
| Chữ in | "PLANTOWER", "PMS5003" | "PMS7003" | "PMSA003" (có thể kèm -A, -C…) | "SDS011", "Nova Fitness" / "inovafitness" | "GP2Y1010AU0F" hoặc "GP2Y1014AU0F", "SHARP" |
| Hình dạng | Hộp kim loại khá dày, khoảng 50×38×21 mm | Hộp kim loại mỏng, khoảng 48×37×12 mm | Nhỏ nhất, khoảng 38×35×12 mm | Hộp lớn khoảng 71×70×23 mm, có ống hút gió nhô ra, quạt lộ bên ngoài | GP2Y1010: hộp nhựa đen. GP2Y1014: vỏ kim loại sáng. Cả hai khoảng 46×30×18 mm, có **lỗ tròn xuyên giữa**, không có quạt |
| Đầu nối | 8 chân, 1 hàng, bước 1,25 mm | 10 chân, 2 hàng, bước 1,27 mm | 10 chân, 2 hàng (giống PMS7003) | 7 chân, 1 hàng, bước 2,5 mm (thường bán kèm mạch USB-UART) | 6 chân, bước 1,5 mm |
| Nguồn | 5 V | 5 V | 5 V | 5 V | 5 V |
| Mức logic | 3,3 V | 3,3 V | 3,3 V | 3,3 V (**không** chịu 5 V) | Ngõ ra analog 0 đến khoảng 3,7 V |
| Cách cho ngủ | Chân SET | Chân SET | Chân SET | Lệnh qua UART | Không cần: chỉ bật LED khi đo |
| Dòng khi chạy / khi ngủ (datasheet) | ≤ 100 mA / ≤ 200 µA | ≤ 100 mA / ≤ 200 µA | ≤ 100 mA / ≤ 200 µA | khoảng 70 mA / < 4 mA | khoảng 11–20 mA, không có chế độ ngủ |
| Có quạt (gây ồn) | Có | Có | Có | Có, to hơn | **Không** |

**Ghi chú:**

- Ba model PMS5003, PMS7003 và PMSA003 dùng **cùng giao thức UART** (khung 32 byte, bắt đầu bằng `0x42 0x4D`). Chỉ khác hình dạng và đầu nối.
- Nếu nhãn ghi **PMS5003T** hoặc **PMS5003ST**, đó là bản có đo thêm nhiệt độ/độ ẩm (và formaldehyde với bản ST). Khung dữ liệu của chúng dài khác, nên firmware phải đọc trường "độ dài khung" chứ không được giả định cố định 32 byte.
- Đa số người bán kèm **board chuyển** có in chữ `VCC GND SET RX TX RESET`. Nếu có board chuyển, hãy **nối theo chữ in trên board**, không cần đếm số chân.
- **Màu dây cáp không theo chuẩn nào.** Không bao giờ nối theo màu dây, luôn xác định chân bằng chữ in hoặc bằng datasheet.
- Nếu mua được thì nên chọn PMS. GP2Y1010 rẻ và không ồn, nhưng chỉ đo được "mật độ bụi" thô, không phải PM2.5 đúng nghĩa, và phải tự hiệu chỉnh.

### 2.2 Mạch sạc

| Loại | Cách nhận ra | Có bảo vệ pin? | Có ra 5 V? | Đọc được trạng thái sạc? |
|---|---|---|---|---|
| **TP4056 không bảo vệ** | Chỉ có **1 IC** 8 chân in "TP4056" (hàng nhái có thể in "4056", "TC4056A"…), 2 đèn LED, **4 lỗ hàn**: `IN+ IN−` (hoặc `+ −`) cạnh cổng USB và `B+ B−` (hoặc `BAT+ BAT−`) | **Không** | Không, ngõ ra là áp pin 3,0–4,2 V | Có: chân CHRG (chân 7) và STDBY (chân 6) |
| **TP4056 có bảo vệ** (hay gặp nhất) | Thêm 2 IC nhỏ: 1 con 6 chân in "DW01", "DW01A" hoặc "D W01" và 1 con in "8205A" hoặc "8205". Có **6 lỗ hàn**: `IN± B± OUT±` | **Có**: ngắt khi quá xả khoảng 2,4 V, quá sạc khoảng 4,3 V, quá dòng khoảng 3 A hoặc ngắn mạch | Không | Có: CHRG, STDBY |
| **IP5306** hoặc **MH-CD42** (MH-CD42 dùng IP5306 bên trong) | IC in "IP5306" (8 chân, có pad tản nhiệt dưới bụng). MH-CD42 có 4 LED báo mức pin, các chân `VIN BAT GND VOUT KEY` | Có cắt khi áp thấp và bảo vệ quá dòng trong IC. Vẫn nên dùng pin có mạch bảo vệ | **Có 5 V** | Khó: các LED được điều khiển xen kẽ nhau, không đọc trực tiếp được |
| **Module sạc + boost 5 V khác** | IC in "TP5400", "FM5324GA", "IP5310"…, thường có cổng USB-A cái để ra 5 V, hoặc pad `5V/OUT` | Tùy IC | **Có 5 V** | Thường chỉ có LED. Phải tra datasheet của IC |

**Cảnh báo riêng cho IP5306 / MH-CD42:** theo datasheet, IP5306 **tự tắt ngõ ra 5 V** khi dòng tải nhỏ hơn khoảng 45–50 mA liên tục trong khoảng 32 giây. Patient Node lúc rảnh hoặc light sleep tiêu thụ ít hơn mức đó, nên **thiết bị sẽ tự sập nguồn**. Nếu chỉ có IP5306 thì xem cách xử lý ở mục 3.5.

**Dòng sạc của TP4056** được đặt bằng điện trở PROG (thường ký hiệu R3, in "122" = 1,2 kΩ → khoảng 1 A). Với pin 18650 từ 2000 mAh trở lên thì 1 A là hợp lý. Với pin nhỏ hơn 1000 mAh, phải đổi sang điện trở khoảng 2,4 kΩ (khoảng 500 mA).

**Sơ đồ chân IC TP4056 (SOP-8),** chấm tròn trên IC đánh dấu chân 1:

```
         ┌──────┐
 TEMP  1 │●     │ 8  CE
 PROG  2 │      │ 7  CHRG   (LED đỏ, thấp khi ĐANG SẠC)
 GND   3 │      │ 6  STDBY  (LED xanh, thấp khi ĐẦY)
 VCC   4 │      │ 5  BAT
         └──────┘
```

Hàn dây trực tiếp vào chân IC rất khó. Cách dễ hơn là hàn vào **chân LED phía nối với IC**: dùng chế độ thông mạch của đồng hồ, tìm chân nào của LED đỏ thông với chân 7, chân nào của LED xanh thông với chân 6.

### 2.3 Pin

| Kiểm tra | Cách làm | Kết luận |
|---|---|---|
| Loại pin | 18650 trần dài khoảng 65 mm. Pin có mạch bảo vệ dài khoảng 67–70 mm, có miếng mạch tròn ở đáy, thường in "Protected" | Pin có bảo vệ đôi khi không vừa đế pin loại ngắn |
| Chữ in | Hãng và mã, ví dụ Samsung INR18650-25R, LG MJ1, Panasonic NCR18650B, Molicel… | Tra dung lượng thật và dòng xả tối đa |
| Pin giả | Nhãn ghi 6800–9900 mAh, hoặc pin nhẹ dưới 40 g (pin thật thường 44–48 g) | Dung lượng thật rất thấp, dễ hỏng. Không nên dùng |
| Áp hiện tại | Đo giữa cực + và − | 3,0–4,2 V: bình thường. 2,5–3,0 V: xả sâu, sạc được nhưng phải theo dõi nhiệt độ. **< 2,5 V, vỏ móp, rách lớp bọc, phồng hoặc rỉ: không dùng** |
| Pin LiPo dẹt (túi bạc) | Thường có mạch bảo vệ nhỏ ở đầu dây | Đầu cắm JST của LiPo **không thống nhất cực tính**. Phải đo trước khi cắm |

---

## 3. Kiến trúc nguồn đề xuất

### 3.1 Sơ đồ tổng

Pin 18650 1S → mạch sạc có bảo vệ → công tắc → boost 5 V → (cảm biến PM + diode → chân 5V của ESP32).

Sơ đồ dưới đây viết dạng "nối từ đâu tới đâu". Mỗi dòng là một sợi dây hoặc một linh kiện.

```
 ─── KHỐI SẠC (dùng cổng USB của mạch sạc, không phải cổng của ESP32) ───
 Cáp USB sạc 5 V        ──► IN+ / IN−  của mạch TP4056 có bảo vệ
 Pin 18650 cực (+)      ──► B+
 Pin 18650 cực (−)      ──► B−        (B− CHỈ nối với pin, không nối GND nào khác)
 OUT+                   ──► chân 1 của CÔNG TẮC
 chân 2 của CÔNG TẮC    ──► điểm "VBAT_SW"
 OUT−                   ──► điểm "GND CHUNG" (mọi GND trong hệ đều về đây)

 ─── KHỐI TĂNG ÁP ───
 VBAT_SW                ──► MT3608 VIN+
 GND CHUNG              ──► MT3608 VIN−
 MT3608 VOUT+           ──► điểm "5V_BOOST"   (đã chỉnh 5,1–5,2 V)
 MT3608 VOUT−           ──► GND CHUNG

 ─── PHÂN PHỐI 5 V ───
 5V_BOOST ──► VCC của cảm biến bụi (5 V cho quạt)
 5V_BOOST ──► (+) tụ 470 µF ;  (−) tụ ──► GND CHUNG   (thêm 1 tụ 100 nF song song)
 5V_BOOST ──► ANODE diode Schottky │▶│ CATHODE (đầu có vạch) ──► chân "5V" của ESP32-S3-DevKitC-1 (≈ 4,8 V)
 GND CHUNG ──► chân "G" của ESP32-S3-DevKitC-1, GND cảm biến bụi

 ─── ĐO ÁP PIN (vào GPIO1) ───
 VBAT_SW ── R1 100 kΩ ──┬── R2 100 kΩ ── GND CHUNG
                        ├── GPIO1
                        └── tụ 100 nF ── GND CHUNG   (đặt sát chân GPIO1)

 ─── TRẠNG THÁI SẠC (TP4056) ───
 GPIO2  ── ANODE │▶│ CATHODE (vạch) ── chân CHRG  của TP4056 (chân 7 / chân LED đỏ)
 GPIO10 ── ANODE │▶│ CATHODE (vạch) ── chân STDBY của TP4056 (chân 6 / chân LED xanh)
```

**Vì sao sắp xếp như vậy:**

- **Mạch sạc đứng trước công tắc**, nên khi tắt công tắc vẫn sạc được.
- **Cầu chia đo pin đặt sau công tắc**, nên khi tắt máy thì cầu chia không rút pin. Cầu chia 200 kΩ tổng rút khoảng 21 µA lúc pin 4,2 V. Ít, nhưng để cả tháng thì vẫn hao pin.
- **Cảm biến bụi lấy 5 V trước diode.** PMS cần 4,5–5,5 V. Nếu lấy sau diode thì chỉ còn khoảng 4,8 V và còn tụt thêm khi có tải.
- **Với board TP4056 có bảo vệ**, mạch bảo vệ nằm ở dây âm (giữa `B−` và `OUT−`). GND của toàn hệ thống phải là `OUT−`. Nếu nối nhầm GND chung vào `B−`, mạch bảo vệ bị bỏ qua hoàn toàn.

### 3.2 Tránh xung đột khi cắm USB vào ESP32 lúc đang chạy pin

Tài liệu của Espressif cho ESP32-S3-DevKitC-1 ghi rằng 3 cách cấp nguồn (cổng USB, chân 5V, chân 3V3) là **loại trừ nhau**: chỉ được dùng một cách tại một thời điểm. Khi bạn cắm USB để nạp code hoặc xem log trong lúc boost đang cấp 5,2 V vào chân 5V, hai nguồn 5 V sẽ "đánh nhau". Dòng có thể chảy ngược vào cổng USB của máy tính hoặc vào boost.

**Cách khuyến nghị: lắp diode Schottky** như sơ đồ 3.1, theo chiều 5V_BOOST → chân 5V.

- Không cắm USB: boost cấp qua diode, chân 5V nhận khoảng 4,8 V. Bộ ổn áp 3,3 V trên board vẫn chạy tốt với mức này.
- Có cắm USB: USB thường cho khoảng 5,0 V, cao hơn 4,8 V, nên ESP32 lấy điện từ USB. Diode bị phân cực ngược nên không có dòng chảy ngược. Cảm biến bụi vẫn chạy bằng pin qua boost. Nếu bên trong board có sẵn diode sau cổng USB, hai nguồn có thể cùng chia tải. Trường hợp nào cũng không có dòng chảy ngược vào USB hay vào boost.

**Cách thay thế (không khuyến khích):** không dùng diode, đặt quy tắc "luôn tắt công tắc trước khi cắm USB". Rất dễ quên, nhất là khi nhiều người cùng dùng mạch.

**Trường hợp đặc biệt:** khi công tắc tắt mà cắm USB vào ESP32, ESP32 vẫn chạy nhưng cảm biến bụi **không có điện**, và GPIO1 đọc ra khoảng 0 V. Firmware phải hiểu đây là "đang chạy bằng USB / không có pin", không được báo 0 % (xem mục 7.2).

### 3.3 Công tắc nguồn

- Đặt công tắc **giữa `OUT+` và `MT3608 VIN+`**, tức ở dây dương phía pin. Không đặt ở dây GND.
- Dòng phía pin có thể lên khoảng 1 A khi WiFi phát cùng lúc quạt khởi động (mục 5). Vì vậy chọn công tắc chịu **≥ 1 A**, dây nguồn từ AWG 24 trở lên (dây to hơn dây tín hiệu).
- Nếu công tắc của bạn quá nhỏ (loại gạt mini), hãy thay bằng loại bập bênh.

### 3.4 Sạc trong khi đang dùng

TP4056 không có chức năng "vừa sạc vừa cấp điện cho tải" đúng nghĩa (power-path). Nếu vừa sạc vừa chạy thiết bị, dòng tải làm TP4056 khó nhận ra lúc pin đầy. Pin có thể bị giữ ở 4,2 V lâu, giảm tuổi thọ. Đề xuất:

- Khi sạc qua đêm: **tắt công tắc**.
- Trong lúc demo thì vừa sạc vừa chạy được, nhưng con số % pin lúc đó không chính xác (áp đo được là áp của bộ sạc), và mạch sạc sẽ nóng.

### 3.5 Nếu mạch sạc của bạn đã có ngõ ra 5 V (IP5306, MH-CD42, TP5400…)

- **Bỏ MT3608.** Ngõ ra 5 V của module thay cho điểm `5V_BOOST` trong sơ đồ 3.1. Diode, tụ 470 µF và nguồn cho cảm biến bụi giữ nguyên.
- Đặt công tắc ở **ngõ ra 5 V** của module. Cầu chia đo áp lấy từ chân `BAT` của module. Lúc tắt máy, cầu chia vẫn rút khoảng 21 µA (chấp nhận được), hoặc dùng công tắc 2 tiếp điểm để cắt luôn cầu chia.
- Thường **không có chân CHRG/STDBY** để đọc. Hãy bỏ GPIO2 và GPIO10, và trạng thái sạc trong dữ liệu sẽ là `UNKNOWN` (mục 7.5). Nếu muốn biết có đang cắm sạc hay không, có thể chia áp từ chân `VIN 5 V` của module bằng 100 kΩ (trên) / 150 kΩ (dưới) để ra khoảng 3,0 V, đưa vào GPIO10, **không** bật pull-up.
- **IP5306 tự tắt khi tải nhẹ** (mục 2.2). Cách xử lý, theo thứ tự ưu tiên:
  1. Dùng TP4056 có bảo vệ + MT3608 (khuyến nghị).
  2. Dùng bản IP5306 có I2C (loại dùng trong M5Stack), cho phép tắt chế độ tự ngắt.
  3. Gắn thêm tải giả để luôn hút trên 50 mA: tốn pin, **không khuyến khích**.

### 3.6 An toàn pin Li-ion: đọc kỹ trước khi làm

- **Cực tính:** đo bằng đồng hồ trước khi lắp pin và trước khi hàn dây vào `B+/B−`. Lắp ngược pin vào TP4056 làm hỏng IC ngay, có thể gây nóng và cháy.
- **Bảo vệ quá xả và quá sạc:** chỉ dùng board TP4056 **có** DW01A + 8205A, hoặc pin loại có mạch bảo vệ. **Không sạc pin trần bằng board TP4056 không có bảo vệ.**
- **Đừng trông vào DW01A để bảo vệ pin hằng ngày.** Ngưỡng cắt khoảng 2,4 V là rất sâu và làm pin giảm tuổi thọ. Firmware phải cảnh báo từ 15 %, và người dùng tắt máy khi áp xuống khoảng 3,3–3,4 V (mục 7.6).
- **Không hàn trực tiếp lên thân pin.** Dùng đế pin, hoặc pin có sẵn lá hàn được hàn điểm từ nhà sản xuất.
- **Không làm chập mạch pin.** Một pin 18650 chập có thể cho hàng chục ampe: dây đỏ rực, pin nóng nhanh.
- **Lớp bọc pin bị rách là nguy hiểm.** Vỏ kim loại của pin là cực âm, nằm ngay sát cực dương ở đầu pin.
- **Mấy lần sạc đầu tiên:** đặt mạch trên bề mặt không cháy (gạch men, khay kim loại), có người trông. Dùng tay kiểm tra nhiệt độ: TP4056 nóng khoảng 60–80 °C khi sạc 1 A là bình thường, nhưng **pin không được nóng quá ấm tay**.
- **Nhiệt độ sạc** từ 0 đến 45 °C. Không sạc khi pin lạnh hoặc để dưới nắng.
- **Nếu pin phồng, nóng bất thường hoặc có mùi lạ:** rút sạc ngay, tháo pin ra (nếu an toàn), để vào hộp kim loại hoặc thùng cát, xa vật dễ cháy.

---

## 4. Bảng nối dây theo từng model

### 4.1 Nguồn, đo pin, trạng thái sạc (TP4056 có bảo vệ + MT3608)

| # | Từ | Đến | Ghi chú |
|---|---|---|---|
| 1 | Pin (+), dây đỏ của đế pin | `B+` mạch sạc | Đo cực tính trước |
| 2 | Pin (−), dây đen | `B−` mạch sạc | `B−` chỉ nối với pin |
| 3 | `OUT+` | Chân 1 công tắc | Nếu board **không bảo vệ** thì lấy từ `B+`, và **bắt buộc** dùng pin có mạch bảo vệ |
| 4 | Chân 2 công tắc | `MT3608 VIN+` | Đây là điểm `VBAT_SW` |
| 5 | `OUT−` | `MT3608 VIN−` và GND chung | Board không bảo vệ thì lấy từ `B−` |
| 6 | `MT3608 VOUT+` | VCC cảm biến bụi, (+) tụ 470 µF, anode diode Schottky 1N5819/SS14 | **Chỉnh 5,1–5,2 V trước** (mục 8.1) |
| 7 | Cathode diode (đầu có vạch) | Chân **5V** của ESP32-S3-DevKitC-1 | Không nối vào chân 3V3 |
| 8 | `MT3608 VOUT−` | Chân **G** của ESP32, GND cảm biến, (−) tụ | |
| 9 | `VBAT_SW` | R1 100 kΩ | |
| 10 | Điểm giữa R1 và R2 | **GPIO1** | Thêm tụ 100 nF từ GPIO1 xuống GND, đặt sát chân |
| 11 | R2 100 kΩ | GND chung | Áp vào GPIO1 = áp pin ÷ 2, tối đa 2,1 V, an toàn |
| 12 | Chân CHRG (chân 7 TP4056 hoặc chân LED đỏ phía nối IC) | Cathode diode BAT54 → anode → **GPIO2** | Vạch của diode quay về phía TP4056 |
| 13 | Chân STDBY (chân 6 TP4056 hoặc chân LED xanh phía nối IC) | Cathode diode BAT54 → anode → **GPIO10** | Không hàn được thì bỏ qua, chỉ dùng CHRG |

**Vì sao CHRG/STDBY phải đi qua diode:** CHRG và STDBY là ngõ ra kiểu "cực máng hở" (open-drain): chỉ biết kéo xuống GND hoặc thả nổi. Trên board, chúng nối với LED và điện trở lên **5 V** của cổng sạc. Khi thả nổi, điện áp ở chân có thể cao hơn 3,3 V và lọt vào ESP. Diode chỉ cho dòng đi từ ESP sang TP4056:

- Khi TP4056 kéo xuống, GPIO đọc khoảng 0,3–0,5 V, tức LOW (ngưỡng LOW của ESP32-S3 là ≤ 0,25 × 3,3 ≈ 0,8 V).
- Khi TP4056 thả nổi, pull-up bên trong ESP (khoảng 45 kΩ) kéo GPIO lên 3,3 V, tức HIGH, và 5 V từ phía LED bị diode chặn lại.
- Khi ESP tắt mà đang sạc, diode cũng ngăn dòng từ phía sạc chạy ngược vào ESP.

**Bảng đọc trạng thái (TP4056):**

| GPIO2 (CHRG) | GPIO10 (STDBY) | Ý nghĩa |
|---|---|---|
| LOW | HIGH | Đang sạc (LED đỏ sáng) |
| HIGH | LOW | Sạc đầy (LED xanh sáng) |
| HIGH | HIGH | Không cắm sạc, hoặc lỗi (ví dụ quá nhiệt) |
| Đổi liên tục | | Thường là không có pin hoặc pin tiếp xúc kém. Firmware phải lọc bằng cách đọc nhiều lần |

### 4.2 PMS5003 (8 chân, 1 hàng)

Đánh số chân theo datasheet Plantower. Nếu có board chuyển thì nối theo chữ in trên board.

| Chân PMS5003 | Tên | Nối tới | Ghi chú |
|---|---|---|---|
| 1 | VCC | `5V_BOOST` | 5 V cho quạt |
| 2 | GND | GND chung | |
| 3 | SET | **GPIO17** | HIGH hoặc để trống = chạy. LOW = ngủ (tắt quạt và laser). Có sẵn điện trở kéo lên 3,3 V bên trong |
| 4 | RX | **GPIO21** (tùy chọn) | Chỉ cần khi muốn gửi lệnh (chế độ đọc theo yêu cầu). Cho ngủ bằng SET thì không cần |
| 5 | TX | **GPIO18** | 9600 baud, 8N1, mức 3,3 V |
| 6 | RESET | Để trống | Có kéo lên bên trong |
| 7, 8 | NC | Để trống | |

### 4.3 PMS7003 và PMSA003 (10 chân, 2 hàng)

| Chân | Tên | Nối tới | Ghi chú |
|---|---|---|---|
| 1, 2 | VCC | `5V_BOOST` | Nối **cả hai** |
| 3, 4 | GND | GND chung | Nối **cả hai** |
| 5 | RESET | Để trống | |
| 6, 8 | NC | Để trống | |
| 7 | RX | **GPIO21** (tùy chọn) | Như PMS5003 |
| 9 | TX | **GPIO18** | |
| 10 | SET | **GPIO17** | |

PMSA003 dùng cùng sơ đồ chân với PMS7003 theo datasheet. Vẫn nên đối chiếu với datasheet hoặc board chuyển đi kèm hàng của bạn, vì một số người bán đổi thứ tự chân trên cáp.

### 4.4 SDS011 (7 chân)

**Tháo bỏ mạch USB-UART (chip CH340) đi kèm.** Nối dây thẳng vào hàng 7 chân trên thân cảm biến. Chữ in trên board SDS011 thường là `NC 1um 5V 25um GND R T`.

| Chân | Chữ in | Nối tới | Ghi chú |
|---|---|---|---|
| 1 | NC (CTL) | Để trống | |
| 2 | 1um | Để trống | Ngõ ra PWM của PM2.5, không dùng |
| 3 | 5V | `5V_BOOST` | |
| 4 | 25um | Để trống | Ngõ ra PWM của PM10, không dùng |
| 5 | GND | GND chung | |
| 6 | R (RX) | **GPIO21** | **Bắt buộc**, để gửi lệnh ngủ và đánh thức |
| 7 | T (TX) | **GPIO18** | 9600 baud, 8N1, 3,3 V |

GPIO17 không dùng với SDS011. Lưu ý: khi ngủ SDS011 vẫn rút dưới 4 mA (theo datasheet), nhiều hơn PMS khoảng 20 lần.

### 4.5 Sharp GP2Y1010AU0F / GP2Y1014AU0F (6 chân, analog + xung LED)

> **Nhóm đang có GP2Y1014AU0F** (bản vỏ kim loại, ảnh chụp ngày 30/11/2026). GP2Y1014 dùng **cùng sơ đồ chân và cùng cách nối** với GP2Y1010; chỉ khác mức Vo khi không khí sạch và độ chính xác. Mọi chỗ ghi "GP2Y1010" trong tài liệu này áp dụng luôn cho GP2Y1014.

GP2Y1010 không có UART. Nó cần **một chân analog** để đọc điện áp và **một chân phát xung** để bật LED đúng thời điểm. Vì vậy phải dùng bộ chân riêng:

- **GPIO7 (ADC1_CH6)** đọc ngõ ra Vo. Không dùng GPIO18 vì đó là ADC2, bị WiFi chiếm.
- **GPIO17** phát xung LED. Dùng lại chân điều khiển vì mỗi thiết bị chỉ lắp một loại cảm biến bụi.

| Chân GP2Y | Tên | Nối tới | Ghi chú |
|---|---|---|---|
| 1 | V-LED | Qua điện trở **150 Ω** lên `5V_BOOST`. Thêm tụ **220 µF** từ chân 1 xuống GND | Mạch lọc theo datasheet |
| 2 | LED-GND | GND chung | |
| 3 | LED | Cực C (collector) của NPN. Điện trở **10 kΩ** kéo chân 3 lên 5 V | LED **sáng khi chân 3 ở mức LOW** |
| 4 | S-GND | GND chung | |
| 5 | Vo | Qua **10 kΩ** tới điểm giữa. Điểm giữa → **GPIO7**. Điểm giữa → **20 kΩ** → GND | Cầu chia nhân 2/3: Vo tối đa khoảng 3,7 V còn khoảng 2,5 V. **Không** gắn tụ 100 nF ở đây vì làm chậm tín hiệu xung |
| 6 | Vcc | `5V_BOOST` | |

**Xác định chân 1 trước khi nối. Không nối theo màu dây**: cáp đi kèm không theo quy ước màu nào cố định.

1. Nhìn đầu nối trắng trên thân cảm biến: thường có số "1" hoặc dấu tam giác nhỏ ở một đầu.
2. Nếu không thấy, khi cảm biến **chưa cấp điện**, để đồng hồ ở chế độ thông mạch, chạm một que vào vỏ kim loại (GP2Y1014) và que kia lần lượt vào từng dây. Dây nào kêu thì đó là chân GND (chân 2 hoặc 4). Đếm từ một đầu dây: nếu dây kêu nằm ở vị trí thứ 2 và/hoặc thứ 4 thì đầu đó là chân 1. Nếu nằm ở vị trí thứ 3 và/hoặc thứ 5 thì đầu bên kia là chân 1.
3. Không dây nào kêu, hoặc kết quả không khớp quy tắc trên: chụp cận đầu nối và mặt sau cảm biến, gửi người hướng dẫn kiểm tra rồi mới cấp điện.

Transistor NPN (2N3904, BC547, S8050, 2SC1815 hoặc 2N2222): chân E nối GND, chân B qua **1 kΩ** nối GPIO17, chân C nối chân 3 của GP2Y. Logic bị **đảo**: GPIO17 HIGH thì LED sáng. **Thứ tự chân E, B, C khác nhau giữa các mã transistor** (ví dụ 2SC1815 là E-C-B, BC547 là C-B-E khi nhìn mặt phẳng có chữ): tra datasheet đúng mã in trên transistor của bạn.

Trên breadboard: các module I2C và micro INMP441 đang chạy 3,3 V. **Không cắm 5 V vào thanh nguồn đang mang 3,3 V.** Dùng thanh nguồn bên kia cho 5 V và dán nhãn. Nối GND của hai thanh với nhau.

#### Lắp thử GP2Y1014 trên breadboard

> **Có sơ đồ hình ảnh** cho breadboard thật của nhóm (ảnh 30/11/2026), gồm cả pin, mạch sạc, công tắc 3 chân và GP2Y1014: [`so_do_mach/so_do_noi_pin_pm25.png`](so_do_mach/so_do_noi_pin_pm25.png). Sơ đồ đó dùng **cột khác** với bảng dưới đây (đặt ở cột 44–63, cạnh OLED). Hãy làm theo **một trong hai**, đừng trộn cột của hai bản.
>
> Chưa có MT3608 và 1N5819 thì dùng bản tạm [`so_do_mach/so_do_noi_pin_pm25_khong_boost.png`](so_do_mach/so_do_noi_pin_pm25_khong_boost.png): pin cấp thẳng vào chân 5V của ESP32 và GP2Y chạy bằng áp pin 3,0–4,2 V, nên số bụi chỉ dùng để thử. **Phải gạt công tắc TẮT trước khi cắm USB vào ESP32.**

**Bộ GP2Y1014 bán kèm sẵn** 1 điện trở 150 Ω (vòng màu nâu-xanh lá-đen-đen-nâu; đo lại phải ra khoảng 148–152 Ω) và 1 tụ hóa 220 µF 16 V. Đây đúng là hai linh kiện cho chân 1 (V-LED). Phải **mua thêm**: 1 transistor NPN (S8050 là dễ mua nhất), 1 điện trở 1 kΩ và 4 điện trở 10 kΩ. Dùng 10 kΩ thay cho 1 kΩ ở chân B cũng được, khi đó chỉ cần mua 5 con 10 kΩ.

**Đầu cáp:** cáp kèm theo có đầu cắm JST 1,5 mm ở cả hai đầu, không cắm được vào breadboard, và **không** nhét chân dupont vào (chân to hơn, làm hỏng đầu cắm). Cắm một đầu vào cảm biến, xác định chân 1 và dán nhãn số 1–6 lên từng dây, **rồi mới** cắt bỏ đầu cắm còn lại. Tuốt khoảng 5 mm, xoắn lõi và tráng thiếc, hoặc hàn vào chân header đực rồi bọc ống co nhiệt.

**Quy ước:** "cột N" là 5 lỗ cùng một cột ở cùng một nửa breadboard (5 lỗ này thông nhau, cắm lỗ nào cũng được). "Thanh +" là thanh nguồn dùng cho 5 V, "thanh −" là thanh GND, cả hai ở **cùng phía** với nửa đang dùng. Số cột chỉ là ví dụ; nếu chỗ đó bị chiếm thì dịch sang vùng trống, giữ nguyên khoảng cách giữa các cột.

| # | Linh kiện / dây | Đầu 1 | Đầu 2 |
|---|---|---|---|
| 1 | Dây từ chân **5V** của ESP32 | chân 5V | thanh + |
| 2 | Dây từ chân **G** của ESP32 | chân G | thanh − |
| 3 | Dây chân 1 (V-LED) | cột 42 | |
| 4 | Điện trở 150 Ω | cột 42 | thanh + |
| 5 | Tụ 220 µF | chân **dài** (+) vào cột 42 | chân **ngắn**, phía có sọc in dấu "−", vào thanh − |
| 6 | Dây chân 2 (LED-GND) | thanh − | |
| 7 | Transistor S8050, mặt phẳng có chữ quay về phía bạn, chân từ trái sang phải E-B-C | E: cột 48, B: cột 49, C: cột 50 | |
| 8 | Dây nối | cột 48 (E) | thanh − |
| 9 | Điện trở 1 kΩ | cột 49 (B) | cột 45 |
| 10 | Dây nối | cột 45 | chân **17** của ESP32 |
| 11 | Dây chân 3 (LED) | cột 50 (C) | |
| 12 | Điện trở 10 kΩ (kéo lên) | cột 50 | thanh + |
| 13 | Dây chân 4 (S-GND) | thanh − | |
| 14 | Dây chân 5 (Vo) | cột 54 | |
| 15 | Điện trở 10 kΩ | cột 54 | cột 57 |
| 16 | Điện trở 10 kΩ | cột 57 | cột 60 |
| 17 | Điện trở 10 kΩ | cột 60 | thanh − (hàng 16 + 17 = 20 kΩ) |
| 18 | Dây nối | cột 57 | chân **7** của ESP32 |
| 19 | Dây chân 6 (Vcc) | thanh + | |

Nếu transistor không phải S8050 thì thứ tự chân khác. Cắm sao cho chân C vào cột 50, chân B vào cột 49, chân E vào cột 48.

**Đo trước khi cắm USB:** điện trở giữa thanh + và thanh − không gần 0 Ω (con số tăng dần vì tụ đang nạp là bình thường). **Sau khi cắm USB:** thanh + khoảng 4,6–5,1 V; cột 42 gần bằng thanh +; cột 50 gần 5 V (LED tắt vì chưa có firmware phát xung); cột 57 (vào GPIO7) phải **dưới 3,0 V**. Firmware hiện tại chưa dùng GPIO7 và GPIO17, nên các chức năng khác vẫn chạy như cũ.

Lý do cần transistor: chân LED của cảm biến được thiết kế cho vi điều khiển 5 V. Mức HIGH 3,3 V của ESP có thể không tắt hẳn được LED. Nếu bạn mua loại có **board đế** (ví dụ của Waveshare) đã có sẵn transistor, hãy đọc chữ in trên board đế và bỏ phần transistor ở trên.

Cách đo (để firmware làm sau): mỗi 10 ms bật LED 0,32 ms, đọc ADC tại thời điểm 0,28 ms sau khi bật LED, rồi lấy trung bình nhiều xung.

### 4.6 Mạch sạc khác (IP5306, MH-CD42, module tích hợp)

| Từ | Đến | Ghi chú |
|---|---|---|
| Ngõ ra 5 V của module (`VOUT`, `5V`, `OUT+`) | Công tắc → điểm `5V_BOOST` | Không cần MT3608 |
| GND của module | GND chung | |
| `BAT+` của module | R1 100 kΩ → GPIO1 → R2 100 kΩ → GND, kèm tụ 100 nF | Giống 4.1 |
| (Tùy chọn) `VIN` 5 V của module | 100 kΩ → GPIO10 → 150 kΩ → GND | Để biết "đang cắm sạc". Không bật pull-up |

### 4.7 Kiểm tra mức logic (5 V hay 3,3 V)

ESP32-S3 **không chịu 5 V** ở bất kỳ GPIO nào. Ngưỡng LOW ≤ khoảng 0,8 V, ngưỡng HIGH ≥ khoảng 2,5 V.

| Tín hiệu | Mức thực tế | Nối thẳng vào ESP được không? | Cách kiểm tra |
|---|---|---|---|
| TX của PMS | 3,3 V (datasheet) | Được | Cấp 5 V cho PMS (chưa nối ESP), đo chân TX so với GND: phải ≈ 3,3 V. **Nếu ≈ 5 V** (hàng nhái) thì chèn cầu chia 10 kΩ / 20 kΩ |
| SET, RX của PMS | Ngõ vào 3,3 V, có kéo lên bên trong | Được | Đo chân SET khi để trống: ≈ 3,3 V |
| TX, RX của SDS011 | 3,3 V, không chịu 5 V | Được | Đo TX ≈ 3,3 V |
| Vo của GP2Y1010 | Analog 0 đến khoảng 3,7 V | **Không**, phải qua cầu chia 2/3 | |
| LED của GP2Y1010 | Cần kéo xuống GND | Qua transistor NPN | |
| CHRG, STDBY của TP4056 | Open-drain, LED kéo lên 5 V | **Không**, phải qua diode | |
| Áp pin | 3,0–4,2 V | **Không**, phải qua cầu chia 1/2 | |

### 4.8 Vì sao chọn các chân này (đối chiếu với code thật)

Đã đọc các file sau ngày 29/11/2026:

- `Patient_Node/main/main.ino`: `BTN_CHECK 4`, `BTN_MONITOR 5`, `BTN_SLEEP 6`, `BTN_BOOT 0`. Light sleep chỉ đánh thức bằng GPIO4 và GPIO5.
- `Patient_Node/main/sensors/oled_display.cpp` và `sensors/max30102_sensor.cpp`: I2C SDA 8, SCL 9.
- `Patient_Node/main/sensors/inmp441_sensor.cpp`: I2S SCK 14, WS 15, SD 16. Chân MCLK tắt (`I2S_PIN_NO_CHANGE`) để không chiếm GPIO0.
- `Patient_Node/main/node_features.h`: chỉ chứa cờ tính năng, không định nghĩa chân.
- `Patient_Node/platformio.ini`: board `esp32-s3-devkitc-1`, `memory_type = qio_opi`, `ARDUINO_USB_CDC_ON_BOOT=1` (Serial chạy qua USB-CDC GPIO19/20; UART0 ở 43/44 để trống nhưng không dùng).
- Core Arduino-ESP32 trong `~/.platformio/packages/framework-arduinoespressif32/cores/esp32/HardwareSerial.h`: với ESP32-S3, `RX1 = 15` và `TX1 = 16` là chân mặc định. Đây là lý do của bẫy UART1 nêu ở mục 0.1.

| Chân | Lý do chọn | Kiểm tra |
|---|---|---|
| GPIO1 | ADC1_CH0. ADC1 vẫn dùng được khi WiFi bật | Không trùng, không phải chân strapping |
| GPIO7 | ADC1_CH6, dùng cho Vo của GP2Y | Không trùng |
| GPIO2, GPIO10 | Chân số tự do, có pull-up bên trong | Không trùng |
| GPIO17, GPIO18 | Chân số tự do. Là cặp UART1 mặc định của chip (IO MUX), nhưng **không phải** mặc định của Arduino (Arduino dùng 15/16) | Không trùng. GPIO18 là ADC2 nên không dùng cho analog |
| GPIO21 | Chân số tự do | Không trùng |

Các chân **tránh dùng** (giữ nguyên như đã thống nhất): 19/20 (USB), 26–37 (flash và PSRAM OPI), 43/44 (UART0), 0/3/45/46 (strapping), 38/48 (đèn RGB trên board), cùng các chân 11–20 nếu cần đọc analog (ADC2).

---

## 5. Ước lượng công suất và thời lượng pin

> **Toàn bộ mục này là ước lượng.** Hãy đo thật bằng USB tester hoặc đồng hồ mắc nối tiếp với pin (bắt đầu ở thang 10 A, sau đó mới chuyển xuống thang mA) cho từng chế độ: IDLE, CHECK, MONITOR, light sleep, PMS bật và PMS ngủ.

### 5.1 Dòng tiêu thụ từng phần (đo ở đường 5 V)

| Thành phần | Trạng thái | Dòng ước lượng ở 5 V |
|---|---|---|
| ESP32-S3 + board | Chạy DSP + model, WiFi đang kết nối | 80–150 mA. Đỉnh 300–500 mA khi WiFi phát hoặc bắt tay TLS |
| ESP32-S3 + board | Light sleep (đèn nguồn đỏ, bộ ổn áp, PSRAM vẫn giữ) | Vài mA, cần đo |
| OLED SSD1306 | Đang hiển thị | 10–20 mA (càng nhiều điểm sáng càng tốn) |
| MAX30102 + INMP441 + BME280 | Đang đo | 3–8 mA |
| **Quạt PMS** | **Đang chạy** | **khoảng 100 mA** |
| **PMS** | **Ngủ (SET = LOW)** | **khoảng 200 µA** |
| Cầu chia đo pin | Luôn có khi công tắc bật | khoảng 0,02 mA |
| MT3608 | Không tải | Vài trăm µA đến vài mA, cần đo |

**Đổi sang dòng phía pin:** dòng pin ≈ dòng 5 V × 5 V ÷ (3,7 V × hiệu suất boost). Với hiệu suất 85 %, hệ số này khoảng **1,6**. Ở tải nhẹ, hiệu suất boost thấp hơn (khoảng 70–80 %).

### 5.2 Quạt PMS chạy theo chu kỳ

PMS cần **khoảng 30 giây** sau khi bật quạt thì số đo mới ổn định (theo datasheet). Mỗi lần đo: bật quạt, chờ 30 giây, đọc khoảng 5 giây, rồi cho ngủ. Tổng thời gian quạt chạy khoảng **35 giây mỗi lần**.

| Chu kỳ đo | Tỷ lệ thời gian quạt chạy | Dòng trung bình PMS ở 5 V | Mỗi ngày ở 5 V | Mỗi ngày phía pin (≈) |
|---|---|---|---|---|
| 5 phút | 11,7 % | khoảng 12 mA | khoảng 285 mAh | khoảng 450 mAh |
| **10 phút (đề xuất)** | **5,8 %** | **khoảng 6 mA** | **khoảng 145 mAh** | **khoảng 230 mAh** |
| 20 phút | 2,9 % | khoảng 3 mA | khoảng 75 mAh | khoảng 120 mAh |
| 30 phút | 1,9 % | khoảng 2 mA | khoảng 50 mAh | khoảng 80 mAh |

Ví dụ cách tính cho chu kỳ 10 phút: 100 mA × 35/600 + 0,2 mA × 565/600 ≈ 6,0 mA.

### 5.3 Thời lượng pin (pin 18650 2500 mAh, dùng được khoảng 80 %, tức khoảng 7,4 Wh)

| Kịch bản | Tổng dòng ở 5 V | Công suất lấy từ pin | Thời lượng ước lượng |
|---|---|---|---|
| **A. MONITOR liên tục**, WiFi bật, OLED sáng, PMS 10 phút/lần | khoảng 100–185 mA | khoảng 0,6–1,1 W | **khoảng 7–12 giờ** |
| **B. Chủ yếu IDLE / light sleep**, vài lần CHECK mỗi giờ, PMS 10 phút/lần | khoảng 16–31 mA | khoảng 0,11–0,21 W | **khoảng 1,5–3 ngày** |
| B nhưng không có PMS | khoảng 10–25 mA | khoảng 0,07–0,17 W | khoảng 2–4,5 ngày |

Ở kịch bản B, PMS chiếm khoảng 20–40 % điện năng. Nếu cần pin lâu hơn, hãy kéo dài chu kỳ đo lên 20–30 phút, hoặc chỉ đo khi thiết bị đang ở IDLE.

### 5.4 Dòng đỉnh và thời gian sạc

- **Dòng đỉnh:** WiFi phát + TLS + quạt khởi động + OLED có thể lên khoảng 500–700 mA ở 5 V, tức khoảng 0,8–1,2 A phía pin. Vì vậy công tắc và dây nguồn phải chịu ≥ 1 A, và phải có tụ 470 µF ở 5 V để ESP không bị reset do sụt áp (brownout).
- **Thời gian sạc:** TP4056 sạc 1 A, pin 2500 mAh mất khoảng 3–3,5 giờ (lâu hơn nếu vừa sạc vừa chạy).

---

## 6. Lưu ý cơ khí và âm thanh

### 6.1 Quạt PMS là nguồn nhiễu cho micro

Model AI nghe tiếng khò khè qua micro INMP441. Quạt của PMS (và SDS011, quạt còn to hơn) tạo ra **tiếng ù và rung**, nằm trong dải tần mà model dùng để nhận ra tiếng thở. Micro MEMS còn nhạy với **rung truyền qua vỏ và mạch**, không chỉ qua không khí. Hậu quả có thể là báo nhầm WHEEZE/SUSPECTED, báo BAD_AUDIO nhiều hơn, hoặc bộ phát hiện tiếng (VAD) bị kích hoạt sai.

**Quy tắc firmware bắt buộc:**

| Trạng thái | Quy tắc |
|---|---|
| **CHECK** | Trước khi thu âm: kéo SET xuống LOW (quạt ngủ), **chờ quạt dừng hẳn** (khoảng 2 giây, cần đo lại), rồi mới thu. Chỉ cho chu kỳ đo bụi chạy tiếp khi CHECK xong. Nếu đang dở một chu kỳ đo bụi mà người dùng bấm CHECK: **hủy chu kỳ đó** (không ghi pm25) và ưu tiên CHECK |
| **MONITOR** | Khi quạt đang chạy, kể cả khoảng 2 giây sau khi tắt: **bỏ qua phân tích âm thanh**. Không chạy model và không đếm các cửa sổ đó vào `nNormal`, `nBad`… của `MONITOR_SUMMARY`. OLED hiện chữ "Đo bụi…" để người dùng hiểu. Có thể dời chu kỳ đo bụi vài phút nếu đang có tiếng thở cần nghe |
| **IDLE** | Chạy chu kỳ đo bụi bình thường |
| **SLEEP** (light sleep) | Kéo SET xuống LOW trước khi ngủ, **không** đo bụi khi ngủ. Hiện tại thiết bị chỉ thức dậy khi bấm nút, không có hẹn giờ |
| GP2Y1010 | Không có quạt, nhưng xung LED 100 lần/giây có thể gây nhiễu điện qua nguồn. Giữ đúng mạch lọc 150 Ω + 220 µF và đo thử mức nhiễu nền của micro |

### 6.2 Bố trí trong hộp

- **Đặt micro và cảm biến bụi ở hai đầu xa nhất của hộp** (cách nhau 8–10 cm nếu được). Micro có lỗ thu âm riêng hướng về phía người dùng, có vách ngăn hoặc xốp giữa hai khoang.
- **Gắn PMS trên đệm cao su hoặc băng keo xốp hai mặt loại dày.** Không bắt vít cứng PMS lên cùng tấm với micro, và không để PMS chạm vào board micro.
- **Gắn INMP441 trên đệm mềm.** Đừng để dây cáp của PMS kéo căng, vì dây căng truyền rung.
- **Hướng gió của PMS:** với PMS5003, PMS7003 và PMSA003, lỗ hút và lỗ thổi nằm **cùng một mặt**. Đặt mặt đó áp sát khe thông gió của hộp, có vách ngăn giữa lỗ hút và lỗ thổi để khí vừa thổi ra không bị hút lại. Không bịt lỗ, tránh để lỗ hút ngửa lên hứng bụi và nước. Xem thêm hình lắp đặt trong datasheet.
- **SDS011:** có thể nối ống mềm từ ống hút ra ngoài hộp. Khí thổi ra từ quạt phải thoát ra ngoài.
- **Không để luồng gió của quạt thổi vào lỗ micro** (tiếng gió).
- **GP2Y1010:** để lỗ đo trong tối, tránh ánh sáng mạnh chiếu vào.

### 6.3 BME280 và các nguồn nhiệt

- Đặt BME280 **xa ESP32** (chip và bộ ổn áp làm mạch nóng hơn môi trường vài độ), **xa MT3608** (cuộn cảm nóng), **xa TP4056** (rất nóng khi sạc 1 A) và xa pin.
- Tốt nhất là đặt BME280 gần khe thông gió, hoặc kéo dây ra sát vỏ hộp.
- Khi đang sạc, nhiệt độ `env.t` đọc được có thể cao hơn thực tế. Nên đánh dấu hoặc bỏ qua giá trị này trong lúc sạc.
- Cảm biến bụi quang học thường **đo cao hơn thực tế khi độ ẩm trên khoảng 75–80 %** (hạt bụi hút ẩm, nở to). Dùng `env.rh` của BME280 để gắn cờ "độ ẩm cao" cho số PM2.5.

---

## 7. Kế hoạch firmware và dữ liệu (chỉ mô tả)

> Mục này chỉ mô tả việc cần làm. Code sẽ viết sau, trong phiên làm firmware. Map `env` đang được một phiên khác triển khai (`t`, `rh`, `p`, `at`), nên phải phối hợp trước khi thêm `pm25`.

### 7.1 Cờ tính năng (thêm vào `node_features.h`)

- `NODE_ENABLE_BATTERY` (0/1): bật module đo pin.
- `NODE_PM_SENSOR`: 0 = không có, 1 = PMS (5003/7003/A003), 2 = SDS011, 3 = GP2Y1010.
- `NODE_BAT_HAS_STDBY` (0/1): có hàn dây STDBY vào GPIO10 hay không.

Giá trị mặc định là 0, để bản build hiện tại không thay đổi gì khi chưa nối phần cứng.

### 7.2 Module `sensors/battery_monitor` (`.h` + `.cpp`)

- **Khởi tạo:** GPIO1 dùng ADC với suy hao 11 dB (tên trong core 2.0.x; IDF mới gọi là 12 dB), đo được 0 đến khoảng 3,1 V. GPIO2 và GPIO10 đặt INPUT_PULLUP.
- **Đọc áp:** dùng hàm đọc mV đã hiệu chuẩn (`analogReadMilliVolts`), không dùng giá trị ADC thô. Lấy trung bình 16–32 mẫu, nhân 2 (do cầu chia), rồi nhân hệ số hiệu chỉnh. Hệ số = áp đo bằng đồng hồ ÷ áp firmware đọc được, đo một lần rồi lưu lại.
- **Chỉ đo lúc tải nhẹ:** quạt PM đang tắt, không đang gửi WiFi/TLS. Đo khoảng 60 giây một lần.
- **Lọc:** dùng trung bình trượt. Khi không sạc thì % pin không được tăng lên (tránh nhảy số). Thêm vùng trễ khoảng 2 %.
- **Trạng thái sạc:** đọc GPIO2/GPIO10 vài lần, cách nhau vài chục ms, rồi mới kết luận (chống nhấp nháy).
- **Không có pin:** nếu áp đọc < 2,5 V thì kết luận "không có pin / công tắc tắt, đang chạy bằng USB". Khi đó **không ghi** `bat` lên Firestore, OLED hiện "USB".
- **Ngưỡng:** dưới 15 % thì cảnh báo. Dưới 5 % hoặc dưới khoảng 3,40 V thì OLED hiện "Hết pin, hãy tắt máy và sạc", đồng thời giảm tải (cho PMS ngủ, tạm dừng WiFi).
- **Hàm công khai dự kiến:** khởi tạo; cập nhật không chặn (gọi trong `loop`); lấy mV, %, trạng thái sạc; cờ pin yếu.

### 7.3 Module `sensors/pm_sensor` (`.h` + `.cpp`)

- **UART1 ở 9600 8N1, ghi rõ RX = GPIO18 và TX = GPIO21** (hoặc không dùng TX khi chỉ có PMS). **Tuyệt đối không** để chân mặc định, vì mặc định là 15/16 (chân của micro).
- **Máy trạng thái** (không chặn, chạy trong `loop`, không đụng tới `audioTask` ở core 1):
  `NGỦ` → `BẬT QUẠT` (SET HIGH, hoặc lệnh đánh thức với SDS011) → `CHỜ 30 s` (bỏ qua mọi khung nhận được) → `ĐỌC` (gom 5–10 khung hợp lệ, kiểm checksum, lấy trung vị) → `NGỦ` (SET LOW, hoặc lệnh ngủ) → chờ tới chu kỳ sau (10 phút).
- **Đọc khung PMS:** đầu khung `0x42 0x4D`, đọc độ dài khung (28 với PMS5003/7003/A003; khác với bản T và ST), kiểm checksum. Lấy giá trị **PM2.5 theo môi trường khí quyển** ("atmospheric environment", trong nhiều thư viện tên là `pm25_env` hoặc `atm`), **không** lấy giá trị CF=1.
- **Đọc khung SDS011:** 10 byte, dạng `AA C0 … AB`, có checksum. PM2.5 = (byte cao × 256 + byte thấp) ÷ 10.
- **GP2Y1010:** phát xung LED và đọc ADC như mục 4.5. Quy đổi theo độ nhạy trong datasheet (khoảng 0,5 V cho mỗi 0,1 mg/m³), trừ mức nền đo được khi không khí sạch. Ghi rõ trong báo cáo đây là số ước lượng.
- **Đầu ra:** `pm25` (µg/m³, số nguyên); thời điểm đo; cờ `fan_running` để `main.ino` chặn phân tích âm thanh; cờ lỗi khi không nhận được khung nào sau N giây ("không thấy cảm biến").
- **Lúc khởi động:** đặt GPIO17 = LOW **sớm nhất có thể trong `setup()`**. Chân SET có kéo lên bên trong, nên lúc ESP reset hoặc nạp code (chân thả nổi) quạt sẽ chạy một lúc. Điều này là bình thường.
- **Khi light sleep:** mức GPIO17 thường được giữ nguyên, nhưng phải kiểm chứng bằng cách đo GPIO17 ≈ 0 V lúc thiết bị đang ngủ. Nếu không giữ được thì phải khóa chân (gpio hold) trước khi ngủ.
- **Khi PMS mất điện** (công tắc tắt, đang chạy bằng USB): đưa GPIO17 về LOW hoặc chuyển thành ngõ vào, để không cấp điện ngược vào cảm biến qua chân SET.

### 7.4 Tích hợp vào `main.ino`

- Gọi hàm cập nhật của hai module trong `loop`, cạnh chỗ đọc BME280 hiện có.
- **CHECK:** trước khi thu âm thì hỏi `pm_sensor` xem quạt có đang chạy không. Nếu có, ra lệnh ngủ, chờ quạt dừng, rồi mới thu. Thời gian thu và xử lý của CHECK hiện khoảng 10–20 giây; trong suốt thời gian đó quạt phải tắt.
- **MONITOR:** khi `fan_running` đang bật, bỏ qua cửa sổ âm thanh như mục 6.1.
- **Vào light sleep:** cho PMS ngủ trước, cùng chỗ với lệnh tắt micro, MAX30102 và OLED hiện có.
- **OLED:** thêm biểu tượng pin (%, tia sét khi đang sạc) và dòng "PM2.5: xx".

### 7.5 Quy đổi % pin (pin Li-ion 1S, đo lúc tải nhẹ)

Áp lúc có tải nặng thường thấp hơn 0,05–0,15 V, nên chỉ đo khi quạt tắt và WiFi không phát. Áp lúc đang sạc cao giả tạo (gần 4,2 V), nên khi đang sạc chỉ hiện "đang sạc" chứ không tin vào %. Giữa hai mốc trong bảng thì nội suy tuyến tính.

| Áp pin (V) | % ước lượng |
|---|---|
| ≥ 4,20 | 100 |
| 4,10 | 90 |
| 4,00 | 80 |
| 3,90 | 68 |
| 3,80 | 55 |
| 3,75 | 47 |
| 3,70 | 38 |
| 3,65 | 28 |
| 3,60 | 20 |
| 3,55 | 15 ← ngưỡng cảnh báo |
| 3,50 | 10 |
| 3,40 | 5 ← báo hết pin |
| ≤ 3,30 | 0 (tắt máy) |

Bảng này là đường cong trung bình. Mỗi loại pin hơi khác nhau, nên nếu cần chính xác thì tự xả pin với tải cố định, ghi lại áp theo thời gian để dựng bảng riêng.

### 7.6 Dữ liệu Firestore

**Trường mới trên `devices/{D}`:**

| Trường | Kiểu | Ý nghĩa |
|---|---|---|
| `bat.pct` | int 0–100 | % pin |
| `bat.mv` | int | Áp pin (mV) |
| `bat.chg` | string: `CHARGING`, `FULL`, `DISCHARGING`, `UNKNOWN` | Trạng thái sạc. `UNKNOWN` khi mạch sạc không có chân trạng thái |
| `env.pm25` | number (µg/m³, làm tròn số nguyên) hoặc `null` | Nằm cùng map `env` với `t`, `rh`, `p`, `at` |

**Cách ghi:**

- Code hiện tại (`cloud/fb_payload.h`) ghi `env` theo từng trường con (`env.t`, `env.rh`, `env.p` trong updateMask, `env.at` do server đặt), để không xóa các trường khác. Làm tương tự: thêm `env.pm25` vào mask, và ghi `bat.pct`, `bat.mv`, `bat.chg` theo từng trường trong **cùng lần commit** cập nhật `lastSeen`. Không tạo thêm lần ghi riêng.
- `env.at` được đặt lại mỗi lần ghi `env`. Vì vậy nếu số PM đã cũ (quá khoảng 15 phút, hoặc cảm biến lỗi), phải **ghi `env.pm25 = null`**. Nếu không, app sẽ tưởng con số cũ là mới.
- Chỉ ghi `bat` khi % đổi ≥ 2 hoặc trạng thái sạc đổi, để tiết kiệm lượt ghi và pin.
- Sự kiện (`devices/{D}/events`) đã có `env?{t, rh, p}` lúc xảy ra sự kiện. Có thể thêm `pm25` vào đó (tùy chọn).

**Security rules phải sửa** (file `firebase/firestore.rules`). Từ firmware 3.3, rules đã có `env` cho cả `devices/{D}` và sự kiện, nhưng hàm `validEnv` chỉ cho các khóa `t, rh, p, at`. `devices/{D}` cũng **chưa có `bat`**. Thiết bị ghi `env.pm25` hoặc `bat` sẽ bị từ chối (PERMISSION_DENIED) cho tới khi sửa rules. Cần:

- Thêm `bat` vào `hasOnly` của `validDevice`, và thêm `pm25` vào `hasOnly` của `validEnv`.
- Kiểm tra `bat`: là map; chỉ có các khóa `pct`, `mv`, `chg`; `pct` là int 0–100; `mv` là int trong khoảng hợp lý (0–6000); `chg` thuộc danh sách 4 giá trị ở bảng trên.
- Kiểm tra `env.pm25`: `null`, hoặc số từ 0 đến 1000.
- Thêm test vào `firebase/test/rules` và test payload phía host trong `Patient_Node/tests`.

**App Flutter:** đọc `bat` và `env.pm25` từ document `devices/{D}` mà app đang lắng nghe realtime. Hiện biểu tượng pin (% và trạng thái sạc), và một ô PM2.5 đổi màu theo ngưỡng.

### 7.7 Ngưỡng cảnh báo tham khảo

| Cảnh báo | Điều kiện bật | Điều kiện tắt | Ghi chú |
|---|---|---|---|
| **Bụi PM2.5 cao** | PM2.5 > **35 µg/m³ kéo dài ≥ 10 phút**. Với chu kỳ 10 phút, nghĩa là **2 lần đo liên tiếp** đều > 35. Có thể rút chu kỳ xuống 5 phút ngay sau lần đầu vượt ngưỡng để xác nhận nhanh hơn, đổi lại quạt ồn nhiều hơn | 2 lần đo liên tiếp < 25 µg/m³ | Tối đa 1 thông báo mỗi giờ. Nếu `env.rh` > 80 % thì kèm ghi chú "độ ẩm cao, số đo có thể cao hơn thực" |
| **Pin yếu** | % < **15** | % > 20 hoặc đang sạc | Chỉ báo 1 lần mỗi lần tụt qua ngưỡng |
| **Pin cạn** | % < 5 hoặc áp < 3,40 V | Đang sạc | Báo khẩn trên OLED, giảm tải |

Ngưỡng 35 µg/m³ gần với mốc bắt đầu mức "không tốt cho nhóm nhạy cảm" (35,5 µg/m³, trung bình 24 giờ) trên thang AQI của US EPA. Người bị hen suyễn thuộc nhóm nhạy cảm. Để so sánh: QCVN 05:2023/BTNMT đặt giới hạn trung bình 24 giờ là 50 µg/m³, hướng dẫn WHO 2021 là 15 µg/m³. Hãy tra lại văn bản gốc khi viết báo cáo. Đây là **ngưỡng tham khảo cho đồ án, không phải chỉ định y khoa**.

**Kênh gửi cảnh báo, hai lựa chọn:**

1. **App tự so ngưỡng** từ `devices/{D}.env.pm25` và `bat`. Đơn giản nhất, không phải sửa phần sự kiện. **Đề xuất làm trước.**
2. **Đẩy thông báo qua FCM:** thiết bị tạo sự kiện mới. Hiện `eventTypes()` trong rules chỉ có `WHEEZE, SUSPECTED, NORMAL, COUGH, UNCERTAIN, BAD_AUDIO, MONITOR_SUMMARY`, và `source` chỉ nhận `CHECK` hoặc `MONITOR`. Muốn dùng cách này phải thêm loại sự kiện mới (ví dụ cho bụi cao và pin yếu) và nguồn mới, đồng thời sửa rules, Cloud Function `notifyOnDeviceEvent` và app.

### 7.8 Thứ tự làm đề xuất

1. Nối nguồn (mục 3 và 4.1), chạy firmware hiện tại bằng pin, đo dòng thật cho từng chế độ.
2. Viết `battery_monitor`, so số mV với đồng hồ, hiện lên OLED.
3. Nối cảm biến bụi, viết `pm_sensor`, in PM2.5 ra Serial.
4. Chặn âm thanh khi quạt chạy. Thử CHECK khi quạt bật và khi quạt tắt để so sánh.
5. Ghi lên Firestore, sửa rules và test, cập nhật app.

---

## 8. Checklist kiểm tra sau khi nối

### 8.1 Trước khi nối ESP32 và cảm biến (chỉ có pin, mạch sạc, công tắc, boost)

- [ ] Đo áp pin: nằm trong 3,0–4,2 V. Ghi vào phiếu ở mục 9.
- [ ] Đo cực tính đế pin: que đỏ vào dây đỏ cho số **dương**.
- [ ] Ở thang Ω, chưa lắp pin: điện trở giữa `OUT+` và `OUT−`, và giữa `5V_BOOST` và GND, **không gần 0 Ω** (không chập).
- [ ] Lắp pin, công tắc tắt: `VBAT_SW` ≈ 0 V.
- [ ] Bật công tắc: `VBAT_SW` ≈ áp pin.
- [ ] **Đo `MT3608 VOUT+` rồi vặn biến trở từ từ cho tới 5,1–5,2 V.** Chiều vặn tăng/giảm tùy từng module. Có thể phải vặn hơn 10 vòng mới thấy áp đổi.
- [ ] (Nên làm) Thử tải: nối một điện trở 33 Ω loại ≥ 1 W vào 5V_BOOST (khoảng 150 mA). Áp vẫn phải ≥ 5,0 V. Tháo ra sau khi thử, vì điện trở sẽ nóng.
- [ ] Đo phía cathode của diode Schottky: khoảng 4,7–4,9 V.
- [ ] Đo điểm giữa cầu chia (dây sẽ nối GPIO1): ≈ áp pin ÷ 2, và luôn < 2,2 V.
- [ ] Cắm USB vào mạch sạc: LED đỏ sáng, áp `B+` tăng dần. Rút ra thì LED tắt.
- [ ] Khi đang sạc: đo chân CHRG (phía TP4056) ≈ 0 V. Khi rút sạc: chân thả nổi.
- [ ] Sạc khoảng 10 phút: mạch sạc ấm là bình thường, **pin không được nóng**.

### 8.2 Nối ESP32 (chưa nối cảm biến bụi)

- [ ] **Tắt công tắc** rồi mới nối dây. Nối GND trước, dây 5V sau.
- [ ] Bật công tắc: ESP32 khởi động, OLED hiện màn hình như khi chạy USB.
- [ ] Đo chân 3V3 trên board ≈ 3,3 V.
- [ ] **Thử cắm USB máy tính khi đang chạy pin:** ESP không reset, log hiện bình thường. Đo anode diode ≈ 5,1–5,2 V (từ boost) và cathode (chân 5V của board) khoảng 4,7–5,0 V. Không linh kiện nào nóng lên, máy tính không báo lỗi cổng USB. Điều cần đảm bảo là không có dòng đi ngược từ chân 5V về boost, và diode lo việc đó.
- [ ] Bật WiFi và ghi Firestore vài lần: không reset (không có log "Brownout").

### 8.3 Nối cảm biến bụi

- [ ] **Trước khi nối dây TX/SET vào ESP:** chỉ cấp 5 V và GND cho cảm biến. Quạt phải quay (nghe tiếng).
- [ ] Đo chân TX của cảm biến so với GND: ≈ 3,3 V (đúng), **không được ≈ 5 V**.
- [ ] Đo chân SET khi để trống (PMS): ≈ 3,3 V.
- [ ] Tắt công tắc, nối TX → GPIO18, SET → GPIO17 (và RX → GPIO21 nếu cần).
- [ ] Bật công tắc. Khi chưa có firmware mới, quạt có thể chạy liên tục. Bình thường.
- [ ] Với GP2Y1010/GP2Y1014: trước khi cấp điện, đo điện trở giữa dây 5 V và GND **không gần 0 Ω**. Sau khi cấp điện, chân 6 (Vcc) ≈ 4,5–5,5 V, chân 3 (LED) ≈ 5 V khi GPIO17 đang LOW. Vo chỉ có ý nghĩa khi firmware đang phát xung LED, nên không kiểm tra Vo bằng đồng hồ.

### 8.4 Thử từng phần khi đã có firmware mới

| Phần | Cách thử | Đạt khi |
|---|---|---|
| Đo áp pin | So mV trong log với đồng hồ đo ở `VBAT_SW` | Lệch ≤ 50 mV sau khi hiệu chỉnh |
| Trạng thái sạc | Cắm và rút sạc USB | Log đổi `DISCHARGING` ↔ `CHARGING`. Khi đầy thì `FULL` |
| Chạy bằng USB | Tắt công tắc, cắm USB vào ESP | Hiện "USB", không báo 0 %, không ghi `bat` |
| UART cảm biến | Xem log khung dữ liệu | Checksum đúng, PM2.5 trong phòng khoảng 5–50 µg/m³ |
| Chân SET | Quan sát quạt theo chu kỳ đo | Quạt chạy khoảng 35 giây rồi tắt, đều 10 phút một lần |
| Phản ứng với khói | Đốt que hương hoặc que diêm, **cách xa cảm biến, ngoài trời hoặc gần cửa sổ, có người trông** | PM2.5 tăng rõ rồi giảm dần |
| Micro vẫn nhận tín hiệu | CHECK bình thường sau khi đã bật UART1 | Không có lỗi I2S hoặc mất mẫu (kiểm chứng không bị dính bẫy chân 15/16) |
| Chặn nhiễu quạt | CHECK lúc quạt tắt và lúc ép quạt chạy, so kết quả và mức RMS | Lúc quạt chạy firmware phải chờ hoặc bỏ qua, không ra WHEEZE giả |
| Light sleep | Vào SLEEP, đo GPIO17 | ≈ 0 V, quạt im |
| Firestore | Xem `devices/{D}` trên Firebase Console | Có `bat{pct, mv, chg}` và `env.pm25`, không có lỗi PERMISSION_DENIED |
| Thời lượng pin | Sạc đầy, chạy kịch bản A hoặc B, ghi log % theo thời gian | So với ước lượng ở mục 5.3 |

### 8.5 Lỗi thường gặp

| Hiện tượng | Nguyên nhân hay gặp | Cách xử lý |
|---|---|---|
| Bật công tắc: mạch sạc sáng nhưng OLED và ESP32 tối | Chỗ chờ diode 1N5819 đang hở (chưa có diode thì phải thay bằng dây cứng); hoặc mạch sạc đã ngắt ngõ ra; hoặc công tắc, dây chưa thông | Rút USB khỏi ESP32, bật công tắc, đo lần lượt: `OUT+`–`OUT−`, sau công tắc, rồi chân 5V–G của ESP32. Điểm đầu tiên không còn 3,3–4,2 V chính là chỗ hỏng |
| Muốn xem % pin trên OLED khi vẫn cắm USB, công tắc TẮT | Cầu chia đang đo sau công tắc nên chỉ thấy khoảng 0–1,5 V | Dời đầu dây VBAT của cầu chia (j44) từ sau công tắc sang `OUT+` của mạch sạc. Giữ nguyên hai điện trở 100 kΩ và GND chung |
| Nối xong ESP không lên, boost nóng | Áp boost quá cao, hoặc chập | Tắt ngay. Đo lại VOUT, kiểm tra chập |
| ESP reset khi WiFi gửi hoặc quạt bật | Sụt áp | Thêm hoặc tăng tụ 470–1000 µF, dùng dây ngắn và to hơn, kiểm tra pin yếu |
| Micro mất tín hiệu sau khi thêm PMS | Khởi tạo UART1 không chỉ định chân → chiếm GPIO15/16 | Ghi rõ RX = 18, TX = 21 hoặc không dùng TX |
| Không nhận được khung PMS | Đấu nhầm TX/RX, sai baud, PMS đang ngủ (SET = LOW) | TX của cảm biến phải vào RX của ESP (GPIO18). Đo chân SET |
| % pin nhảy lung tung | Đo lúc quạt hoặc WiFi đang chạy, thiếu tụ 100 nF | Chỉ đo lúc tải nhẹ, thêm tụ, lấy trung bình |
| Thiết bị tự tắt sau khoảng 30 giây (IP5306) | Chế độ tự tắt khi tải nhẹ | Xem mục 3.5 |
| Mạch sạc báo đầy rất nhanh hoặc không bao giờ đầy | Vừa sạc vừa chạy, hoặc pin hỏng hay pin giả | Tắt công tắc khi sạc, kiểm tra pin |
| Đèn LED đỏ và xanh nhấp nháy | Không có pin hoặc tiếp xúc kém | Kiểm tra lò xo đế pin và mối hàn |

---

## 9. Phiếu ghi nhận: bạn tự điền

Điền phiếu này trước khi nối dây, rồi gửi lại cho người viết firmware.

| Mục | Kết quả của bạn |
|---|---|
| Chữ in trên cảm biến bụi (model chính xác, có T/ST không) | |
| Cảm biến có board chuyển không? Chữ in trên board chuyển | |
| Đo TX của cảm biến khi cấp 5 V (V) | |
| Chữ in trên IC chính của mạch sạc (TP4056 / IP5306 / khác) | |
| Có IC DW01A và 8205A không? Có pad `OUT+/OUT−` không? | |
| Cổng sạc là micro-USB hay USB-C? | |
| Điện trở PROG (chữ in, ví dụ "122") | |
| Hàn được dây vào CHRG không? STDBY không? | |
| Loại pin (18650 / LiPo dẹt / khác), chữ in hãng và mã | |
| Pin có mạch bảo vệ không? Chiều dài (mm), cân nặng (g) | |
| Áp pin lúc mới nhận (V) | |
| Module boost (MT3608 / khác), áp đã chỉnh (V) | |
| Phiên bản board ESP32-S3-DevKitC-1 (v1.0 / v1.1, in mặt dưới) | |

---

## Tài liệu tham khảo

- Plantower: datasheet PMS5003, PMS7003, PMSA003 (dòng tiêu thụ, khung dữ liệu, chân SET/RESET, yêu cầu chờ 30 giây sau khi bật quạt).
- Nova Fitness: datasheet SDS011 và tài liệu giao thức lệnh (lệnh ngủ và thức).
- Sharp: datasheet GP2Y1010AU0F và application note (mạch 150 Ω + 220 µF, xung LED 0,32 ms / 10 ms).
- NanJing Top Power: datasheet TP4056. Fortune Semiconductor: DW01A. FS8205A.
- Injoinic: datasheet IP5306 (chế độ tự tắt khi tải nhẹ).
- Aerosemi: datasheet MT3608.
- Espressif: [ESP32-S3-DevKitC-1 User Guide](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp32-s3-devkitc-1/user_guide.html) (các cách cấp nguồn loại trừ nhau, chân 5V), ESP32-S3 Datasheet (ADC1/ADC2, ngưỡng logic GPIO).
- Sơ đồ chân và giao thức tham khảo thêm: [ESPHome: PMSX003](https://esphome.io/components/sensor/pmsx003.html), [PyPMS: Plantower](https://avaldebe.github.io/PyPMS/sensors/Plantower), [PyPMS: NovaFitness](https://avaldebe.github.io/PyPMS/sensors/NovaFitness).
