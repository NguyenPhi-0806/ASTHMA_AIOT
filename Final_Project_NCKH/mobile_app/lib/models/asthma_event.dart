import '../core/parse.dart';

/// `devices/{deviceUid}/events/{id}.type`
enum EventType {
  wheeze('WHEEZE'),
  suspected('SUSPECTED'),
  normal('NORMAL'),
  cough('COUGH'),
  uncertain('UNCERTAIN'),
  badAudio('BAD_AUDIO'),
  monitorSummary('MONITOR_SUMMARY'),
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

/// `source: CHECK|MONITOR`
enum EventSource {
  check('CHECK'),
  monitor('MONITOR'),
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

  bool get isAlert => severity == Severity.high || severity == Severity.watch;

  bool get isSummary => type == EventType.monitorSummary;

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
    );
  }
}
