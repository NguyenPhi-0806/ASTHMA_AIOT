import 'package:asthma_app/core/format.dart';
import 'package:asthma_app/core/parse.dart';
import 'package:asthma_app/models/asthma_event.dart';
import 'package:asthma_app/models/device.dart';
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
      expect(at(const Duration(minutes: 19, seconds: 59)).isOnline(now), isTrue);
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
      expect(asDateTime({'_seconds': t0.millisecondsSinceEpoch ~/ 1000})!
          .toUtc(), t0);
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
}
