import '../core/parse.dart';

/// Số đo môi trường quá thời gian này coi như cũ (thiết bị gửi 5 phút/lần).
const Duration kEnvFreshWindow = Duration(minutes: 20);

/// Môi trường trong phòng do thiết bị đo: BME280 (nhiệt độ, độ ẩm, áp suất) và
/// cảm biến bụi GP2Y1014 (PM2.5 ước tính).
/// `devices/{D}.env {t, rh, p, pm25, at}` (mới nhất) và
/// `events/{e}.env {t, rh, p, pm25}` (lúc xảy ra sự kiện).
class EnvReading {
  const EnvReading({
    this.tempC,
    this.humidity,
    this.pressureHpa,
    this.pm25,
    this.at,
  });

  /// Nhiệt độ (°C).
  final double? tempC;

  /// Độ ẩm tương đối (%).
  final double? humidity;

  /// Áp suất (hPa).
  final double? pressureHpa;

  /// Bụi mịn PM2.5 ước tính (µg/m³, firmware 3.4+).
  final double? pm25;

  /// Thời điểm thiết bị gửi (chỉ có ở `devices/{D}.env`).
  final DateTime? at;

  bool get isEmpty =>
      tempC == null && humidity == null && pressureHpa == null && pm25 == null;

  bool isFresh([DateTime? now]) {
    final a = at;
    if (a == null) return false;
    return (now ?? DateTime.now()).difference(a) < kEnvFreshWindow;
  }

  static EnvReading? fromMap(Map<String, dynamic>? m) {
    if (m == null) return null;
    final r = EnvReading(
      tempC: asDouble(m['t']),
      humidity: asDouble(m['rh']),
      pressureHpa: asDouble(m['p']),
      pm25: asDouble(m['pm25']),
      at: asDateTime(m['at']),
    );
    return r.isEmpty ? null : r;
  }
}

/// Pin 18650 khi thiết bị đang chạy bằng pin: `devices/{D}.battery {v, pct}`
/// và `events/{e}.battery`.
class BatteryInfo {
  const BatteryInfo({this.volts, this.percent});

  final double? volts;
  final int? percent;

  bool get isLow => (percent ?? 100) <= 15;

  static BatteryInfo? fromMap(Map<String, dynamic>? m) {
    if (m == null) return null;
    final b = BatteryInfo(volts: asDouble(m['v']), percent: asInt(m['pct']));
    return (b.volts == null && b.percent == null) ? null : b;
  }
}

/// Mã lý do firmware gửi kèm ENV_ALERT / ENV_REPORT (`reasons`) -> tiếng Việt.
const Map<String, String> kEnvReasonText = {
  'PM25_HIGH': 'bụi mịn PM2.5 cao',
  'HUMID_HIGH': 'độ ẩm cao',
  'HUMID_LOW': 'không khí khô',
  'TEMP_HIGH': 'phòng nóng',
  'TEMP_LOW': 'phòng lạnh',
  'TEMP_SWING': 'nhiệt độ thay đổi đột ngột',
  'PRESSURE_DROP': 'áp suất giảm nhanh, thời tiết chuyển xấu',
};

/// ['PM25_HIGH', 'HUMID_HIGH'] -> "Bụi mịn PM2.5 cao, độ ẩm cao" ('' nếu không có).
String describeEnvReasons(List<String> reasons) {
  final parts = [
    for (final r in reasons)
      if (kEnvReasonText[r] != null) kEnvReasonText[r]!,
  ];
  if (parts.isEmpty) return '';
  final text = parts.join(', ');
  return text[0].toUpperCase() + text.substring(1);
}

// Ngưỡng cảnh báo — PHẢI khớp firmware `Patient_Node/main/env_alert.h`
// (ENV_*_WATCH / ENV_*_HIGH). Lời khuyên trong app chỉ hiện khi số đo vượt
// đúng ngưỡng mà thiết bị dùng để gửi ENV_ALERT, tránh báo lệch nhau.
const double kPm25Watch = 35.5; // µg/m³ — mức "kém" cho nhóm nhạy cảm
const double kPm25High = 55.5; // µg/m³ — mức "xấu"
const double kHumidHighWatch = 70; // %
const double kHumidHighHigh = 85; // %
const double kHumidLowWatch = 30; // %
const double kTempHighWatch = 32; // °C
const double kTempHighHigh = 37; // °C
const double kTempLowWatch = 18; // °C
const double kTempLowHigh = 12; // °C

