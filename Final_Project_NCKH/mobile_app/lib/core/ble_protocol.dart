// Hợp đồng BLE provisioning giữa app và firmware ESP32-S3 Patient Node.
//
// File này KHÔNG phụ thuộc flutter_blue_plus để có thể unit-test thuần Dart.
// Mọi UUID / tên trường / mã lỗi phải khớp chính xác với firmware —
// không được đổi nếu firmware chưa đổi theo.

import 'dart:convert';

/// UUID và tên quảng bá (advertising) của thiết bị.
abstract final class BleUuids {
  /// Hậu tố chung của mọi UUID trong hợp đồng.
  static const String suffix = '-6b1a-4f6e-9c3d-2f8b7e1d4c01';

  /// Service provisioning.
  static const String service = 'a5e70001-6b1a-4f6e-9c3d-2f8b7e1d4c01';

  /// INFO (read): {"mac","fw","model","has_wifi","owner_set","device_uid"}.
  static const String info = 'a5e70002-6b1a-4f6e-9c3d-2f8b7e1d4c01';

  /// CONFIG (write with response): {"ssid","pass","owner","name","blynk"}.
  static const String config = 'a5e70003-6b1a-4f6e-9c3d-2f8b7e1d4c01';

  /// STATUS (read + notify): {"state","device_uid","ip","err"}.
  static const String status = 'a5e70004-6b1a-4f6e-9c3d-2f8b7e1d4c01';

  /// Tên quảng bá có dạng `ASTHMA-XXXX`.
  static const String namePrefix = 'ASTHMA-';

  /// MTU yêu cầu sau khi kết nối.
  static const int requestedMtu = 247;

  /// Giới hạn độ dài ghi dài (long write) của BLE ATT.
  static const int maxWriteBytes = 512;
}

/// Giải mã bytes UTF-8 chứa JSON object. Bỏ qua byte NUL ở cuối (firmware C
/// có thể gửi kèm `\0`). Ném [FormatException] nếu không phải JSON object.
Map<String, dynamic> decodeJsonObjectBytes(List<int> bytes) {
  var end = bytes.length;
  while (end > 0 && bytes[end - 1] == 0) {
    end--;
  }
  final text = utf8.decode(bytes.sublist(0, end), allowMalformed: true).trim();
  if (text.isEmpty) {
    throw const FormatException('Dữ liệu BLE rỗng');
  }
  final Object? obj = jsonDecode(text);
  if (obj is! Map) {
    throw FormatException('Dữ liệu BLE không phải JSON object', text);
  }
  return Map<String, dynamic>.from(obj);
}

String _str(Object? v) => v == null ? '' : v.toString();

bool _bool(Object? v) {
  if (v is bool) return v;
  if (v is num) return v != 0;
  if (v is String) {
    final s = v.trim().toLowerCase();
    return s == 'true' || s == '1' || s == 'yes';
  }
  return false;
}

/// Nội dung characteristic INFO.
class DeviceInfo {
  const DeviceInfo({
    required this.mac,
    required this.fw,
    required this.model,
    required this.hasWifi,
    required this.ownerSet,
    required this.deviceUid,
  });

  final String mac;
  final String fw;
  final String model;

  /// Thiết bị đã lưu WiFi từ trước (cho phép để trống SSID để giữ WiFi cũ).
  final bool hasWifi;

  /// Thiết bị đã được gán chủ sở hữu.
  final bool ownerSet;

  /// UID ẩn danh Firebase của thiết bị (có thể rỗng nếu chưa đăng nhập lần nào).
  final String deviceUid;

  factory DeviceInfo.fromJson(Map<String, dynamic> json) => DeviceInfo(
    mac: _str(json['mac']),
    fw: _str(json['fw']),
    model: _str(json['model']),
    hasWifi: _bool(json['has_wifi']),
    ownerSet: _bool(json['owner_set']),
    deviceUid: _str(json['device_uid']),
  );

  static DeviceInfo decode(List<int> bytes) =>
      DeviceInfo.fromJson(decodeJsonObjectBytes(bytes));

  Map<String, dynamic> toJson() => {
    'mac': mac,
    'fw': fw,
    'model': model,
    'has_wifi': hasWifi,
    'owner_set': ownerSet,
    'device_uid': deviceUid,
  };
}

/// Nội dung ghi vào characteristic CONFIG.
class ProvisionConfig {
  const ProvisionConfig({
    required this.ssid,
    required this.pass,
    required this.owner,
    required this.name,
    this.blynk = '',
  });

  /// SSID rỗng = giữ WiFi đã lưu trên thiết bị.
  final String ssid;
  final String pass;

  /// UID Firebase của người dùng (chủ sở hữu).
  final String owner;

