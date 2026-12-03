// firebase_messaging 17 đánh dấu getToken()/onTokenRefresh là deprecated để
// chuyển sang register()/onRegistered (trả về Firebase Installation ID cho
// "direct-send"). Hợp đồng backend hiện tại lưu FCM *registration token* vào
// `users/{uid}/fcmTokens/{token}` và Cloud Function gửi bằng Admin SDK
// `send({token})`, nên vẫn dùng API token cổ điển (vẫn hoạt động).
// ignore_for_file: deprecated_member_use

import 'dart:async';
import 'dart:convert';

import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_local_notifications/flutter_local_notifications.dart';

import '../core/realtime_alert.dart';
import '../firebase_options.dart';
import '../models/asthma_event.dart';
import '../ui/event_style.dart';
import 'firestore_service.dart';

/// Kênh thông báo Android dùng cho cảnh báo (trùng với Cloud Function và
/// `default_notification_channel_id` trong AndroidManifest).
const AndroidNotificationChannel kAlertChannel = AndroidNotificationChannel(
  'asthma_alerts',
  'Cảnh báo hen suyễn',
  description: 'Thông báo khi thiết bị phát hiện khò khè / bất thường',
  importance: Importance.high,
);

/// Kênh riêng cho báo cáo môi trường định kỳ (ít gây phiền hơn cảnh báo),
/// trùng `REPORT_CHANNEL_ID` của Cloud Function.
const AndroidNotificationChannel kReportChannel = AndroidNotificationChannel(
  'env_reports',
  'Báo cáo môi trường',
  description: 'Nhiệt độ, độ ẩm, bụi mịn trong phòng theo định kỳ',
  importance: Importance.defaultImportance,
);

AndroidNotificationChannel _channelFor(EventType t) =>
    t == EventType.envReport ? kReportChannel : kAlertChannel;

/// Dữ liệu điều hướng trong data payload FCM: {deviceId, eventId, type}.
class PushTarget {
  const PushTarget(this.deviceId, this.eventId, this.type);
  final String deviceId;
  final String eventId;
  final String type;

  static PushTarget? fromData(Map<String, dynamic> data) {
    final d = data['deviceId']?.toString() ?? '';
    final e = data['eventId']?.toString() ?? '';
    if (d.isEmpty || e.isEmpty) return null;
    return PushTarget(d, e, data['type']?.toString() ?? '');
  }

  static PushTarget? fromPayload(String? payload) {
    if (payload == null || payload.isEmpty) return null;
    try {
      final obj = jsonDecode(payload);
      if (obj is Map) return fromData(Map<String, dynamic>.from(obj));
    } catch (_) {}
    return null;
  }
}

final FlutterLocalNotificationsPlugin _local =
    FlutterLocalNotificationsPlugin();

Future<void> _initLocal({DidReceiveNotificationResponseCallback? onTap}) async {
  await _local.initialize(
    settings: const InitializationSettings(
      android: AndroidInitializationSettings('@mipmap/ic_launcher'),
      iOS: DarwinInitializationSettings(
        requestAlertPermission: false,
        requestBadgePermission: false,
        requestSoundPermission: false,
      ),
    ),
    onDidReceiveNotificationResponse: onTap,
  );
  final android = _local
      .resolvePlatformSpecificImplementation<
        AndroidFlutterLocalNotificationsPlugin
      >();
  await android?.createNotificationChannel(kAlertChannel);
  await android?.createNotificationChannel(kReportChannel);
}

Future<void> _showLocal(RemoteMessage m) async {
  final type = EventType.parse(m.data['type']);
  final title =
      m.notification?.title ??
      (type == EventType.unknown
          ? 'Asthma AIoT'
          : 'Cảnh báo: ${eventTypeLabel(type)}');
  final body =
      m.notification?.body ??
      m.data['body']?.toString() ??
      'Thiết bị vừa ghi nhận một sự kiện cần chú ý. Chạm để xem chi tiết.';
  final target = PushTarget.fromData(m.data);
  await _local.show(
    // Cùng ID với thông báo realtime của cùng sự kiện -> không hiện 2 lần.
    id: target != null
        ? notificationIdFor(target.deviceId, target.eventId)
        : (m.messageId?.hashCode ??
              DateTime.now().millisecondsSinceEpoch ~/ 1000),
    title: title,
    body: body,
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        _channelFor(type).id,
        _channelFor(type).name,
        channelDescription: _channelFor(type).description,
        importance: _channelFor(type).importance,
        priority: type == EventType.envReport
            ? Priority.defaultPriority
            : Priority.high,
        color: eventTypeColor(type),
        styleInformation: BigTextStyleInformation(body),
      ),
    ),
    payload: jsonEncode(m.data),
  );
}

