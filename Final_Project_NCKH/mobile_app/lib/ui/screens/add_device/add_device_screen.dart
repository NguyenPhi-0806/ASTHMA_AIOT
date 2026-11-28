import 'dart:async';
import 'dart:convert';

import 'package:flutter/material.dart';
import 'package:flutter_blue_plus/flutter_blue_plus.dart';
import 'package:go_router/go_router.dart';
import 'package:permission_handler/permission_handler.dart';
import 'package:provider/provider.dart';

import '../../../core/ble_protocol.dart';
import '../../../services/auth_service.dart';
import '../../../services/ble_service.dart';
import '../../../services/firestore_service.dart';
import '../../widgets/common.dart';

/// Thời gian tối đa từ lúc gửi CONFIG tới khi nhận `linked`.
const int kProvisionTimeoutSec = 60;

enum _Phase { intro, scanning, connecting, form, provisioning }

/// Wizard thêm thiết bị qua BLE:
/// hướng dẫn → quét → kết nối & đọc INFO → nhập WiFi → gửi CONFIG &
/// theo dõi STATUS → ghi `users/{uid}/devices/{device_uid}` → về Home.
class AddDeviceScreen extends StatefulWidget {
  const AddDeviceScreen({super.key});

  @override
  State<AddDeviceScreen> createState() => _AddDeviceScreenState();
}

class _AddDeviceScreenState extends State<AddDeviceScreen> {
  _Phase _phase = _Phase.intro;
  String? _error;
  bool _errorNeedsSettings = false;
  bool _preparing = false;

  // Quét
  StreamSubscription<List<ScanResult>>? _scanSub;
  StreamSubscription<bool>? _scanningSub;
  List<ScanResult> _results = const [];
  bool _scanning = false;

  // Kết nối
  BleProvisioningClient? _client;
  StreamSubscription<BluetoothConnectionState>? _connSub;
  String _bleName = '';
  DeviceInfo? _info;

  // Form
  final _formKey = GlobalKey<FormState>();
  final _ssid = TextEditingController();
  final _pass = TextEditingController();
  final _name = TextEditingController();
  final _blynk = TextEditingController();
  bool _obscure = true;

  // Provisioning
  ProvisionConfig? _config;
  ProvisionProgress _progress = ProvisionProgress.initial;
  StreamSubscription<ProvisionStatus>? _statusSub;
  Timer? _timeoutTimer;
  Timer? _countdownTimer;
  Timer? _pollTimer;
  int _remaining = kProvisionTimeoutSec;
  bool _sending = false;
  bool _completed = false;
  String _ip = '';

  /// STATUS đọc được ngay trước khi ghi CONFIG (trạng thái cũ, vd. lỗi của
  /// lần thử trước). Bỏ qua các giá trị trùng nó cho tới khi thấy trạng thái mới.
  String? _staleStatusJson;
  bool _freshSeen = false;

  @override
  void dispose() {
    _cancelProvisionTimers();
    _statusSub?.cancel();
    _scanSub?.cancel();
    _scanningSub?.cancel();
    _connSub?.cancel();
    BleScanner.stopScan();
    _client?.disconnect();
    for (final c in [_ssid, _pass, _name, _blynk]) {
      c.dispose();
    }
    super.dispose();
  }

  // ------------------------------------------------------------ bước (b) --

  Future<void> _prepareAndScan() async {
    setState(() {
      _preparing = true;
      _error = null;
      _errorNeedsSettings = false;
    });
    try {
      await BleScanner.ensureReady();
      if (!mounted) return;
      await _startScan();
    } on BleFailure catch (e) {
      if (mounted) {
        setState(() {
          _error = e.message;
          _errorNeedsSettings = e.needsSettings;
        });
      }
    } finally {
      if (mounted) setState(() => _preparing = false);
    }
  }

  Future<void> _startScan() async {
    await _scanSub?.cancel();
    await _scanningSub?.cancel();
    setState(() {
      _phase = _Phase.scanning;
      _results = const [];
      _error = null;
    });
    _scanSub = BleScanner.results.listen((r) {
      if (!mounted) return;
      final sorted = [...r]..sort((a, b) => b.rssi.compareTo(a.rssi));
      setState(() => _results = sorted);
    });
    _scanningSub = BleScanner.isScanning.listen((s) {
      if (mounted) setState(() => _scanning = s);
    });
    try {
      await BleScanner.startScan();
    } on BleFailure catch (e) {
      if (mounted) setState(() => _error = e.message);
    }
  }

