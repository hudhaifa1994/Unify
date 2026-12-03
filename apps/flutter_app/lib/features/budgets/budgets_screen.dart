import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

/// Dedicated Budgets Management Screen (Desktop & Mobile) with item edits,
/// budget transfers, approval, and revision audit trail.
class BudgetsScreen extends ConsumerStatefulWidget {
  const BudgetsScreen({super.key});
  @override
  ConsumerState<BudgetsScreen> createState() => _BudgetsScreenState();
}

class _BudgetsScreenState extends ConsumerState<BudgetsScreen> {
  List<Map<String, dynamic>> _programs = [];
  int? _selectedPid;
  Map<String, dynamic>? _budget;
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _loadPrograms();
  }

  Future<void> _loadPrograms() async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/programs');
      final list = List<Map<String, dynamic>>.from(resp.data);
      setState(() {
        _programs = list;
        _selectedPid ??= list.isNotEmpty ? list.first['id'] as int : null;
      });
      if (_selectedPid != null) {
        await _loadBudget(_selectedPid!);
      } else {
        setState(() => _loading = false);
      }
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _loadBudget(int pid) async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/budgets/program/$pid');
      setState(() {
        _budget = Map<String, dynamic>.from(resp.data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showEditItemDialog(Map<String, dynamic> item) async {
    final amtCtrl = TextEditingController(text: item['approved_amount'].toString());
    final reasonCtrl = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('تعديل بند: ${item['name_ar']}'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المبلغ المعتمد الجديد')),
            const SizedBox(height: 10),
            TextField(controller: reasonCtrl, decoration: const InputDecoration(labelText: 'سبب التعديل الموثّق *')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ')),
        ],
      ),
    );
    if (ok == true && reasonCtrl.text.trim().isNotEmpty) {
      await ref.read(apiClientProvider).dio.patch(
        '/budgets/items/${item['budget_item_id']}',
        data: {'approved_amount': amtCtrl.text.trim(), 'reason': reasonCtrl.text.trim()},
      );
      if (_selectedPid != null) await _loadBudget(_selectedPid!);
    }
  }

  Future<void> _showTransferDialog() async {
    final items = List<Map<String, dynamic>>.from(_budget?['items'] ?? []);
    if (items.length < 2 || _selectedPid == null) return;
    int fromId = items.first['budget_item_id'] as int;
    int toId = items[1]['budget_item_id'] as int;
    final amtCtrl = TextEditingController();
    final reasonCtrl = TextEditingController();

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('مناقلة ميزانية بين بندين'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<int>(
                value: fromId,
                decoration: const InputDecoration(labelText: 'من البند (المصدر)'),
                items: items.map((it) => DropdownMenuItem(value: it['budget_item_id'] as int, child: Text('${it['name_ar']}'))).toList(),
                onChanged: (v) => setS(() => fromId = v!),
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<int>(
                value: toId,
                decoration: const InputDecoration(labelText: 'إلى البند (المستفيد)'),
                items: items.map((it) => DropdownMenuItem(value: it['budget_item_id'] as int, child: Text('${it['name_ar']}'))).toList(),
                onChanged: (v) => setS(() => toId = v!),
              ),
              const SizedBox(height: 10),
              TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المبلغ المحوّل')),
              const SizedBox(height: 10),
              TextField(controller: reasonCtrl, decoration: const InputDecoration(labelText: 'مبرر المناقلة *')),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تنفيذ المناقلة')),
          ],
        ),
      ),
    );
    if (ok == true && amtCtrl.text.trim().isNotEmpty && reasonCtrl.text.trim().isNotEmpty) {
      await ref.read(apiClientProvider).dio.post(
        '/budgets/program/$_selectedPid/transfer',
        data: {'from_item_id': fromId, 'to_item_id': toId, 'amount': amtCtrl.text.trim(), 'reason': reasonCtrl.text.trim()},
      );
      await _loadBudget(_selectedPid!);
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    final items = List<Map<String, dynamic>>.from(_budget?['items'] ?? []);
    final cur = _budget?['currency_code']?.toString() ?? 'SAR';

    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 16, 20, 8),
            child: Wrap(
              spacing: 12,
              runSpacing: 8,
              crossAxisAlignment: WrapCrossAlignment.center,
              children: [
                SizedBox(
                  width: 280,
                  child: DropdownButtonFormField<int>(
                    value: _selectedPid,
                    decoration: const InputDecoration(labelText: 'اختر البرنامج'),
                    items: _programs.map((p) => DropdownMenuItem(value: p['id'] as int, child: Text('${p['name']} (${p['currency_code']})'))).toList(),
                    onChanged: (v) {
                      if (v != null) {
                        setState(() => _selectedPid = v);
                        _loadBudget(v);
                      }
                    },
                  ),
                ),
                if (user?.can('budgets.edit') == true)
                  OutlinedButton.icon(
                    onPressed: _showTransferDialog,
                    icon: const Icon(Icons.swap_horiz_rounded),
                    label: const Text('مناقلة بين بندين'),
                  ),
                if (user?.can('budgets.approve') == true && _budget != null && _budget!['budget_status'] != 'approved')
                  ElevatedButton.icon(
                    onPressed: () async {
                      await ref.read(apiClientProvider).dio.post('/budgets/program/$_selectedPid/approve');
                      await _loadBudget(_selectedPid!);
                    },
                    icon: const Icon(Icons.check_circle_outline),
                    label: const Text('اعتماد الميزانية'),
                  ),
              ],
            ),
          ),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : RefreshIndicator(
                    onRefresh: () async => _selectedPid != null ? _loadBudget(_selectedPid!) : _loadPrograms(),
                    child: ListView(
                      padding: const EdgeInsets.all(20),
                      children: [
                        if (_budget != null)
                          Card(
                            color: AkkadColors.deepNavy,
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Wrap(
                                spacing: 24,
                                runSpacing: 12,
                                children: [
                                  _metric('المعتمد', formatMoney(_budget!['approved_budget'], currency: cur), AkkadColors.gold),
                                  _metric('المصروف الفعلي', formatMoney(_budget!['actual_spent'], currency: cur), Colors.white),
                                  _metric('الالتزامات', formatMoney(_budget!['committed_unpaid'], currency: cur), AkkadColors.orange),
                                  _metric('المتاح للالتزام', formatMoney(_budget!['remaining_available_for_commitment'], currency: cur), AkkadColors.lightBlue),
                                ],
                              ),
                            ),
                          ),
                        const SizedBox(height: 12),
                        ...items.map((it) {
                          final pct = double.tryParse(it['total_utilization_pct'].toString()) ?? 0;
                          return Card(
                            margin: const EdgeInsets.only(bottom: 10),
                            child: ListTile(
                              title: Text(it['name_ar'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                              subtitle: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('المعتمد: ${formatMoney(it['approved_amount'], currency: cur)} • الفعلي: ${formatMoney(it['actual_spent'], currency: cur)} • الالتزامات: ${formatMoney(it['committed_unpaid'], currency: cur)} • المتاح: ${formatMoney(it['remaining_available_for_commitment'], currency: cur)}'),
                                  const SizedBox(height: 6),
                                  LinearProgressIndicator(
                                    value: (pct / 100).clamp(0.0, 1.0),
                                    color: pct >= 100 ? AkkadColors.danger : pct >= 80 ? AkkadColors.orange : AkkadColors.royalBlue,
                                  ),
                                ],
                              ),
                              trailing: user?.can('budgets.edit') == true
                                  ? IconButton(
                                      icon: const Icon(Icons.edit_rounded, color: AkkadColors.royalBlue),
                                      onPressed: () => _showEditItemDialog(it),
                                    )
                                  : null,
                            ),
                          );
                        }),
                      ],
                    ),
                  ),
          ),
        ],
      ),
    );
  }

  Widget _metric(String label, String value, Color color) {
    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        Text(label, style: const TextStyle(color: Colors.white70, fontSize: 12)),
        const SizedBox(height: 4),
        Text(value, style: TextStyle(color: color, fontWeight: FontWeight.w800, fontSize: 16)),
      ],
    );
  }
}
