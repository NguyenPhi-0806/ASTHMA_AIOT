import 'package:intl/intl.dart';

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