  /// Tên thiết bị do người dùng đặt.
  final String name;

  /// Blynk token (tuỳ chọn, rỗng nếu không dùng).
  final String blynk;

  bool get keepSavedWifi => ssid.isEmpty;

  Map<String, dynamic> toJson() => {
    'ssid': ssid,
    'pass': pass,
    'owner': owner,
    'name': name,
    'blynk': blynk,
  };

  /// Mã hoá thành bytes UTF-8. Ném [FormatException] nếu vượt
  /// [BleUuids.maxWriteBytes] hoặc thiếu owner.
  List<int> encode() {
    final err = validate();
    if (err != null) throw FormatException(err);
    return utf8.encode(jsonEncode(toJson()));
  }

  int get byteLength => utf8.encode(jsonEncode(toJson())).length;

  // Giới hạn theo buffer C của firmware (ble_prov_config_t, kể cả '\0'):
  // ssid[33] pass[65] owner[64] name[48] blynk[48]. Vượt quá -> firmware trả
  // `bad_json`, nên app chặn trước.
  static const int maxSsidBytes = 32;
  static const int maxPassBytes = 64;
  static const int maxOwnerBytes = 63;
  static const int maxNameBytes = 47;
  static const int maxBlynkBytes = 47;

  static int utf8Length(String s) => utf8.encode(s).length;

  /// Trả về thông báo lỗi tiếng Việt, hoặc `null` nếu hợp lệ.
  String? validate() {
    if (owner.length < 6) return 'Thiếu tài khoản chủ sở hữu (chưa đăng nhập).';
    if (utf8Length(owner) > maxOwnerBytes) return 'Mã tài khoản quá dài.';
    if (utf8Length(ssid) > maxSsidBytes) {
      return 'Tên WiFi (SSID) dài tối đa $maxSsidBytes byte.';
    }
    if (utf8Length(pass) > maxPassBytes) {
      return 'Mật khẩu WiFi dài tối đa $maxPassBytes ký tự.';
    }
    if (utf8Length(name) > maxNameBytes) {
      return 'Tên thiết bị quá dài (tối đa $maxNameBytes byte, chữ có dấu '
          'tính 2–3 byte).';
    }
    if (utf8Length(blynk) > maxBlynkBytes) {
      return 'Blynk token dài tối đa $maxBlynkBytes ký tự.';
    }
    if (byteLength > BleUuids.maxWriteBytes) {
      return 'Cấu hình quá dài (tối đa ${BleUuids.maxWriteBytes} byte).';
    }
    return null;
  }

  static ProvisionConfig decode(List<int> bytes) {
    final j = decodeJsonObjectBytes(bytes);
    return ProvisionConfig(
      ssid: _str(j['ssid']),
      pass: _str(j['pass']),
      owner: _str(j['owner']),
      name: _str(j['name']),
      blynk: _str(j['blynk']),
    );
  }
}

/// Giá trị `state` trong STATUS.
enum ProvisionState {
  idle('idle'),
  wifiConnecting('wifi_connecting'),
  wifiOk('wifi_ok'),
  wifiFail('wifi_fail'),
  authOk('auth_ok'),
  authFail('auth_fail'),
  linking('linking'),
  linked('linked'),
  error('error'),
  unknown('');

  const ProvisionState(this.wire);

  /// Chuỗi đúng như firmware gửi.
  final String wire;

  static ProvisionState parse(String? s) {
    final v = (s ?? '').trim().toLowerCase();
    for (final st in values) {
      if (st != unknown && st.wire == v) return st;
    }
    return unknown;
  }

  bool get isFailure => this == wifiFail || this == authFail || this == error;
}

/// Nội dung characteristic STATUS.
class ProvisionStatus {
  const ProvisionStatus({
    required this.state,
    this.rawState = '',
    this.deviceUid = '',
    this.ip = '',
    this.err = '',
  });

  final ProvisionState state;
  final String rawState;
  final String deviceUid;
  final String ip;

  /// Mã lỗi: wrong_password | no_ap | timeout | auth | firestore | bad_json | no_owner.
  final String err;

  factory ProvisionStatus.fromJson(Map<String, dynamic> json) {
    final raw = _str(json['state']);
    return ProvisionStatus(
      state: ProvisionState.parse(raw),
      rawState: raw,
      deviceUid: _str(json['device_uid']),
      ip: _str(json['ip']),
      err: _str(json['err']),
    );
  }

  static ProvisionStatus decode(List<int> bytes) =>
      ProvisionStatus.fromJson(decodeJsonObjectBytes(bytes));

  /// Như [decode] nhưng trả `null` thay vì ném lỗi (dùng cho notify).
  static ProvisionStatus? tryDecode(List<int> bytes) {
    try {
      return decode(bytes);
    } on FormatException {
      return null;
    }
  }

