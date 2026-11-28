// PLACEHOLDER — file này sẽ bị GHI ĐÈ khi chạy:
//
//   flutterfire configure --project <firebase-project-id>
//
// Giữ nguyên tên lớp `DefaultFirebaseOptions` và getter `currentPlatform`
// (giống file do FlutterFire CLI sinh ra) để app biên dịch được trước khi có
// cấu hình thật. Khi còn giá trị 'TODO', app hiển thị màn hình
// "Chưa cấu hình Firebase" thay vì khởi tạo Firebase.
// ignore_for_file: type=lint
import 'package:firebase_core/firebase_core.dart' show FirebaseOptions;
import 'package:flutter/foundation.dart'
    show defaultTargetPlatform, kIsWeb, TargetPlatform;

class DefaultFirebaseOptions {
  static FirebaseOptions get currentPlatform {
    if (kIsWeb) {
      throw UnsupportedError('Ứng dụng chưa hỗ trợ Web.');
    }
    switch (defaultTargetPlatform) {
      case TargetPlatform.android:
        return android;
      case TargetPlatform.iOS:
        return ios;
      default:
        throw UnsupportedError(
          'DefaultFirebaseOptions chưa cấu hình cho nền tảng này.',
        );
    }
  }

  // TODO: chạy `flutterfire configure --project <id>` để thay các giá trị này.
  static const FirebaseOptions android = FirebaseOptions(
    apiKey: 'TODO-android-api-key',
    appId: 'TODO-android-app-id',
    messagingSenderId: 'TODO-sender-id',
    projectId: 'TODO-project-id',
    storageBucket: 'TODO-project-id.appspot.com',
  );

  // TODO: chạy `flutterfire configure --project <id>` để thay các giá trị này.
  static const FirebaseOptions ios = FirebaseOptions(
    apiKey: 'TODO-ios-api-key',
    appId: 'TODO-ios-app-id',
    messagingSenderId: 'TODO-sender-id',
    projectId: 'TODO-project-id',
    storageBucket: 'TODO-project-id.appspot.com',
    iosBundleId: 'vn.asthmaaiot.asthmaApp',
  );
}
