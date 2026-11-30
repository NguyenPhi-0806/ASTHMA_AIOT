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

/// Gợi ý theo ngưỡng tham khảo cho người bị hen (không phải chẩn đoán):
/// độ ẩm trong nhà nên 30–60%, nhiệt độ phòng không dưới 18 °C, PM2.5 dưới
/// 35 µg/m³.
List<String> envAdvice(EnvReading e) {
  final out = <String>[];
  final rh = e.humidity;
  final t = e.tempC;
  final pm = e.pm25;
  if (pm != null) {
    if (pm >= 55.5) {
      out.add(
        'Bụi mịn rất cao: đóng cửa sổ, bật máy lọc không khí, tránh vận động '
        'mạnh và để thuốc cắt cơn trong tầm tay.',
      );
    } else if (pm >= 35.5) {
      out.add('Bụi mịn cao: nên đóng cửa sổ, bật máy lọc không khí nếu có.');
    }
  }
  if (rh != null) {
    if (rh > 60) {
      out.add(
        'Độ ẩm cao (trên 60%): dễ sinh nấm mốc, mạt bụi. Nên thông gió '
        'hoặc bật hút ẩm.',
      );
    } else if (rh < 30) {
      out.add(
        'Không khí khô (dưới 30%): dễ kích ứng đường thở. Có thể dùng máy '
        'tạo ẩm.',
      );
    }
  }
  if (t != null) {
    if (t < 18) {
      out.add(
        'Phòng lạnh (dưới 18 °C): không khí lạnh có thể gây co thắt phế '
        'quản. Nên giữ ấm.',
      );
    } else if (t > 30) {
      out.add('Phòng nóng (trên 30 °C): nên làm mát và uống đủ nước.');
    }
  }
  return out;
}
