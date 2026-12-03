import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class TeamScreen extends ConsumerStatefulWidget {
  const TeamScreen({super.key});
  @override
  ConsumerState<TeamScreen> createState() => _TeamScreenState();
}

class _TeamScreenState extends ConsumerState<TeamScreen> {
  List<Map<String, dynamic>> _entitlements = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/team/entitlements');
      setState(() {
        _entitlements = List<Map<String, dynamic>>.from(resp.data);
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
        itemCount: _entitlements.length,
        itemBuilder: (_, i) {
          final e = _entitlements[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              title: Text('${e['team_member_name']} • ${e['job_role_name']}', style: const TextStyle(fontWeight: FontWeight.w700, color: AkkadColors.deepNavy)),
              subtitle: Text('${e['program_name']} (${e['code']})\nالمستحق: ${formatMoney(e['net_amount'], currency: e['currency_code'])} • المدفوع: ${formatMoney(e['paid_amount'], currency: e['currency_code'])} • المتبقي: ${formatMoney(e['remaining_amount'], currency: e['currency_code'])}'),
              isThreeLine: true,
              trailing: AkkadStatusBadge(status: e['status'].toString()),
            ),
          );
        },
      ),
    );
  }
}
