import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/export/local_desktop_exporter.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

/// Phase 2 Unified Enterprise Screen for Windows, Android & iOS:
/// 1) الخزينة والبنوك  2) الموردون وشركات التأجير  3) الإيرادات والربحية P&L  4) إقفال الفترات والاعتمادات
class TreasuryFinanceScreen extends ConsumerStatefulWidget {
  const TreasuryFinanceScreen({super.key});
  @override
  ConsumerState<TreasuryFinanceScreen> createState() => _TreasuryFinanceScreenState();
}

class _TreasuryFinanceScreenState extends ConsumerState<TreasuryFinanceScreen> with SingleTickerProviderStateMixin {
  late TabController _tabs;
  Map<String, dynamic> _treasury = {'accounts': [], 'summary': {}};
  List<Map<String, dynamic>> _vendors = [];
  Map<String, dynamic> _pnl = {'programs': [], 'totals': {}};
  List<Map<String, dynamic>> _locks = [];
  List<Map<String, dynamic>> _rules = [];
  Map<String, dynamic> _trialBalance = {
    'trial_balance': [],
    'totals': {'total_debit': '0.00', 'total_credit': '0.00'},
    'is_balanced': true,
  };
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _tabs = TabController(length: 5, vsync: this);
    _load();
  }

  @override
  void dispose() {
    _tabs.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    final api = ref.read(apiClientProvider).dio;
    try {
      final res = await Future.wait([
        api.get('/treasury/accounts'),
        api.get('/vendors'),
        api.get('/revenues/pnl'),
        api.get('/governance/period-locks'),
        api.get('/governance/approval-rules'),
        api.get('/gl/trial-balance'),
      ]);
      setState(() {
        _treasury = Map<String, dynamic>.from(res[0].data);
        _vendors = List<Map<String, dynamic>>.from(res[1].data);
        _pnl = Map<String, dynamic>.from(res[2].data);
        _locks = List<Map<String, dynamic>>.from(res[3].data);
        _rules = List<Map<String, dynamic>>.from(res[4].data);
        _trialBalance = Map<String, dynamic>.from(res[5].data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showAddVendorDialog() async {
    final nameCtrl = TextEditingController();
    final phoneCtrl = TextEditingController();
    final taxCtrl = TextEditingController();
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('إضافة مورد جديد'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'اسم المورد / الشركة *')),
            const SizedBox(height: 10),
            TextField(controller: phoneCtrl, decoration: const InputDecoration(labelText: 'الهاتف')),
            const SizedBox(height: 10),
            TextField(controller: taxCtrl, decoration: const InputDecoration(labelText: 'الرقم الضريبي')),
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
        '/vendors',
        data: {'name': nameCtrl.text.trim(), 'category': 'general', 'phone': phoneCtrl.text.trim(), 'tax_number': taxCtrl.text.trim()},
      );
      await _load();
    }
  }

  Future<void> _showTransferDialog() async {
    final accounts = List<Map<String, dynamic>>.from(_treasury['accounts'] ?? []);
    if (accounts.length < 2) return;
    int fromId = accounts.first['id'] as int;
    int toId = accounts[1]['id'] as int;
    final amtCtrl = TextEditingController();
    final descCtrl = TextEditingController(text: 'تغذية صندوق الإنتاج');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('تحويل بين حسابات الخزينة'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              DropdownButtonFormField<int>(
                value: fromId,
                decoration: const InputDecoration(labelText: 'من حساب'),
                items: accounts.map((a) => DropdownMenuItem(value: a['id'] as int, child: Text('${a['name_ar']}'))).toList(),
                onChanged: (v) => setS(() => fromId = v!),
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<int>(
                value: toId,
                decoration: const InputDecoration(labelText: 'إلى حساب'),
                items: accounts.map((a) => DropdownMenuItem(value: a['id'] as int, child: Text('${a['name_ar']}'))).toList(),
                onChanged: (v) => setS(() => toId = v!),
              ),
              const SizedBox(height: 10),
              TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المبلغ *')),
              const SizedBox(height: 10),
              TextField(controller: descCtrl, decoration: const InputDecoration(labelText: 'البيان')),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تحويل')),
          ],
        ),
      ),
    );
    if (ok == true && amtCtrl.text.trim().isNotEmpty) {
      await ref.read(apiClientProvider).dio.post(
        '/treasury/transfer',
        data: {'from_account_id': fromId, 'to_account_id': toId, 'amount': amtCtrl.text.trim(), 'description': descCtrl.text.trim()},
      );
      await _load();
    }
  }

  Future<void> _showAddRevenueDialog() async {
    final pResp = await ref.read(apiClientProvider).dio.get('/programs');
    final progs = List<Map<String, dynamic>>.from(pResp.data as List);
    if (progs.isEmpty || !mounted) return;
    int pid = progs.first['id'] as int;
    String revType = 'sponsorship';
    bool collectedNow = true;
    final clientCtrl = TextEditingController();
    final amtCtrl = TextEditingController();

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('تسجيل إيراد جديد على برنامج'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                DropdownButtonFormField<int>(
                  value: pid,
                  decoration: const InputDecoration(labelText: 'البرنامج *'),
                  items: progs.map((p) => DropdownMenuItem(value: p['id'] as int, child: Text(p['name'].toString()))).toList(),
                  onChanged: (v) => setS(() => pid = v!),
                ),
                const SizedBox(height: 10),
                TextField(controller: clientCtrl, decoration: const InputDecoration(labelText: 'العميل / القناة / الراعي *')),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  value: revType,
                  decoration: const InputDecoration(labelText: 'نوع الإيراد'),
                  items: const [
                    DropdownMenuItem(value: 'broadcast_sale', child: Text('بيع حقوق بث')),
                    DropdownMenuItem(value: 'sponsorship', child: Text('رعاية وإعلان')),
                    DropdownMenuItem(value: 'digital', child: Text('عوائد رقمية ومنصات')),
                  ],
                  onChanged: (v) => setS(() => revType = v ?? 'sponsorship'),
                ),
                const SizedBox(height: 10),
                TextField(controller: amtCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'قيمة الإيراد (SAR) *')),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('تم التحصيل في الحساب البنكي فوراً'),
                  value: collectedNow,
                  onChanged: (v) => setS(() => collectedNow = v),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ الإيراد')),
          ],
        ),
      ),
    );
    if (ok == true && clientCtrl.text.trim().isNotEmpty && amtCtrl.text.trim().isNotEmpty) {
      await ref.read(apiClientProvider).dio.post('/revenues', data: {
        'program_id': pid,
        'client_name': clientCtrl.text.trim(),
        'revenue_type': revType,
        'amount': amtCtrl.text.trim(),
        'currency_code': 'SAR',
        'collected_immediately': collectedNow,
      });
      await _load();
    }
  }

  Future<void> _showAddPeriodLockDialog() async {
    final nameCtrl = TextEditingController(text: 'إقفال الربع الأول 2026');
    final startCtrl = TextEditingController(text: '2026-01-01');
    final endCtrl = TextEditingController(text: '2026-03-31');
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('إقفال فترة مالية جديدة'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'اسم الفترة المالية *')),
            const SizedBox(height: 10),
            TextField(controller: startCtrl, textDirection: TextDirection.ltr, decoration: const InputDecoration(labelText: 'من تاريخ (YYYY-MM-DD) *')),
            const SizedBox(height: 10),
            TextField(controller: endCtrl, textDirection: TextDirection.ltr, decoration: const InputDecoration(labelText: 'إلى تاريخ (YYYY-MM-DD) *')),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('إقفال الفترة')),
        ],
      ),
    );
    if (ok == true && nameCtrl.text.trim().isNotEmpty) {
      await ref.read(apiClientProvider).dio.post('/governance/period-locks', data: {
        'period_name': nameCtrl.text.trim(),
        'start_date': startCtrl.text.trim(),
        'end_date': endCtrl.text.trim(),
        'reason': 'إقفال محاسبي معتمد',
      });
      await _load();
    }
  }

  Future<void> _openVendorPdf(Map<String, dynamic> vendor) async {
    final api = ref.read(apiClientProvider);
    if (!api.localMode) {
      final token = await api.readAccessToken();
      await launchUrl(Uri.parse('${api.baseUrl}/vendors/${vendor['id']}/statement/pdf?token=$token'), mode: LaunchMode.externalApplication);
      return;
    }
    final path = await LocalDesktopExporter.exportPrintableHtml(
      filenamePrefix: 'vendor_${vendor['code']}',
      titleAr: 'كشف حساب مورد — ${vendor['name']}',
      subtitleAr: 'رمز المورد: ${vendor['code']}',
      summaryCards: [
        {'label': 'إجمالي المدفوعات', 'value': formatMoney(vendor['total_paid_base'] ?? 0)},
        {'label': 'عدد العمليات', 'value': '${vendor['transactions_count'] ?? 0}'},
      ],
      headers: ['البيان', 'القيمة'],
      rows: [
        ['الاسم', vendor['name']],
        ['الهاتف', vendor['phone'] ?? '—'],
        ['الرقم الضريبي', vendor['tax_number'] ?? '—'],
      ],
    );
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تم فتح كشف المورد للطباعة: $path')));
    }
  }

  Future<void> _openTrialBalancePdf() async {
    final api = ref.read(apiClientProvider);
    if (!api.localMode) {
      final token = await api.readAccessToken();
      await launchUrl(Uri.parse('${api.baseUrl}/gl/trial-balance/pdf?token=$token'), mode: LaunchMode.externalApplication);
      return;
    }
    final tots = Map<String, dynamic>.from((_trialBalance['totals'] as Map?) ?? {});
    final rows = List<Map<String, dynamic>>.from(_trialBalance['trial_balance'] ?? const [])
        .map((r) => [r['account_code'], r['account_name_ar'], r['account_type'], r['total_debit'], r['total_credit'], r['net_debit'], r['net_credit']])
        .toList();
    final path = await LocalDesktopExporter.exportPrintableHtml(
      filenamePrefix: 'trial_balance_gl',
      titleAr: 'ميزان المراجعة والأستاذ العام (GL)',
      subtitleAr: 'قيد مزدوج متوازن 100%',
      summaryCards: [
        {'label': 'إجمالي المدين', 'value': formatMoney(tots['total_debit'] ?? 0)},
        {'label': 'إجمالي الدائن', 'value': formatMoney(tots['total_credit'] ?? 0)},
        {'label': 'الحالة', 'value': _trialBalance['is_balanced'] == true ? 'متوازن ✓' : 'مراجعة'},
      ],
      headers: ['الرمز', 'الحساب', 'النوع', 'مدين', 'دائن', 'صافي مدين', 'صافي دائن'],
      rows: rows,
    );
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تم فتح ميزان المراجعة للطباعة: $path')));
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    final accounts = List<Map<String, dynamic>>.from(_treasury['accounts'] ?? []);
    final summary = Map<String, dynamic>.from(_treasury['summary'] ?? {});
    final pnlPrograms = List<Map<String, dynamic>>.from(_pnl['programs'] ?? []);
    final cur = summary['base_currency']?.toString() ?? 'SAR';

    return Scaffold(
      backgroundColor: Colors.transparent,
      body: Column(
        children: [
          TabBar(
            controller: _tabs,
            isScrollable: true,
            labelColor: AkkadColors.deepNavy,
            indicatorColor: AkkadColors.royalBlue,
            tabs: [
              Tab(text: 'الخزينة والبنوك (${accounts.length})'),
              Tab(text: 'الموردون (${_vendors.length})'),
              Tab(text: 'الإيرادات والربحية P&L (${pnlPrograms.length})'),
              Tab(text: 'الإقفال والاعتمادات (${_locks.length})'),
              const Tab(text: 'ميزان المراجعة GL'),
            ],
          ),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : TabBarView(
                    controller: _tabs,
                    children: [
                      // 1. Treasury
                      RefreshIndicator(
                        onRefresh: _load,
                        child: ListView(
                          padding: const EdgeInsets.all(20),
                          children: [
                            Card(
                              color: AkkadColors.deepNavy,
                              child: Padding(
                                padding: const EdgeInsets.all(16),
                                child: Wrap(
                                  spacing: 24,
                                  runSpacing: 12,
                                  alignment: WrapAlignment.spaceBetween,
                                  children: [
                                    Text('إجمالي السيولة: ${formatMoney(summary['total_liquidity'] ?? 0, currency: cur)}', style: const TextStyle(color: AkkadColors.gold, fontWeight: FontWeight.w800, fontSize: 16)),
                                    if (user?.can('treasury.manage') == true)
                                      ElevatedButton.icon(
                                        onPressed: _showTransferDialog,
                                        icon: const Icon(Icons.swap_horiz_rounded, size: 16),
                                        label: const Text('تحويل بين الحسابات'),
                                      ),
                                  ],
                                ),
                              ),
                            ),
                            const SizedBox(height: 10),
                            ...accounts.map((a) => Card(
                                  child: ListTile(
                                    leading: Icon(a['account_type'] == 'cashbox' ? Icons.savings_rounded : Icons.account_balance_rounded, color: AkkadColors.royalBlue),
                                    title: Text('${a['name_ar']} (${a['code']})', style: const TextStyle(fontWeight: FontWeight.w700)),
                                    subtitle: Text('الوارد: ${formatMoney(a['total_inflow'], currency: a['currency_code'])} • المنصرف: ${formatMoney(a['total_outflow'], currency: a['currency_code'])}'),
                                    trailing: Text(formatMoney(a['current_balance'], currency: a['currency_code']), style: const TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.deepNavy)),
                                  ),
                                )),
                          ],
                        ),
                      ),
                      // 2. Vendors
                      ListView(
                        padding: const EdgeInsets.all(20),
                        children: [
                          if (user?.can('vendors.manage') == true)
                            Align(
                              alignment: AlignmentDirectional.centerStart,
                              child: ElevatedButton.icon(
                                onPressed: _showAddVendorDialog,
                                icon: const Icon(Icons.add_business_rounded, size: 16),
                                label: const Text('إضافة مورد جديد'),
                              ),
                            ),
                          const SizedBox(height: 10),
                          ..._vendors.map((v) => Card(
                                child: ListTile(
                                  title: Text('${v['name']} (${v['code']})', style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text('العمليات: ${v['transactions_count']} • المدفوع: ${formatMoney(v['total_paid_base'], currency: cur)}'),
                                  trailing: IconButton(
                                    icon: const Icon(Icons.picture_as_pdf_rounded, color: AkkadColors.deepNavy),
                                    onPressed: () => _openVendorPdf(v),
                                  ),
                                ),
                              )),
                        ],
                      ),
                      // 3. Revenues & P&L
                      ListView(
                        padding: const EdgeInsets.all(20),
                        children: [
                          if (user?.can('revenues.manage') == true)
                            Align(
                              alignment: AlignmentDirectional.centerStart,
                              child: ElevatedButton.icon(
                                onPressed: _showAddRevenueDialog,
                                icon: const Icon(Icons.add_chart_rounded, size: 16),
                                label: const Text('تسجيل إيراد جديد'),
                              ),
                            ),
                          const SizedBox(height: 10),
                          ...pnlPrograms.map((p) => Card(
                                child: ListTile(
                                  title: Text(p['program_name'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text('الإيراد التعاقدي: ${formatMoney(p['contracted_revenue_base'], currency: cur)} • المصروف: ${formatMoney(p['actual_spent_base'], currency: cur)}'),
                                  trailing: Column(
                                    mainAxisAlignment: MainAxisAlignment.center,
                                    crossAxisAlignment: CrossAxisAlignment.end,
                                    children: [
                                      Text(formatMoney(p['projected_net_profit_base'], currency: cur), style: const TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.success)),
                                      Text('هامش ${p['profit_margin_pct']}%', style: const TextStyle(fontSize: 11, color: AkkadColors.textMuted)),
                                    ],
                                  ),
                                ),
                              )),
                        ],
                      ),
                      // 4. Governance (Locks & Approval Matrix)
                      ListView(
                        padding: const EdgeInsets.all(20),
                        children: [
                          Row(
                            mainAxisAlignment: MainAxisAlignment.spaceBetween,
                            children: [
                              const Text('الفترات المالية المقفلة', style: TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.deepNavy)),
                              if (user?.can('governance.manage') == true)
                                ElevatedButton.icon(
                                  onPressed: _showAddPeriodLockDialog,
                                  icon: const Icon(Icons.lock_clock_rounded, size: 16),
                                  label: const Text('إقفال فترة مالية'),
                                ),
                            ],
                          ),
                          const SizedBox(height: 6),
                          ..._locks.map((l) => Card(
                                child: ListTile(
                                  leading: Icon(l['is_locked'] == true ? Icons.lock_rounded : Icons.lock_open_rounded, color: l['is_locked'] == true ? AkkadColors.danger : AkkadColors.success),
                                  title: Text(l['period_name'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text('${l['start_date']} إلى ${l['end_date']}'),
                                ),
                              )),
                          const SizedBox(height: 14),
                          const Text('مصفوفة الاعتمادات متعددة المستويات', style: TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.deepNavy)),
                          const SizedBox(height: 6),
                          ..._rules.map((r) => Card(
                                child: ListTile(
                                  leading: const Icon(Icons.verified_user_rounded, color: AkkadColors.royalBlue),
                                  title: Text('المستوى ${r['step_order']}: ${r['description_ar']}', style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text('الحد الأدنى: ${formatMoney(r['min_amount_base'], currency: cur)} • الدور: ${r['required_role_code']}'),
                                ),
                              )),
                        ],
                      ),
                      // 5. Phase 3 General Ledger & Trial Balance
                      ListView(
                        padding: const EdgeInsets.all(20),
                        children: [
                          Card(
                            color: AkkadColors.deepNavy,
                            child: Padding(
                              padding: const EdgeInsets.all(16),
                              child: Wrap(
                                spacing: 20,
                                runSpacing: 10,
                                alignment: WrapAlignment.spaceBetween,
                                children: [
                                  Column(
                                    crossAxisAlignment: CrossAxisAlignment.start,
                                    children: [
                                      Text(
                                        'المدين: ${formatMoney((_trialBalance['totals'] as Map?)?['total_debit'] ?? 0, currency: cur)} • الدائن: ${formatMoney((_trialBalance['totals'] as Map?)?['total_credit'] ?? 0, currency: cur)}',
                                        style: const TextStyle(color: AkkadColors.gold, fontWeight: FontWeight.w800),
                                      ),
                                      Text(
                                        _trialBalance['is_balanced'] == true ? 'حالة الميزان: متوازن 100% ✓' : 'حالة الميزان: يحتاج مراجعة',
                                        style: const TextStyle(color: Colors.white70, fontSize: 12),
                                      ),
                                    ],
                                  ),
                                  ElevatedButton.icon(
                                    onPressed: _openTrialBalancePdf,
                                    icon: const Icon(Icons.picture_as_pdf_rounded, size: 16),
                                    label: const Text('تصدير ميزان المراجعة PDF'),
                                  ),
                                ],
                              ),
                            ),
                          ),
                          const SizedBox(height: 10),
                          ...List<Map<String, dynamic>>.from(_trialBalance['trial_balance'] ?? const []).map((acc) => Card(
                                child: ListTile(
                                  leading: CircleAvatar(
                                    backgroundColor: AkkadColors.royalBlue,
                                    child: Text(acc['account_code'].toString(), style: const TextStyle(color: Colors.white, fontSize: 11, fontWeight: FontWeight.w700)),
                                  ),
                                  title: Text(acc['account_name_ar'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                                  subtitle: Text('مدين: ${formatMoney(acc['total_debit'], currency: cur)} • دائن: ${formatMoney(acc['total_credit'], currency: cur)}'),
                                  trailing: Text(
                                    formatMoney(
                                      (double.tryParse(acc['net_debit'].toString()) ?? 0) > 0 ? acc['net_debit'] : acc['net_credit'],
                                      currency: cur,
                                    ),
                                    style: const TextStyle(fontWeight: FontWeight.w800),
                                  ),
                                ),
                              )),
                        ],
                      ),
                    ],
                  ),
          ),
        ],
      ),
    );
  }
}