  // ------------------------------------------------------------ bước (c) --

  Future<void> _connect(ScanResult r) async {
    await BleScanner.stopScan();
    await _connSub?.cancel();
    await _client?.disconnect();
    final client = BleProvisioningClient(r.device);
    setState(() {
      _phase = _Phase.connecting;
      _bleName = BleScanner.nameOf(r);
      _client = client;
      _error = null;
    });
    try {
      final info = await client.connectAndReadInfo();
      if (!mounted) return;
      _connSub = client.connectionState.listen(_onConnectionState);
      setState(() {
        _info = info;
        if (_name.text.trim().isEmpty) _name.text = _bleName;
        _phase = _Phase.form;
      });
    } catch (e) {
      await client.disconnect();
      if (!mounted) return;
      setState(() {
        _phase = _Phase.scanning;
        _error = e is BleFailure ? e.message : 'Không kết nối được thiết bị: $e';
      });
    }
  }

  void _onConnectionState(BluetoothConnectionState s) {
    if (s != BluetoothConnectionState.disconnected || !mounted) return;
    if (_completed) return;
    if (_phase == _Phase.provisioning && !_progress.failed && !_sending) {
      _fail(
        'Mất kết nối Bluetooth với thiết bị. Hãy giữ nút SLEEP 3 giây để vào '
        'lại chế độ KET NOI APP rồi bấm Thử lại.',
      );
    }
  }

  // ------------------------------------------------------- bước (d), (e) --

  Future<void> _submitForm() async {
    if (!_formKey.currentState!.validate()) return;
    final uid = context.read<AuthService>().uid;
    if (uid == null) {
      showSnack(context, 'Phiên đăng nhập đã hết. Vui lòng đăng nhập lại.');
      return;
    }
    final ssid = _ssid.text.trim().isEmpty ? '' : _ssid.text;
    final cfg = ProvisionConfig(
      ssid: ssid,
      pass: ssid.isEmpty ? '' : _pass.text,
      owner: uid,
      name: _name.text.trim(),
      blynk: _blynk.text.trim(),
    );
    final err = cfg.validate();
    if (err != null) {
      showSnack(context, err);
      return;
    }
    FocusScope.of(context).unfocus();
    _config = cfg;
    setState(() => _phase = _Phase.provisioning);
    await _runProvisioning();
  }

  Future<void> _runProvisioning() async {
    final client = _client;
    final cfg = _config;
    if (client == null || cfg == null) return;
    _cancelProvisionTimers();
    setState(() {
      _progress = ProvisionProgress.initial;
      _sending = true;
      _completed = false;
      _remaining = kProvisionTimeoutSec;
      _ip = '';
    });
    try {
      if (!client.isConnected) {
        final info = await client.connectAndReadInfo();
        _info = info;
      }
      await _statusSub?.cancel();
      final stream = await client.subscribeStatus();
      _statusSub = stream.listen(_onStatus);
      _freshSeen = false;
      _staleStatusJson = null;
      try {
        final st = await client.readStatus();
        if (st != null) _staleStatusJson = jsonEncode(st.toJson());
      } catch (_) {}
      await client.writeConfig(cfg);
      if (!mounted) return;
      setState(() => _sending = false);
      _startProvisionTimers();
    } on BleFailure catch (e) {
      if (!mounted) return;
      setState(() => _sending = false);
      _fail(e.message);
    } catch (e) {
      if (!mounted) return;
      setState(() => _sending = false);
      _fail('Không gửi được cấu hình: $e');
    }
  }

  void _startProvisionTimers() {
    _timeoutTimer = Timer(const Duration(seconds: kProvisionTimeoutSec), () {
      if (!_completed && !_progress.failed) {
        _fail(
          'Quá $kProvisionTimeoutSec giây chưa hoàn tất. Kiểm tra tên/mật khẩu '
          'WiFi (chỉ 2.4 GHz), đặt thiết bị gần bộ phát rồi thử lại.',
        );
      }
    });
    _countdownTimer = Timer.periodic(const Duration(seconds: 1), (_) {
      if (mounted && _remaining > 0) setState(() => _remaining--);
    });
    // Dự phòng nếu notify bị lỡ: đọc STATUS định kỳ (kết quả đi qua _onStatus).
    _pollTimer = Timer.periodic(const Duration(seconds: 4), (_) async {
      final c = _client;
      if (c == null || !c.isConnected || _completed) return;
      try {
        await c.readStatus();
      } catch (_) {}
    });
  }

