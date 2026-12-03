import 'package:flutter/material.dart';

import '../models/asthma_event.dart';

/// Màu theo loại sự kiện:
/// WHEEZE đỏ, SUSPECTED cam, NORMAL xanh lá, COUGH xanh dương,
/// BAD_AUDIO / UNCERTAIN xám.
abstract final class EventColors {
  static const Color wheeze = Color(0xFFD32F2F);
  static const Color suspected = Color(0xFFEF6C00);
  static const Color normal = Color(0xFF2E7D32);
  static const Color cough = Color(0xFF1565C0);
  static const Color grey = Color(0xFF757575);
  static const Color summary = Color(0xFF3949AB);
  static const Color environment = Color(0xFF00897B);
  static const Color battery = Color(0xFF6D4C41);
}

Color eventTypeColor(EventType t) {
  switch (t) {
    case EventType.wheeze:
      return EventColors.wheeze;
    case EventType.suspected:
      return EventColors.suspected;
    case EventType.normal:
      return EventColors.normal;
    case EventType.cough:
      return EventColors.cough;
    case EventType.monitorSummary:
      return EventColors.summary;
    case EventType.envAlert:
      return EventColors.suspected;
    case EventType.envReport:
      return EventColors.environment;
    case EventType.batteryLow:
      return EventColors.battery;
    case EventType.badAudio:
    case EventType.uncertain:
    case EventType.unknown:
      return EventColors.grey;
  }
}

String eventTypeLabel(EventType t, [String raw = '']) {
  switch (t) {
    case EventType.wheeze:
      return 'Khò khè';
    case EventType.suspected:
      return 'Nghi ngờ khò khè';
    case EventType.normal:
      return 'Bình thường';
    case EventType.cough:
      return 'Ho';
    case EventType.uncertain:
      return 'Không chắc chắn';
    case EventType.badAudio:
      return 'Âm thanh kém';
    case EventType.monitorSummary:
      return 'Tổng kết theo dõi';
    case EventType.envAlert:
      return 'Cảnh báo môi trường';
    case EventType.envReport:
      return 'Báo cáo môi trường';
    case EventType.batteryLow:
      return 'Pin yếu';
    case EventType.unknown:
      return raw.isEmpty ? 'Không rõ' : raw;
  }
}

IconData eventTypeIcon(EventType t) {
  switch (t) {
    case EventType.wheeze:
      return Icons.warning_rounded;
    case EventType.suspected:
      return Icons.report_problem_outlined;
    case EventType.normal:
      return Icons.check_circle_outline;
    case EventType.cough:
      return Icons.sick_outlined;
    case EventType.uncertain:
      return Icons.help_outline;
    case EventType.badAudio:
      return Icons.mic_off_outlined;
    case EventType.monitorSummary:
      return Icons.summarize_outlined;
    case EventType.envAlert:
      return Icons.air;
    case EventType.envReport:
      return Icons.thermostat_outlined;
    case EventType.batteryLow:
      return Icons.battery_alert;
    case EventType.unknown:
      return Icons.circle_outlined;
  }
}

String severityLabel(Severity s) {
  switch (s) {
    case Severity.high:
      return 'Nguy cơ cao';
    case Severity.watch:
      return 'Cần theo dõi';
    case Severity.info:
      return 'Thông tin';
    case Severity.unknown:
      return '—';
  }
}

Color severityColor(Severity s) {
  switch (s) {
    case Severity.high:
      return EventColors.wheeze;
    case Severity.watch:
      return EventColors.suspected;
    case Severity.info:
    case Severity.unknown:
      return EventColors.grey;
  }
}

String sourceLabel(EventSource s) {
  switch (s) {
    case EventSource.check:
      return 'Kiểm tra nhanh (CHECK)';
    case EventSource.monitor:
      return 'Theo dõi liên tục (MONITOR)';
    case EventSource.env:
      return 'Cảm biến môi trường / pin';
    case EventSource.unknown:
      return '—';
  }
}
