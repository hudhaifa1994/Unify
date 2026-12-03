import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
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
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/expenses');
      setState(() {
        _items = List<Map<String, dynamic>>.from(resp.data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _queueOfflineExpenseDemo() async {
    await ref.read(offlineSyncProvider.notifier).enqueue(
      endpoint: '/expenses',
      titleAr: 'طلب مصروف مسجّل محلياً (بانتظار المزامنة)',
      payload: {'note': 'queued_offline'},
    );
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        padding: const EdgeInsets.all(20),
        itemCount: _items.length,
        itemBuilder: (_, i) {
          final e = _items[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              title: Text('${e['receiver_name']} — ${formatMoney(e['amount'], currency: e['currency_code'])}', style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text('${e['expense_date']} • ${e['program_name']} • ${e['budget_item_name']}\n${e['description']}'),
              isThreeLine: true,
              trailing: AkkadStatusBadge(status: e['status'].toString()),
            ),
          );
        },
      ),
    );
  }
}
