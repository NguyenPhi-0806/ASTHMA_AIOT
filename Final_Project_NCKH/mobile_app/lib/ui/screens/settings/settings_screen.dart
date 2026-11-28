import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../../models/device.dart';
import '../../../models/user_profile.dart';
import '../../../services/auth_service.dart';
import '../../../services/firestore_service.dart';
import '../../../services/push_service.dart';
import '../../widgets/common.dart';

class SettingsScreen extends StatelessWidget {
  const SettingsScreen({super.key});

  Future<void> _logout(BuildContext context) async {
    final ok = await confirmDialog(
      context,
      title: 'Đăng xuất',
      message: 'Bạn sẽ không nhận thông báo cảnh báo trên máy này sau khi '
          'đăng xuất.',
      confirmText: 'Đăng xuất',
    );
    if (!ok || !context.mounted) return;
    final push = context.read<PushService>();
    final auth = context.read<AuthService>();
    await push.unregister();
    await auth.signOut();
  }

  Future<void> _removeDevice(
    BuildContext context,
    String uid,
    LinkedDevice d,
  ) async {
    final ok = await confirmDialog(
      context,
      title: 'Gỡ thiết bị',
      message: 'Gỡ "${d.name}" khỏi tài khoản? Bạn sẽ không còn thấy dữ liệu '
          'và cảnh báo của thiết bị này. Có thể thêm lại bằng Bluetooth.',
      confirmText: 'Gỡ thiết bị',
      destructive: true,
    );
    if (!ok || !context.mounted) return;
    try {
      await context.read<FirestoreService>().removeDevice(uid, d.id);
      if (context.mounted) showSnack(context, 'Đã gỡ "${d.name}".');
    } catch (e) {
      if (context.mounted) showSnack(context, friendlyError(e));
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthService>();
    final uid = auth.uid;
    if (uid == null) return const SizedBox.shrink();
    final db = context.read<FirestoreService>();
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Cài đặt')),
      body: ListView(
        children: [
          CachedStreamBuilder<UserProfile?>(
            streamKey: uid,
            create: () => db.profile(uid),
            loading: const LinearProgressIndicator(),
            builder: (context, p) => Column(
              children: [
                ListTile(
                  leading: const CircleAvatar(child: Icon(Icons.person)),
                  title: Text(
                    (p?.displayName.isNotEmpty ?? false)
                        ? p!.displayName
                        : (auth.user?.displayName ?? 'Chưa đặt tên'),
                  ),
                  subtitle: Text(p?.email ?? auth.user?.email ?? ''),
                  trailing: const Icon(Icons.edit_outlined),
                  onTap: () => context.push('/profile'),
                ),
                SwitchListTile(
                  secondary: const Icon(Icons.notifications_active_outlined),
                  title: const Text('Nhận thông báo cảnh báo'),
                  subtitle: const Text(
                    'Thông báo đẩy khi thiết bị phát hiện khò khè',
                  ),
                  value: p?.notifyEnabled ?? true,
                  onChanged: (v) async {
                    try {
                      await db.setNotifyEnabled(uid, v);
                    } catch (e) {
                      if (context.mounted) showSnack(context, friendlyError(e));
                    }
                  },
                ),
              ],
            ),
          ),
          const Divider(),
          Padding(
            padding: const EdgeInsets.fromLTRB(16, 8, 16, 0),
            child: Text('Thiết bị đã liên kết', style: theme.textTheme.titleSmall),
          ),
          CachedStreamBuilder<List<LinkedDevice>>(
            streamKey: uid,
            create: () => db.linkedDevices(uid),
            loading: const LinearProgressIndicator(),
            builder: (context, devices) => Column(
              children: [
                if (devices.isEmpty)
                  const ListTile(title: Text('Chưa có thiết bị.')),
                for (final d in devices)
                  ListTile(
                    leading: const Icon(Icons.sensors),
                    title: Text(d.name),
                    subtitle: Text(d.mac?.isNotEmpty ?? false ? d.mac! : d.id),
                    trailing: IconButton(
                      tooltip: 'Gỡ thiết bị',
                      icon: Icon(Icons.link_off, color: theme.colorScheme.error),
                      onPressed: () => _removeDevice(context, uid, d),
                    ),
                  ),
                ListTile(
                  leading: const Icon(Icons.add),
                  title: const Text('Thêm thiết bị'),
                  onTap: () => context.push('/add-device'),
                ),
              ],
            ),
          ),
          const Divider(),
          ListTile(
            leading: Icon(Icons.logout, color: theme.colorScheme.error),
            title: Text(
              'Đăng xuất',
              style: TextStyle(color: theme.colorScheme.error),
            ),
            onTap: () => _logout(context),
          ),
          const MedicalDisclaimer(),
        ],
      ),
    );
  }
}
