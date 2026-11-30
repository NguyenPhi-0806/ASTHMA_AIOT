import '../core/parse.dart';
import 'env_reading.dart';

/// `devices/{deviceUid}/events/{id}.type`
enum EventType {
  wheeze('WHEEZE'),
  suspected('SUSPECTED'),
  normal('NORMAL'),
  cough('COUGH'),
  uncertain('UNCERTAIN'),
  badAudio('BAD_AUDIO'),
  monitorSummary('MONITOR_SUMMARY'),

  /// Môi trường trong phòng bất lợi / thời tiết chuyển xấu (firmware 3.4+).
  envAlert('ENV_ALERT'),

  /// Báo cáo môi trường định kỳ.
  envReport('ENV_REPORT'),

  /// Pin thiết bị sắp hết.
  batteryLow('BATTERY_LOW'),
  unknown('');

  const EventType(this.wire);
  final String wire;

  static EventType parse(Object? v) {
    final s = (v?.toString() ?? '').trim().toUpperCase();
    for (final t in values) {
      if (t != unknown && t.wire == s) return t;
    }
    return unknown;
  }
}

/// `severity: high|watch|info`
enum Severity {
  high('high'),
  watch('watch'),
  info('info'),
  unknown('');

  const Severity(this.wire);
  final String wire;

  static Severity parse(Object? v) {
    final s = (v?.toString() ?? '').trim().toLowerCase();
    for (final t in values) {
      if (t != unknown && t.wire == s) return t;
    }
    return unknown;
  }
}

/// `source: CHECK|MONITOR|ENV`
enum EventSource {
  check('CHECK'),
  monitor('MONITOR'),

  /// Sự kiện môi trường / pin (không có xác suất AI).
  env('ENV'),
  unknown('');

  const EventSource(this.wire);
  final String wire;

  static EventSource parse(Object? v) {
    final s = (v?.toString() ?? '').trim().toUpperCase();
    for (final t in values) {
      if (t != unknown && t.wire == s) return t;
    }
    return unknown;
  }
}

/// Một sự kiện do thiết bị ghi (không có audio).
class AsthmaEvent {
  const AsthmaEvent({
    required this.id,
    required this.deviceId,
    required this.ownerUid,
    required this.type,
    required this.rawType,
    required this.severity,
    required this.source,
    this.pWheeze,
    this.pNormal,
    this.pCough,
    this.conf,
    this.hr,
    this.spo2,
    this.seq,
    this.createdAt,
    this.test = false,
    this.badReason,
    this.durationSec,
    this.nNormal,
    this.nCough,
    this.nSuspected,
    this.nWheeze,
    this.nBad,
    this.fw,
    this.env,
    this.reasons = const [],
    this.dp3h,
    this.battery,
  });

  final String id;
  final String deviceId;
  final String ownerUid;
  final EventType type;
  final String rawType;
  final Severity severity;
  final EventSource source;
  final double? pWheeze;
  final double? pNormal;
  final double? pCough;
  final double? conf;
  final double? hr;
  final double? spo2;
  final int? seq;
  final DateTime? createdAt;
  final bool test;
  final String? badReason;
  final int? durationSec;
  final int? nNormal;
  final int? nCough;
  final int? nSuspected;
  final int? nWheeze;
  final int? nBad;

  /// Phiên bản firmware ghi sự kiện (tuỳ chọn).
  final String? fw;

  /// Môi trường trong phòng lúc xảy ra sự kiện (BME280, firmware 3.3+).
  final EnvReading? env;

  /// Mã lý do của ENV_ALERT / ENV_REPORT, ví dụ `['PM25_HIGH', 'HUMID_HIGH']`.
  final List<String> reasons;

  /// Áp suất thay đổi trong 3 giờ (hPa, âm = giảm).
  final double? dp3h;

  /// Pin lúc xảy ra sự kiện môi trường / pin yếu.
  final BatteryInfo? battery;

  bool get isAlert => severity == Severity.high || severity == Severity.watch;

  bool get isSummary => type == EventType.monitorSummary;

  /// Sự kiện môi trường / pin (không có kết quả phân tích âm thanh).
  bool get isEnvironment =>
      type == EventType.envAlert ||
      type == EventType.envReport ||
      type == EventType.batteryLow;

  factory AsthmaEvent.fromMap(
    String id,
    String deviceId,
    Map<String, dynamic> m,
  ) {
    return AsthmaEvent(
      id: id,
      deviceId: deviceId,
      ownerUid: asString(m['ownerUid']) ?? '',
      type: EventType.parse(m['type']),
      rawType: asString(m['type']) ?? '',
      severity: Severity.parse(m['severity']),
      source: EventSource.parse(m['source']),
      pWheeze: asDouble(m['pWheeze']),
      pNormal: asDouble(m['pNormal']),
      pCough: asDouble(m['pCough']),
      conf: asDouble(m['conf']),
      hr: asDouble(m['hr']),
      spo2: asDouble(m['spo2']),
      seq: asInt(m['seq']),
      createdAt: asDateTime(m['createdAt']),
      test: asBool(m['test']),
      badReason: asString(m['badReason']),
      durationSec: asInt(m['durationSec']),
      nNormal: asInt(m['nNormal']),
      nCough: asInt(m['nCough']),
      nSuspected: asInt(m['nSuspected']),
      nWheeze: asInt(m['nWheeze']),
      nBad: asInt(m['nBad']),
      fw: asString(m['fw']),
      env: EnvReading.fromMap(asMap(m['env'])),
      reasons: _splitReasons(m['reasons']),
      dp3h: asDouble(m['dp3h']),
      battery: BatteryInfo.fromMap(asMap(m['battery'])),
    );
  }
}

List<String> _splitReasons(Object? v) {
  final s = asString(v);
  if (s == null || s.trim().isEmpty) return const [];
  return [
    for (final r in s.split(','))
      if (r.trim().isNotEmpty) r.trim().toUpperCase(),
  ];
}
