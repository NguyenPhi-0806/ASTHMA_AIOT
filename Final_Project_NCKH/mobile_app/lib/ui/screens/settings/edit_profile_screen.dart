import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';
import 'package:provider/provider.dart';

import '../../../models/user_profile.dart';
import '../../../services/auth_service.dart';
import '../../../services/firestore_service.dart';
import '../../widgets/common.dart';
import '../auth/validators.dart';

class EditProfileScreen extends StatefulWidget {
  const EditProfileScreen({super.key});

  @override
  State<EditProfileScreen> createState() => _EditProfileScreenState();
}

class _EditProfileScreenState extends State<EditProfileScreen> {
  Future<UserProfile?>? _future;
  String? _uid;

  @override
  void didChangeDependencies() {
    super.didChangeDependencies();
    final uid = context.read<AuthService>().uid;
    if (uid != null && uid != _uid) {
      _uid = uid;
      _future = context.read<FirestoreService>().profile(uid).first;
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = context.read<AuthService>();
    final uid = _uid;
    if (uid == null) return const SizedBox.shrink();
    return Scaffold(
      appBar: AppBar(title: const Text('Hồ sơ cá nhân')),
      body: FutureBuilder<UserProfile?>(
        future: _future,
        builder: (context, snap) {
          if (snap.hasError) return ErrorView(error: snap.error!);
          if (snap.connectionState != ConnectionState.done) {
            return const Center(child: CircularProgressIndicator());
          }
          final p =
              snap.data ??
              UserProfile(
                uid: uid,
                displayName: auth.user?.displayName ?? '',
                email: auth.user?.email ?? '',
              );
          return _ProfileForm(initial: p);
        },
      ),
    );
  }
}

class _ProfileForm extends StatefulWidget {
  const _ProfileForm({required this.initial});
  final UserProfile initial;

  @override
  State<_ProfileForm> createState() => _ProfileFormState();
}

class _ProfileFormState extends State<_ProfileForm> {
  final _form = GlobalKey<FormState>();
  late final _name = TextEditingController(text: widget.initial.displayName);
  late final _phone = TextEditingController(text: widget.initial.phone ?? '');
  late final _birthYear = TextEditingController(
    text: widget.initial.birthYear?.toString() ?? '',
  );
  late final _emergency = TextEditingController(
    text: widget.initial.emergencyContact ?? '',
  );
  bool _busy = false;

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    _birthYear.dispose();
    _emergency.dispose();
    super.dispose();
  }

  String? _opt(TextEditingController c) {
    final t = c.text.trim();
    return t.isEmpty ? null : t;
  }

  Future<void> _save() async {
    if (!_form.currentState!.validate()) return;
    setState(() => _busy = true);
    final auth = context.read<AuthService>();
    final db = context.read<FirestoreService>();
    final p = UserProfile(
      uid: widget.initial.uid,
      displayName: _name.text.trim(),
      email: widget.initial.email,
      phone: _opt(_phone),
      birthYear: parseBirthYear(_birthYear.text),
      emergencyContact: _opt(_emergency),
      notifyEnabled: widget.initial.notifyEnabled,
    );
    try {
      final fields = p.toEditableMap();
      // Hồ sơ chưa tồn tại (vd. lỗi lúc đăng ký) -> tạo đủ trường.
      if (widget.initial.createdAt == null) {
        fields['email'] = p.email;
        fields['notifyEnabled'] = p.notifyEnabled;
      }
      await db.updateProfile(p.uid, fields);
      await auth.updateDisplayName(p.displayName);
      if (!mounted) return;
      showSnack(context, 'Đã lưu hồ sơ.');
      context.pop();
    } catch (e) {
      if (mounted) showSnack(context, friendlyError(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Form(
      key: _form,
      child: ListView(
        padding: const EdgeInsets.all(24),
        children: [
          TextFormField(
            initialValue: widget.initial.email,
            enabled: false,
            decoration: const InputDecoration(
              labelText: 'Email',
              prefixIcon: Icon(Icons.email_outlined),
            ),
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _name,
            textCapitalization: TextCapitalization.words,
            decoration: const InputDecoration(
              labelText: 'Họ tên *',
              prefixIcon: Icon(Icons.person_outline),
            ),
            validator: validateRequiredName,
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _phone,
            keyboardType: TextInputType.phone,
            decoration: const InputDecoration(
              labelText: 'Số điện thoại',
              prefixIcon: Icon(Icons.phone_outlined),
            ),
            validator: validateOptionalPhone,
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _birthYear,
            keyboardType: TextInputType.number,
            decoration: const InputDecoration(
              labelText: 'Năm sinh',
              prefixIcon: Icon(Icons.cake_outlined),
            ),
            validator: validateOptionalBirthYear,
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _emergency,
            decoration: const InputDecoration(
              labelText: 'Người liên hệ khẩn cấp',
              hintText: 'VD: Mẹ - 0901 234 567',
              prefixIcon: Icon(Icons.contact_emergency_outlined),
            ),
          ),
          const SizedBox(height: 32),
          FilledButton(
            onPressed: _busy ? null : _save,
            child: _busy
                ? const SizedBox.square(
                    dimension: 22,
                    child: CircularProgressIndicator(strokeWidth: 2),
                  )
                : const Text('Lưu'),
          ),
        ],
      ),
    );
  }
}