/// Gợi ý cho người bị hen theo cùng ngưỡng với firmware (không phải chẩn đoán).
/// [reasons]: mã lý do của sự kiện (`TEMP_SWING`, `PRESSURE_DROP` chỉ biết được
/// từ lịch sử số đo trên thiết bị, không suy ra từ một lần đo).
List<String> envAdvice(EnvReading e, {Iterable<String> reasons = const []}) {
  final out = <String>[];
  final rh = e.humidity;
  final t = e.tempC;
  final pm = e.pm25;
  final why = reasons.toSet();
  if (pm != null) {
    if (pm >= kPm25High) {
      out.add(
        'Bụi mịn rất cao (từ ${kPm25High.toStringAsFixed(1)} µg/m³): đóng cửa '
        'sổ, bật máy lọc không khí, tránh vận động mạnh và để thuốc cắt cơn '
        'trong tầm tay.',
      );
    } else if (pm >= kPm25Watch) {
      out.add(
        'Bụi mịn cao (từ ${kPm25Watch.toStringAsFixed(1)} µg/m³): nên đóng cửa '
        'sổ, bật máy lọc không khí nếu có.',
      );
    }
  }
  if (rh != null) {
    if (rh >= kHumidHighHigh) {
      out.add(
        'Độ ẩm rất cao (từ ${kHumidHighHigh.round()}%): nấm mốc, mạt bụi phát '
        'triển mạnh. Nên bật hút ẩm hoặc điều hoà chế độ khô.',
      );
    } else if (rh >= kHumidHighWatch) {
      out.add(
        'Độ ẩm cao (từ ${kHumidHighWatch.round()}%): dễ sinh nấm mốc, mạt bụi. '
        'Nên thông gió hoặc bật hút ẩm.',
      );
    } else if (rh < kHumidLowWatch) {
      out.add(
        'Không khí khô (dưới ${kHumidLowWatch.round()}%): dễ kích ứng đường '
        'thở. Có thể dùng máy tạo ẩm.',
      );
    }
  }
  if (t != null) {
    if (t < kTempLowHigh) {
      out.add(
        'Phòng rất lạnh (dưới ${kTempLowHigh.round()} °C): không khí lạnh dễ '
        'gây co thắt phế quản. Cần sưởi ấm phòng và giữ ấm cổ, ngực.',
      );
    } else if (t < kTempLowWatch) {
      out.add(
        'Phòng lạnh (dưới ${kTempLowWatch.round()} °C): không khí lạnh có thể '
        'gây co thắt phế quản. Nên giữ ấm.',
      );
    } else if (t >= kTempHighHigh) {
      out.add(
        'Phòng rất nóng (từ ${kTempHighHigh.round()} °C): cần làm mát ngay, '
        'uống đủ nước, tránh gắng sức.',
      );
    } else if (t >= kTempHighWatch) {
      out.add(
        'Phòng nóng (từ ${kTempHighWatch.round()} °C): nên làm mát và uống đủ '
        'nước.',
      );
    }
  }
  if (why.contains('TEMP_SWING')) {
    out.add(
      'Nhiệt độ thay đổi đột ngột (từ 5 °C trong 1 giờ): dễ khởi phát cơn hen. '
      'Tránh ra vào chỗ nóng – lạnh liên tục, không để điều hoà thổi thẳng.',
    );
  }
  if (why.contains('PRESSURE_DROP')) {
    out.add(
      'Áp suất giảm nhanh (từ 3 hPa trong 3 giờ): thời tiết sắp chuyển mưa, '
      'giông. Nên đóng cửa, để thuốc cắt cơn trong tầm tay.',
    );
  }
  return out;
}
