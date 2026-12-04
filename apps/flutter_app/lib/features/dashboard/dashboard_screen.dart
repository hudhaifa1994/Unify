import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/sync/offline_sync_service.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class DashboardScreen extends ConsumerStatefulWidget {
  const DashboardScreen({super.key});

  @override
  ConsumerState<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends ConsumerState<DashboardScreen> {
  Map<String, dynamic>? _data;
  bool _loading = true;
  bool _fromCache = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final api = ref.read(apiClientProvider);
    final sync = ref.read(offlineSyncProvider.notifier);
    try {
      final resp = await api.dio.get('/dashboard/summary');
      final map = Map<String, dynamic>.from(resp.data);
      await sync.cacheReadData('dashboard_summary', map);
      if (mounted) {
        setState(() {
          _data = map;
          _fromCache = false;
          _loading = false;
        });
      }
    } catch (e) {
      final cached = await sync.readCachedData('dashboard_summary');
      if (mounted) {
        setState(() {
          _data = cached != null ? Map<String, dynamic>.from(cached) : null;
          _fromCache = cached != null;
          _error = cached == null ? 'تعذر تحميل مؤشرات لوحة التحكم' : null;
          _loading = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    if (_error != null || _data == null) {
      return Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            Text(_error ?? 'لا توجد بيانات', style: const TextStyle(color: AkkadColors.danger)),
            const SizedBox(height: 12),
            ElevatedButton(onPressed: _load, child: const Text('إعادة المحاولة')),
          ],
        ),
      );
    }

    final kpis = Map<String, dynamic>.from(_data!['kpis'] ?? {});
    final cur = (_data!['base_currency'] ?? 'SAR').toString();
    final alerts = List<Map<String, dynamic>>.from(_data!['alerts'] ?? []);
    final programs = List<Map<String, dynamic>>.from(_data!['programs'] ?? []);
    final isWide = MediaQuery.of(context).size.width >= 900;

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          if (_fromCache)
            Container(
              margin: const EdgeInsets.only(bottom: 12),
              padding: const EdgeInsets.all(10),
              decoration: BoxDecoration(color: AkkadColors.gold.withOpacity(0.18), borderRadius: BorderRadius.circular(10)),
              child: const Text('وضع عدم الاتصال: يتم عرض آخر نسخة محفوظة محلياً.', style: TextStyle(fontSize: 12)),
            ),
          GridView.count(
            crossAxisCount: isWide ? 4 : 2,
            crossAxisSpacing: 12,
            mainAxisSpacing: 12,
            childAspectRatio: isWide ? 1.8 : 1.35,
            shrinkWrap: true,
            physics: const NeverScrollableScrollPhysics(),
            children: [
              AkkadKpiCard(label: 'إجمالي الميزانيات المعتمدة', value: formatMoney(kpis['total_approved_budget'], currency: cur), icon: Icons.account_balance_wallet, accent: AkkadColors.deepNavy),
              AkkadKpiCard(label: 'إجمالي المصروفات الفعلية', value: formatMoney(kpis['total_actual_spent'], currency: cur), icon: Icons.payments_outlined, accent: AkkadColors.royalBlue),
              AkkadKpiCard(label: 'المستحقات المعتمدة غير المدفوعة', value: formatMoney(kpis['total_committed_unpaid_entitlements'], currency: cur), icon: Icons.pending_actions, accent: AkkadColors.orange),
              AkkadKpiCard(label: 'المتبقي المتاح للالتزام', value: formatMoney(kpis['total_remaining_available_for_commitment'], currency: cur), icon: Icons.savings_outlined, accent: AkkadColors.success),
              AkkadKpiCard(label: 'المدفوع لفريق العمل', value: formatMoney(kpis['total_team_paid'], currency: cur), icon: Icons.groups, accent: AkkadColors.royalBlue),
              AkkadKpiCard(label: 'السلف القائمة غير المسوّاة', value: formatMoney(kpis['total_outstanding_advances'], currency: cur), icon: Icons.swap_horiz, accent: AkkadColors.gold),
              AkkadKpiCard(label: 'طلبات الصرف المعلقة', value: '${kpis['pending_approvals_count'] ?? 0}', icon: Icons.fact_check, accent: AkkadColors.orange),
              AkkadKpiCard(label: 'المستحقات المتأخرة', value: '${kpis['overdue_entitlements_count'] ?? 0}', icon: Icons.warning_amber_rounded, accent: AkkadColors.danger),
            ],
          ),
          if (alerts.isNotEmpty) ...[
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('تنبيهات الميزانيات', style: TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.deepNavy)),
                    const SizedBox(height: 8),
                    ...alerts.map((a) => ListTile(
                          dense: true,
                          leading: Icon(Icons.warning_rounded, color: a['severity'] == 'danger' ? AkkadColors.danger : AkkadColors.orange),
                          title: Text(a['message'].toString()),
                        )),
                  ],
                ),
              ),
            ),
          ],
          const SizedBox(height: 16),
          Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  const Text('ملخص البرامج والمشاريع', style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15, color: AkkadColors.deepNavy)),
                  const SizedBox(height: 12),
                  ...programs.map((p) => ListTile(
                        title: Text('${p['name']} (${p['code']})', style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text('المعتمد: ${formatMoney(p['approved_budget'], currency: p['currency_code'])}  •  المصروف: ${formatMoney(p['actual_spent'], currency: p['currency_code'])}'),
                        trailing: AkkadStatusBadge(status: p['status'].toString()),
                      )),
                ],
              ),
            ),
          ),
        ],
      ),
    );
  }
}