  void _cancelProvisionTimers() {
    _timeoutTimer?.cancel();
    _countdownTimer?.cancel();
    _pollTimer?.cancel();
    _timeoutTimer = null;
    _countdownTimer = null;
    _pollTimer = null;
  }

  void _onStatus(ProvisionStatus s) {
    if (!mounted || _completed) return;
    // Trước khi CONFIG được ghi xong, mọi STATUS đều là trạng thái cũ.
    if (_sending) return;
    if (!_freshSeen) {
      if (_staleStatusJson != null &&
          jsonEncode(s.toJson()) == _staleStatusJson) {
        return;
      }
      _freshSeen = true;
    }
    if (s.ip.isNotEmpty) _ip = s.ip;
    if (s.state == ProvisionState.linked) {
      _onLinked(s);
      return;
    }
    if (_progress.failed) return;
    final next = ProvisionProgress.fromStatus(
      s,
      previousStep: _progress.activeStep,
    );
    if (next.failed) _cancelProvisionTimers();
    setState(() => _progress = next);
  }

  void _fail(String message, {int? step}) {
    _cancelProvisionTimers();
    if (!mounted) return;
    setState(() {
      _progress = ProvisionProgress(
        activeStep: step ?? _progress.activeStep,
        failed: true,
        errorMessage: message,
      );
    });
  }

  // ------------------------------------------------------------ bước (f) --

  Future<void> _onLinked(ProvisionStatus s) async {
    _completed = true;
    _cancelProvisionTimers();
    final deviceUid = s.deviceUid.isNotEmpty
        ? s.deviceUid
        : (_info?.deviceUid ?? '');
    final uid = context.read<AuthService>().uid;
    final db = context.read<FirestoreService>();
    if (deviceUid.isEmpty || uid == null) {
      _completed = false;
      _fail(
        'Thiết bị báo đã liên kết nhưng không gửi mã thiết bị (device_uid). '
        'Vui lòng thử lại.',
        step: 3,
      );
      return;
    }
    setState(() => _progress = const ProvisionProgress(activeStep: 3));
    final name = _config?.name ?? _name.text.trim();
    try {
      await db
          .linkDevice(
            uid: uid,
            deviceUid: deviceUid,
            name: name,
            mac: _info?.mac ?? '',
          )
          .timeout(const Duration(seconds: 15));
    } on TimeoutException {
      // Ghi đã nằm trong hàng đợi offline của Firestore, sẽ tự đồng bộ.
    } catch (e) {
      _completed = false;
      _fail('Không lưu được liên kết vào tài khoản: ${friendlyError(e)}', step: 3);
      return;
    }
    if (!mounted) return;
    setState(() {
      _progress = ProvisionProgress(
        activeStep: provisionStepLabels.length,
        done: true,
      );
    });
    await _statusSub?.cancel();
    await _connSub?.cancel();
    await _client?.disconnect();
    await Future<void>.delayed(const Duration(milliseconds: 1200));
    if (!mounted) return;
    final messenger = ScaffoldMessenger.of(context);
    context.go('/home');
    messenger.showSnackBar(
      SnackBar(content: Text('Đã thêm thiết bị "$name".')),
    );
  }

  void _editWifi() {
    _cancelProvisionTimers();
    _statusSub?.cancel();
    _statusSub = null;
    setState(() => _phase = _Phase.form);
  }

  // ------------------------------------------------------------------ UI --

  @override
  Widget build(BuildContext context) {
    final Widget body;
    switch (_phase) {
      case _Phase.intro:
        body = _buildIntro(context);
      case _Phase.scanning:
        body = _buildScan(context);
      case _Phase.connecting:
        body = _buildConnecting(context);
      case _Phase.form:
        body = _buildForm(context);
      case _Phase.provisioning:
        body = _buildProvisioning(context);
    }
    return Scaffold(
      appBar: AppBar(title: const Text('Thêm thiết bị')),
      body: SafeArea(child: body),
    );
  }

