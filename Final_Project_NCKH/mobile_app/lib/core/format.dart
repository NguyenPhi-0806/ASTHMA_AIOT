import 'package:intl/intl.dart';

import '../models/env_reading.dart';

/// Xác suất có thể là 0..1 (chuẩn) hoặc 0..100; trả về phần trăm 0..100.
double? probabilityToPercent(double? v) {
  if (v == null) return null;
  return v <= 1.0 ? v * 100.0 : v;
}

String formatPercent(double? probability, {int decimals = 0}) {
  final p = probabilityToPercent(probability);
  if (p == null) return '—';
  return '${p.toStringAsFixed(decimals)}%';
}

/// `conf` theo Firestore rules là số nguyên 0..100 (phần trăm). Chấp nhận
/// thêm dạng phân số 0 < v < 1 cho an toàn.
String formatConfidence(double? v) {
  if (v == null) return '—';
  final pct = (v > 0 && v < 1) ? v * 100 : v;
  return '${pct.round()}%';
}

String formatDateTime(DateTime? t) {
  if (t == null) return '—';
  return DateFormat('HH:mm, dd/MM/yyyy', 'vi').format(t);
}

String formatTime(DateTime? t) {
  if (t == null) return '—';
  return DateFormat('HH:mm:ss', 'vi').format(t);
}

String formatRelative(DateTime? t, {DateTime? now}) {
  if (t == null) return 'chưa có dữ liệu';
  final n = now ?? DateTime.now();
  final d = n.difference(t);
  if (d.isNegative || d.inSeconds < 60) return 'vừa xong';
  if (d.inMinutes < 60) return '${d.inMinutes} phút trước';
  if (d.inHours < 24) return '${d.inHours} giờ trước';
  if (d.inDays < 7) return '${d.inDays} ngày trước';
  return formatDateTime(t);
}

String formatDuration(int? seconds) {
  if (seconds == null) return '—';
  final h = seconds ~/ 3600;
  final m = (seconds % 3600) ~/ 60;
  final s = seconds % 60;
  if (h > 0) return '$h giờ $m phút';
  if (m > 0) return s > 0 ? '$m phút $s giây' : '$m phút';
  return '$s giây';
}

String formatTemp(double? c) => c == null ? '—' : '${c.toStringAsFixed(1)} °C';

String formatHumidity(double? rh) => rh == null ? '—' : '${rh.round()}%';

String formatPressure(double? p) => p == null ? '—' : '${p.round()} hPa';

/// Bụi mịn PM2.5 (ước tính): "~12 µg/m³".
String formatPm25(double? v) => v == null ? '—' : '~${v.round()} µg/m³';

/// "78% (3.92 V)" / "78%" / "—".
String formatBattery(BatteryInfo? b) {
  if (b == null) return '—';
  final pct = b.percent;
  final v = b.volts;
  if (pct == null) return v == null ? '—' : '${v.toStringAsFixed(2)} V';
  return v == null ? '$pct%' : '$pct% (${v.toStringAsFixed(2)} V)';
}

/// Áp suất thay đổi 3 giờ: "-3.5 hPa / 3 giờ".
String formatPressureTrend(double? dp) => dp == null
    ? '—'
    : '${dp > 0 ? '+' : ''}${dp.toStringAsFixed(1)} hPa / 3 giờ';

/// "27.3 °C · 65% · 1008 hPa · PM2.5 ~12 µg/m³" (bỏ trường không có).
String formatEnvShort(EnvReading e) => [
  if (e.tempC != null) formatTemp(e.tempC),
  if (e.humidity != null) formatHumidity(e.humidity),
  if (e.pressureHpa != null) formatPressure(e.pressureHpa),
  if (e.pm25 != null) 'PM2.5 ${formatPm25(e.pm25)}',
].join(' · ');
