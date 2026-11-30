import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import '../../core/format.dart';
import '../../models/asthma_event.dart';
import '../../models/env_reading.dart';
import '../event_style.dart';
import 'common.dart';

class EventTile extends StatelessWidget {
  const EventTile({super.key, required this.event, this.deviceName});

  final AsthmaEvent event;

  /// Hiển thị tên thiết bị (dùng ở tab Cảnh báo).
  final String? deviceName;

  String _subtitle() {
    final parts = <String>[formatDateTime(event.createdAt)];
    if (event.isSummary) {
      if (event.durationSec != null) {
        parts.add(formatDuration(event.durationSec));
      }
      final w = event.nWheeze ?? 0;
      final s = event.nSuspected ?? 0;
      parts.add('$w khò khè, $s nghi ngờ');
    } else if (event.type == EventType.batteryLow) {
      parts.add('Pin ${formatBattery(event.battery)}');
    } else if (event.isEnvironment) {
      final why = describeEnvReasons(event.reasons);
      if (why.isNotEmpty) parts.add(why);
      final pm = event.env?.pm25;
      if (pm != null) parts.add('PM2.5 ${formatPm25(pm)}');
    } else if (event.pWheeze != null) {
      parts.add('pWheeze ${formatPercent(event.pWheeze)}');
    }
    if (deviceName != null) parts.add(deviceName!);
    return parts.join(' · ');
  }

  @override
  Widget build(BuildContext context) {
    final color = eventTypeColor(event.type);
    return ListTile(
      leading: CircleAvatar(
        backgroundColor: color.withValues(alpha: 0.15),
        foregroundColor: color,
        child: Icon(eventTypeIcon(event.type)),
      ),
      title: Row(
        children: [
          Flexible(
            child: Text(
              eventTypeLabel(event.type, event.rawType),
              style: TextStyle(color: color, fontWeight: FontWeight.w600),
              overflow: TextOverflow.ellipsis,
            ),
          ),
          if (event.test) ...[
            const SizedBox(width: 6),
            const ColorChip(label: 'TEST', color: EventColors.grey),
          ],
        ],
      ),
      subtitle: Text(_subtitle()),
      trailing:
          event.severity == Severity.info || event.severity == Severity.unknown
          ? const Icon(Icons.chevron_right)
          : ColorChip(
              label: severityLabel(event.severity),
              color: severityColor(event.severity),
            ),
      onTap: () => context.push('/event/${event.deviceId}/${event.id}'),
    );
  }
}
