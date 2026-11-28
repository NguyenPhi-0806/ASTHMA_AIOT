import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';

/// Thông tin nền tảng lấy qua MethodChannel (xem MainActivity.kt).
abstract final class PlatformInfo {
  static const MethodChannel _ch = MethodChannel('vn.asthmaaiot/platform');
  static int? _sdkInt;

  /// Android API level (vd. 30 = Android 11, 31 = Android 12). 0 nếu không
  /// phải Android hoặc không đọc được.
  static Future<int> androidSdkInt() async {
    if (defaultTargetPlatform != TargetPlatform.android) return 0;
    if (_sdkInt != null) return _sdkInt!;
    try {
      _sdkInt = await _ch.invokeMethod<int>('sdkInt') ?? 0;
    } catch (_) {
      _sdkInt = 0;
    }
    return _sdkInt!;
  }
}
