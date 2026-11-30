import 'package:cloud_firestore/cloud_firestore.dart';
import 'package:firebase_auth/firebase_auth.dart';
import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import 'router.dart';
import 'services/auth_service.dart';
import 'services/firestore_service.dart';
import 'services/push_service.dart';
import 'services/realtime_alert_service.dart';
import 'ui/theme.dart';

const List<LocalizationsDelegate<dynamic>> _l10n = [
  GlobalMaterialLocalizations.delegate,
  GlobalWidgetsLocalizations.delegate,
  GlobalCupertinoLocalizations.delegate,
];

class AsthmaApp extends StatefulWidget {
  const AsthmaApp({super.key});

  @override
  State<AsthmaApp> createState() => _AsthmaAppState();
}

class _AsthmaAppState extends State<AsthmaApp> {
  late final FirestoreService _db = FirestoreService(
    FirebaseFirestore.instance,
  );
  late final AuthService _auth = AuthService(FirebaseAuth.instance, _db);
  late final PushService _push = PushService(_db);
  // Thông báo khi có sự kiện mới, nghe thẳng Firestore realtime (không cần
  // Cloud Function). Chạy khi app còn sống (đang mở / ở nền).
  late final RealtimeAlertService _realtime = RealtimeAlertService(
    _db,
    showEventNotification,
  );
  late final GoRouter _router = buildRouter(_auth);
  String? _registeredUid;

  @override
  void initState() {
    super.initState();
    _push.onOpenTarget = (t) =>
        _router.push('/event/${t.deviceId}/${t.eventId}');
    _push.initialize();
    _auth.addListener(_onAuthChanged);
    _onAuthChanged();
  }

  void _onAuthChanged() {
    final uid = _auth.uid;
    if (uid == _registeredUid) return;
    _registeredUid = uid;
    if (uid != null) {
      _push.register(uid);
      _realtime.start(uid);
    } else {
      _realtime.stop();
    }
  }

  @override
  void dispose() {
    _auth.removeListener(_onAuthChanged);
    _auth.dispose();
    _realtime.stop();
    _push.dispose();
    _router.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return MultiProvider(
      providers: [
        ChangeNotifierProvider<AuthService>.value(value: _auth),
        Provider<FirestoreService>.value(value: _db),
        Provider<PushService>.value(value: _push),
      ],
      child: MaterialApp.router(
        title: 'Asthma AIoT',
        debugShowCheckedModeBanner: false,
        theme: buildTheme(Brightness.light),
        darkTheme: buildTheme(Brightness.dark),
        locale: const Locale('vi'),
        supportedLocales: const [Locale('vi'), Locale('en')],
        localizationsDelegates: _l10n,
        routerConfig: _router,
      ),
    );
  }
}

/// Hiển thị khi `lib/firebase_options.dart` vẫn là bản placeholder.
class FirebaseNotConfiguredApp extends StatelessWidget {
  const FirebaseNotConfiguredApp({super.key, this.detail});
  final String? detail;

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Asthma AIoT',
      debugShowCheckedModeBanner: false,
      theme: buildTheme(Brightness.light),
      locale: const Locale('vi'),
      supportedLocales: const [Locale('vi'), Locale('en')],
      localizationsDelegates: _l10n,
      home: Scaffold(
        body: SafeArea(
          child: Padding(
            padding: const EdgeInsets.all(24),
            child: Column(
              mainAxisAlignment: MainAxisAlignment.center,
              children: [
                const Icon(Icons.cloud_off, size: 64),
                const SizedBox(height: 16),
                const Text(
                  'Chưa cấu hình Firebase',
                  style: TextStyle(fontSize: 22, fontWeight: FontWeight.bold),
                ),
                const SizedBox(height: 12),
                const Text(
                  'Chạy lệnh sau trong thư mục mobile_app rồi build lại:\n\n'
                  'flutterfire configure --project <firebase-project-id>',
                  textAlign: TextAlign.center,
                ),
                if (detail != null) ...[
                  const SizedBox(height: 12),
                  Text(detail!, textAlign: TextAlign.center),
                ],
              ],
            ),
          ),
        ),
      ),
    );
  }
}
