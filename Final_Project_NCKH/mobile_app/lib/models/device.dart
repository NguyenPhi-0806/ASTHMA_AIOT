import '../core/parse.dart';
import 'asthma_event.dart';
import 'env_reading.dart';

/// Ngưỡng coi thiết bị là Online: lastSeen trong vòng 20 phút.
const Duration kOnlineWindow = Duration(minutes: 20);

/// `devices/{deviceUid}.lastEvent`
class LastEvent {
  const LastEvent({
    required this.type,
    required this.rawType,
    this.at,
    this.pWheeze,
  });

  final EventType type;
  final String rawType;
  final DateTime? at;
  final double? pWheeze;

  static LastEvent? fromMap(Map<String, dynamic>? m) {
    if (m == null || m.isEmpty) return null;
    return LastEvent(
      type: EventType.parse(m['type']),
      rawType: asString(m['type']) ?? '',
      at: asDateTime(m['at']),
      pWheeze: asDouble(m['pWheeze']),
    );
  }
}

/// `devices/{deviceUid}` — do thiết bị ghi, app chỉ đọc.
class DeviceStatus {
  const DeviceStatus({
    required this.id,
    required this.ownerUid,
    this.mac,
    this.name,
    this.fw,
    this.modelId,
    this.mode,
    this.lastSeen,
    this.rssi,
    this.lastEvent,
    this.env,
    this.battery,
  });

  final String id;
  final String ownerUid;
  final String? mac;
  final String? name;
  final String? fw;
  final String? modelId;
  final String? mode;
  final DateTime? lastSeen;
  final int? rssi;
  final LastEvent? lastEvent;

  /// Nhiệt độ / độ ẩm / áp suất / bụi PM2.5 mới nhất (gửi kèm heartbeat).
  final EnvReading? env;

  /// Pin khi thiết bị đang chạy bằng pin (firmware 3.4+). `null` = cắm USB /
  /// chưa có số đo.
  final BatteryInfo? battery;

  bool isOnline([DateTime? now]) {
    final seen = lastSeen;
    if (seen == null) return false;
    final diff = (now ?? DateTime.now()).difference(seen);
    return diff < kOnlineWindow;
  }

  factory DeviceStatus.fromMap(String id, Map<String, dynamic> m) {
    return DeviceStatus(
      id: id,
      ownerUid: asString(m['ownerUid']) ?? '',
      mac: asString(m['mac']),
      name: asString(m['name']),
      fw: asString(m['fw']),
      modelId: asString(m['modelId']),
      mode: asString(m['mode']),
      lastSeen: asDateTime(m['lastSeen']),
      rssi: asInt(m['rssi']),
      lastEvent: LastEvent.fromMap(asMap(m['lastEvent'])),
      env: EnvReading.fromMap(asMap(m['env'])),
      battery: BatteryInfo.fromMap(asMap(m['battery'])),
    );
  }
}

/// `users/{uid}/devices/{deviceUid}` — app ghi khi liên kết thành công.
class LinkedDevice {
  const LinkedDevice({
    required this.id,
    required this.name,
    this.mac,
    this.linkedAt,
  });

  final String id;
  final String name;
  final String? mac;
  final DateTime? linkedAt;

  factory LinkedDevice.fromMap(String id, Map<String, dynamic> m) {
    return LinkedDevice(
      id: id,
      name: asString(m['name']) ?? 'Thiết bị',
      mac: asString(m['mac']),
      linkedAt: asDateTime(m['linkedAt']),
    );
  }

  /// Không gồm `linkedAt` (service thêm serverTimestamp).
  Map<String, dynamic> toMap() => {'name': name, 'mac': mac ?? ''};
}

/// Hiển thị chế độ thiết bị bằng tiếng Việt.
String deviceModeLabel(String? mode) {
  if (mode == null || mode.isEmpty) return '—';
  switch (mode.toUpperCase()) {
    case 'MONITOR':
      return 'Theo dõi liên tục';
    case 'CHECK':
      return 'Kiểm tra nhanh';
    case 'SLEEP':
      return 'Ngủ';
    case 'IDLE':
      return 'Chờ';
    case 'PROVISION':
    case 'PROVISIONING':
    case 'BLE':
      return 'Kết nối app';
    default:
      return mode;
  }
}
