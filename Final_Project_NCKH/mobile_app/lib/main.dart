import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';

import 'app.dart';
import 'firebase_options.dart';
import 'services/push_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await initializeDateFormatting('vi');

  final FirebaseOptions options;
  try {
    options = DefaultFirebaseOptions.currentPlatform;
  } catch (e) {
    runApp(FirebaseNotConfiguredApp(detail: '$e'));
    return;
  }
  if (_isPlaceholder(options)) {
    runApp(const FirebaseNotConfiguredApp());
    return;
  }

  await Firebase.initializeApp(options: options);
  FirebaseMessaging.onBackgroundMessage(firebaseMessagingBackgroundHandler);
  runApp(const AsthmaApp());
}

/// `firebase_options.dart` gốc chứa giá trị 'TODO...' cho tới khi chạy
/// `flutterfire configure`.
bool _isPlaceholder(FirebaseOptions o) =>
    o.apiKey.startsWith('TODO') ||
    o.appId.startsWith('TODO') ||
    o.projectId.startsWith('TODO');
