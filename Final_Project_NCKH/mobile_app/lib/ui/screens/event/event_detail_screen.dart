import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../../../core/format.dart';
import '../../../models/asthma_event.dart';
import '../../../services/firestore_service.dart';
import '../../event_style.dart';
import '../../widgets/common.dart';

class EventDetailScreen extends StatelessWidget {
  const EventDetailScreen({
    super.key,
    required this.deviceId,
    required this.eventId,
  });

  final String deviceId;
  final String eventId;

  @override
  Widget build(BuildContext context) {
    final db = context.read<FirestoreService>();
    return Scaffold(
      appBar: AppBar(title: const Text('Chi tiết sự kiện')),
      body: CachedStreamBuilder<AsthmaEvent?>(
        streamKey: '$deviceId/$eventId',
        create: () => db.event(deviceId, eventId),
        builder: (context, e) {
          if (e == null) {
            return const EmptyView(
              icon: Icons.search_off,
              title: 'Không tìm thấy sự kiện',
              message: 'Sự kiện có thể đã bị xoá hoặc bạn không có quyền xem.',
            );
          }
          return _EventBody(event: e);
        },
      ),
    );
  }
}

class _EventBody extends StatelessWidget {
  const _EventBody({required this.event});
  final AsthmaEvent event;

  String _num(double? v, String unit, {int decimals = 0}) =>
      v == null ? '—' : '${v.toStringAsFixed(decimals)}$unit';

  String _count(int? v) => v == null ? '—' : '$v';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final e = event;
    final color = eventTypeColor(e.type);
    return ListView(
      padding: const EdgeInsets.symmetric(vertical: 8),
      children: [
        Card(
          color: color.withValues(alpha: 0.10),
          child: Padding(
            padding: const EdgeInsets.all(20),
            child: Row(
              children: [
                CircleAvatar(
                  radius: 28,
                  backgroundColor: color,
                  foregroundColor: Colors.white,
                  child: Icon(eventTypeIcon(e.type), size: 30),
                ),
                const SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        eventTypeLabel(e.type, e.rawType),
                        style: theme.textTheme.headlineSmall?.copyWith(
                          color: color,
                          fontWeight: FontWeight.bold,
                        ),
                      ),
                      const SizedBox(height: 4),
                      Text(formatDateTime(e.createdAt)),
                      const SizedBox(height: 6),
                      Wrap(
                        spacing: 6,
                        runSpacing: 4,
                        children: [
                          if (e.severity != Severity.unknown)
                            ColorChip(
                              label: severityLabel(e.severity),
                              color: severityColor(e.severity),
                            ),
                          if (e.test)
                            const ColorChip(
                              label: 'Sự kiện thử nghiệm',
                              color: EventColors.grey,
                            ),
                        ],
                      ),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Kết quả phân tích', style: theme.textTheme.titleMedium),
                const SizedBox(height: 8),
                if (!e.isSummary) ...[
                  _ProbBar(
                    label: 'Khò khè (pWheeze)',
                    value: e.pWheeze,
                    color: EventColors.wheeze,
                  ),
                  _ProbBar(
                    label: 'Bình thường (pNormal)',
                    value: e.pNormal,
                    color: EventColors.normal,
                  ),
                  _ProbBar(
                    label: 'Ho (pCough)',
                    value: e.pCough,
                    color: EventColors.cough,
                  ),
                  const SizedBox(height: 8),
                ],
                if (e.conf != null)
                  InfoRow(label: 'Độ tin cậy', value: formatConfidence(e.conf)),
                InfoRow(label: 'Nhịp tim (HR)', value: _num(e.hr, ' bpm')),
                InfoRow(label: 'SpO2', value: _num(e.spo2, '%')),
                InfoRow(label: 'Nguồn', value: sourceLabel(e.source)),
                if (e.badReason != null)
                  InfoRow(label: 'Lý do âm thanh kém', value: e.badReason!),
                if (e.seq != null) InfoRow(label: 'Số thứ tự', value: '${e.seq}'),
                if (e.fw != null) InfoRow(label: 'Firmware', value: e.fw!),
              ],
            ),
          ),
        ),
        if (e.isSummary)
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text(
                    'Tổng kết phiên theo dõi',
                    style: theme.textTheme.titleMedium,
                  ),
                  const SizedBox(height: 8),
                  InfoRow(
                    label: 'Thời lượng',
                    value: formatDuration(e.durationSec),
                  ),
                  InfoRow(label: 'Khò khè', value: _count(e.nWheeze)),
                  InfoRow(label: 'Nghi ngờ', value: _count(e.nSuspected)),
                  InfoRow(label: 'Ho', value: _count(e.nCough)),
                  InfoRow(label: 'Bình thường', value: _count(e.nNormal)),
                  InfoRow(label: 'Âm thanh kém', value: _count(e.nBad)),
                ],
              ),
            ),
          ),
        const MedicalDisclaimer(),
      ],
    );
  }
}

class _ProbBar extends StatelessWidget {
  const _ProbBar({
    required this.label,
    required this.value,
    required this.color,
  });

  final String label;
  final double? value;
  final Color color;

  @override
  Widget build(BuildContext context) {
    final pct = probabilityToPercent(value);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 6),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Row(
            children: [
              Expanded(child: Text(label)),
              Text(
                formatPercent(value, decimals: 1),
                style: TextStyle(color: color, fontWeight: FontWeight.bold),
              ),
            ],
          ),
          const SizedBox(height: 4),
          ClipRRect(
            borderRadius: BorderRadius.circular(4),
            child: LinearProgressIndicator(
              value: pct == null ? 0 : (pct / 100).clamp(0.0, 1.0),
              minHeight: 8,
              color: color,
              backgroundColor: color.withValues(alpha: 0.15),
            ),
          ),
        ],
      ),
    );
  }
}