  Map<String, dynamic> toJson() => {
    'state': rawState.isNotEmpty ? rawState : state.wire,
    'device_uid': deviceUid,
    'ip': ip,
    'err': err,
  };
}

/// Mã lỗi firmware -> thông báo tiếng Việt.
String provisionErrorMessage(String err, {ProvisionState? state}) {
  switch (err.trim().toLowerCase()) {
    case 'wrong_password':
      return 'Sai mật khẩu WiFi. Vui lòng kiểm tra và nhập lại.';
    case 'no_ap':
      return 'Không tìm thấy mạng WiFi. Kiểm tra tên WiFi và chắc chắn đó là '
          'mạng 2.4 GHz ở gần thiết bị.';
    case 'timeout':
      return 'Hết thời gian chờ kết nối WiFi. Hãy đặt thiết bị gần bộ phát '
          'WiFi rồi thử lại.';
    case 'auth':
      return 'Thiết bị không đăng ký được với máy chủ (Firebase). Kiểm tra '
          'WiFi có truy cập Internet không.';
    case 'firestore':
      return 'Thiết bị không ghi được dữ liệu lên máy chủ (Firestore). '
          'Vui lòng thử lại sau ít phút.';
    case 'bad_json':
      return 'Thiết bị không đọc được cấu hình. Hãy cập nhật ứng dụng hoặc '
          'firmware rồi thử lại.';
    case 'no_owner':
      return 'Thiếu thông tin tài khoản chủ sở hữu. Hãy đăng nhập lại rồi '
          'thử lại.';
    case '':
      switch (state) {
        case ProvisionState.wifiFail:
          return 'Không kết nối được WiFi. Kiểm tra tên, mật khẩu và chắc chắn '
              'đó là WiFi 2.4 GHz.';
        case ProvisionState.authFail:
          return 'Thiết bị không đăng ký được với máy chủ (Firebase).';
        default:
          return 'Thiết bị báo lỗi không xác định. Vui lòng thử lại.';
      }
    default:
      return 'Thiết bị báo lỗi: $err';
  }
}

/// Các bước hiển thị cho người dùng trong quá trình provisioning.
const List<String> provisionStepLabels = [
  'Đang kết nối WiFi',
  'Đăng ký thiết bị',
  'Liên kết tài khoản',
  'Hoàn tất',
];

/// Tiến trình provisioning suy ra từ STATUS.
///
/// [activeStep] là chỉ số trong [provisionStepLabels] đang chạy (hoặc bị lỗi).
/// Khi [done] = true, mọi bước đều hoàn tất và [activeStep] = số bước.
class ProvisionProgress {
  const ProvisionProgress({
    required this.activeStep,
    this.failed = false,
    this.done = false,
    this.errorMessage,
  });

  static const ProvisionProgress initial = ProvisionProgress(activeStep: 0);

  final int activeStep;
  final bool failed;
  final bool done;
  final String? errorMessage;

  /// [previousStep] dùng khi `state == error` và mã lỗi không cho biết bước.
  factory ProvisionProgress.fromStatus(
    ProvisionStatus s, {
    int previousStep = 0,
  }) {
    switch (s.state) {
      case ProvisionState.idle:
      case ProvisionState.wifiConnecting:
        return const ProvisionProgress(activeStep: 0);
      case ProvisionState.wifiOk:
        return const ProvisionProgress(activeStep: 1);
      case ProvisionState.authOk:
      case ProvisionState.linking:
        return const ProvisionProgress(activeStep: 2);
      case ProvisionState.linked:
        return ProvisionProgress(
          activeStep: provisionStepLabels.length,
          done: true,
        );
      case ProvisionState.wifiFail:
        return ProvisionProgress(
          activeStep: 0,
          failed: true,
          errorMessage: provisionErrorMessage(s.err, state: s.state),
        );
      case ProvisionState.authFail:
        return ProvisionProgress(
          activeStep: 1,
          failed: true,
          errorMessage: provisionErrorMessage(s.err, state: s.state),
        );
      case ProvisionState.error:
        return ProvisionProgress(
          activeStep: _stepForError(s.err) ?? previousStep,
          failed: true,
          errorMessage: provisionErrorMessage(s.err, state: s.state),
        );
      case ProvisionState.unknown:
        return ProvisionProgress(activeStep: previousStep);
    }
  }

  static int? _stepForError(String err) {
    switch (err.trim().toLowerCase()) {
      case 'wrong_password':
      case 'no_ap':
      case 'timeout':
      case 'bad_json':
        return 0;
      case 'auth':
        return 1;
      case 'firestore':
      case 'no_owner':
        return 2;
      default:
        return null;
    }
  }
}
