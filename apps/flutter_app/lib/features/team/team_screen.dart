import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class TeamScreen extends ConsumerStatefulWidget {
  const TeamScreen({super.key});
  @override
  ConsumerState<TeamScreen> createState() => _TeamScreenState();
}

class _TeamScreenState extends ConsumerState<TeamScreen> with SingleTickerProviderStateMixin {
  late TabController _tabs;
  List<Map<String, dynamic>> _entitlements = [];
  List<Map<String, dynamic>> _members = [];
  List<Map<String, dynamic>> _roles = [];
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
    try {
      final api = ref.read(apiClientProvider).dio;
      final res = await Future.wait([
        api.get('/team/entitlements'),
        api.get('/team/members'),
        api.get('/team/job-roles'),
      ]);
      setState(() {
        _entitlements = List<Map<String, dynamic>>.from(res[0].data);
        _members = List<Map<String, dynamic>>.from(res[1].data);
        _roles = List<Map<String, dynamic>>.from(res[2].data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showAddMemberDialog() async {
    final nameCtrl = TextEditingController();
    final phoneCtrl = TextEditingController();
    final bankCtrl = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('إضافة شخص جديد للملف الموحّد'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'الاسم الكامل *')),
            const SizedBox(height: 10),
            TextField(controller: phoneCtrl, decoration: const InputDecoration(labelText: 'رقم الهاتف')),
            const SizedBox(height: 10),
            TextField(controller: bankCtrl, decoration: const InputDecoration(labelText: 'بيانات الحساب البنكي')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ')),
        ],
      ),
    );
    if (ok == true && nameCtrl.text.trim().isNotEmpty) {
      await ref.read(apiClientProvider).dio.post(
        '/team/members',
        data: {'full_name': nameCtrl.text.trim(), 'phone': phoneCtrl.text.trim(), 'bank_account_info': bankCtrl.text.trim()},
      );
      await _load();
    }
  }

  Future<void> _showPayDialog(Map<String, dynamic> ent) async {
    final amtCtrl = TextEditingController(text: ent['remaining_amount'].toString());
    final notesCtrl = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('صرف دفعة — ${ent['team_member_name']}'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text('المتبقي: ${formatMoney(ent['remaining_amount'], currency: ent['currency_code'])}'),
            const SizedBox(height: 10),
            TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'مبلغ الدفعة *')),
            const SizedBox(height: 10),
            TextField(controller: notesCtrl, decoration: const InputDecoration(labelText: 'البيان')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تنفيذ الصرف')),
        ],
      ),
    );
    if (ok == true && amtCtrl.text.trim().isNotEmpty) {
      final api = ref.read(apiClientProvider);
      await api.dio.post(
        '/team/entitlements/${ent['id']}/pay',
        data: {'amount': amtCtrl.text.trim(), 'payment_method': 'bank_transfer', 'notes': notesCtrl.text.trim()},
        options: Options(headers: {'Idempotency-Key': api.newIdempotencyKey()}),
      );
      await _load();
    }
  }

  Future<void> _openStatementPdf(int memberId) async {
    final api = ref.read(apiClientProvider);
    final token = await api.readAccessToken();
    await launchUrl(Uri.parse('${api.baseUrl}/team/members/$memberId/statement/pdf?token=$token'), mode: LaunchMode.externalApplication);
  }

  Future<void> _openContractPdf(int assignmentId) async {
    final api = ref.read(apiClientProvider);
    final token = await api.readAccessToken();
    await launchUrl(Uri.parse('${api.baseUrl}/team/assignments/$assignmentId/contract/pdf?token=$token'), mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: user?.can('team.manage') == true
          ? FloatingActionButton.extended(
              onPressed: _showAddMemberDialog,
              backgroundColor: AkkadColors.royalBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.person_add_rounded),
              label: const Text('إضافة عضو'),
            )
          : null,
      body: Column(
        children: [
          TabBar(
            controller: _tabs,
            labelColor: AkkadColors.deepNavy,
            indicatorColor: AkkadColors.royalBlue,
            tabs: [
              Tab(text: 'المستحقات (${_entitlements.length})'),
              Tab(text: 'الملف الموحّد (${_members.length})'),
              Tab(text: 'الأدوار الوظيفية (${_roles.length})'),
            ],
          ),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : TabBarView(
                    controller: _tabs,
                    children: [
                      RefreshIndicator(
                        onRefresh: _load,
                        child: ListView.builder(
                          padding: const EdgeInsets.all(20),
                          itemCount: _entitlements.length,
                          itemBuilder: (_, i) {
                            final e = _entitlements[i];
                            final st = e['status'].toString();
                            return Card(
                              margin: const EdgeInsets.only(bottom: 10),
                              child: Padding(
                                padding: const EdgeInsets.all(14),
                                child: Column(
                                  crossAxisAlignment: CrossAxisAlignment.start,
                                  children: [
                                    Row(
                                      mainAxisAlignment: MainAxisAlignment.spaceBetween,
                                      children: [
                                        Expanded(child: Text('${e['team_member_name']} • ${e['job_role_name']}', style: const TextStyle(fontWeight: FontWeight.w700, color: AkkadColors.deepNavy))),
                                        AkkadStatusBadge(status: st),
                                      ],
                                    ),
                                    Text('${e['program_name']} (${e['code']})'),
                                    Text('الصافي: ${formatMoney(e['net_amount'], currency: e['currency_code'])} • المدفوع: ${formatMoney(e['paid_amount'], currency: e['currency_code'])} • المتبقي: ${formatMoney(e['remaining_amount'], currency: e['currency_code'])}'),
                                    const SizedBox(height: 8),
                                    Wrap(
                                      spacing: 8,
                                      children: [
                                        if ((st == 'unapproved' || st == 'pending_approval') && user?.can('entitlements.approve') == true)
                                          ElevatedButton(
                                            onPressed: () async {
                                              await ref.read(apiClientProvider).dio.post('/team/entitlements/${e['id']}/approve', data: {});
                                              await _load();
                                            },
                                            child: const Text('اعتماد'),
                                          ),
                                        if ((st == 'approved' || st == 'partially_paid' || st == 'overdue') && user?.can('entitlements.pay') == true)
                                          ElevatedButton(
                                            onPressed: () => _showPayDialog(e),
                                            child: const Text('صرف دفعة'),
                                          ),
                                        if (e['program_team_member_id'] != null)
                                          OutlinedButton.icon(
                                            onPressed: () => _openContractPdf(e['program_team_member_id'] as int),
                                            icon: const Icon(Icons.picture_as_pdf_rounded, size: 16),
                                            label: const Text('عقد العمل PDF'),
                                          ),
                                      ],
                                    ),
                                  ],
                                ),
                              ),
                            );
                          },
                        ),
                      ),
                      ListView.builder(
                        padding: const EdgeInsets.all(20),
                        itemCount: _members.length,
                        itemBuilder: (_, i) {
                          final m = _members[i];
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              title: Text('${m['full_name']} (${m['internal_code']})', style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Text('البرامج: ${m['programs_count']} • المستحقات: ${formatMoney(m['total_entitlements_base'])} • المتبقي: ${formatMoney(m['total_remaining_base'])}'),
                              trailing: IconButton(
                                icon: const Icon(Icons.picture_as_pdf_rounded, color: AkkadColors.deepNavy),
                                tooltip: 'كشف موحّد PDF',
                                onPressed: () => _openStatementPdf(m['id'] as int),
                              ),
                            ),
                          );
                        },
                      ),
                      ListView.builder(
                        padding: const EdgeInsets.all(20),
                        itemCount: _roles.length,
                        itemBuilder: (_, i) => Card(
                          child: ListTile(
                            leading: const Icon(Icons.work_outline_rounded, color: AkkadColors.royalBlue),
                            title: Text(_roles[i]['name_ar'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text(_roles[i]['name_en']?.toString() ?? ''),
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
