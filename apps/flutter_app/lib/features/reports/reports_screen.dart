import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';

class ReportsScreen extends ConsumerStatefulWidget {
  const ReportsScreen({super.key});
  @override
  ConsumerState<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends ConsumerState<ReportsScreen> {
  List<Map<String, dynamic>> _catalog = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/reports/catalog');
      setState(() {
        _catalog = List<Map<String, dynamic>>.from(resp.data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _export(String key, String fmt) async {
    final api = ref.read(apiClientProvider);
    final token = await api.readAccessToken();
    final uri = Uri.parse('${api.baseUrl}/reports/$key/export/$fmt?token=$token');
    await launchUrl(uri, mode: LaunchMode.externalApplication);
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    return ListView.builder(
      padding: const EdgeInsets.all(20),
      itemCount: _catalog.length,
      itemBuilder: (_, i) {
        final item = _catalog[i];
        final key = item['key'].toString();
        return Card(
          margin: const EdgeInsets.only(bottom: 10),
          child: ListTile(
            leading: const Icon(Icons.assessment_rounded, color: AkkadColors.royalBlue),
            title: Text(item['title_ar'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
            trailing: Wrap(
              spacing: 6,
              children: [
                OutlinedButton(onPressed: () => _export(key, 'pdf'), child: const Text('PDF')),
                OutlinedButton(onPressed: () => _export(key, 'xlsx'), child: const Text('Excel')),
                OutlinedButton(onPressed: () => _export(key, 'csv'), child: const Text('CSV')),
              ],
            ),
          ),
        );
      },
    );
  }
}
