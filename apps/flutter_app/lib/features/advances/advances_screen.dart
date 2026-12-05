import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class AdvancesScreen extends ConsumerStatefulWidget {
  const AdvancesScreen({super.key});
  @override
  ConsumerState<AdvancesScreen> createState() => _AdvancesScreenState();
}

class _AdvancesScreenState extends ConsumerState<AdvancesScreen> {
  List<Map<String, dynamic>> _items = [];
  List<Map<String, dynamic>> _programs = [];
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
      final res = await Future.wait([api.get('/advances'), api.get('/programs')]);
      setState(() {
        _items = List<Map<String, dynamic>>.from(res[0].data);
        _programs = List<Map<String, dynamic>>.from(res[1].data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showCreateAdvanceDialog() async {
    if (_programs.isEmpty) return;
    int pid = _programs.first['id'] as int;
    String cur = _programs.first['currency_code']?.toString() ?? 'SAR';
    final benCtrl = TextEditingController();
    final amtCtrl = TextEditingController();
    final purposeCtrl = TextEditingController();

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('تسجيل طلب سلفة جديدة'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<int>(
                  value: pid,
                  decoration: const InputDecoration(labelText: 'البرنامج *'),
                  items: _programs.map((p) => DropdownMenuItem(value: p['id'] as int, child: Text(p['name'].toString()))).toList(),
                  onChanged: (v) {
                    if (v != null) {
                      final p = _programs.firstWhere((e) => e['id'] == v);
                      setS(() {
                        pid = v;
                        cur = p['currency_code']?.toString() ?? 'SAR';
                      });
                    }
                  },
                ),
                const SizedBox(height: 10),
                TextField(controller: benCtrl, decoration: const InputDecoration(labelText: 'المستفيد *')),
                const SizedBox(height: 10),
                TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: InputDecoration(labelText: 'المبلغ ($cur) *')),
                const SizedBox(height: 10),
                TextField(controller: purposeCtrl, decoration: const InputDecoration(labelText: 'الغرض من السلفة *')),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ')),
          ],
        ),
      ),
    );
    if (ok == true && benCtrl.text.trim().isNotEmpty && amtCtrl.text.trim().isNotEmpty) {
      final api = ref.read(apiClientProvider);
      await api.dio.post(
        '/advances',
        data: {
          'program_id': pid,
          'beneficiary_name': benCtrl.text.trim(),
          'amount': amtCtrl.text.trim(),
          'currency_code': cur,
          'purpose': purposeCtrl.text.trim(),
        },
        options: Options(headers: {'Idempotency-Key': api.newIdempotencyKey()}),
      );
      await _load();
    }
  }

  Future<void> _showSettleDialog(Map<String, dynamic> adv) async {
    final bResp = await ref.read(apiClientProvider).dio.get('/budgets/program/${adv['program_id']}');
    final bItems = List<Map<String, dynamic>>.from(bResp.data['items'] ?? []);
    String settleType = 'expense';
    int? itemId = adv['budget_item_id'] as int? ?? (bItems.isNotEmpty ? bItems.first['budget_item_id'] as int : null);
    final amtCtrl = TextEditingController(text: adv['remaining_amount'].toString());
    final descCtrl = TextEditingController();

    if (!mounted) return;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: Text('تسوية السلفة ${adv['advance_number']}'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<String>(
                  value: settleType,
                  decoration: const InputDecoration(labelText: 'نوع التسوية'),
                  items: const [
                    DropdownMenuItem(value: 'expense', child: Text('مصروف فعلي بفواتير')),
                    DropdownMenuItem(value: 'cash_return', child: Text('إرجاع نقدي للصندوق')),
                  ],
                  onChanged: (v) => setS(() => settleType = v ?? 'expense'),
                ),
                const SizedBox(height: 10),
                if (settleType == 'expense' && bItems.isNotEmpty)
                  DropdownButtonFormField<int>(
                    value: itemId,
                    decoration: const InputDecoration(labelText: 'بند الميزانية'),
                    items: bItems.map((it) => DropdownMenuItem(value: it['budget_item_id'] as int, child: Text('${it['name_ar']}'))).toList(),
                    onChanged: (v) => setS(() => itemId = v),
                  ),
                const SizedBox(height: 10),
                TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المبلغ *')),
                const SizedBox(height: 10),
                TextField(controller: descCtrl, decoration: const InputDecoration(labelText: 'بيان التسوية *')),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('اعتماد التسوية')),
          ],
        ),
      ),
    );
    if (ok == true && amtCtrl.text.trim().isNotEmpty && descCtrl.text.trim().isNotEmpty) {
      final api = ref.read(apiClientProvider);
      await api.dio.post(
        '/advances/${adv['id']}/settle',
        data: {
          'settlement_type': settleType,
          'amount': amtCtrl.text.trim(),
          'budget_item_id': settleType == 'expense' ? itemId : null,
          'description': descCtrl.text.trim(),
        },
        options: Options(headers: {'Idempotency-Key': api.newIdempotencyKey()}),
      );
      await _load();
    }
  }

  Future<void> _openSettlementPdf(int advanceId) async {
    final api = ref.read(apiClientProvider);
    final token = await api.readAccessToken();
    await launchUrl(Uri.parse('${api.baseUrl}/advances/$advanceId/settlement-report/pdf?token=$token'), mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: user?.can('advances.create') == true
          ? FloatingActionButton.extended(
              onPressed: _showCreateAdvanceDialog,
              backgroundColor: AkkadColors.royalBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.add),
              label: const Text('سلفة جديدة'),
            )
          : null,
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView.builder(
                padding: const EdgeInsets.all(20),
                itemCount: _items.length,
                itemBuilder: (_, i) {
                  final a = _items[i];
                  final st = a['status'].toString();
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
                              Expanded(child: Text('${a['advance_number']} — ${a['beneficiary_name']}', style: const TextStyle(fontWeight: FontWeight.w700))),
                              AkkadStatusBadge(status: st),
                            ],
                          ),
                          Text('${a['program_name']} • القيمة: ${formatMoney(a['amount'], currency: a['currency_code'])} • المتبقي: ${formatMoney(a['remaining_amount'], currency: a['currency_code'])}'),
                          const SizedBox(height: 8),
                          Wrap(
                            spacing: 8,
                            children: [
                              if ((st == 'new' || st == 'pending_approval') && user?.can('advances.approve') == true)
                                ElevatedButton(
                                  onPressed: () async {
                                    await ref.read(apiClientProvider).dio.post('/advances/${a['id']}/approve', data: {});
                                    await _load();
                                  },
                                  child: const Text('اعتماد'),
                                ),
                              if (st == 'approved' && user?.can('advances.disburse') == true)
                                ElevatedButton(
                                  onPressed: () async {
                                    final api = ref.read(apiClientProvider);
                                    await api.dio.post(
                                      '/advances/${a['id']}/disburse',
                                      data: {'payment_method': 'cash'},
                                      options: Options(headers: {'Idempotency-Key': api.newIdempotencyKey()}),
                                    );
                                    await _load();
                                  },
                                  child: const Text('صرف العهدة'),
                                ),
                              if ((st == 'disbursed' || st == 'settling' || st == 'partially_settled') && user?.can('advances.settle') == true)
                                ElevatedButton(
                                  onPressed: () => _showSettleDialog(a),
                                  child: const Text('تسوية / إرجاع'),
                                ),
                              OutlinedButton.icon(
                                onPressed: () => _openSettlementPdf(a['id'] as int),
                                icon: const Icon(Icons.picture_as_pdf_rounded, size: 16),
                                label: const Text('تقرير التسوية PDF'),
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
    );
  }
}
