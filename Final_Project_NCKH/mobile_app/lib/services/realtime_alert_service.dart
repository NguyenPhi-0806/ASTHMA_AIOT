import 'dart:async';

import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:flutter/foundation.dart';

import '../core/realtime_alert.dart';
import '../models/asthma_event.dart';
import 'firestore_service.dart';

/// Hiển thị một thông báo cục bộ cho sự kiện (được [PushService] cung cấp).
typedef ShowEventNotification =
    Future<void> Function(AsthmaEvent event, LocalAlert alert);

/// Nghe Firestore realtime các sự kiện mới của tài khoản và tự hiển thị thông
/// báo cục bộ — KHÔNG cần Cloud Function / gói Blaze.
///
/// Giới hạn: chỉ chạy khi tiến trình app còn sống (đang mở hoặc ở nền chưa bị
/// hệ thống đóng). Muốn nhận khi app đã bị tắt hẳn thì cần FCM từ server.
class RealtimeAlertService {
  RealtimeAlertService(this._db, this._show);

  final FirestoreService _db;
  final ShowEventNotification _show;

  String? _uid;
  StreamSubscription<dynamic>? _eventsSub;
  StreamSubscription<dynamic>? _devicesSub;
  StreamSubscription<dynamic>? _profileSub;

  /// deviceId -> tên do người dùng đặt (chỉ thiết bị đã liên kết).
  final Map<String, String> _deviceNames = {};
  bool _notifyEnabled = true;
  bool _primed = false;
  final Set<String> _seen = {};

  void start(String uid) {
    if (_uid == uid) return;
    stop();
    _uid = uid;
    _devicesSub = _db.linkedDevices(uid).listen((list) {
      _deviceNames
        ..clear()
        ..addEntries(list.map((d) => MapEntry(d.id, d.name)));
    }, onError: (Object e) => debugPrint('RealtimeAlert devices: $e'));
    _profileSub = _db
        .profile(uid)
        .listen(
          (p) => _notifyEnabled = p?.notifyEnabled ?? true,
          onError: (Object e) => debugPrint('RealtimeAlert profile: $e'),
        );
    _eventsSub = _db
        .recentEventsQuery(uid)
        .snapshots()
        .listen(
          _onSnapshot,
          onError: (Object e) => debugPrint('RealtimeAlert events: $e'),
        );
  }

  void stop() {
    _eventsSub?.cancel();
    _devicesSub?.cancel();
    _profileSub?.cancel();
    _eventsSub = _devicesSub = _profileSub = null;
    _uid = null;
    _primed = false;
    _seen.clear();
    _deviceNames.clear();
    _notifyEnabled = true;
  }

  void _onSnapshot(QuerySnapshot<Map<String, dynamic>> snap) {
    // Lần đầu: chỉ ghi nhận lịch sử hiện có, không báo lại.
    if (!_primed) {
      for (final d in snap.docs) {
        _seen.add(d.reference.path);
      }
      _primed = true;
      return;
    }
    for (final ch in snap.docChanges) {
      if (ch.type != DocumentChangeType.added) continue;
      final doc = ch.doc;
      if (!_seen.add(doc.reference.path)) continue;
      if (_seen.length > 500) _seen.remove(_seen.first);

      final data = doc.data();
      if (data == null || !_notifyEnabled) continue;
      final deviceId = doc.reference.parent.parent?.id ?? '';
      // Chỉ báo cho thiết bị người dùng đã xác nhận (users/{uid}/devices).
      if (!_deviceNames.containsKey(deviceId)) continue;

      final event = AsthmaEvent.fromMap(doc.id, deviceId, data);
      if (!isFreshEvent(event.createdAt, DateTime.now())) continue;
      final alert = buildLocalAlert(event, deviceName: _deviceNames[deviceId]);
      if (alert == null) continue;
      unawaited(
        _show(
          event,
          alert,
        ).catchError((Object e) => debugPrint('RealtimeAlert show: $e')),
      );
    }
  }
}
