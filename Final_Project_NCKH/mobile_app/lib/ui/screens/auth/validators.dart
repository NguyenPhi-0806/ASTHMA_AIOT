final RegExp _emailRe = RegExp(r'^[^\s@]+@[^\s@]+\.[^\s@]+$');
final RegExp _phoneRe = RegExp(r'^\+?[0-9 .-]{8,15}$');

String? validateEmail(String? v) {
  final s = v?.trim() ?? '';
  if (s.isEmpty) return 'Vui lòng nhập email';
  if (!_emailRe.hasMatch(s)) return 'Email không hợp lệ';
  return null;
}

String? validateNewPassword(String? v) {
  if (v == null || v.isEmpty) return 'Vui lòng nhập mật khẩu';
  if (v.length < 6) return 'Mật khẩu tối thiểu 6 ký tự';
  return null;
}

String? validateRequiredName(String? v) {
  final s = v?.trim() ?? '';
  if (s.isEmpty) return 'Vui lòng nhập họ tên';
  if (s.length > 60) return 'Họ tên tối đa 60 ký tự';
  return null;
}

String? validateOptionalPhone(String? v) {
  final s = v?.trim() ?? '';
  if (s.isEmpty) return null;
  if (!_phoneRe.hasMatch(s)) return 'Số điện thoại không hợp lệ';
  return null;
}

String? validateOptionalBirthYear(String? v) {
  final s = v?.trim() ?? '';
  if (s.isEmpty) return null;
  final y = int.tryParse(s);
  final now = DateTime.now().year;
  if (y == null || y < 1900 || y > now) {
    return 'Năm sinh phải từ 1900 đến $now';
  }
  return null;
}

int? parseBirthYear(String? v) => int.tryParse(v?.trim() ?? '');
