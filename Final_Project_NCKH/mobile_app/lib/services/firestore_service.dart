import 'package:cloud_firestore/cloud_firestore.dart';

import '../models/asthma_event.dart';
import '../models/device.dart';
import '../models/user_profile.dart';

/// Truy cập Firestore theo đúng hợp đồng dữ liệu:
/// - `users/{uid}` (+ `devices`, `fcmTokens`)  — app ghi.
/// - `devices/{deviceUid}` (+ `events`)         — thiết bị ghi, app chỉ đọc.
class FirestoreService {
  FirestoreService(this._db);

  final FirebaseFirestore _db;

  DocumentReference<Map<String, dynamic>> _user(String uid) =>
      _db.collection('users').doc(uid);

  CollectionReference<Map<String, dynamic>> _userDevices(String uid) =>
      _user(uid).collection('devices');

  DocumentReference<Map<String, dynamic>> _device(String deviceUid) =>
      _db.collection('devices').doc(deviceUid);

  // ---------------------------------------------------------------- users --

  Future<void> createProfile(UserProfile p) => _user(
    p.uid,
  ).set({...p.toCreateMap(), 'createdAt': FieldValue.serverTimestamp()});

  Stream<UserProfile?> profile(String uid) => _user(uid).snapshots().map(
    (s) => s.exists ? UserProfile.fromMap(uid, s.data()!) : null,
  );

  Future<void> updateProfile(String uid, Map<String, dynamic> fields) =>
      _user(uid).set(fields, SetOptions(merge: true));

  Future<void> setNotifyEnabled(String uid, bool enabled) =>
      _user(uid).set({'notifyEnabled': enabled}, SetOptions(merge: true));

  Future<void> saveFcmToken(String uid, String token, String platform) =>
      _user(uid).collection('fcmTokens').doc(token).set({
        'platform': platform,
        'updatedAt': FieldValue.serverTimestamp(),
      });

  Future<void> deleteFcmToken(String uid, String token) =>
      _user(uid).collection('fcmTokens').doc(token).delete();

  // ------------------------------------------------------- linked devices --

  /// Sắp xếp phía client (doc vừa ghi có `linkedAt` đang chờ serverTimestamp).
  Stream<List<LinkedDevice>> linkedDevices(String uid) =>
      _userDevices(uid).snapshots().map((q) {
        final list = q.docs
            .map((d) => LinkedDevice.fromMap(d.id, d.data()))
            .toList();
        final far = DateTime(9999);
        list.sort((a, b) => (a.linkedAt ?? far).compareTo(b.linkedAt ?? far));
        return list;
      });

  Stream<LinkedDevice?> linkedDevice(String uid, String deviceUid) =>
      _userDevices(uid)
          .doc(deviceUid)
          .snapshots()
          .map((s) => s.exists ? LinkedDevice.fromMap(s.id, s.data()!) : null);

  Future<void> linkDevice({
    required String uid,
    required String deviceUid,
    required String name,
    required String mac,
  }) => _userDevices(uid).doc(deviceUid).set({
    'name': name,
    'mac': mac,
    'linkedAt': FieldValue.serverTimestamp(),
  });

  Future<void> renameDevice(String uid, String deviceUid, String name) =>
      _userDevices(uid).doc(deviceUid).update({'name': name});

  Future<void> removeDevice(String uid, String deviceUid) =>
      _userDevices(uid).doc(deviceUid).delete();

  // --------------------------------------------------- device-written data --

  Stream<DeviceStatus?> deviceStatus(String deviceUid) => _device(deviceUid)
      .snapshots()
      .map((s) => s.exists ? DeviceStatus.fromMap(s.id, s.data()!) : null);

  /// Timeline của một thiết bị (cần index: events ownerUid ASC, createdAt DESC).
  Stream<List<AsthmaEvent>> deviceEvents(
    String uid,
    String deviceUid, {
    int limit = 50,
  }) => _device(deviceUid)
      .collection('events')
      .where('ownerUid', isEqualTo: uid)
      .orderBy('createdAt', descending: true)
      .limit(limit)
      .snapshots()
      .map(
        (q) => q.docs
            .map((d) => AsthmaEvent.fromMap(d.id, deviceUid, d.data()))
            .toList(),
      );

  /// Sự kiện mới nhất của tài khoản trên mọi thiết bị, để nghe realtime và
  /// tự hiển thị thông báo (index collection group: ownerUid ASC, createdAt DESC).
  Query<Map<String, dynamic>> recentEventsQuery(String uid, {int limit = 20}) =>
      _db
          .collectionGroup('events')
          .where('ownerUid', isEqualTo: uid)
          .orderBy('createdAt', descending: true)
          .limit(limit);

  /// Cảnh báo trên mọi thiết bị (cần index collection group:
  /// events ownerUid ASC, severity ASC, createdAt DESC).
  Stream<List<AsthmaEvent>> alerts(String uid, {int limit = 100}) => _db
      .collectionGroup('events')
      .where('ownerUid', isEqualTo: uid)
      .where('severity', whereIn: const ['high', 'watch'])
      .orderBy('createdAt', descending: true)
      .limit(limit)
      .snapshots()
      .map(
        (q) => q.docs
            .map(
              (d) => AsthmaEvent.fromMap(
                d.id,
                d.reference.parent.parent?.id ?? '',
                d.data(),
              ),
            )
            .toList(),
      );

  Stream<AsthmaEvent?> event(String deviceUid, String eventId) =>
      _device(deviceUid)
          .collection('events')
          .doc(eventId)
          .snapshots()
          .map(
            (s) => s.exists
                ? AsthmaEvent.fromMap(s.id, deviceUid, s.data()!)
                : null,
          );
}
