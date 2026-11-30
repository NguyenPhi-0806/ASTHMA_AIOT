import 'dart:async';

import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../../core/format.dart';
import '../../../models/device.dart';
import '../../../services/auth_service.dart';
import '../../../services/firestore_service.dart';
import '../../event_style.dart';
import '../../widgets/common.dart';

class HomeScreen extends StatefulWidget {
  const HomeScreen({super.key});

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  Timer? _tick;

  @override
  void initState() {
    super.initState();
    // Cập nhật trạng thái Online/Offline theo thời gian thực.
    _tick = Timer.periodic(const Duration(seconds: 30), (_) {
      if (mounted) setState(() {});
    });
  }

  @override
  void dispose() {
    _tick?.cancel();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final uid = context.watch<AuthService>().uid;
    if (uid == null) return const SizedBox.shrink();
    final db = context.read<FirestoreService>();
    return CachedStreamBuilder<List<LinkedDevice>>(
      streamKey: uid,
      create: () => db.linkedDevices(uid),
      loading: const Scaffold(body: Center(child: CircularProgressIndicator())),
      builder: (context, devices) => Scaffold(
        appBar: AppBar(title: const Text('Thiết bị của tôi')),
        floatingActionButton: devices.isEmpty
            ? null
            : FloatingActionButton.extended(
                onPressed: () => context.push('/add-device'),
                icon: const Icon(Icons.add),
                label: const Text('Thêm thiết bị'),
              ),
        body: devices.isEmpty
            ? EmptyView(
                icon: Icons.sensors,
                title: 'Chưa có thiết bị nào',
                message:
                    'Kết nối thiết bị Asthma AIoT qua Bluetooth để bắt đầu '
                    'theo dõi khò khè và ho.',
                action: SizedBox(
                  width: double.infinity,
                  height: 64,
                  child: FilledButton.icon(
                    onPressed: () => context.push('/add-device'),
                    icon: const Icon(Icons.add_circle_outline, size: 28),
                    label: const Text(
                      'Thêm thiết bị',
                      style: TextStyle(fontSize: 20),
                    ),
                  ),
                ),
              )
            : ListView.builder(
                padding: const EdgeInsets.only(top: 8, bottom: 96),
                itemCount: devices.length,
                itemBuilder: (_, i) => DeviceCard(linked: devices[i]),
              ),
      ),
    );
  }
}

/// Thẻ thiết bị: ghép `users/{uid}/devices/{d}` với `devices/{d}` (live).
class DeviceCard extends StatelessWidget {
  const DeviceCard({super.key, required this.linked});

  final LinkedDevice linked;

  @override
  Widget build(BuildContext context) {
    final db = context.read<FirestoreService>();
    final theme = Theme.of(context);
    return Card(
      child: InkWell(
        onTap: () => context.push('/device/${linked.id}'),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: CachedStreamBuilder<DeviceStatus?>(
            streamKey: linked.id,
            create: () => db.deviceStatus(linked.id),
            loading: const LinearProgressIndicator(),
            errorBuilder: (e) => Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(linked.name, style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                Text(deviceReadError(e), style: theme.textTheme.bodySmall),
              ],
            ),
            builder: (context, status) {
              final online = status?.isOnline() ?? false;
              final last = status?.lastEvent;
              return Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Icon(
                        Icons.sensors,
                        color: online
                            ? theme.colorScheme.primary
                            : theme.disabledColor,
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: Text(
                          linked.name,
                          style: theme.textTheme.titleMedium,
                          overflow: TextOverflow.ellipsis,
                        ),
                      ),
                      OnlineChip(online: online),
                    ],
                  ),
                  const SizedBox(height: 8),
                  if (status == null)
                    const Text(
                      'Chưa nhận dữ liệu từ thiết bị. Thiết bị sẽ cập nhật khi '
                      'có WiFi.',
                    )
                  else ...[
                    Text(
                      'Chế độ: ${deviceModeLabel(status.mode)} · '
                      'Lần cuối: ${formatRelative(status.lastSeen)}',
                      style: theme.textTheme.bodySmall,
                    ),
                    if (status.env != null) ...[
                      const SizedBox(height: 6),
                      Row(
                        children: [
                          Icon(
                            Icons.thermostat,
                            size: 16,
                            color: status.env!.isFresh()
                                ? theme.colorScheme.primary
                                : theme.disabledColor,
                          ),
                          const SizedBox(width: 4),
                          Expanded(
                            child: Text(
                              formatEnvShort(status.env!),
                              style: theme.textTheme.bodySmall,
                            ),
                          ),
                        ],
                      ),
                    ],
                    if (last != null) ...[
                      const SizedBox(height: 8),
                      Row(
                        children: [
                          ColorChip(
                            label: eventTypeLabel(last.type, last.rawType),
                            color: eventTypeColor(last.type),
                            icon: eventTypeIcon(last.type),
                          ),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              [
                                formatRelative(last.at),
                                if (last.pWheeze != null)
                                  'pWheeze ${formatPercent(last.pWheeze)}',
                              ].join(' · '),
                              style: theme.textTheme.bodySmall,
                            ),
                          ),
                        ],
                      ),
                    ],
                  ],
                ],
              );
            },
          ),
        ),
      ),
    );
  }
}
