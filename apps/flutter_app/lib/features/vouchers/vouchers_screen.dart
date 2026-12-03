import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class VouchersScreen extends ConsumerStatefulWidget {
  const VouchersScreen({super.key});
  @override
  ConsumerState<VouchersScreen> createState() => _VouchersScreenState();
}

class _VouchersScreenState extends ConsumerState<VouchersScreen> {
  List<Map<String, dynamic>> _vouchers = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/vouchers');
      setState(() {
        _vouchers = List<Map<String, dynamic>>.from(resp.data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _openPdf(int voucherId) async {
    final api = ref.read(apiClientProvider);
    final token = await api.readAccessToken();
    final uri = Uri.parse('${api.baseUrl}/vouchers/$voucherId/pdf?token=$token');
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    return RefreshIndicator(
      onRefresh: _load,
      child: ListView.builder(
        padding: const EdgeInsets.all(20),
        itemCount: _vouchers.length,
        itemBuilder: (_, i) {
          final v = _vouchers[i];
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              leading: const Icon(Icons.description_rounded, color: AkkadColors.royalBlue),
              title: Text('${v['voucher_number']} — ${v['beneficiary_name']}', style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text('${v['issue_date']} • ${v['program_name']} • ${formatMoney(v['amount'], currency: v['currency_code'])}'),
              trailing: Row(
                mainAxisSize: MainAxisSize.min,
                children: [
                  AkkadStatusBadge(status: v['status'].toString()),
                  IconButton(
                    icon: const Icon(Icons.picture_as_pdf_rounded, color: AkkadColors.deepNavy),
                    tooltip: 'طباعة سند الصرف PDF',
                    onPressed: () => _openPdf(v['id'] as int),
                  ),
                ],
              ),
            ),
          );
        },
      ),
    );
  }
}
