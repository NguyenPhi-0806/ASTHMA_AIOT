import 'package:firebase_core/firebase_core.dart';
import 'package:flutter/material.dart';

/// StreamBuilder giữ nguyên stream giữa các lần rebuild (chỉ tạo lại khi
/// [streamKey] đổi) và có sẵn giao diện đang tải / lỗi.
class CachedStreamBuilder<T> extends StatefulWidget {
  const CachedStreamBuilder({
    super.key,
    required this.streamKey,
    required this.create,
    required this.builder,
    this.loading,
    this.errorBuilder,
  });

  final Object streamKey;
  final Stream<T> Function() create;
  final Widget Function(BuildContext context, T data) builder;
  final Widget? loading;

  /// Mặc định [ErrorView]; dùng khi cần widget khác (vd. trong sliver).
  final Widget Function(Object error)? errorBuilder;

  @override
  State<CachedStreamBuilder<T>> createState() => _CachedStreamBuilderState<T>();
}

class _CachedStreamBuilderState<T> extends State<CachedStreamBuilder<T>> {
  late Stream<T> _stream = widget.create();

  @override
  void didUpdateWidget(covariant CachedStreamBuilder<T> old) {
    super.didUpdateWidget(old);
    if (old.streamKey != widget.streamKey) _stream = widget.create();
  }

  @override
  Widget build(BuildContext context) {
    return StreamBuilder<T>(
      stream: _stream,
      builder: (context, snap) {
        if (snap.hasError) {
          final eb = widget.errorBuilder;
          return eb != null ? eb(snap.error!) : ErrorView(error: snap.error!);
        }
        if (!snap.hasData) {
          return widget.loading ??
              const Center(child: CircularProgressIndicator());
        }
        return widget.builder(context, snap.data as T);
      },
    );
  }
}

String friendlyError(Object error) {
  if (error is FirebaseException) {
    switch (error.code) {
      case 'permission-denied':
        return 'Không có quyền truy cập dữ liệu. Kiểm tra Firestore Security '
            'Rules hoặc đăng nhập lại.';
      case 'failed-precondition':
        return 'Thiếu chỉ mục (index) Firestore cho truy vấn này. Mở log '
            '(flutter logs) để lấy đường link tạo index, hoặc deploy '
            'firestore.indexes.json.';
      case 'unavailable':
        return 'Không kết nối được máy chủ. Kiểm tra Internet.';
      default:
        return error.message ?? error.code;
    }
  }
  return error.toString();
}

/// Lỗi khi đọc `devices/{deviceUid}`: rules chỉ cho đọc khi ownerUid == uid,
/// nên doc chưa tồn tại hoặc đã đổi chủ đều báo permission-denied.
String deviceReadError(Object error) {
  if (error is FirebaseException && error.code == 'permission-denied') {
    return 'Chưa đọc được trạng thái thiết bị. Thiết bị có thể chưa đồng bộ '
        'lên máy chủ hoặc đã được liên kết với tài khoản khác.';
  }
  return friendlyError(error);
}

class ErrorView extends StatelessWidget {
  const ErrorView({super.key, required this.error});
  final Object error;

  @override
  Widget build(BuildContext context) {
    debugPrint('ErrorView: $error');
    final cs = Theme.of(context).colorScheme;
    return Center(
      child: Padding(
        padding: const EdgeInsets.all(24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(Icons.error_outline, size: 48, color: cs.error),
            const SizedBox(height: 12),
            Text(friendlyError(error), textAlign: TextAlign.center),
          ],
        ),
      ),
    );
  }
}

class EmptyView extends StatelessWidget {
  const EmptyView({
    super.key,
    required this.icon,
    required this.title,
    this.message,
    this.action,
  });

  final IconData icon;
  final String title;
  final String? message;
  final Widget? action;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Center(
      child: SingleChildScrollView(
        padding: const EdgeInsets.all(32),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Icon(icon, size: 72, color: theme.colorScheme.primary),
            const SizedBox(height: 16),
            Text(
              title,
              style: theme.textTheme.titleLarge,
              textAlign: TextAlign.center,
            ),
            if (message != null) ...[
              const SizedBox(height: 8),
              Text(
                message!,
                style: theme.textTheme.bodyMedium,
                textAlign: TextAlign.center,
              ),
            ],
            if (action != null) ...[const SizedBox(height: 24), action!],
          ],
        ),
      ),
    );
  }
}

