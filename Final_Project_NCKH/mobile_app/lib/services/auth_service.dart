import 'dart:async';

import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/foundation.dart';

import '../models/user_profile.dart';
import 'firestore_service.dart';

/// Lỗi xác thực đã dịch sang tiếng Việt.
class AuthFailure implements Exception {
  const AuthFailure(this.message);
  final String message;
  @override
  String toString() => message;
}

/// Trạng thái đăng nhập (Firebase Auth email/password) cho router & UI.
class AuthService extends ChangeNotifier {
  AuthService(this._auth, this._db) {
    _sub = _auth.authStateChanges().listen((u) {
      _user = u;
      _initialized = true;
      notifyListeners();
    });
  }

  final FirebaseAuth _auth;
  final FirestoreService _db;
  late final StreamSubscription<User?> _sub;

  User? _user;
  bool _initialized = false;

  /// `false` cho đến khi Firebase khôi phục xong phiên đăng nhập.
  bool get initialized => _initialized;
  User? get user => _user;
  String? get uid => _user?.uid;
  bool get isLoggedIn => _user != null;

  Future<void> signIn(String email, String password) async {
    try {
      await _auth.signInWithEmailAndPassword(
        email: email.trim(),
        password: password,
      );
    } on FirebaseAuthException catch (e) {
      throw AuthFailure(authErrorMessage(e.code));
    }
  }

  /// Tạo tài khoản + tài liệu `users/{uid}`.
  Future<void> register({
    required String email,
    required String password,
    required String displayName,
    String? phone,
    int? birthYear,
    String? emergencyContact,
  }) async {
    final UserCredential cred;
    try {
      cred = await _auth.createUserWithEmailAndPassword(
        email: email.trim(),
        password: password,
      );
    } on FirebaseAuthException catch (e) {
      throw AuthFailure(authErrorMessage(e.code));
    }
    final user = cred.user!;
    try {
      await user.updateDisplayName(displayName.trim());
    } catch (e) {
      debugPrint('updateDisplayName failed: $e');
    }
    try {
      await _db.createProfile(
        UserProfile(
          uid: user.uid,
          displayName: displayName.trim(),
          email: email.trim(),
          phone: _nullIfEmpty(phone),
          birthYear: birthYear,
          emergencyContact: _nullIfEmpty(emergencyContact),
          notifyEnabled: true,
        ),
      );
    } catch (e) {
      throw AuthFailure(
        'Đã tạo tài khoản nhưng chưa lưu được hồ sơ: $e. '
        'Bạn có thể cập nhật lại trong mục Cài đặt.',
      );
    }
  }

  Future<void> sendPasswordReset(String email) async {
    try {
      await _auth.sendPasswordResetEmail(email: email.trim());
    } on FirebaseAuthException catch (e) {
      throw AuthFailure(authErrorMessage(e.code));
    }
  }

  Future<void> updateDisplayName(String name) async {
    await _user?.updateDisplayName(name);
  }

  Future<void> signOut() => _auth.signOut();

  @override
  void dispose() {
    _sub.cancel();
    super.dispose();
  }

  static String? _nullIfEmpty(String? s) {
    final t = s?.trim();
    return (t == null || t.isEmpty) ? null : t;
  }
}

String authErrorMessage(String code) {
  switch (code) {
    case 'invalid-email':
      return 'Email không hợp lệ.';
    case 'user-disabled':
      return 'Tài khoản đã bị vô hiệu hoá.';
    case 'user-not-found':
    case 'wrong-password':
    case 'invalid-credential':
    case 'INVALID_LOGIN_CREDENTIALS':
      return 'Email hoặc mật khẩu không đúng.';
    case 'email-already-in-use':
      return 'Email này đã được đăng ký.';
    case 'weak-password':
      return 'Mật khẩu quá yếu (tối thiểu 6 ký tự).';
    case 'too-many-requests':
      return 'Bạn thử quá nhiều lần. Vui lòng đợi một lúc rồi thử lại.';
    case 'network-request-failed':
      return 'Không có kết nối mạng.';
    case 'operation-not-allowed':
      return 'Phương thức đăng nhập email/mật khẩu chưa được bật trên Firebase.';
    case 'missing-email':
      return 'Vui lòng nhập email.';
    default:
      return 'Lỗi xác thực ($code).';
  }
}