  Widget _errorBanner(String message, {bool settings = false}) {
    final cs = Theme.of(context).colorScheme;
    return Card(
      color: cs.errorContainer,
      margin: const EdgeInsets.symmetric(vertical: 8),
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Icon(Icons.error_outline, color: cs.onErrorContainer),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    message,
                    style: TextStyle(color: cs.onErrorContainer),
                  ),
                ),
              ],
            ),
            if (settings)
              Align(
                alignment: Alignment.centerRight,
                child: TextButton(
                  onPressed: openAppSettings,
                  child: const Text('Mở cài đặt ứng dụng'),
                ),
              ),
          ],
        ),
      ),
    );
  }

  Widget _buildIntro(BuildContext context) {
    final theme = Theme.of(context);
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Icon(
          Icons.bluetooth_searching,
          size: 80,
          color: theme.colorScheme.primary,
        ),
        const SizedBox(height: 16),
        Text(
          'Đưa thiết bị vào chế độ kết nối',
          style: theme.textTheme.titleLarge,
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 24),
        const _NumberedStep(n: 1, text: 'Bật thiết bị Asthma AIoT.'),
        const _NumberedStep(
          n: 2,
          text:
              'Giữ nút SLEEP 3 giây đến khi màn hình hiện KET NOI APP.',
          bold: true,
        ),
        const _NumberedStep(
          n: 3,
          text: 'Để điện thoại gần thiết bị (dưới 1 mét) và bật Bluetooth.',
        ),
        const SizedBox(height: 16),
        if (_error != null)
          _errorBanner(_error!, settings: _errorNeedsSettings),
        const SizedBox(height: 16),
        FilledButton.icon(
          onPressed: _preparing ? null : _prepareAndScan,
          icon: _preparing
              ? const SizedBox.square(
                  dimension: 20,
                  child: CircularProgressIndicator(strokeWidth: 2),
                )
              : const Icon(Icons.search),
          label: const Text('Màn hình đã hiện KET NOI APP — Tìm thiết bị'),
        ),
      ],
    );
  }

  Widget _buildScan(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (_scanning) const LinearProgressIndicator(),
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 16, 16, 8),
          child: Text(
            _scanning ? 'Đang tìm thiết bị ASTHMA-…' : 'Chọn thiết bị của bạn',
            style: theme.textTheme.titleMedium,
          ),
        ),
        if (_error != null)
          Padding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            child: _errorBanner(_error!),
          ),
        Expanded(
          child: _results.isEmpty
              ? EmptyView(
                  icon: Icons.bluetooth_disabled,
                  title: _scanning
                      ? 'Đang quét…'
                      : 'Không tìm thấy thiết bị',
                  message:
                      'Chắc chắn màn hình thiết bị đang hiện KET NOI APP '
                      '(giữ nút SLEEP 3 giây) và điện thoại ở gần.',
                )
              : ListView.builder(
                  itemCount: _results.length,
                  itemBuilder: (_, i) {
                    final r = _results[i];
                    return Card(
                      child: ListTile(
                        leading: const Icon(Icons.bluetooth),
                        title: Text(BleScanner.nameOf(r)),
                        subtitle: Text(
                          'Tín hiệu: ${r.rssi} dBm · ${r.device.remoteId.str}',
                        ),
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () => _connect(r),
                      ),
                    );
                  },
                ),
        ),
        Padding(
          padding: const EdgeInsets.all(16),
          child: OutlinedButton.icon(
            onPressed: _scanning ? null : _startScan,
            icon: const Icon(Icons.refresh),
            label: const Text('Quét lại'),
          ),
        ),
      ],
    );
  }

  Widget _buildConnecting(BuildContext context) {
    return Center(
      child: Column(
        mainAxisSize: MainAxisSize.min,
        children: [
          const CircularProgressIndicator(),
          const SizedBox(height: 24),
          Text(
            'Đang kết nối $_bleName…',
            style: Theme.of(context).textTheme.titleMedium,
          ),
          const SizedBox(height: 8),
          const Text('Đang đọc thông tin thiết bị'),
        ],
      ),
    );
  }

  Widget _buildForm(BuildContext context) {
    final theme = Theme.of(context);
    final info = _info;
    final hasWifi = info?.hasWifi ?? false;
    return Form(
      key: _formKey,
      child: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Card(
            margin: EdgeInsets.zero,
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      const Icon(Icons.bluetooth_connected),
                      const SizedBox(width: 8),
                      Text(_bleName, style: theme.textTheme.titleMedium),
                    ],
                  ),
                  const SizedBox(height: 8),
                  InfoRow(label: 'MAC', value: _orDash(info?.mac)),
                  InfoRow(label: 'Firmware', value: _orDash(info?.fw)),
                  InfoRow(label: 'Mô hình AI', value: _orDash(info?.model)),
                  InfoRow(
                    label: 'WiFi đã lưu',
                    value: hasWifi ? 'Có' : 'Chưa',
                  ),
                ],
              ),
            ),
          ),
          if (info?.ownerSet ?? false)
            Card(
              margin: const EdgeInsets.only(top: 12),
              color: theme.colorScheme.tertiaryContainer,
              child: const ListTile(
                leading: Icon(Icons.info_outline),
                title: Text('Thiết bị đã từng được liên kết'),
                subtitle: Text(
                  'Tiếp tục sẽ liên kết thiết bị với tài khoản của bạn.',
                ),
              ),
            ),
          const SizedBox(height: 12),
          Card(
            margin: EdgeInsets.zero,
            color: const Color(0xFFFFF3E0),
            child: const ListTile(
              leading: Icon(Icons.wifi, color: Color(0xFFEF6C00)),
              title: Text(
                'Chỉ hỗ trợ WiFi 2.4 GHz',
                style: TextStyle(color: Color(0xFF5D4037)),
              ),
              subtitle: Text(
                'Thiết bị không kết nối được mạng 5 GHz. Nếu router phát cả '
                'hai băng tần, hãy chọn mạng 2.4 GHz.',
                style: TextStyle(color: Color(0xFF5D4037)),
              ),
            ),
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _ssid,
            textInputAction: TextInputAction.next,
            decoration: InputDecoration(
              labelText: hasWifi ? 'Tên WiFi (SSID)' : 'Tên WiFi (SSID) *',
              helperText: hasWifi
                  ? 'Để trống để giữ WiFi đã lưu trên thiết bị'
                  : null,
              prefixIcon: const Icon(Icons.wifi),
            ),
            validator: (v) {
              final s = v ?? '';
              if (s.trim().isEmpty) {
                return hasWifi ? null : 'Vui lòng nhập tên WiFi';
              }
              if (ProvisionConfig.utf8Length(s) >
                  ProvisionConfig.maxSsidBytes) {
                return 'Tên WiFi dài tối đa ${ProvisionConfig.maxSsidBytes} byte';
              }
              return null;
            },
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _pass,
            obscureText: _obscure,
            textInputAction: TextInputAction.next,
            decoration: InputDecoration(
              labelText: 'Mật khẩu WiFi',
              helperText: 'Để trống nếu mạng không có mật khẩu',
              prefixIcon: const Icon(Icons.lock_outline),
              suffixIcon: IconButton(
                icon: Icon(_obscure ? Icons.visibility : Icons.visibility_off),
                onPressed: () => setState(() => _obscure = !_obscure),
              ),
            ),
            validator: (v) {
              final p = v ?? '';
              if (_ssid.text.trim().isEmpty || p.isEmpty) return null;
              if (p.length < 8) return 'Mật khẩu WiFi tối thiểu 8 ký tự';
              if (p.length > 64) return 'Mật khẩu WiFi tối đa 64 ký tự';
              return null;
            },
          ),
          const SizedBox(height: 16),
          TextFormField(
            controller: _name,
            textInputAction: TextInputAction.done,
            decoration: const InputDecoration(
              labelText: 'Tên thiết bị *',
              hintText: 'VD: Máy của bố',
              prefixIcon: Icon(Icons.label_outline),
            ),
            validator: (v) {
              final s = v?.trim() ?? '';
              if (s.isEmpty) return 'Vui lòng đặt tên thiết bị';
              if (ProvisionConfig.utf8Length(s) >
                  ProvisionConfig.maxNameBytes) {
                return 'Tên quá dài, hãy rút ngắn (chữ có dấu tính 2–3 byte, '
                    'tối đa ${ProvisionConfig.maxNameBytes} byte)';
              }
              return null;
            },
          ),
          const SizedBox(height: 8),
          ExpansionTile(
            tilePadding: EdgeInsets.zero,
            title: const Text('Nâng cao'),
            children: [
              TextFormField(
                controller: _blynk,
                decoration: const InputDecoration(
                  labelText: 'Blynk token (không bắt buộc)',
                  prefixIcon: Icon(Icons.key_outlined),
                ),
                validator: (v) =>
                    ProvisionConfig.utf8Length(v?.trim() ?? '') >
                        ProvisionConfig.maxBlynkBytes
                    ? 'Token tối đa ${ProvisionConfig.maxBlynkBytes} ký tự'
                    : null,
              ),
              const SizedBox(height: 8),
            ],
          ),
          const SizedBox(height: 16),
          FilledButton.icon(
            onPressed: _submitForm,
            icon: const Icon(Icons.send),
            label: const Text('Gửi cấu hình'),
          ),
        ],
      ),
    );
  }

  static String _orDash(String? s) => (s == null || s.isEmpty) ? '—' : s;

  Widget _buildProvisioning(BuildContext context) {
    final theme = Theme.of(context);
    final p = _progress;
    final running = !p.failed && !p.done;
    return ListView(
      padding: const EdgeInsets.all(24),
      children: [
        Text(
          p.done
              ? 'Đã thêm thiết bị!'
              : p.failed
              ? 'Chưa hoàn tất'
              : 'Đang cài đặt thiết bị…',
          style: theme.textTheme.titleLarge,
          textAlign: TextAlign.center,
        ),
        const SizedBox(height: 24),
        for (var i = 0; i < provisionStepLabels.length; i++)
          _StepRow(
            label: provisionStepLabels[i],
            subtitle: i == 0 && _ip.isNotEmpty ? 'IP: $_ip' : null,
            state: _stepState(i, p),
          ),
        const SizedBox(height: 16),
        if (running) ...[
          LinearProgressIndicator(
            value: _sending ? null : _remaining / kProvisionTimeoutSec,
          ),
          const SizedBox(height: 8),
          Text(
            _sending
                ? 'Đang gửi cấu hình qua Bluetooth…'
                : 'Thời gian chờ còn lại: $_remaining giây',
            textAlign: TextAlign.center,
            style: theme.textTheme.bodySmall,
          ),
        ],
        if (p.failed) ...[
          _errorBanner(p.errorMessage ?? 'Đã xảy ra lỗi.'),
          const SizedBox(height: 8),
          FilledButton.icon(
            onPressed: _sending ? null : _runProvisioning,
            icon: const Icon(Icons.refresh),
            label: const Text('Thử lại'),
          ),
          const SizedBox(height: 8),
          OutlinedButton.icon(
            onPressed: _editWifi,
            icon: const Icon(Icons.edit),
            label: const Text('Sửa thông tin WiFi'),
          ),
          const SizedBox(height: 8),
          TextButton(
            onPressed: () => context.pop(),
            child: const Text('Huỷ'),
          ),
        ],
        if (p.done)
          Icon(Icons.check_circle, size: 72, color: theme.colorScheme.primary),
      ],
    );
  }

  _StepState _stepState(int i, ProvisionProgress p) {
    if (p.done || i < p.activeStep) return _StepState.done;
    if (i == p.activeStep) return p.failed ? _StepState.failed : _StepState.active;
    return _StepState.pending;
  }
}

