import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../models/asthma_event.dart';
import '../../../models/device.dart';
import '../../../services/auth_service.dart';
import '../../../services/firestore_service.dart';
import '../../widgets/common.dart';
import '../../widgets/event_tile.dart';

/// Cảnh báo (severity high/watch) trên mọi thiết bị của người dùng.
class AlertsScreen extends StatelessWidget {
  const AlertsScreen({super.key});

  @override
  Widget build(BuildContext context) {
    final uid = context.watch<AuthService>().uid;
    if (uid == null) return const SizedBox.shrink();
    final db = context.read<FirestoreService>();
    return Scaffold(
      appBar: AppBar(title: const Text('Cảnh báo')),
      body: CachedStreamBuilder<List<LinkedDevice>>(
        streamKey: uid,
        create: () => db.linkedDevices(uid),
        builder: (context, devices) {
          final names = {for (final d in devices) d.id: d.name};
          return CachedStreamBuilder<List<AsthmaEvent>>(
            streamKey: uid,
            create: () => db.alerts(uid),
            builder: (context, events) {
              if (events.isEmpty) {
                return const EmptyView(
                  icon: Icons.verified_user_outlined,
                  title: 'Không có cảnh báo',
                  message:
                      'Các sự kiện khò khè hoặc cần theo dõi sẽ hiển thị '
                      'tại đây.',
                );
              }
              return ListView.separated(
                itemCount: events.length + 1,
                separatorBuilder: (_, _) =>
                    const Divider(height: 1, indent: 72),
                itemBuilder: (_, i) => i == events.length
                    ? const MedicalDisclaimer()
                    : EventTile(
                        event: events[i],
                        deviceName: names[events[i].deviceId],
                      ),
              );
            },
          );
        },
      ),
    );
  }
}
