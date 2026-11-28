import '../core/parse.dart';

/// `users/{uid}`
class UserProfile {
  const UserProfile({
    required this.uid,
    required this.displayName,
    required this.email,
    this.phone,
    this.birthYear,
    this.emergencyContact,
    this.notifyEnabled = true,
    this.createdAt,
  });

  final String uid;
  final String displayName;
  final String email;
  final String? phone;
  final int? birthYear;
  final String? emergencyContact;
  final bool notifyEnabled;
  final DateTime? createdAt;

  factory UserProfile.fromMap(String uid, Map<String, dynamic> m) {
    return UserProfile(
      uid: uid,
      displayName: asString(m['displayName']) ?? '',
      email: asString(m['email']) ?? '',
      phone: asString(m['phone']),
      birthYear: asInt(m['birthYear']),
      emergencyContact: asString(m['emergencyContact']),
      // Mặc định bật nếu thiếu trường.
      notifyEnabled: m['notifyEnabled'] == null
          ? true
          : asBool(m['notifyEnabled']),
      createdAt: asDateTime(m['createdAt']),
    );
  }

  /// Dữ liệu tạo mới khi đăng ký (service thêm `createdAt: serverTimestamp`).
  Map<String, dynamic> toCreateMap() => {
    'displayName': displayName,
    'email': email,
    'phone': phone,
    'birthYear': birthYear,
    'emergencyContact': emergencyContact,
    'notifyEnabled': notifyEnabled,
  };

  /// Các trường người dùng được sửa trong màn hình hồ sơ.
  Map<String, dynamic> toEditableMap() => {
    'displayName': displayName,
    'phone': phone,
    'birthYear': birthYear,
    'emergencyContact': emergencyContact,
  };
}
