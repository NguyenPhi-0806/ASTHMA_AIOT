import 'package:asthma_app/core/realtime_alert.dart';
import 'package:asthma_app/models/asthma_event.dart';
import 'package:flutter_test/flutter_test.dart';

AsthmaEvent ev(Map<String, dynamic> m, {String id = 'e1', String dev = 'D1'}) =>
    AsthmaEvent.fromMap(id, dev, {'ownerUid': 'U1', 'severity': 'info', ...m});

void main() {
  group('buildLocalAlert', () {
    test('WHEEZE from MONITOR is an urgent alert with percent', () {
      final a = buildLocalAlert(
        ev({
          'type': 'WHEEZE',
          'severity': 'high',
          'source': 'MONITOR',
          'pWheeze': 0.873,
        }),
        deviceName: 'Phòng ngủ',
      )!;
      expect(a.title, '⚠️ Phát hiện tiếng khò khè');
      expect(a.body, 'Phòng ngủ: khả năng khò khè 87% — chạm để xem chi tiết');
      expect(a.urgent, isTrue);
    });

    test('SUSPECTED is urgent; [TEST] prefix when test=true', () {
      final a = buildLocalAlert(
        ev({
          'type': 'SUSPECTED',
          'source': 'CHECK',
          'pWheeze': 0.5,
          'test': true,
        }),
      )!;
      expect(a.title, '[TEST] Nghi ngờ khò khè');
      expect(a.body, startsWith('Thiết bị: khả năng khò khè 50%'));
      expect(a.urgent, isTrue);
    });

    test('CHECK results the user asked for are reported', () {
      expect(
        buildLocalAlert(
          ev({'type': 'NORMAL', 'source': 'CHECK', 'pNormal': 0.92}),
          deviceName: 'X',
        )!.title,
        'Kết quả kiểm tra: Bình thường',
      );
      expect(
        buildLocalAlert(
          ev({'type': 'COUGH', 'source': 'CHECK', 'pCough': 0.6}),
        )!.body,
        contains('phát hiện tiếng ho (60%)'),
      );
      expect(
        buildLocalAlert(ev({'type': 'UNCERTAIN', 'source': 'CHECK'}))!.title,
        'Kết quả kiểm tra: Chưa rõ',
      );
      final bad = buildLocalAlert(
        ev({'type': 'BAD_AUDIO', 'source': 'CHECK', 'badReason': 'TOO_QUIET'}),
      )!;
      expect(bad.body, contains('đặt micro gần hơn'));
      expect(bad.urgent, isFalse);
    });

    test('non-alert MONITOR events are not reported', () {
      for (final t in ['NORMAL', 'COUGH', 'UNCERTAIN', 'BAD_AUDIO']) {
        expect(
          buildLocalAlert(ev({'type': t, 'source': 'MONITOR'})),
          isNull,
          reason: t,
        );
      }
      expect(
        buildLocalAlert(ev({'type': 'SOMETHING', 'source': 'CHECK'})),
        isNull,
      );
    });

    test('MONITOR_SUMMARY gives a session recap', () {
      final a = buildLocalAlert(
        ev({
          'type': 'MONITOR_SUMMARY',
          'source': 'MONITOR',
          'durationSec': 1800,
          'nWheeze': 2,
          'nSuspected': 1,
          'nCough': 4,
        }),
        deviceName: 'ESP',
      )!;
      expect(a.title, 'Tổng kết theo dõi âm thanh');
      expect(a.body, 'ESP: 30 phút — 2 khò khè, 1 nghi ngờ, 4 ho');
    });

    test('MONITOR_SUMMARY with nothing heard stays silent at night only', () {
      final quiet = ev({
        'type': 'MONITOR_SUMMARY',
        'source': 'MONITOR',
        'durationSec': 7200,
        'nNormal': 9,
      });
      final heard = ev({
        'type': 'MONITOR_SUMMARY',
        'source': 'MONITOR',
        'durationSec': 7200,
        'nCough': 1,
      });
      final night = DateTime(2026, 12, 2, 2);
      expect(buildLocalAlert(quiet, now: night), isNull);
      expect(buildLocalAlert(heard, now: night), isNotNull);
      expect(buildLocalAlert(quiet, now: DateTime(2026, 12, 2, 12)), isNotNull);
    });

    test('frequent cough from auto listening (watch) is urgent', () {
      final a = buildLocalAlert(
        ev({
          'type': 'COUGH',
          'source': 'MONITOR',
          'severity': 'watch',
          'pCough': 0.8,
        }),
        deviceName: 'ESP',
      )!;
      expect(a.title, 'Ho nhiều');
      expect(a.urgent, isTrue);
    });
  });

  test('isFreshEvent', () {
    final now = DateTime(2026, 11, 29, 10);
    expect(isFreshEvent(now.subtract(const Duration(minutes: 1)), now), isTrue);
    expect(
      isFreshEvent(now.subtract(const Duration(minutes: 20)), now),
      isFalse,
    );
    expect(
      isFreshEvent(now.add(const Duration(minutes: 2)), now),
      isTrue,
    ); // lệch đồng hồ nhỏ
    expect(isFreshEvent(now.add(const Duration(hours: 1)), now), isFalse);
    expect(isFreshEvent(null, now), isFalse);
  });

  test('notificationIdFor is stable, positive and distinct', () {
    final a = notificationIdFor('D1', 'e0000000001');
    expect(a, notificationIdFor('D1', 'e0000000001'));
    expect(a, greaterThanOrEqualTo(0));
    expect(a, lessThan(1 << 31));
    expect(a, isNot(notificationIdFor('D1', 'e0000000002')));
    expect(a, isNot(notificationIdFor('D2', 'e0000000001')));
  });

  group('environment / battery alerts', () {
    final noon = DateTime(2026, 11, 30, 12);
    final night = DateTime(2026, 11, 30, 23, 30);

    test('ENV_ALERT high/watch is urgent with reasons and readings', () {
      final a = buildLocalAlert(
        ev({
          'type': 'ENV_ALERT',
          'severity': 'high',
          'source': 'ENV',
          'reasons': 'PM25_HIGH,HUMID_HIGH',
          'env': {'t': 31.24, 'rh': 88.4, 'pm25': 61.5},
          'battery': {'v': 3.71, 'pct': 42},
        }),
        deviceName: 'Phòng ngủ',
        now: night,
      )!;
      expect(a.title, '⚠️ Môi trường nguy cơ cao cho người hen');
      expect(
        a.body,
        'Phòng ngủ: Bụi mịn PM2.5 cao, độ ẩm cao '
        '(31.2°C · ẩm 88% · PM2.5 ~62 µg/m³ · pin 42%) — chạm để xem lời khuyên',
      );
      expect(a.urgent, isTrue);
      final w = buildLocalAlert(
        ev({'type': 'ENV_ALERT', 'severity': 'watch', 'source': 'ENV'}),
        now: noon,
      )!;
      expect(w.title, '🌫️ Môi trường trong phòng cần chú ý');
      expect(w.body, 'Thiết bị: Môi trường bất lợi — chạm để xem lời khuyên');
    });

    test('ENV_REPORT in the daytime only', () {
      final report = ev({
        'type': 'ENV_REPORT',
        'source': 'ENV',
        'env': {'t': 27, 'rh': 60, 'pm25': 12},
      });
      final a = buildLocalAlert(report, deviceName: 'Phòng ngủ', now: noon)!;
      expect(a.title, '🌤️ Báo cáo môi trường trong phòng');
      expect(
        a.body,
        'Phòng ngủ: 27.0°C · ẩm 60% · PM2.5 ~12 µg/m³ — môi trường ổn định',
      );
      expect(a.urgent, isFalse);
      expect(buildLocalAlert(report, now: night), isNull);
      final warn = buildLocalAlert(
        ev({'type': 'ENV_REPORT', 'source': 'ENV', 'reasons': 'HUMID_HIGH'}),
        now: noon,
      )!;
      expect(warn.body, 'Thiết bị: chưa có số đo — lưu ý độ ẩm cao');
    });

    test('BATTERY_LOW is urgent', () {
      final a = buildLocalAlert(
        ev({
          'type': 'BATTERY_LOW',
          'severity': 'watch',
          'source': 'ENV',
          'battery': {'v': 3.418, 'pct': 9},
        }),
        deviceName: 'Phòng ngủ',
      )!;
      expect(a.title, '🔋 Pin thiết bị sắp hết');
      expect(a.body, 'Phòng ngủ: pin còn 9% (3.42 V) — hãy sạc thiết bị');
      expect(a.urgent, isTrue);
    });

    test('quiet hours 22:00-06:00', () {
      expect(isQuietHour(DateTime(2026, 1, 1, 21, 59)), isFalse);
      expect(isQuietHour(DateTime(2026, 1, 1, 22)), isTrue);
      expect(isQuietHour(DateTime(2026, 1, 1, 5, 59)), isTrue);
      expect(isQuietHour(DateTime(2026, 1, 1, 6)), isFalse);
    });
  });
}
