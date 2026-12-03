import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../shared/widgets/akkad_widgets.dart';

class AdvancesScreen extends ConsumerStatefulWidget {
  const AdvancesScreen({super.key});
  @override
  ConsumerState<AdvancesScreen> createState() => _AdvancesScreenState();
}

class _AdvancesScreenState extends ConsumerState<AdvancesScreen> {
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
      final resp = await ref.read(apiClientProvider).dio.get('/advances');
      setState(() {
        _items = List<Map<String, dynamic>>.from(resp.data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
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
          final a = _items[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              title: Text('${a['advance_number']} — ${a['beneficiary_name']}', style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text('${a['program_name']} • القيمة: ${formatMoney(a['amount'], currency: a['currency_code'])} • مصروف مسوّى: ${formatMoney(a['settled_expense_amount'], currency: a['currency_code'])} • مرتجع: ${formatMoney(a['returned_cash_amount'], currency: a['currency_code'])} • المتبقي: ${formatMoney(a['remaining_amount'], currency: a['currency_code'])}'),
              isThreeLine: true,
              trailing: AkkadStatusBadge(status: a['status'].toString()),
            ),
          );
        },
      ),
    );
  }
}
