import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/sync/offline_sync_service.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class ExpensesScreen extends ConsumerStatefulWidget {
  const ExpensesScreen({super.key});
  @override
  ConsumerState<ExpensesScreen> createState() => _ExpensesScreenState();
}

class _ExpensesScreenState extends ConsumerState<ExpensesScreen> {
  List<Map<String, dynamic>> _items = [];
  List<Map<String, dynamic>> _programs = [];
  List<Map<String, dynamic>> _vendors = [];
  String _statusFilter = '';
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final api = ref.read(apiClientProvider).dio;
      final q = _statusFilter.isNotEmpty ? '?status=$_statusFilter' : '';
      final results = await Future.wait([api.get('/expenses$q'), api.get('/programs')]);
      List<Map<String, dynamic>> vendors = [];
      try {
        final vr = await api.get('/vendors');
        vendors = List<Map<String, dynamic>>.from(vr.data);
      } catch (_) {}
      setState(() {
        _items = List<Map<String, dynamic>>.from(results[0].data);
        _programs = List<Map<String, dynamic>>.from(results[1].data);
        _vendors = vendors;
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showCreateExpenseDialog() async {
    if (_programs.isEmpty) return;
    int programId = _programs.first['id'] as int;
    String currency = _programs.first['currency_code']?.toString() ?? 'SAR';
    List<Map<String, dynamic>> budgetItems = [];
    int? budgetItemId;

    Future<void> loadItems(int pid, StateSetter setS) async {
      final resp = await ref.read(apiClientProvider).dio.get('/budgets/program/$pid');
      final list = List<Map<String, dynamic>>.from(resp.data['items'] ?? []);
      setS(() {
        budgetItems = list;
        currency = resp.data['currency_code']?.toString() ?? 'SAR';
        budgetItemId = list.isNotEmpty ? list.first['budget_item_id'] as int : null;
      });
    }

    final amountCtrl = TextEditingController();
    final receiverCtrl = TextEditingController();
    final descCtrl = TextEditingController();
    final episodeCtrl = TextEditingController();
    final shootDayCtrl = TextEditingController();
    int? vendorId;
    String paymentMethod = 'cash';
    bool initialized = false;

    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) {
          if (!initialized) {
            initialized = true;
            loadItems(programId, setS);
          }
          return AlertDialog(
            title: const Text('تسجيل مصروف جديد'),
            content: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                children: [
                  DropdownButtonFormField<int>(
                    value: programId,
                    decoration: const InputDecoration(labelText: 'البرنامج *'),
                    items: _programs.map((p) => DropdownMenuItem(value: p['id'] as int, child: Text(p['name'].toString()))).toList(),
                    onChanged: (v) {
                      if (v != null) {
                        setS(() => programId = v);
                        loadItems(v, setS);
                      }
                    },
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<int>(
                    value: budgetItemId,
                    decoration: const InputDecoration(labelText: 'بند الميزانية *'),
                    items: budgetItems.map((it) => DropdownMenuItem(value: it['budget_item_id'] as int, child: Text('${it['name_ar']}'))).toList(),
                    onChanged: (v) => setS(() => budgetItemId = v),
                  ),
                  const SizedBox(height: 10),
                  TextField(controller: amountCtrl, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: 'المبلغ ($currency) *')),
                  const SizedBox(height: 10),
                  if (_vendors.isNotEmpty) ...[
                    DropdownButtonFormField<int?>(
                      value: vendorId,
                      decoration: const InputDecoration(labelText: 'مورد مسجّل (اختياري)'),
                      items: [
                        const DropdownMenuItem<int?>(value: null, child: Text('— إدخال المستلم يدوياً —')),
                        ..._vendors.map((v) => DropdownMenuItem<int?>(value: v['id'] as int, child: Text('${v['name']} (${v['code']})'))),
                      ],
                      onChanged: (v) {
                        setS(() => vendorId = v);
                        if (v != null) {
                          final match = _vendors.firstWhere((x) => x['id'] == v);
                          receiverCtrl.text = match['name'].toString();
                        }
                      },
                    ),
                    const SizedBox(height: 10),
                  ],
                  TextField(controller: receiverCtrl, decoration: const InputDecoration(labelText: 'المستلم / المورد *')),
                  const SizedBox(height: 10),
                  Row(
                    children: [
                      Expanded(
                        child: TextField(
                          controller: episodeCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'رقم الحلقة (اختياري)'),
                        ),
                      ),
                      const SizedBox(width: 8),
                      Expanded(
                        child: TextField(
                          controller: shootDayCtrl,
                          keyboardType: TextInputType.number,
                          decoration: const InputDecoration(labelText: 'يوم التصوير (اختياري)'),
                        ),
                      ),
                    ],
                  ),
                  const SizedBox(height: 10),
                  DropdownButtonFormField<String>(
                    value: paymentMethod,
                    decoration: const InputDecoration(labelText: 'وسيلة الدفع'),
                    items: const [
                      DropdownMenuItem(value: 'cash', child: Text('نقداً')),
                      DropdownMenuItem(value: 'bank_transfer', child: Text('تحويل بنكي')),
                      DropdownMenuItem(value: 'check', child: Text('شيك')),
                    ],
                    onChanged: (v) => setS(() => paymentMethod = v ?? 'cash'),
                  ),
                  const SizedBox(height: 10),
                  TextField(controller: descCtrl, maxLines: 2, decoration: const InputDecoration(labelText: 'البيان / الوصف *')),
                ],
              ),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
              ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ المصروف')),
            ],
          );
        },
      ),
    );

    if (saved == true && budgetItemId != null && amountCtrl.text.trim().isNotEmpty) {
      final epNum = int.tryParse(episodeCtrl.text.trim());
      final dayNum = int.tryParse(shootDayCtrl.text.trim());
      final payload = <String, dynamic>{
        'program_id': programId,
        'budget_item_id': budgetItemId,
        'vendor_id': vendorId,
        'amount': amountCtrl.text.trim(),
        'currency_code': currency,
        'receiver_name': receiverCtrl.text.trim(),
        'payment_method': paymentMethod,
        'episode_number': epNum,
        'shooting_day': dayNum,
        'description': descCtrl.text.trim(),
        'submit_immediately': true,
      };
      try {
        final api = ref.read(apiClientProvider);
        await api.dio.post(
          '/expenses',
          data: payload,
          options: Options(headers: {'Idempotency-Key': api.newIdempotencyKey()}),
        );
        await _load();
      } catch (_) {
        // Offline-safe fallback: queue locally with Idempotency-Key
        await ref.read(offlineSyncProvider.notifier).enqueue(
          endpoint: '/expenses',
          titleAr: 'مصروف محلي: ${receiverCtrl.text.trim()} (${amountCtrl.text.trim()} $currency)',
          payload: payload,
        );
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('تعذر الاتصال بالخادم — تم حفظ المصروف في قائمة المزامنة المحلية بأمان.')),
          );
        }
      }
    }
  }

  Future<void> _action(String path, {Map<String, dynamic>? body, bool idempotent = false}) async {
    final api = ref.read(apiClientProvider);
    await api.dio.post(
      path,
      data: body ?? {},
      options: idempotent ? Options(headers: {'Idempotency-Key': api.newIdempotencyKey()}) : null,
    );
    await _load();
  }

  Future<void> _openVoucherPdf(int voucherId) async {
    final api = ref.read(apiClientProvider);
    final token = await api.readAccessToken();
    await launchUrl(Uri.parse('${api.baseUrl}/vouchers/$voucherId/pdf?token=$token'), mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: user?.can('expenses.create') == true
          ? FloatingActionButton.extended(
              onPressed: _showCreateExpenseDialog,
              backgroundColor: AkkadColors.royalBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.add),
              label: const Text('مصروف جديد'),
            )
          : null,
      body: Column(
        children: [
          if (ref.watch(authProvider).user?.isProgramScoped == true)
            Container(
              width: double.infinity,
              margin: const EdgeInsets.fromLTRB(20, 14, 20, 0),
              padding: const EdgeInsets.all(12),
              decoration: BoxDecoration(
                color: AkkadColors.royalBlue.withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: AkkadColors.royalBlue.withOpacity(0.3)),
              ),
              child: Row(
                children: [
                  const Icon(Icons.sync_rounded, color: AkkadColors.royalBlue),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'حساب مدير إنتاج مخصص لبرنامج: ${ref.watch(authProvider).user!.assignedProgramNames} — أي مصروف تُسجّله يُزامَن تلقائياً وبشكل فوري مع حساب المدير.',
                      style: const TextStyle(fontSize: 12, fontWeight: FontWeight.w600, color: AkkadColors.deepNavy),
                    ),
                  ),
                ],
              ),
            ),
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 6),
            child: Row(
              children: [
                SizedBox(
                  width: 220,
                  child: DropdownButtonFormField<String>(
                    value: _statusFilter,
                    decoration: const InputDecoration(labelText: 'تصفية حسب الحالة'),
                    items: const [
                      DropdownMenuItem(value: '', child: Text('جميع الحالات')),
                      DropdownMenuItem(value: 'pending_approval', child: Text('بانتظار الاعتماد')),
                      DropdownMenuItem(value: 'approved', child: Text('معتمد')),
                      DropdownMenuItem(value: 'disbursed', child: Text('مصروف فعلياً')),
                      DropdownMenuItem(value: 'reversed', child: Text('معكوس محاسبياً')),
                    ],
                    onChanged: (v) {
                      setState(() => _statusFilter = v ?? '');
                      _load();
                    },
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : RefreshIndicator(
                    onRefresh: _load,
                    child: ListView.builder(
                      padding: const EdgeInsets.all(20),
                      itemCount: _items.length,
                      itemBuilder: (_, i) {
                        final e = _items[i];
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
                                    Expanded(
                                      child: Text(
                                        '${e['receiver_name']} — ${formatMoney(e['amount'], currency: e['currency_code'])}',
                                        style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 14),
                                      ),
                                    ),
                                    AkkadStatusBadge(status: st),
                                  ],
                                ),
                                if (e['episode_number'] != null || e['shooting_day'] != null)
                                  Padding(
                                    padding: const EdgeInsets.only(top: 6),
                                    child: Wrap(
                                      spacing: 6,
                                      children: [
                                        if (e['episode_number'] != null)
                                          Chip(
                                            label: Text('حلقة #${e['episode_number']}', style: const TextStyle(fontSize: 11)),
                                            visualDensity: VisualDensity.compact,
                                          ),
                                        if (e['shooting_day'] != null)
                                          Chip(
                                            label: Text('يوم تصوير #${e['shooting_day']}', style: const TextStyle(fontSize: 11)),
                                            visualDensity: VisualDensity.compact,
                                          ),
                                      ],
                                    ),
                                  ),
                                const SizedBox(height: 4),
                                Text('${e['expense_date']} • ${e['program_name']} • ${e['budget_item_name']}'),
                                Text('${e['description']}', style: const TextStyle(color: AkkadColors.textMuted)),
                                const SizedBox(height: 8),
                                Wrap(
                                  spacing: 8,
                                  children: [
                                    if (st == 'pending_approval' && user?.can('expenses.approve') == true)
                                      ElevatedButton(
                                        onPressed: () => _action('/expenses/${e['id']}/approve'),
                                        child: const Text('اعتماد'),
                                      ),
                                    if (st == 'approved' && user?.can('expenses.disburse') == true)
                                      ElevatedButton(
                                        onPressed: () => _action('/expenses/${e['id']}/disburse', idempotent: true),
                                        child: const Text('صرف وإصدار سند'),
                                      ),
                                    if (e['voucher_id'] != null)
                                      OutlinedButton.icon(
                                        onPressed: () => _openVoucherPdf(e['voucher_id'] as int),
                                        icon: const Icon(Icons.picture_as_pdf_rounded, size: 16),
                                        label: Text('سند ${e['voucher_number']}'),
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
          ),
        ],
      ),
    );
  }
}
