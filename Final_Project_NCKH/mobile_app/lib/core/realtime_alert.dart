// Nội dung thông báo cục bộ khi app nhận sự kiện mới qua Firestore realtime
// (không cần Cloud Function / FCM). Thuần Dart để unit-test được.

import '../models/asthma_event.dart';
import '../models/env_reading.dart';

/// Thông báo cần hiển thị cho một sự kiện.
class LocalAlert {
  const LocalAlert({
    required this.title,
    required this.body,
    required this.urgent,
  });

  final String title;
  final String body;

  /// Khò khè / nghi ngờ khò khè / môi trường bất lợi / pin yếu (cảnh báo thật sự).
  final bool urgent;
}

/// Giờ yên lặng ban đêm của báo cáo môi trường định kỳ (giờ máy điện thoại),
/// khớp Cloud Function: 22:00–06:00 không đẩy ENV_REPORT.
bool isQuietHour(DateTime t) => t.hour >= 22 || t.hour < 6;

/// "27.3°C · ẩm 65% · PM2.5 ~12 µg/m³ · pin 78%" (khớp Cloud Function).
String envSummaryLine(EnvReading? env, BatteryInfo? battery) => [
  if (env?.tempC != null) '${env!.tempC!.toStringAsFixed(1)}°C',
  if (env?.humidity != null) 'ẩm ${env!.humidity!.round()}%',
  if (env?.pm25 != null) 'PM2.5 ~${env!.pm25!.round()} µg/m³',
  if (battery?.percent != null) 'pin ${battery!.percent}%',
].join(' · ');

String _pct(double p) => '${(p.clamp(0.0, 1.0) * 100).round()}%';

String _name(String? n) =>
    (n == null || n.trim().isEmpty) ? 'Thiết bị' : n.trim();

/// Gợi ý cho người dùng theo lý do BAD_AUDIO của firmware.
String badAudioHint(String? reason) {
  switch ((reason ?? '').trim().toUpperCase()) {
    case 'TOO_QUIET':
      return 'âm quá nhỏ, hãy đặt micro gần hơn rồi đo lại';
    case 'CLIPPING':
      return 'âm bị vỡ, hãy đặt micro xa hơn rồi đo lại';
    case 'INACTIVE':
      return 'không thu được âm, hãy kiểm tra micro';
    case 'NOISE':
    case 'RUMBLE':
      return 'xung quanh quá ồn, hãy đo ở nơi yên tĩnh';
    default:
      return 'âm thanh chưa đạt, hãy đo lại';
  }
}

