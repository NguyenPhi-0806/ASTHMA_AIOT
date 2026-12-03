import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/format.dart';
import '../../../models/asthma_event.dart';
import '../../../models/device.dart';
import '../../../models/env_reading.dart';
import '../../../services/auth_service.dart';
import '../../../services/firestore_service.dart';
import '../../event_style.dart';
import '../../widgets/common.dart';
import '../../widgets/event_tile.dart';

class DeviceDetailScreen extends StatelessWidget {
  const DeviceDetailScreen({super.key, required this.deviceId});

  final String deviceId;

  @override
  Widget build(BuildContext context) {
    final uid = context.watch<AuthService>().uid;
    if (uid == null) return const SizedBox.shrink();
    final db = context.read<FirestoreService>();
    return Scaffold(
      appBar: AppBar(
        title: CachedStreamBuilder<LinkedDevice?>(
          streamKey: '$uid/$deviceId',
          create: () => db.linkedDevice(uid, deviceId),
          loading: const Text('Thiết bị'),
          builder: (_, d) => Text(d?.name ?? 'Thiết bị'),
        ),
      ),
      body: CustomScrollView(
        slivers: [
          SliverToBoxAdapter(
            child: CachedStreamBuilder<DeviceStatus?>(
              streamKey: deviceId,
              create: () => db.deviceStatus(deviceId),
              errorBuilder: (e) => Card(
                child: ListTile(
                  leading: const Icon(Icons.info_outline),
                  title: Text(deviceReadError(e)),
                ),
              ),
              loading: const Padding(
                padding: EdgeInsets.all(16),
                child: LinearProgressIndicator(),
              ),
              builder: (_, s) => _StatusCard(status: s, deviceId: deviceId),
            ),
          ),
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
              child: Text(
                'Lịch sử sự kiện (50 gần nhất)',
                style: Theme.of(context).textTheme.titleMedium,
              ),
            ),
          ),
          CachedStreamBuilder<List<AsthmaEvent>>(
            streamKey: '$uid/$deviceId',
            create: () => db.deviceEvents(uid, deviceId),
            errorBuilder: (e) => SliverToBoxAdapter(child: ErrorView(error: e)),
            loading: const SliverToBoxAdapter(
              child: Padding(
                padding: EdgeInsets.all(32),
                child: Center(child: CircularProgressIndicator()),
              ),
            ),
            builder: (_, events) => events.isEmpty
                ? const SliverToBoxAdapter(
                    child: Padding(
                      padding: EdgeInsets.all(32),
                      child: Text(
                        'Chưa có sự kiện nào.',
                        textAlign: TextAlign.center,
                      ),
                    ),
                  )
                : SliverList.separated(
                    itemCount: events.length,
                    separatorBuilder: (_, _) =>
                        const Divider(height: 1, indent: 72),
                    itemBuilder: (_, i) => EventTile(event: events[i]),
                  ),
          ),
          const SliverToBoxAdapter(child: MedicalDisclaimer()),
        ],
      ),
    );
  }
}

class _StatusCard extends StatelessWidget {
  const _StatusCard({required this.status, required this.deviceId});

  final DeviceStatus? status;
  final String deviceId;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final s = status;
    if (s == null) {
      return const Card(
        child: ListTile(
          leading: Icon(Icons.hourglass_empty),
          title: Text('Chưa có dữ liệu trạng thái'),
          subtitle: Text(
            'Thiết bị chưa gửi trạng thái lên máy chủ. Kiểm tra thiết bị đã '
            'kết nối WiFi.',
          ),
        ),
      );
    }
    final last = s.lastEvent;
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Expanded(
                  child: Text(
                    'Trạng thái thiết bị',
                    style: theme.textTheme.titleMedium,
                  ),
                ),
                OnlineChip(online: s.isOnline()),
              ],
            ),
            const SizedBox(height: 8),
            InfoRow(
              label: 'Lần cuối hoạt động',
              value: formatRelative(s.lastSeen),
            ),
            InfoRow(label: 'Chế độ', value: deviceModeLabel(s.mode)),
            if (s.rssi != null)
              InfoRow(label: 'Tín hiệu WiFi', value: '${s.rssi} dBm'),
            InfoRow(label: 'Firmware', value: s.fw ?? '—'),
            InfoRow(label: 'Mô hình AI', value: s.modelId ?? '—'),
            InfoRow(label: 'MAC', value: s.mac ?? '—'),
            const Divider(height: 24),
            _EnvSection(env: s.env),
            const SizedBox(height: 8),
            InfoRow(
              label: 'Pin',
              value: s.battery == null
                  ? 'Đang cắm USB / chưa có số đo'
                  : formatBattery(s.battery),
            ),
            if (last != null) ...[
              const Divider(height: 24),
              Text('Sự kiện gần nhất', style: theme.textTheme.titleSmall),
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
                        formatDateTime(last.at),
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
        ),
      ),
    );
  }
}

/// Nhiệt độ / độ ẩm / áp suất / bụi PM2.5 mới nhất + gợi ý cho người bị hen.
class _EnvSection extends StatelessWidget {
  const _EnvSection({required this.env});
  final EnvReading? env;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final e = env;
    final title = Text(
      'Môi trường trong phòng',
      style: theme.textTheme.titleSmall,
    );
    if (e == null) {
      return Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          title,
          const SizedBox(height: 4),
          Text(
            'Thiết bị chưa gửi nhiệt độ, độ ẩm, bụi (cần cảm biến BME280 / '
            'GP2Y1014 và firmware 3.4 trở lên).',
            style: theme.textTheme.bodySmall,
          ),
        ],
      );
    }
    final advice = envAdvice(e);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        title,
        const SizedBox(height: 8),
        InfoRow(label: 'Nhiệt độ', value: formatTemp(e.tempC)),
        InfoRow(label: 'Độ ẩm', value: formatHumidity(e.humidity)),
        InfoRow(label: 'Áp suất', value: formatPressure(e.pressureHpa)),
        InfoRow(label: 'Bụi mịn PM2.5', value: formatPm25(e.pm25)),
        InfoRow(
          label: 'Cập nhật',
          value: e.isFresh()
              ? formatRelative(e.at)
              : '${formatRelative(e.at)} (số đo cũ)',
        ),
        for (final a in advice)
          Padding(
            padding: const EdgeInsets.only(top: 6),
            child: Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(
                  Icons.info_outline,
                  size: 16,
                  color: theme.colorScheme.tertiary,
                ),
                const SizedBox(width: 6),
                Expanded(child: Text(a, style: theme.textTheme.bodySmall)),
              ],
            ),
          ),
      ],
    );
  }
}
