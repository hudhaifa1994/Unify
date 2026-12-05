import 'dart:convert';
import 'dart:io';
import 'package:file_picker/file_picker.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/export/local_desktop_exporter.dart';
import '../../core/network/api_client.dart';
import '../../core/sync/offline_sync_service.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';
import 'device_linking_dialog.dart';

class ArchiveScreen extends ConsumerWidget {
  const ArchiveScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final api = ref.read(apiClientProvider);
    return FutureBuilder(
      future: api.dio.get('/attachments'),
      builder: (_, snap) {
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        final items = List<Map<String, dynamic>>.from(snap.data!.data);
        return ListView.builder(
          padding: const EdgeInsets.all(20),
          itemCount: items.length,
          itemBuilder: (_, i) => Card(
            child: ListTile(
              leading: const Icon(Icons.folder_open, color: AkkadColors.royalBlue),
              title: Text(items[i]['original_filename'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text('${items[i]['program_name']} • ${items[i]['doc_type']}'),
              trailing: IconButton(
                icon: const Icon(Icons.download_rounded, color: AkkadColors.deepNavy),
                onPressed: () async {
                  final token = await api.readAccessToken();
                  await launchUrl(Uri.parse('${api.baseUrl}/attachments/${items[i]['id']}/download?token=$token'), mode: LaunchMode.externalApplication);
                },
              ),
            ),
          ),
        );
      },
    );
  }
}

class UsersScreen extends ConsumerStatefulWidget {
  const UsersScreen({super.key});
  @override
  ConsumerState<UsersScreen> createState() => _UsersScreenState();
}

class _UsersScreenState extends ConsumerState<UsersScreen> with SingleTickerProviderStateMixin {
  late TabController _tabs;
  List<Map<String, dynamic>> _users = [];
  List<Map<String, dynamic>> _roles = [];
  List<Map<String, dynamic>> _programs = [];
  List<Map<String, dynamic>> _approvals = [];
  List<Map<String, dynamic>> _audit = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 3, vsync: this);
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    final api = ref.read(apiClientProvider).dio;
    try {
      final res = await Future.wait([
        api.get('/users'),
        api.get('/approvals?status=pending'),
        api.get('/audit-logs?limit=80'),
        api.get('/roles'),
        api.get('/programs'),
      ]);
      setState(() {
        _users = List<Map<String, dynamic>>.from(res[0].data);
        _approvals = List<Map<String, dynamic>>.from(res[1].data);
        _audit = List<Map<String, dynamic>>.from(res[2].data);
        _roles = List<Map<String, dynamic>>.from(res[3].data);
        _programs = List<Map<String, dynamic>>.from(res[4].data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showCreateUserDialog() async {
    final fullCtrl = TextEditingController();
    final userCtrl = TextEditingController();
    final emailCtrl = TextEditingController();
    final passCtrl = TextEditingController(text: r'Prod@2026!');
    String roleCode = 'program_production_manager';
    int? roleId = _roles.isNotEmpty
        ? (_roles.firstWhere((r) => r['code'] == 'program_production_manager', orElse: () => _roles.first)['id'] as int?)
        : null;
    int? programId = _programs.isNotEmpty ? _programs.first['id'] as int : null;

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) {
          final isPm = roleCode == 'program_production_manager';
          return AlertDialog(
            title: const Text('إنشاء مستخدم جديد / تعيين مدير إنتاج برنامج'),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  TextField(controller: fullCtrl, decoration: const InputDecoration(labelText: 'الاسم الكامل *')),
                  const SizedBox(height: 10),
                  TextField(controller: userCtrl, decoration: const InputDecoration(labelText: 'اسم المستخدم (انجليزي) *')),
                  const SizedBox(height: 10),
                  TextField(controller: emailCtrl, decoration: const InputDecoration(labelText: 'البريد الإلكتروني')),
                  const SizedBox(height: 10),
                  TextField(controller: passCtrl, decoration: const InputDecoration(labelText: 'كلمة المرور *')),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<String>(
                    value: roleCode,
                    decoration: const InputDecoration(labelText: 'الدور والصلاحية *'),
                    items: (_roles.isNotEmpty
                            ? _roles
                            : const [
                                {'id': 4, 'code': 'program_production_manager', 'name_ar': 'مدير إنتاج برنامج (المصروفات والديون فقط)'},
                                {'id': 3, 'code': 'financial_manager', 'name_ar': 'المدير المالي'},
                                {'id': 5, 'code': 'auditor', 'name_ar': 'المراجع والمدقق'},
                                {'id': 1, 'code': 'system_admin', 'name_ar': 'مدير النظام'},
                              ])
                        .map((r) => DropdownMenuItem(value: r['code'].toString(), child: Text(r['name_ar'].toString())))
                        .toList(),
                    onChanged: (v) {
                      if (v != null) {
                        final match = _roles.where((r) => r['code'] == v).toList();
                        setS(() {
                          roleCode = v;
                          roleId = match.isNotEmpty ? match.first['id'] as int? : null;
                        });
                      }
                    },
                  ),
                  if (isPm && _programs.isNotEmpty) ...[
                    const SizedBox(height: 10),
                    DropdownButtonFormField<int>(
                      value: programId,
                      decoration: const InputDecoration(labelText: 'البرنامج المخصّص لمدير الإنتاج *'),
                      items: _programs.map((p) => DropdownMenuItem(value: p['id'] as int, child: Text('${p['name']} (${p['code']})'))).toList(),
                      onChanged: (v) => setS(() => programId = v),
                    ),
                    const SizedBox(height: 6),
                    const Text(
                      'سيُقيَّد هذا الحساب ببرنامجه فقط (صفحتا المصروفات والديون) مع مزامنة فورية تلقائية لحساب المدير.',
                      style: TextStyle(fontSize: 11.5, color: AkkadColors.royalBlue),
                    ),
                  ],
                ],
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
              ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('إنشاء الحساب')),
            ],
          );
        },
      ),
    );

    if (ok == true && fullCtrl.text.trim().isNotEmpty && userCtrl.text.trim().isNotEmpty) {
      try {
        await ref.read(apiClientProvider).dio.post('/users', data: {
          'username': userCtrl.text.trim(),
          'full_name': fullCtrl.text.trim(),
          'email': emailCtrl.text.trim().isNotEmpty ? emailCtrl.text.trim() : '${userCtrl.text.trim()}@alakkad.media',
          'password': passCtrl.text,
          'role_code': roleCode,
          if (roleId != null) 'role_ids': [roleId],
          if (roleCode == 'program_production_manager' && programId != null) 'program_id': programId,
        });
        await _load();
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم إنشاء حساب المستخدم وتعيين صلاحياته بنجاح.')));
        }
      } catch (e) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر إنشاء المستخدم: $e')));
        }
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: user?.can('users.manage') == true
          ? FloatingActionButton.extended(
              onPressed: _showCreateUserDialog,
              backgroundColor: AkkadColors.royalBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.person_add_alt_1_rounded),
              label: const Text('إنشاء مستخدم / مدير إنتاج'),
            )
          : null,
      body: Column(
        children: [
          TabBar(
            controller: _tabs,
            labelColor: AkkadColors.deepNavy,
            indicatorColor: AkkadColors.royalBlue,
            tabs: [
              Tab(text: 'المستخدمون (${_users.length})'),
              Tab(text: 'الاعتمادات المعلقة (${_approvals.length})'),
              Tab(text: 'سجل التدقيق (${_audit.length})'),
            ],
          ),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : TabBarView(
                    controller: _tabs,
                    children: [
                      ListView.builder(
                        padding: const EdgeInsets.all(20),
                        itemCount: _users.length,
                        itemBuilder: (_, i) {
                          final u = _users[i];
                          final roles = List<Map<String, dynamic>>.from(u['roles'] ?? []);
                          final assignedProgs = List<Map<String, dynamic>>.from(u['assigned_programs'] ?? []);
                          final progTag = assignedProgs.isNotEmpty
                              ? ' • مخصص لبرنامج: ${assignedProgs.map((p) => p['name']).join('، ')}'
                              : '';
                          return Card(
                            child: ListTile(
                              leading: const CircleAvatar(backgroundColor: AkkadColors.deepNavy, child: Icon(Icons.person, color: Colors.white)),
                              title: Text(u['full_name'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text('${u['username']} • ${roles.map((r) => r['name_ar']).join('، ')}$progTag'),
                              trailing: AkkadStatusBadge(status: u['is_active'] == false ? 'cancelled' : 'active'),
                            ),
                          );
                        },
                      ),
                      ListView.builder(
                        padding: const EdgeInsets.all(20),
                        itemCount: _approvals.length,
                        itemBuilder: (_, i) {
                          final r = _approvals[i];
                          return Card(
                            child: ListTile(
                              title: Text(r['title'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text('${r['program_name']} • ${r['summary']}'),
                              trailing: user?.can('approvals.decide') == true
                                  ? Wrap(
                                      spacing: 6,
                                      children: [
                                        ElevatedButton(
                                          onPressed: () async {
                                            await ref.read(apiClientProvider).dio.post('/approvals/${r['id']}/approve', data: {});
                                            await _load();
                                          },
                                          child: const Text('اعتماد'),
                                        ),
                                        OutlinedButton(
                                          onPressed: () async {
                                            await ref.read(apiClientProvider).dio.post('/approvals/${r['id']}/reject', data: {'notes': 'مرفوض من الإدارة'});
                                            await _load();
                                          },
                                          child: const Text('رفض'),
                                        ),
                                      ],
                                    )
                                  : null,
                            ),
                          );
                        },
                      ),
                      ListView.builder(
                        padding: const EdgeInsets.all(20),
                        itemCount: _audit.length,
                        itemBuilder: (_, i) => Card(
                          child: ListTile(
                            title: Text('${_audit[i]['actor_username']} • ${_audit[i]['action']}'),
                            subtitle: Text(_audit[i]['summary'].toString()),
                          ),
                        ),
                      ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}

class NotificationsScreen extends ConsumerStatefulWidget {
  const NotificationsScreen({super.key});
  @override
  ConsumerState<NotificationsScreen> createState() => _NotificationsScreenState();
}

class _NotificationsScreenState extends ConsumerState<NotificationsScreen> {
  List<Map<String, dynamic>> _items = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/notifications');
      setState(() {
        _items = List<Map<String, dynamic>>.from(resp.data['items'] ?? []);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(20, 14, 20, 4),
          child: Row(
            children: [
              ElevatedButton.icon(
                onPressed: () async {
                  await ref.read(apiClientProvider).dio.post('/notifications/sweep-alerts');
                  await _load();
                },
                icon: const Icon(Icons.refresh_rounded, size: 16),
                label: const Text('فحص المتأخرات الآن'),
              ),
              const SizedBox(width: 10),
              OutlinedButton(
                onPressed: () async {
                  await ref.read(apiClientProvider).dio.post('/notifications/read-all');
                  await _load();
                },
                child: const Text('تعليم الكل كمقروء'),
              ),
            ],
          ),
        ),
        Expanded(
          child: _loading
              ? const Center(child: CircularProgressIndicator())
              : ListView.builder(
                  padding: const EdgeInsets.all(20),
                  itemCount: _items.length,
                  itemBuilder: (_, i) => Card(
                    child: ListTile(
                      leading: Icon(Icons.notifications_active, color: _items[i]['severity'] == 'danger' ? AkkadColors.danger : AkkadColors.orange),
                      title: Text(_items[i]['title'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                      subtitle: Text(_items[i]['message'].toString()),
                    ),
                  ),
                ),
        ),
      ],
    );
  }
}

class SettingsScreen extends ConsumerStatefulWidget {
  const SettingsScreen({super.key});
  @override
  ConsumerState<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends ConsumerState<SettingsScreen> {
  Map<String, dynamic>? _data;
  Map<String, dynamic>? _me;
  List<Map<String, dynamic>> _backups = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    final api = ref.read(apiClientProvider).dio;
    try {
      final s = await api.get('/settings');
      final meResp = await api.get('/auth/me');
      List<Map<String, dynamic>> b = [];
      if (ref.read(authProvider).user?.can('backup.manage') == true) {
        final br = await api.get('/backups');
        b = List<Map<String, dynamic>>.from(br.data);
      }
      setState(() {
        _data = Map<String, dynamic>.from(s.data);
        _me = Map<String, dynamic>.from(meResp.data);
        _backups = b;
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showChangePasswordDialog() async {
    final curCtrl = TextEditingController();
    final newCtrl = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('تغيير كلمة المرور'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: curCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'كلمة المرور الحالية *')),
            const SizedBox(height: 10),
            TextField(controller: newCtrl, obscureText: true, decoration: const InputDecoration(labelText: 'كلمة المرور الجديدة (8+ أحرف) *')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تحديث')),
        ],
      ),
    );
    if (ok == true && curCtrl.text.isNotEmpty && newCtrl.text.length >= 8) {
      try {
        await ref.read(apiClientProvider).dio.post('/auth/change-password', data: {
          'current_password': curCtrl.text,
          'new_password': newCtrl.text,
        });
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم تغيير كلمة المرور بنجاح.')));
        }
      } catch (_) {
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تعذر تغيير كلمة المرور؛ تحقق من كلمة المرور الحالية.')));
        }
      }
    }
  }

  Future<void> _show2faDialog() async {
    final api = ref.read(apiClientProvider).dio;
    final enabled = _me?['totp_enabled'] == true;
    final codeCtrl = TextEditingController();

    if (!enabled) {
      final setupResp = await api.post('/auth/2fa/setup');
      final secret = setupResp.data['secret'].toString();
      if (!mounted) return;
      final ok = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('تفعيل المصادقة الثنائية (2FA)'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              const Text('1. أضف هذا المفتاح السري في تطبيق Authenticator:', style: TextStyle(fontSize: 12)),
              const SizedBox(height: 6),
              SelectableText(secret, style: const TextStyle(fontWeight: FontWeight.w800, letterSpacing: 1.4)),
              const SizedBox(height: 12),
              TextField(
                controller: codeCtrl,
                keyboardType: TextInputType.number,
                maxLength: 6,
                decoration: const InputDecoration(labelText: '2. أدخل الرمز السداسي للتأكيد *'),
              ),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تفعيل')),
          ],
        ),
      );
      if (ok == true && codeCtrl.text.trim().length == 6) {
        await api.post('/auth/2fa/enable', data: {'code': codeCtrl.text.trim()});
        await _load();
      }
    } else {
      final ok = await showDialog<bool>(
        context: context,
        builder: (ctx) => AlertDialog(
          title: const Text('تعطيل المصادقة الثنائية (2FA)'),
          content: TextField(
            controller: codeCtrl,
            keyboardType: TextInputType.number,
            maxLength: 6,
            decoration: const InputDecoration(labelText: 'أدخل الرمز السداسي الحالي لتأكيد التعطيل *'),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تعطيل')),
          ],
        ),
      );
      if (ok == true && codeCtrl.text.trim().length == 6) {
        await api.post('/auth/2fa/disable', data: {'code': codeCtrl.text.trim()});
        await _load();
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final syncQueue = ref.watch(offlineSyncProvider);
    final user = ref.watch(authProvider).user;
    if (_loading) return const Center(child: CircularProgressIndicator());
    final currencies = List<Map<String, dynamic>>.from(_data?['currencies'] ?? []);

    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        Card(
          color: AkkadColors.deepNavy,
          child: const Padding(
            padding: EdgeInsets.all(20),
            child: Row(
              children: [
                AkkadLogo(size: 72, variant: 'header'),
                SizedBox(width: 16),
                Expanded(
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('العقاد – النظام المحاسبي', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: AkkadColors.gold)),
                      Text('AL AKKAD – ACCOUNTING SYSTEM v1.3.0', style: TextStyle(color: Colors.white70)),
                      Text('شركة العقاد للإنتاج الإعلامي والفني', style: TextStyle(color: AkkadColors.lightBlue)),
                    ],
                  ),
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: ListTile(
            leading: Icon(
              ref.watch(apiClientProvider).localMode ? Icons.devices_other_rounded : Icons.cloud_done_rounded,
              color: ref.watch(apiClientProvider).localMode ? AkkadColors.orange : AkkadColors.success,
              size: 28,
            ),
            title: const Text('ربط الأجهزة والمزامنة الفورية للحسابات', style: TextStyle(fontWeight: FontWeight.w800)),
            subtitle: Text(
              ref.watch(apiClientProvider).localMode
                  ? 'يعمل حالياً بالوضع المحلي — اضغط للربط بالخادم المركزي لمزامنة الحسابات بين جميع الأجهزة.'
                  : 'مربوط بالخادم المركزي (${ref.watch(apiClientProvider).baseUrl}) — الحسابات والبيانات متزامنة تلقائياً.',
              style: const TextStyle(fontSize: 12),
            ),
            trailing: ElevatedButton.icon(
              onPressed: () async {
                await showDeviceLinkingDialog(context, ref);
                if (mounted) setState(() {});
              },
              icon: const Icon(Icons.link_rounded, size: 16),
              label: const Text('إدارة الربط'),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Column(
            children: [
              ListTile(
                leading: const Icon(Icons.security_rounded, color: AkkadColors.royalBlue),
                title: const Text('المصادقة الثنائية (TOTP 2FA)', style: TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text(_me?['totp_enabled'] == true ? 'مفعّلة لحسابك ✓' : 'غير مفعّلة — انقر للإعداد والتفعيل'),
                trailing: ElevatedButton(
                  onPressed: _show2faDialog,
                  child: Text(_me?['totp_enabled'] == true ? 'تعطيل 2FA' : 'تفعيل 2FA'),
                ),
              ),
              const Divider(height: 1),
              ListTile(
                leading: const Icon(Icons.key_rounded, color: AkkadColors.deepNavy),
                title: const Text('تغيير كلمة المرور الشخصية', style: TextStyle(fontWeight: FontWeight.w700)),
                subtitle: const Text('تحديث كلمة المرور وإلغاء الجلسات القديمة'),
                trailing: OutlinedButton(
                  onPressed: _showChangePasswordDialog,
                  child: const Text('تغيير'),
                ),
              ),
            ],
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: ListTile(
            leading: const Icon(Icons.sync_rounded, color: AkkadColors.royalBlue),
            title: Text('قائمة المزامنة المحلية (${syncQueue.queue.length} عملية معلقة)', style: const TextStyle(fontWeight: FontWeight.w700)),
            subtitle: const Text('تُحفظ الطلبات تلقائياً عند انقطاع الإنترنت وتُرسل بمفتاح منع التكرار عند عودة الاتصال'),
            trailing: ElevatedButton(
              onPressed: () async {
                final synced = await ref.read(offlineSyncProvider.notifier).syncNow();
                if (context.mounted) {
                  ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تمت مزامنة $synced عملية مع الخادم.')));
                }
              },
              child: const Text('مزامنة الآن'),
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Column(
            children: [
              const ListTile(title: Text('العملات المعتمدة', style: TextStyle(fontWeight: FontWeight.w800))),
              ...currencies.map((c) => ListTile(
                    title: Text('${c['name_ar']} (${c['code']})'),
                    trailing: c['is_base'] == true ? const Chip(label: Text('العملة الأساسية')) : null,
                  )),
            ],
          ),
        ),
        if (user?.can('backup.manage') == true) ...[
          const SizedBox(height: 12),
          Card(
            child: Column(
              children: [
                ListTile(
                  title: const Text('النسخ الاحتياطي الشامل والاستعادة (JSON / DB)', style: TextStyle(fontWeight: FontWeight.w800)),
                  trailing: Wrap(
                    spacing: 8,
                    children: [
                      ElevatedButton.icon(
                        onPressed: () async {
                          final api = ref.read(apiClientProvider);
                          await api.dio.post('/backups', data: {'notes': 'نسخة يدوية من سطح المكتب'});
                          if (api.localMode) {
                            final exp = await api.dio.get('/backups/export');
                            final path = await LocalDesktopExporter.exportJsonFile(
                              filenamePrefix: 'akkad_full_backup',
                              data: Map<String, dynamic>.from(exp.data as Map),
                              openFolder: true,
                            );
                            if (mounted) {
                              ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تم حفظ النسخة الاحتياطية على جهازك: $path')));
                            }
                          }
                          await _load();
                        },
                        icon: const Icon(Icons.backup_rounded, size: 16),
                        label: const Text('تصدير نسخة جديدة'),
                      ),
                      if (ref.read(apiClientProvider).localMode)
                        OutlinedButton.icon(
                          onPressed: () async {
                            final picked = await FilePicker.platform.pickFiles(type: FileType.custom, allowedExtensions: ['json']);
                            if (picked != null && picked.files.single.path != null) {
                              final raw = await File(picked.files.single.path!).readAsString();
                              final parsed = jsonDecode(raw) as Map<String, dynamic>;
                              await ref.read(apiClientProvider).dio.post('/backups/import', data: parsed);
                              await _load();
                              if (mounted) {
                                ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تمت استعادة النسخة الاحتياطية بنجاح!')));
                              }
                            }
                          },
                          icon: const Icon(Icons.restore_rounded, size: 16),
                          label: const Text('استعادة من ملف'),
                        ),
                    ],
                  ),
                ),
                ..._backups.map((b) => ListTile(
                      title: Text(b['filename'].toString(), style: const TextStyle(fontSize: 13)),
                      subtitle: Text('${b['backup_type']} • ${((b['size_bytes'] as int) / 1024).toStringAsFixed(1)} KB'),
                    )),
              ],
            ),
          ),
        ],
        const SizedBox(height: 12),
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('حول النظام والمصمم', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15, color: AkkadColors.deepNavy)),
                SizedBox(height: 8),
                Text('نظام العقاد المحاسبي الاحترافي — الإصدار 1.3.0', style: TextStyle(fontWeight: FontWeight.w600)),
                SizedBox(height: 4),
                Text('تصميم وتطوير: المهندس / حذيفة الحميري', style: TextStyle(fontWeight: FontWeight.w700, color: AkkadColors.royalBlue)),
                SizedBox(height: 2),
                SelectableText('الهاتف / واتساب: +967776604099   |   الحساب: @h_iaa94', textDirection: TextDirection.ltr),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