/// Dựng thông báo cho sự kiện [e]; `null` nếu sự kiện không cần báo.
///
/// - WHEEZE / SUSPECTED (CHECK hoặc MONITOR): cảnh báo.
/// - Kết quả CHECK khác (người dùng chủ động đo): báo kết quả.
/// - MONITOR_SUMMARY: tổng kết phiên theo dõi.
/// - ENV_ALERT / BATTERY_LOW: cảnh báo; ENV_REPORT: báo cáo (trừ ban đêm).
LocalAlert? buildLocalAlert(
  AsthmaEvent e, {
  String? deviceName,
  DateTime? now,
}) {
  final name = _name(deviceName);
  final prefix = e.test ? '[TEST] ' : '';
  final fromCheck = e.source == EventSource.check;
  final pw = e.pWheeze;

  switch (e.type) {
    case EventType.wheeze:
      return LocalAlert(
        title: '$prefix⚠️ Phát hiện tiếng khò khè',
        body: pw == null
            ? '$name: phát hiện tiếng khò khè — chạm để xem chi tiết'
            : '$name: khả năng khò khè ${_pct(pw)} — chạm để xem chi tiết',
        urgent: true,
      );
    case EventType.suspected:
      return LocalAlert(
        title: '${prefix}Nghi ngờ khò khè',
        body: pw == null
            ? '$name: nghi ngờ có tiếng khò khè — chạm để xem chi tiết'
            : '$name: khả năng khò khè ${_pct(pw)} — chạm để xem chi tiết',
        urgent: true,
      );
    case EventType.normal:
      if (!fromCheck) return null;
      final pn = e.pNormal;
      return LocalAlert(
        title: '${prefix}Kết quả kiểm tra: Bình thường',
        body: pn == null
            ? '$name: không phát hiện tiếng khò khè'
            : '$name: không phát hiện tiếng khò khè (bình thường ${_pct(pn)})',
        urgent: false,
      );
    case EventType.cough:
      // Nghe tự động (firmware 3.4+): thiết bị chỉ gửi COUGH mức "watch" khi đã
      // nghe thấy ho ít nhất 5 lần trong 30 phút.
      if (!fromCheck && e.severity == Severity.watch) {
        return LocalAlert(
          title: '${prefix}Ho nhiều',
          body:
              '$name: nghe thấy ho nhiều lần trong 30 phút qua — hãy theo dõi '
              'nhịp thở, chạm để xem chi tiết',
          urgent: true,
        );
      }
      if (!fromCheck) return null;
      final pc = e.pCough;
      return LocalAlert(
        title: '${prefix}Kết quả kiểm tra: Có tiếng ho',
        body: pc == null
            ? '$name: phát hiện tiếng ho — chạm để xem chi tiết'
            : '$name: phát hiện tiếng ho (${_pct(pc)}) — chạm để xem chi tiết',
        urgent: false,
      );
    case EventType.uncertain:
      if (!fromCheck) return null;
      return LocalAlert(
        title: '${prefix}Kết quả kiểm tra: Chưa rõ',
        body: '$name: chưa kết luận được, hãy đo lại ở nơi yên tĩnh',
        urgent: false,
      );
    case EventType.badAudio:
      if (!fromCheck) return null;
      return LocalAlert(
        title: '${prefix}Kết quả kiểm tra: Âm thanh chưa đạt',
        body: '$name: ${badAudioHint(e.badReason)}',
        urgent: false,
      );
    case EventType.monitorSummary:
      // Ban đêm chỉ báo tổng kết khi có tiếng bất thường.
      final quiet =
          (e.nWheeze ?? 0) + (e.nSuspected ?? 0) + (e.nCough ?? 0) == 0;
      if (quiet && isQuietHour(now ?? DateTime.now())) return null;
      final mins = ((e.durationSec ?? 0) / 60).round();
      return LocalAlert(
        title: '${prefix}Tổng kết theo dõi âm thanh',
        body:
            '$name: $mins phút — ${e.nWheeze ?? 0} khò khè, '
            '${e.nSuspected ?? 0} nghi ngờ, ${e.nCough ?? 0} ho',
        urgent: false,
      );
    case EventType.envAlert:
      final why = describeEnvReasons(e.reasons);
      final envLine = envSummaryLine(e.env, e.battery);
      return LocalAlert(
        title: e.severity == Severity.high
            ? '$prefix⚠️ Môi trường nguy cơ cao cho người hen'
            : '$prefix🌫️ Môi trường trong phòng cần chú ý',
        body:
            '$name: ${why.isEmpty ? 'Môi trường bất lợi' : why}'
            '${envLine.isEmpty ? '' : ' ($envLine)'} — chạm để xem lời khuyên',
        urgent: true,
      );
    case EventType.envReport:
      if (isQuietHour(now ?? DateTime.now())) return null;
      final why = describeEnvReasons(e.reasons);
      final envLine = envSummaryLine(e.env, e.battery);
      return LocalAlert(
        title: '$prefix🌤️ Báo cáo môi trường trong phòng',
        body:
            '$name: ${envLine.isEmpty ? 'chưa có số đo' : envLine} — '
            '${why.isEmpty ? 'môi trường ổn định' : 'lưu ý ${why[0].toLowerCase()}${why.substring(1)}'}',
        urgent: false,
      );
    case EventType.batteryLow:
      final pct = e.battery?.percent;
      final v = e.battery?.volts;
      return LocalAlert(
        title: '$prefix🔋 Pin thiết bị sắp hết',
        body:
            '$name: ${pct == null ? 'pin yếu' : 'pin còn $pct%'}'
            '${v == null ? '' : ' (${v.toStringAsFixed(2)} V)'} — hãy sạc thiết bị',
        urgent: true,
      );
    case EventType.unknown:
      return null;
  }
}

/// Sự kiện vừa xảy ra (tránh báo lại lịch sử cũ khi app mở lại / đồng bộ).
bool isFreshEvent(
  DateTime? createdAt,
  DateTime now, {
  Duration maxAge = const Duration(minutes: 15),
  Duration maxSkew = const Duration(minutes: 5),
}) {
  if (createdAt == null) return false;
  final age = now.difference(createdAt);
  return age <= maxAge && age >= -maxSkew;
}

/// ID thông báo ổn định theo sự kiện (FNV-1a 31 bit). Thông báo FCM và
/// thông báo realtime của cùng một sự kiện dùng chung ID -> thay nhau, không trùng.
int notificationIdFor(String deviceId, String eventId) {
  var h = 0x811c9dc5;
  for (final c in '$deviceId/$eventId'.codeUnits) {
    h ^= c;
    h = (h * 0x01000193) & 0xffffffff;
  }
  return h & 0x7fffffff;
}
