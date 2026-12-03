import 'package:asthma_app/core/format.dart';
import 'package:asthma_app/core/parse.dart';
import 'package:asthma_app/models/asthma_event.dart';
import 'package:asthma_app/models/device.dart';
import 'package:asthma_app/models/env_reading.dart';
import 'package:asthma_app/models/user_profile.dart';
import 'package:cloud_firestore/cloud_firestore.dart' show Timestamp;
import 'package:flutter_test/flutter_test.dart';

void main() {
  final t0 = DateTime.utc(2026, 11, 28, 8, 30);

  group('AsthmaEvent.fromMap', () {
    test('parses a full WHEEZE event', () {
      final e = AsthmaEvent.fromMap('ev1', 'dev1', {
        'ownerUid': 'u1',
        'type': 'WHEEZE',
        'severity': 'high',
        'source': 'MONITOR',
        'pWheeze': 0.91,
        'pNormal': 0.05,
        'pCough': 0.04,
        'conf': 0.88,
        'hr': 96,
        'spo2': 94.5,
        'seq': 42,
        'createdAt': Timestamp.fromDate(t0),
        'test': false,
      });
      expect(e.id, 'ev1');
      expect(e.deviceId, 'dev1');
      expect(e.ownerUid, 'u1');
      expect(e.type, EventType.wheeze);
      expect(e.severity, Severity.high);
      expect(e.source, EventSource.monitor);
      expect(e.pWheeze, closeTo(0.91, 1e-9));
      expect(e.hr, 96);
      expect(e.spo2, 94.5);
      expect(e.seq, 42);
      expect(e.createdAt!.toUtc(), t0);
      expect(e.isAlert, isTrue);
      expect(e.isSummary, isFalse);
      expect(e.test, isFalse);
    });

    test('parses MONITOR_SUMMARY counts and optional fields', () {
      final e = AsthmaEvent.fromMap('s1', 'dev1', {
        'ownerUid': 'u1',
        'type': 'MONITOR_SUMMARY',
        'severity': 'info',
        'source': 'MONITOR',
        'durationSec': 3600,
        'nNormal': 50,
        'nCough': 3,
        'nSuspected': 2,
        'nWheeze': 1,
        'nBad': 4,
        'createdAt': t0.millisecondsSinceEpoch,
        'test': true,
      });
      expect(e.type, EventType.monitorSummary);
      expect(e.isSummary, isTrue);
      expect(e.isAlert, isFalse);
      expect(e.durationSec, 3600);
      expect(e.nNormal, 50);
      expect(e.nCough, 3);
      expect(e.nSuspected, 2);
      expect(e.nWheeze, 1);
      expect(e.nBad, 4);
      expect(e.test, isTrue);
      expect(e.hr, isNull);
      expect(e.spo2, isNull);
      expect(e.createdAt!.toUtc(), t0);
    });

    test('BAD_AUDIO with badReason; unknown values degrade gracefully', () {
      final bad = AsthmaEvent.fromMap('b', 'd', {
        'type': 'BAD_AUDIO',
        'severity': 'info',
        'source': 'CHECK',
        'badReason': 'clipping',
      });
      expect(bad.type, EventType.badAudio);
      expect(bad.source, EventSource.check);
      expect(bad.badReason, 'clipping');

      final weird = AsthmaEvent.fromMap('w', 'd', {
        'type': 'SOMETHING_NEW',
        'severity': 'urgent',
        'pWheeze': '0.5',
      });
      expect(weird.type, EventType.unknown);
      expect(weird.rawType, 'SOMETHING_NEW');
      expect(weird.severity, Severity.unknown);
      expect(weird.pWheeze, 0.5);
      expect(weird.ownerUid, '');
      expect(weird.createdAt, isNull);
    });

    test('all contract types parse', () {
      const map = {
        'WHEEZE': EventType.wheeze,
        'SUSPECTED': EventType.suspected,
        'NORMAL': EventType.normal,
        'COUGH': EventType.cough,
        'UNCERTAIN': EventType.uncertain,
        'BAD_AUDIO': EventType.badAudio,
        'MONITOR_SUMMARY': EventType.monitorSummary,
      };
      map.forEach((wire, t) => expect(EventType.parse(wire), t));
      expect(Severity.parse('watch'), Severity.watch);
      expect(Severity.parse('watch').wire, 'watch');
    });
  });

  group('DeviceStatus.fromMap', () {
    test('parses device doc with nested lastEvent', () {
      final now = DateTime.now();
      final d = DeviceStatus.fromMap('devUid', {
        'ownerUid': 'u1',
        'mac': 'AA:BB',
        'name': 'ASTHMA-1A2B',
        'fw': '1.4.0',
        'modelId': 'v15',
        'mode': 'MONITOR',
        'lastSeen': Timestamp.fromDate(
          now.subtract(const Duration(minutes: 5)),
        ),
        'rssi': -61,
        'lastEvent': {
          'type': 'SUSPECTED',
          'at': Timestamp.fromDate(now.subtract(const Duration(minutes: 7))),
          'pWheeze': 0.62,
        },
      });
      expect(d.id, 'devUid');
      expect(d.ownerUid, 'u1');
      expect(d.mode, 'MONITOR');
      expect(d.rssi, -61);
      expect(d.isOnline(now), isTrue);
      expect(d.lastEvent!.type, EventType.suspected);
      expect(d.lastEvent!.pWheeze, 0.62);
      expect(deviceModeLabel(d.mode), 'Theo dõi liên tục');
    });

    test('online window is 20 minutes', () {
      final now = DateTime(2026, 11, 28, 12);
      DeviceStatus at(Duration ago) => DeviceStatus.fromMap('d', {
        'lastSeen': Timestamp.fromDate(now.subtract(ago)),
      });
      expect(
        at(const Duration(minutes: 19, seconds: 59)).isOnline(now),
        isTrue,
      );
      expect(at(const Duration(minutes: 20)).isOnline(now), isFalse);
      expect(at(const Duration(hours: 2)).isOnline(now), isFalse);
      expect(DeviceStatus.fromMap('d', const {}).isOnline(now), isFalse);
      expect(DeviceStatus.fromMap('d', const {}).lastEvent, isNull);
    });

    test('lastSeen accepts epoch seconds', () {
      final d = DeviceStatus.fromMap('d', {
        'lastSeen': t0.millisecondsSinceEpoch ~/ 1000,
      });
      expect(d.lastSeen!.toUtc(), t0);
    });
  });

  group('LinkedDevice / UserProfile', () {
    test('LinkedDevice.fromMap', () {
      final l = LinkedDevice.fromMap('devUid', {
        'name': 'Máy của bố',
        'mac': 'AA:BB',
        'linkedAt': Timestamp.fromDate(t0),
      });
      expect(l.id, 'devUid');
      expect(l.name, 'Máy của bố');
      expect(l.mac, 'AA:BB');
      expect(l.linkedAt!.toUtc(), t0);
      expect(l.toMap(), {'name': 'Máy của bố', 'mac': 'AA:BB'});
      // linkedAt đang chờ serverTimestamp -> null
      expect(LinkedDevice.fromMap('x', {'name': 'n'}).linkedAt, isNull);
    });

    test('UserProfile round trip', () {
      final p = UserProfile.fromMap('u1', {
        'displayName': 'Nguyễn Văn A',
        'email': 'a@example.com',
        'phone': '0901234567',
        'birthYear': 1990,
        'emergencyContact': 'Mẹ - 0909',
        'notifyEnabled': false,
        'createdAt': Timestamp.fromDate(t0),
      });
      expect(p.displayName, 'Nguyễn Văn A');
      expect(p.birthYear, 1990);
      expect(p.notifyEnabled, isFalse);
      expect(p.createdAt!.toUtc(), t0);
      final m = p.toCreateMap();
      expect(m.keys.toSet(), {
        'displayName',
        'email',
        'phone',
        'birthYear',
        'emergencyContact',
        'notifyEnabled',
      });
      expect(UserProfile.fromMap('u1', m).toCreateMap(), m);
    });

    test('notifyEnabled defaults to true; optional fields null', () {
      final p = UserProfile.fromMap('u', {'displayName': 'B', 'email': 'b@x'});
      expect(p.notifyEnabled, isTrue);
      expect(p.phone, isNull);
      expect(p.birthYear, isNull);
      expect(p.emergencyContact, isNull);
    });
  });

  group('parse & format helpers', () {
    test('asDateTime handles ms, s, ISO and Timestamp', () {
      expect(asDateTime(t0.millisecondsSinceEpoch)!.toUtc(), t0);
      expect(asDateTime(t0.millisecondsSinceEpoch ~/ 1000)!.toUtc(), t0);
      expect(asDateTime(t0.toIso8601String())!.toUtc(), t0);
      expect(asDateTime(Timestamp.fromDate(t0))!.toUtc(), t0);
      expect(
        asDateTime({'_seconds': t0.millisecondsSinceEpoch ~/ 1000})!.toUtc(),
        t0,
      );
      expect(asDateTime('nope'), isNull);
    });

    test('probabilities accept 0..1 and 0..100', () {
      expect(formatPercent(0.873), '87%');
      expect(formatPercent(87.3), '87%');
      expect(formatPercent(null), '—');
      expect(formatPercent(0.5, decimals: 1), '50.0%');
    });

    test('conf is an integer percent (Firestore rules: int 0..100)', () {
      expect(formatConfidence(88), '88%');
      expect(formatConfidence(1), '1%');
      expect(formatConfidence(0.88), '88%');
      expect(formatConfidence(null), '—');
      final e = AsthmaEvent.fromMap('e', 'd', {'conf': 73, 'fw': '1.4.0'});
      expect(formatConfidence(e.conf), '73%');
      expect(e.fw, '1.4.0');
    });

    test('formatDuration', () {
      expect(formatDuration(45), '45 giây');
      expect(formatDuration(120), '2 phút');
      expect(formatDuration(3725), '1 giờ 2 phút');
    });
  });

  group('EnvReading (BME280)', () {
    test('device env with server timestamp', () {
      final d = DeviceStatus.fromMap('dev1', {
        'ownerUid': 'u1',
        'env': {'t': 27.3, 'rh': 65, 'p': 1008.1, 'at': Timestamp.fromDate(t0)},
      });
      final e = d.env!;
      expect(e.tempC, 27.3);
      expect(e.humidity, 65.0);
      expect(e.pressureHpa, closeTo(1008.1, 1e-9));
      expect(e.at!.toUtc(), t0);
      expect(e.isFresh(t0.add(const Duration(minutes: 19))), isTrue);
      expect(e.isFresh(t0.add(const Duration(minutes: 21))), isFalse);
      expect(formatEnvShort(e), '27.3 °C · 65% · 1008 hPa');
    });

    test('event env snapshot; old firmware has none', () {
      final withEnv = AsthmaEvent.fromMap('e1', 'dev1', {
        'type': 'WHEEZE',
        'env': {'t': 18.5, 'rh': 72.4, 'p': 1003},
      });
      expect(withEnv.env!.humidity, 72.4);
      expect(withEnv.env!.at, isNull);
      expect(withEnv.env!.isFresh(), isFalse);
      expect(AsthmaEvent.fromMap('e2', 'dev1', {'type': 'WHEEZE'}).env, isNull);
      expect(
        DeviceStatus.fromMap('d', {'env': <String, dynamic>{}}).env,
        isNull,
      );
      expect(DeviceStatus.fromMap('d', {'env': 'rac'}).env, isNull);
    });

    test('formatters handle missing values', () {
      expect(formatTemp(null), '—');
      expect(formatTemp(-5.26), '-5.3 °C');
      expect(formatHumidity(64.6), '65%');
      expect(formatPressure(1013.25), '1013 hPa');
      expect(formatEnvShort(const EnvReading(humidity: 40)), '40%');
    });

    test('advice thresholds match firmware env_alert.h', () {
      expect(envAdvice(const EnvReading(tempC: 25, humidity: 45)), isEmpty);
      // Dưới ngưỡng cảnh báo của firmware -> không khuyên (tránh lệch với ENV_ALERT).
      expect(envAdvice(const EnvReading(tempC: 31.9, humidity: 69.9)), isEmpty);
      expect(
        envAdvice(const EnvReading(humidity: 70)).single,
        allOf(contains('nấm mốc'), contains('70%')),
      );
      expect(
        envAdvice(const EnvReading(humidity: 85)).single,
        contains('rất cao'),
      );
      expect(envAdvice(const EnvReading(humidity: 29)).single, contains('khô'));
      expect(envAdvice(const EnvReading(tempC: 16)).single, contains('lạnh'));
      expect(
        envAdvice(const EnvReading(tempC: 11)).single,
        contains('rất lạnh'),
      );
      expect(envAdvice(const EnvReading(tempC: 32)).single, contains('32 °C'));
      expect(
        envAdvice(const EnvReading(tempC: 37)).single,
        contains('rất nóng'),
      );
      expect(
        envAdvice(const EnvReading(pm25: 35.5)).single,
        contains('Bụi mịn'),
      );
      expect(envAdvice(const EnvReading(pm25: 60)).single, contains('rất cao'));
      expect(
        envAdvice(const EnvReading(tempC: 16, humidity: 75)),
        hasLength(2),
      );
      expect(
        envAdvice(
          const EnvReading(),
          reasons: const ['PRESSURE_DROP', 'TEMP_SWING'],
        ),
        hasLength(2),
      );
    });
  });

  group('Environment / battery (firmware 3.4)', () {
    test('ENV_ALERT parses reasons, dp3h, pm25 and battery', () {
      final e = AsthmaEvent.fromMap('v1', 'D1', {
        'ownerUid': 'U1',
        'type': 'ENV_ALERT',
        'severity': 'high',
        'source': 'ENV',
        'seq': 21,
        'reasons': 'PM25_HIGH, humid_high,',
        'dp3h': -3.5,
        'env': {'t': 31.2, 'rh': 88, 'p': 1004.2, 'pm25': 61.5},
        'battery': {'v': 3.71, 'pct': 42},
      });
      expect(e.type, EventType.envAlert);
      expect(e.source, EventSource.env);
      expect(e.isEnvironment, isTrue);
      expect(e.isAlert, isTrue);
      expect(e.reasons, ['PM25_HIGH', 'HUMID_HIGH']);
      expect(e.dp3h, -3.5);
      expect(e.env!.pm25, 61.5);
      expect(e.battery!.percent, 42);
      expect(e.battery!.volts, 3.71);
      expect(describeEnvReasons(e.reasons), 'Bụi mịn PM2.5 cao, độ ẩm cao');
    });

    test('ENV_REPORT / BATTERY_LOW parse without AI fields', () {
      final r = AsthmaEvent.fromMap('v2', 'D1', {
        'type': 'ENV_REPORT',
        'severity': 'info',
        'source': 'ENV',
      });
      expect(r.type, EventType.envReport);
      expect(r.reasons, isEmpty);
      expect(r.pWheeze, isNull);
      final b = AsthmaEvent.fromMap('v3', 'D1', {
        'type': 'BATTERY_LOW',
        'severity': 'watch',
        'source': 'ENV',
        'battery': {'v': 3.42, 'pct': 9},
      });
      expect(b.type, EventType.batteryLow);
      expect(b.battery!.isLow, isTrue);
    });

    test('DeviceStatus reads battery and env.pm25 (pm25-only env is kept)', () {
      final d = DeviceStatus.fromMap('D1', {
        'ownerUid': 'U1',
        'env': {'pm25': 12},
        'battery': {'v': 3.88, 'pct': 63},
      });
      expect(d.env!.pm25, 12);
      expect(d.env!.tempC, isNull);
      expect(d.battery!.percent, 63);
      expect(DeviceStatus.fromMap('D1', {'ownerUid': 'U1'}).battery, isNull);
      expect(BatteryInfo.fromMap({'foo': 1}), isNull);
    });

    test('format helpers', () {
      expect(formatPm25(41.6), '~42 µg/m³');
      expect(formatPm25(null), '—');
      expect(
        formatBattery(const BatteryInfo(volts: 3.876, percent: 63)),
        '63% (3.88 V)',
      );
      expect(formatBattery(const BatteryInfo(percent: 5)), '5%');
      expect(formatBattery(null), '—');
      expect(formatPressureTrend(-3.46), '-3.5 hPa / 3 giờ');
      expect(formatPressureTrend(1.0), '+1.0 hPa / 3 giờ');
      expect(
        formatEnvShort(const EnvReading(tempC: 27.3, humidity: 65, pm25: 12)),
        '27.3 °C · 65% · PM2.5 ~12 µg/m³',
      );
    });

    test('envAdvice warns about high PM2.5', () {
      expect(envAdvice(const EnvReading(pm25: 20)), isEmpty);
      expect(
        envAdvice(const EnvReading(pm25: 40)).single,
        contains('Bụi mịn cao'),
      );
      expect(
        envAdvice(const EnvReading(pm25: 80)).single,
        contains('Bụi mịn rất cao'),
      );
    });
  });
}
