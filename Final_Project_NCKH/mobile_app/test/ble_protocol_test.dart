import 'dart:convert';

import 'package:asthma_app/core/ble_protocol.dart';
import 'package:flutter_test/flutter_test.dart';

List<int> _bytes(Object json) => utf8.encode(jsonEncode(json));

void main() {
  group('UUID contract', () {
    test('all UUIDs share the contract suffix', () {
      for (final u in [
        BleUuids.service,
        BleUuids.info,
        BleUuids.config,
        BleUuids.status,
      ]) {
        expect(u.endsWith(BleUuids.suffix), isTrue, reason: u);
      }
      expect(BleUuids.service, 'a5e70001-6b1a-4f6e-9c3d-2f8b7e1d4c01');
      expect(BleUuids.info, 'a5e70002-6b1a-4f6e-9c3d-2f8b7e1d4c01');
      expect(BleUuids.config, 'a5e70003-6b1a-4f6e-9c3d-2f8b7e1d4c01');
      expect(BleUuids.status, 'a5e70004-6b1a-4f6e-9c3d-2f8b7e1d4c01');
      expect(BleUuids.namePrefix, 'ASTHMA-');
    });
  });

  group('DeviceInfo (INFO)', () {
    test('decodes firmware JSON', () {
      final info = DeviceInfo.decode(
        _bytes({
          'mac': 'AA:BB:CC:DD:EE:FF',
          'fw': '1.4.0',
          'model': 'v15_qfriendly',
          'has_wifi': true,
          'owner_set': false,
          'device_uid': 'devUid123',
        }),
      );
      expect(info.mac, 'AA:BB:CC:DD:EE:FF');
      expect(info.fw, '1.4.0');
      expect(info.model, 'v15_qfriendly');
      expect(info.hasWifi, isTrue);
      expect(info.ownerSet, isFalse);
      expect(info.deviceUid, 'devUid123');
    });

    test('tolerates trailing NUL bytes and 0/1 booleans', () {
      final bytes = [
        ...utf8.encode(
          '{"mac":"11:22:33:44:55:66","fw":"1","model":"m",'
          '"has_wifi":0,"owner_set":1,"device_uid":""}',
        ),
        0,
        0,
      ];
      final info = DeviceInfo.decode(bytes);
      expect(info.hasWifi, isFalse);
      expect(info.ownerSet, isTrue);
      expect(info.deviceUid, isEmpty);
    });

    test('missing fields default to empty/false', () {
      final info = DeviceInfo.decode(_bytes({'mac': 'X'}));
      expect(info.fw, '');
      expect(info.hasWifi, isFalse);
    });

    test('round-trips through toJson', () {
      const info = DeviceInfo(
        mac: 'M',
        fw: 'F',
        model: 'MO',
        hasWifi: true,
        ownerSet: true,
        deviceUid: 'D',
      );
      final back = DeviceInfo.decode(_bytes(info.toJson()));
      expect(back.toJson(), info.toJson());
    });

    test('throws FormatException on invalid JSON', () {
      expect(
        () => DeviceInfo.decode(utf8.encode('not json')),
        throwsFormatException,
      );
      expect(() => DeviceInfo.decode(const []), throwsFormatException);
      expect(() => DeviceInfo.decode(_bytes([1, 2])), throwsFormatException);
    });
  });

  group('ProvisionConfig (CONFIG)', () {
    test('encodes exactly the contract keys', () {
      const cfg = ProvisionConfig(
        ssid: 'HomeWiFi',
        pass: 'secret123',
        owner: 'uidABC',
        name: 'Máy của bố',
        blynk: '',
      );
      final decoded =
          jsonDecode(utf8.decode(cfg.encode())) as Map<String, dynamic>;
      expect(decoded.keys.toSet(), {'ssid', 'pass', 'owner', 'name', 'blynk'});
      expect(decoded['ssid'], 'HomeWiFi');
      expect(decoded['pass'], 'secret123');
      expect(decoded['owner'], 'uidABC');
      expect(decoded['name'], 'Máy của bố');
      expect(decoded['blynk'], '');
    });

    test('encode/decode round-trip keeps UTF-8 (Vietnamese) text', () {
      const cfg = ProvisionConfig(
        ssid: 'Nhà Tầng 2',
        pass: 'mậtkhẩu!',
        owner: 'uid001',
        name: 'Phòng ngủ',
        blynk: 'tok',
      );
      final back = ProvisionConfig.decode(cfg.encode());
      expect(back.toJson(), cfg.toJson());
    });

    test('empty ssid means keep saved WiFi', () {
      const cfg = ProvisionConfig(
        ssid: '',
        pass: '',
        owner: 'uid123',
        name: 'n',
      );
      expect(cfg.keepSavedWifi, isTrue);
      expect(cfg.validate(), isNull);
      final decoded = jsonDecode(utf8.decode(cfg.encode())) as Map;
      expect(decoded['ssid'], '');
    });

    test('rejects missing owner and oversized fields', () {
      expect(
        const ProvisionConfig(ssid: 'a', pass: '', owner: '', name: 'n')
            .validate(),
        isNotNull,
      );
      expect(
        () => const ProvisionConfig(
          ssid: 'a',
          pass: '',
          owner: '',
          name: 'n',
        ).encode(),
        throwsFormatException,
      );
      expect(
        ProvisionConfig(ssid: 'x' * 33, pass: '', owner: 'uid123', name: 'n')
            .validate(),
        isNotNull,
      );
      expect(
        ProvisionConfig(ssid: 's', pass: 'p' * 65, owner: 'uid123', name: 'n')
            .validate(),
        isNotNull,
      );
      expect(
        ProvisionConfig(
          ssid: 's',
          pass: 'p',
          owner: 'uid123',
          name: 'n',
          blynk: 'b' * 600,
        ).validate(),
        isNotNull,
      );
    });

    test('enforces firmware buffer limits in UTF-8 bytes', () {
      // name[48] trên firmware: 47 byte. "ế" = 3 byte UTF-8.
      expect(
        ProvisionConfig(ssid: 's', pass: '', owner: 'uid123', name: 'ế' * 15)
            .validate(),
        isNull,
      );
      expect(
        ProvisionConfig(ssid: 's', pass: '', owner: 'uid123', name: 'ế' * 16)
            .validate(),
        contains('Tên thiết bị'),
      );
      expect(
        ProvisionConfig(
          ssid: 's',
          pass: '',
          owner: 'uid123',
          name: 'n',
          blynk: 'b' * 48,
        ).validate(),
        isNotNull,
      );
      // owner < 6 ký tự -> firmware trả no_owner, app chặn trước.
      expect(
        const ProvisionConfig(ssid: 's', pass: '', owner: 'abc', name: 'n')
            .validate(),
        isNotNull,
      );
    });

    test('typical config fits in one long write (<= 512 bytes)', () {
      final cfg = ProvisionConfig(
        ssid: 's' * 32,
        pass: 'p' * 63,
        owner: 'u' * 28,
        name: 'n' * 47,
        blynk: 'b' * 32,
      );
      expect(cfg.validate(), isNull);
      expect(cfg.byteLength, lessThanOrEqualTo(BleUuids.maxWriteBytes));
      expect(cfg.encode().length, cfg.byteLength);
    });
  });

  group('ProvisionStatus (STATUS)', () {
    test('parses every contract state', () {
      const states = {
        'idle': ProvisionState.idle,
        'wifi_connecting': ProvisionState.wifiConnecting,
        'wifi_ok': ProvisionState.wifiOk,
        'wifi_fail': ProvisionState.wifiFail,
        'auth_ok': ProvisionState.authOk,
        'auth_fail': ProvisionState.authFail,
        'linking': ProvisionState.linking,
        'linked': ProvisionState.linked,
        'error': ProvisionState.error,
      };
      states.forEach((wire, st) {
        final s = ProvisionStatus.decode(_bytes({'state': wire}));
        expect(s.state, st, reason: wire);
        expect(st.wire, wire);
      });
      expect(
        ProvisionStatus.decode(_bytes({'state': 'weird'})).state,
        ProvisionState.unknown,
      );
    });

    test('decodes fields and re-encodes', () {
      final s = ProvisionStatus.decode(
        _bytes({
          'state': 'linked',
          'device_uid': 'devUid',
          'ip': '192.168.1.20',
          'err': '',
        }),
      );
      expect(s.state, ProvisionState.linked);
      expect(s.deviceUid, 'devUid');
      expect(s.ip, '192.168.1.20');
      expect(s.err, '');
      expect(ProvisionStatus.decode(_bytes(s.toJson())).toJson(), s.toJson());
    });

    test('tryDecode returns null on garbage', () {
      expect(ProvisionStatus.tryDecode(utf8.encode('{bad')), isNull);
      expect(ProvisionStatus.tryDecode(const [0, 0]), isNull);
    });
  });

  group('ProvisionProgress', () {
    ProvisionProgress p(String state, {String err = '', int prev = 0}) =>
        ProvisionProgress.fromStatus(
          ProvisionStatus.decode(_bytes({'state': state, 'err': err})),
          previousStep: prev,
        );

    test('happy path walks the 4 steps', () {
      expect(p('wifi_connecting').activeStep, 0);
      expect(p('wifi_ok').activeStep, 1);
      expect(p('auth_ok').activeStep, 2);
      expect(p('linking').activeStep, 2);
      final done = p('linked');
      expect(done.done, isTrue);
      expect(done.failed, isFalse);
      expect(done.activeStep, provisionStepLabels.length);
      expect(provisionStepLabels, [
        'Đang kết nối WiFi',
        'Đăng ký thiết bị',
        'Liên kết tài khoản',
        'Hoàn tất',
      ]);
    });

    test('failures map to the right step with Vietnamese message', () {
      final wrongPass = p('wifi_fail', err: 'wrong_password');
      expect(wrongPass.failed, isTrue);
      expect(wrongPass.activeStep, 0);
      expect(wrongPass.errorMessage, contains('Sai mật khẩu WiFi'));

      final auth = p('auth_fail', err: 'auth');
      expect(auth.activeStep, 1);
      expect(auth.failed, isTrue);

      final fs = p('error', err: 'firestore', prev: 1);
      expect(fs.activeStep, 2);
      expect(fs.errorMessage, contains('Firestore'));

      final unknownErr = p('error', err: 'zzz', prev: 1);
      expect(unknownErr.activeStep, 1);
      expect(unknownErr.errorMessage, contains('zzz'));
    });

    test('every contract err code has a Vietnamese message', () {
      for (final code in [
        'wrong_password',
        'no_ap',
        'timeout',
        'auth',
        'firestore',
        'bad_json',
        'no_owner',
      ]) {
        final msg = provisionErrorMessage(code);
        expect(msg, isNot(contains(code)), reason: code);
        expect(msg, isNotEmpty);
      }
      expect(
        provisionErrorMessage('', state: ProvisionState.wifiFail),
        contains('WiFi'),
      );
    });
  });
}
