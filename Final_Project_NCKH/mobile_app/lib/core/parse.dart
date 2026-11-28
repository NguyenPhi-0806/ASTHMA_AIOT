// Hàm chuyển đổi kiểu "chịu lỗi" cho dữ liệu Firestore do thiết bị ghi
// (thiết bị có thể ghi số nguyên/thực/chuỗi hoặc Timestamp).

import 'package:cloud_firestore/cloud_firestore.dart' show Timestamp;

double? asDouble(Object? v) {
  if (v is num) return v.toDouble();
  if (v is String) return double.tryParse(v.trim());
  return null;
}

int? asInt(Object? v) {
  if (v is int) return v;
  if (v is num) return v.round();
  if (v is String) {
    final s = v.trim();
    return int.tryParse(s) ?? double.tryParse(s)?.round();
  }
  return null;
}

String? asString(Object? v) {
  if (v == null) return null;
  final s = v.toString();
  return s.isEmpty ? null : s;
}

bool asBool(Object? v) {
  if (v is bool) return v;
  if (v is num) return v != 0;
  if (v is String) {
    final s = v.trim().toLowerCase();
    return s == 'true' || s == '1' || s == 'yes';
  }
  return false;
}

/// Hỗ trợ Timestamp, DateTime, epoch giây/mili-giây (int/double), chuỗi ISO-8601.
DateTime? asDateTime(Object? v) {
  if (v == null) return null;
  if (v is Timestamp) return v.toDate();
  if (v is DateTime) return v;
  if (v is num) {
    // > 1e12 => mili-giây, ngược lại là giây.
    final ms = v.abs() > 1e12 ? v.toInt() : (v * 1000).toInt();
    return DateTime.fromMillisecondsSinceEpoch(ms);
  }
  if (v is String) {
    final n = num.tryParse(v.trim());
    if (n != null) return asDateTime(n);
    return DateTime.tryParse(v.trim())?.toLocal();
  }
  if (v is Map) {
    // Dạng {"seconds": .., "nanoseconds": ..} hoặc {"_seconds": ..}.
    final s = asInt(v['seconds'] ?? v['_seconds']);
    if (s != null) return DateTime.fromMillisecondsSinceEpoch(s * 1000);
  }
  return null;
}

Map<String, dynamic>? asMap(Object? v) {
  if (v is Map<String, dynamic>) return v;
  if (v is Map) return Map<String, dynamic>.from(v);
  return null;
}
