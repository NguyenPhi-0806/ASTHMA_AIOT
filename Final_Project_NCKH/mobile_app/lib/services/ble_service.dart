import 'dart:async';

import 'package:flutter/foundation.dart';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'package:permission_handler/permission_handler.dart';

import '../core/ble_protocol.dart';
import 'platform_info.dart';

/// Lỗi BLE đã có thông báo tiếng Việt.
class BleFailure implements Exception {
  const BleFailure(this.message, {this.needsSettings = false});
  final String message;

  /// Người dùng cần mở Cài đặt ứng dụng để cấp quyền thủ công.
  final bool needsSettings;
  @override
  String toString() => message;
}

/// Quyền & quét thiết bị `ASTHMA-XXXX`.
abstract final class BleScanner {
  static final Guid serviceGuid = Guid(BleUuids.service);

  /// Xin quyền Bluetooth (Android 12+: SCAN/CONNECT; Android ≤ 11: vị trí)
  /// và bật Bluetooth. Ném [BleFailure] nếu không thành công.
  static Future<void> ensureReady() async {
    if (!await FlutterBluePlus.isSupported) {
      throw const BleFailure('Điện thoại không hỗ trợ Bluetooth Low Energy.');
    }

    final sdk = await PlatformInfo.androidSdkInt();
    final List<Permission> perms;
    if (defaultTargetPlatform == TargetPlatform.android) {
      perms = sdk >= 31
          ? [Permission.bluetoothScan, Permission.bluetoothConnect]
          : [Permission.locationWhenInUse];
    } else {
      perms = [Permission.bluetooth];
    }
    final res = await perms.request();
    final denied = res.entries.where((e) => !e.value.isGranted).toList();
    if (denied.isNotEmpty) {
      final permanently = denied.any((e) => e.value.isPermanentlyDenied);
      final what = sdk >= 31 || defaultTargetPlatform != TargetPlatform.android
          ? 'Thiết bị lân cận (Bluetooth)'
          : 'Vị trí (bắt buộc để quét Bluetooth trên Android 11 trở xuống)';
      throw BleFailure(
        permanently
            ? 'Bạn đã từ chối quyền $what. Hãy mở Cài đặt ứng dụng để cấp quyền.'
            : 'Cần cấp quyền $what để tìm thiết bị.',
        needsSettings: permanently,
      );
    }

    var state = await FlutterBluePlus.adapterState
        .where((s) => s != BluetoothAdapterState.unknown)
        .first
        .timeout(
          const Duration(seconds: 3),
          onTimeout: () => FlutterBluePlus.adapterStateNow,
        );
    if (state != BluetoothAdapterState.on &&
        defaultTargetPlatform == TargetPlatform.android) {
      try {
        await FlutterBluePlus.turnOn();
        state = BluetoothAdapterState.on;
      } catch (_) {}
    }
    if (state != BluetoothAdapterState.on) {
      throw const BleFailure('Vui lòng bật Bluetooth trên điện thoại.');
    }
  }

  /// Quét theo service UUID, chỉ giữ thiết bị có tên bắt đầu `ASTHMA-`.
  static Future<void> startScan({
    Duration timeout = const Duration(seconds: 15),
  }) async {
    try {
      await FlutterBluePlus.stopScan();
      await FlutterBluePlus.startScan(
        withServices: [serviceGuid],
        timeout: timeout,
        androidUsesFineLocation: false,
      );
    } on FlutterBluePlusException catch (e) {
      final d = (e.description ?? '').toLowerCase();
      if (d.contains('location')) {
        throw const BleFailure(
          'Hãy bật Vị trí (GPS) trên điện thoại để quét Bluetooth '
          '(yêu cầu của Android 11 trở xuống).',
        );
      }
      throw BleFailure('Không quét được Bluetooth: ${e.description ?? e}');
    }
  }

  static Future<void> stopScan() async {
    try {
      await FlutterBluePlus.stopScan();
    } catch (_) {}
  }

  static String nameOf(ScanResult r) {
    final adv = r.advertisementData.advName;
    return adv.isNotEmpty ? adv : r.device.platformName;
  }

  static bool isAsthmaDevice(ScanResult r) =>
      nameOf(r).startsWith(BleUuids.namePrefix);