enum _StepState { pending, active, done, failed }

class _StepRow extends StatelessWidget {
  const _StepRow({required this.label, required this.state, this.subtitle});

  final String label;
  final String? subtitle;
  final _StepState state;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final Widget leading;
    switch (state) {
      case _StepState.pending:
        leading = Icon(Icons.radio_button_unchecked, color: cs.outline);
      case _StepState.active:
        leading = const SizedBox.square(
          dimension: 24,
          child: CircularProgressIndicator(strokeWidth: 2.5),
        );
      case _StepState.done:
        leading = const Icon(Icons.check_circle, color: Color(0xFF2E7D32));
      case _StepState.failed:
        leading = Icon(Icons.cancel, color: cs.error);
    }
    return ListTile(
      leading: SizedBox(width: 28, child: Center(child: leading)),
      title: Text(
        label,
        style: TextStyle(
          fontWeight: state == _StepState.active
              ? FontWeight.bold
              : FontWeight.normal,
          color: state == _StepState.pending ? cs.outline : null,
        ),
      ),
      subtitle: subtitle == null ? null : Text(subtitle!),
    );
  }
}

class _NumberedStep extends StatelessWidget {
  const _NumberedStep({required this.n, required this.text, this.bold = false});

  final int n;
  final String text;
  final bool bold;

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.symmetric(vertical: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          CircleAvatar(radius: 14, child: Text('$n')),
          const SizedBox(width: 12),
          Expanded(
            child: Text(
              text,
              style: TextStyle(
                fontSize: 16,
                fontWeight: bold ? FontWeight.bold : FontWeight.normal,
              ),
            ),
          ),
        ],
      ),
    );
  }
}