/// Thông báo cục bộ cho một sự kiện mới nhận qua Firestore realtime
/// (dùng bởi RealtimeAlertService, không cần FCM / Cloud Function).
Future<void> showEventNotification(AsthmaEvent e, LocalAlert alert) async {
  await _local.show(
    id: notificationIdFor(e.deviceId, e.id),
    title: alert.title,
    body: alert.body,
    notificationDetails: NotificationDetails(
      android: AndroidNotificationDetails(
        _channelFor(e.type).id,
        _channelFor(e.type).name,
        channelDescription: _channelFor(e.type).description,
        importance: alert.urgent
            ? Importance.high
            : Importance.defaultImportance,
        priority: alert.urgent ? Priority.high : Priority.defaultPriority,
        color: eventTypeColor(e.type),
        styleInformation: BigTextStyleInformation(alert.body),
      ),
    ),
    payload: jsonEncode({
      'deviceId': e.deviceId,
      'eventId': e.id,
      'type': e.rawType,
    }),
  );
}

/// Handler FCM khi app ở nền / bị đóng. Tin có `notification` đã được hệ
/// thống hiển thị; chỉ tự hiển thị tin data-only.
@pragma('vm:entry-point')
Future<void> firebaseMessagingBackgroundHandler(RemoteMessage message) async {
  if (message.notification != null) return;
  await Firebase.initializeApp(options: DefaultFirebaseOptions.currentPlatform);
  await _initLocal();
  await _showLocal(message);
}

/// FCM + thông báo cục bộ. Gọi [initialize] một lần khi khởi động app,
/// [register] khi người dùng đăng nhập và [unregister] trước khi đăng xuất.
class PushService {
  PushService(this._db);

  final FirestoreService _db;
  final FirebaseMessaging _fcm = FirebaseMessaging.instance;

  /// Được gán bởi app để mở màn hình chi tiết sự kiện.
  void Function(PushTarget target)? onOpenTarget;

  final List<StreamSubscription<dynamic>> _subs = [];
  StreamSubscription<String>? _refreshSub;
  String? _uid;
  String? _token;
  bool _launchHandled = false;

  String get _platform =>
      defaultTargetPlatform == TargetPlatform.iOS ? 'ios' : 'android';

  Future<void> initialize() async {
    await _initLocal(
      onTap: (resp) {
        final t = PushTarget.fromPayload(resp.payload);
        if (t != null) _open(t);
      },
    );
    // Tin nhắn khi app đang mở: hiển thị qua flutter_local_notifications.
    _subs.add(FirebaseMessaging.onMessage.listen(_showLocal));
    // Chạm vào thông báo hệ thống khi app ở nền.
    _subs.add(
      FirebaseMessaging.onMessageOpenedApp.listen((m) {
        final t = PushTarget.fromData(m.data);
        if (t != null) _open(t);
      }),
    );
  }

  void _open(PushTarget t) {
    final cb = onOpenTarget;
    if (cb != null) cb(t);
  }

  /// Xin quyền POST_NOTIFICATIONS, lưu token vào
  /// `users/{uid}/fcmTokens/{token}`, theo dõi onTokenRefresh.
  Future<void> register(String uid) async {
    _uid = uid;
    await _handleLaunchTap();
    try {
      await _fcm.requestPermission(alert: true, badge: true, sound: true);
      final token = await _fcm.getToken();
      if (token != null && _uid == uid) {
        _token = token;
        await _db.saveFcmToken(uid, token, _platform);
      }
    } catch (e) {
      debugPrint('FCM register failed: $e');
    }
    _refreshSub ??= _fcm.onTokenRefresh.listen((t) async {
      final u = _uid;
      if (u == null) return;
      final old = _token;
      _token = t;
      try {
        await _db.saveFcmToken(u, t, _platform);
        if (old != null && old != t) await _db.deleteFcmToken(u, old);
      } catch (e) {
        debugPrint('FCM token refresh save failed: $e');
      }
    });
  }

  /// Xoá token của máy này khỏi tài khoản (gọi trước khi signOut).
  Future<void> unregister() async {
    final uid = _uid;
    var token = _token;
    if (token == null) {
      try {
        token = await _fcm.getToken();
      } catch (_) {}
    }
    _uid = null;
    _token = null;
    if (uid != null && token != null) {
      try {
        await _db.deleteFcmToken(uid, token);
      } catch (e) {
        debugPrint('FCM token delete failed: $e');
      }
    }
  }

  /// App được mở từ thông báo khi đang bị đóng hoàn toàn.
  Future<void> _handleLaunchTap() async {
    if (_launchHandled) return;
    _launchHandled = true;
    try {
      final initial = await _fcm.getInitialMessage();
      final t = initial == null ? null : PushTarget.fromData(initial.data);
      if (t != null) {
        _open(t);
        return;
      }
      final details = await _local.getNotificationAppLaunchDetails();
      if (details?.didNotificationLaunchApp ?? false) {
        final lt = PushTarget.fromPayload(
          details!.notificationResponse?.payload,
        );
        if (lt != null) _open(lt);
      }
    } catch (e) {
      debugPrint('Launch notification check failed: $e');
    }
  }

  void dispose() {
    for (final s in _subs) {
      s.cancel();
    }
    _subs.clear();
    _refreshSub?.cancel();
    _refreshSub = null;
  }
}