  static Stream<List<ScanResult>> get results => FlutterBluePlus.scanResults
      .map((list) => list.where(isAsthmaDevice).toList());

  static Stream<bool> get isScanning => FlutterBluePlus.isScanning;
}

/// Phiên kết nối provisioning tới một thiết bị.
class BleProvisioningClient {
  BleProvisioningClient(this.device);

  final BluetoothDevice device;
  BluetoothCharacteristic? _info;
  BluetoothCharacteristic? _config;
  BluetoothCharacteristic? _status;

  bool get isConnected => device.isConnected;

  Stream<BluetoothConnectionState> get connectionState =>
      device.connectionState;

  /// Kết nối, yêu cầu MTU 247, tìm service và đọc INFO.
  Future<DeviceInfo> connectAndReadInfo() async {
    try {
      if (!device.isConnected) {
        await device.connect(
          license: License.nonprofit,
          timeout: const Duration(seconds: 15),
          mtu: null,
        );
      }
      if (defaultTargetPlatform == TargetPlatform.android) {
        try {
          await device.requestMtu(BleUuids.requestedMtu);
        } catch (e) {
          debugPrint('requestMtu failed: $e');
        }
      }
      final services = await device.discoverServices();
      final svc = services
          .where((s) => s.uuid == BleScanner.serviceGuid)
          .firstOrNull;
      if (svc == null) {
        throw const BleFailure(
          'Thiết bị không có dịch vụ cấu hình. Hãy giữ nút SLEEP 3 giây để '
          'vào chế độ KET NOI APP rồi thử lại.',
        );
      }
      BluetoothCharacteristic? find(String uuid) => svc.characteristics
          .where((c) => c.uuid == Guid(uuid))
          .firstOrNull;
      _info = find(BleUuids.info);
      _config = find(BleUuids.config);
      _status = find(BleUuids.status);
      if (_info == null || _config == null || _status == null) {
        throw const BleFailure(
          'Firmware thiết bị không khớp phiên bản ứng dụng (thiếu '
          'characteristic). Hãy cập nhật firmware.',
        );
      }
      final bytes = await _info!.read();
      try {
        return DeviceInfo.decode(bytes);
      } on FormatException {
        throw const BleFailure('Không đọc được thông tin thiết bị (INFO).');
      }
    } on BleFailure {
      rethrow;
    } on FlutterBluePlusException catch (e) {
      throw BleFailure(
        'Không kết nối được thiết bị: ${e.description ?? e.code}',
      );
    } on TimeoutException {
      throw const BleFailure(
        'Hết thời gian kết nối. Hãy đặt điện thoại gần thiết bị và thử lại.',
      );
    }
  }

  /// Bật notify STATUS và trả về luồng trạng thái đã giải mã.
  /// Luồng cũng phát khi gọi [readStatus].
  Future<Stream<ProvisionStatus>> subscribeStatus() async {
    final ch = _requireStatus();
    final stream = ch.onValueReceived
        .map(ProvisionStatus.tryDecode)
        .where((s) => s != null)
        .cast<ProvisionStatus>();
    await ch.setNotifyValue(true);
    return stream;
  }

  Future<ProvisionStatus?> readStatus() async {
    final bytes = await _requireStatus().read();
    return ProvisionStatus.tryDecode(bytes);
  }

  /// Ghi CONFIG (write with response, cho phép long write).
  Future<void> writeConfig(ProvisionConfig config) async {
    final ch = _config;
    if (ch == null) throw const BleFailure('Chưa kết nối thiết bị.');
    final List<int> bytes;
    try {
      bytes = config.encode();
    } on FormatException catch (e) {
      throw BleFailure(e.message);
    }
    try {
      await ch.write(bytes, withoutResponse: false, allowLongWrite: true);
    } on FlutterBluePlusException catch (e) {
      throw BleFailure(
        'Không gửi được cấu hình tới thiết bị: ${e.description ?? e.code}',
      );
    }
  }

  BluetoothCharacteristic _requireStatus() {
    final ch = _status;
    if (ch == null) throw const BleFailure('Chưa kết nối thiết bị.');
    return ch;
  }

  Future<void> disconnect() async {
    try {
      await device.disconnect();
    } catch (_) {}
  }
}