/// Nhãn nhỏ có màu.
class ColorChip extends StatelessWidget {
  const ColorChip({
    super.key,
    required this.label,
    required this.color,
    this.icon,
  });

  final String label;
  final Color color;
  final IconData? icon;

  @override
  Widget build(BuildContext context) {
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 3),
      decoration: BoxDecoration(
        color: color.withValues(alpha: 0.12),
        borderRadius: BorderRadius.circular(12),
        border: Border.all(color: color.withValues(alpha: 0.5)),
      ),
      child: Row(
        mainAxisSize: MainAxisSize.min,
        children: [
          if (icon != null) ...[
            Icon(icon, size: 14, color: color),
            const SizedBox(width: 4),
          ],
          Text(
            label,
            style: TextStyle(
              color: color,
              fontSize: 12,
              fontWeight: FontWeight.w600,
            ),
          ),
        ],
      ),
    );
  }
}

class OnlineChip extends StatelessWidget {
  const OnlineChip({super.key, required this.online});
  final bool online;

  @override
  Widget build(BuildContext context) {
    return ColorChip(
      label: online ? 'Online' : 'Offline',
      color: online ? const Color(0xFF2E7D32) : const Color(0xFF757575),
      icon: online ? Icons.wifi : Icons.wifi_off,
    );
  }
}

/// Hàng "nhãn — giá trị" trong thẻ thông tin.
class InfoRow extends StatelessWidget {
  const InfoRow({super.key, required this.label, required this.value});
  final String label;
  final String value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 4),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          Expanded(
            flex: 5,
            child: Text(
              label,
              style: theme.textTheme.bodyMedium?.copyWith(
                color: theme.colorScheme.onSurfaceVariant,
              ),
            ),
          ),
          Expanded(
            flex: 6,
            child: Text(
              value,
              style: theme.textTheme.bodyMedium?.copyWith(
                fontWeight: FontWeight.w600,
              ),
              textAlign: TextAlign.right,
            ),
          ),
        ],
      ),
    );
  }
}

Future<bool> confirmDialog(
  BuildContext context, {
  required String title,
  required String message,
  String confirmText = 'Đồng ý',
  bool destructive = false,
}) async {
  final cs = Theme.of(context).colorScheme;
  final ok = await showDialog<bool>(
    context: context,
    builder: (ctx) => AlertDialog(
      title: Text(title),
      content: Text(message),
      actions: [
        TextButton(
          onPressed: () => Navigator.pop(ctx, false),
          child: const Text('Huỷ'),
        ),
        FilledButton(
          style: destructive
              ? FilledButton.styleFrom(
                  backgroundColor: cs.error,
                  foregroundColor: cs.onError,
                )
              : null,
          onPressed: () => Navigator.pop(ctx, true),
          child: Text(confirmText),
        ),
      ],
    ),
  );
  return ok ?? false;
}

void showSnack(BuildContext context, String message) {
  ScaffoldMessenger.of(context)
    ..hideCurrentSnackBar()
    ..showSnackBar(SnackBar(content: Text(message)));
}

/// Lời nhắc y khoa bắt buộc.
class MedicalDisclaimer extends StatelessWidget {
  const MedicalDisclaimer({super.key});

  static const String text =
      'Kết quả chỉ mang tính tham khảo, không thay thế chẩn đoán y khoa.';

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Container(
      margin: const EdgeInsets.all(16),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: theme.colorScheme.surfaceContainerHighest,
        borderRadius: BorderRadius.circular(12),
      ),
      child: Row(
        children: [
          Icon(Icons.info_outline, color: theme.colorScheme.onSurfaceVariant),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              text,
              style: theme.textTheme.bodySmall?.copyWith(
                fontStyle: FontStyle.italic,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
