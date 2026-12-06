import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/export/local_desktop_exporter.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class ReportsScreen extends ConsumerStatefulWidget {
  const ReportsScreen({super.key});
  @override
  ConsumerState<ReportsScreen> createState() => _ReportsScreenState();
}

class _ReportsScreenState extends ConsumerState<ReportsScreen> {
  List<Map<String, dynamic>> _catalog = [];
  bool _loading = true;
  bool _exporting = false;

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

  Future<void> _export(String key, String titleAr, String fmt) async {
    final api = ref.read(apiClientProvider);
    if (!api.localMode) {
      final token = await api.readAccessToken();
      final uri = Uri.parse('${api.baseUrl}/reports/$key/export/$fmt?token=$token');
      await launchUrl(uri, mode: LaunchMode.externalApplication);
      return;
    }

    // 100% Native Local Desktop / Offline Report Generation (HTML/PDF Print + Excel-safe UTF-8 BOM CSV)
    setState(() => _exporting = true);
    try {
      List<String> headers = [];
      List<List<dynamic>> rows = [];
      List<Map<String, String>> cards = [];

      if (key == 'executive_summary' || key == 'programs_budgets') {
        final dash = Map<String, dynamic>.from((await api.dio.get('/dashboard/summary')).data as Map);
        final kpis = Map<String, dynamic>.from(dash['kpis'] ?? {});
        cards = [
          {'label': 'إجمالي الميزانية المعتمدة', 'value': formatMoney(kpis['total_approved_budget'])},
          {'label': 'المصروف الفعلي', 'value': formatMoney(kpis['total_actual_spent'])},
          {'label': 'الالتزامات غير المدفوعة', 'value': formatMoney(kpis['total_committed_unpaid_entitlements'])},
          {'label': 'المتاح للالتزام', 'value': formatMoney(kpis['total_remaining_available_for_commitment'])},
        ];
        final progs = List<Map<String, dynamic>>.from((await api.dio.get('/programs')).data as List);
        headers = ['الرمز', 'البرنامج', 'العملة', 'الميزانية المعتمدة', 'المصروف الفعلي', 'الالتزامات', 'المتاح للالتزام'];
        rows = progs.map((p) {
          final fin = Map<String, dynamic>.from(p['financials'] ?? {});
          return [p['code'], p['name'], p['currency_code'], fin['approved_budget'], fin['actual_spent'], fin['committed_unpaid'], fin['remaining_available_for_commitment']];
        }).toList();
      } else if (key == 'expenses_ledger') {
        final exps = List<Map<String, dynamic>>.from((await api.dio.get('/expenses')).data as List);
        headers = ['التاريخ', 'البرنامج', 'البند', 'المستلم', 'المبلغ', 'العملة', 'وسيلة الدفع', 'رقم السند', 'البيان'];
        rows = exps
            .map((e) => [e['expense_date'], e['program_name'], e['budget_item_name'], e['receiver_name'], e['amount'], e['currency_code'], e['payment_method'], e['voucher_number'] ?? '—', e['description']])
            .toList();
      } else if (key == 'program_debts') {
        final res = Map<String, dynamic>.from((await api.dio.get('/debts')).data as Map);
        final sum = Map<String, dynamic>.from(res['summary'] ?? {});
        cards = [
          {'label': 'إجمالي الديون المفتوحة', 'value': formatMoney(sum['total_open_debts_base'])},
          {'label': 'إجمالي المسدّد', 'value': formatMoney(sum['total_paid_base'])},
        ];
        final debts = List<Map<String, dynamic>>.from(res['debts'] ?? const []);
        headers = ['الرمز', 'البرنامج', 'الدائن', 'النوع', 'القيمة', 'المدفوع', 'المتبقي', 'الاستحقاق', 'الحالة'];
        rows = debts
            .map((d) => [d['code'], d['program_name'], d['creditor_name'], d['debt_type'], d['amount'], d['paid_amount'], d['remaining_amount'], d['due_date'] ?? '—', d['status']])
            .toList();
      } else if (key == 'team_entitlements') {
        final ents = List<Map<String, dynamic>>.from((await api.dio.get('/team/entitlements')).data as List);
        headers = ['الرمز', 'العضو', 'الدور', 'البرنامج', 'الصافي', 'المدفوع', 'المتبقي', 'الحالة'];
        rows = ents
            .map((e) => [e['code'], e['team_member_name'], e['job_role_name'], e['program_name'], e['net_amount'], e['paid_amount'], e['remaining_amount'], e['status']])
            .toList();
      } else if (key == 'advances_settlements') {
        final advs = List<Map<String, dynamic>>.from((await api.dio.get('/advances')).data as List);
        headers = ['رقم السلفة', 'البرنامج', 'المستفيد', 'المبلغ', 'المسوّى', 'المُعاد نقداً', 'المتبقي', 'الحالة'];
        rows = advs
            .map((a) => [a['advance_number'], a['program_name'], a['beneficiary_name'], a['amount'], a['settled_amount'], a['returned_amount'], a['remaining_amount'], a['status']])
            .toList();
      } else {
        final tb = Map<String, dynamic>.from((await api.dio.get('/gl/trial-balance')).data as Map);
        final tots = Map<String, dynamic>.from(tb['totals'] ?? {});
        cards = [
          {'label': 'إجمالي المدين', 'value': formatMoney(tots['total_debit'])},
          {'label': 'إجمالي الدائن', 'value': formatMoney(tots['total_credit'])},
          {'label': 'حالة التوازن', 'value': tb['is_balanced'] == true ? 'متوازن ✓' : 'غير متوازن'},
        ];
        final list = List<Map<String, dynamic>>.from(tb['trial_balance'] ?? const []);
        headers = ['رقم الحساب', 'اسم الحساب', 'النوع', 'مدين', 'دائن', 'صافي مدين', 'صافي دائن'];
        rows = list
            .map((r) => [r['account_code'], r['account_name_ar'], r['account_type'], r['total_debit'], r['total_credit'], r['net_debit'], r['net_credit']])
            .toList();
      }

      String savedPath;
      if (fmt == 'pdf') {
        savedPath = await LocalDesktopExporter.exportPrintableHtml(
          filenamePrefix: 'akkad_$key',
          titleAr: titleAr,
          subtitleAr: 'تقرير مالي رسمي — نظام العقاد المحاسبي',
          summaryCards: cards,
          headers: headers,
          rows: rows,
        );
      } else {
        savedPath = await LocalDesktopExporter.exportCsv(
          filenamePrefix: 'akkad_$key',
          headers: headers,
          rows: rows,
        );
      }
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('تم تصدير التقرير بنجاح وفتحه: $savedPath')),
        );
      }
    } catch (e) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تعذر تصدير التقرير: $e')));
      }
    } finally {
      if (mounted) setState(() => _exporting = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_loading) return const Center(child: CircularProgressIndicator());
    return ListView(
      padding: const EdgeInsets.all(20),
      children: [
        const Text('مركز التقارير والتصدير الرسمي', style: TextStyle(fontSize: 19, fontWeight: FontWeight.w800)),
        const SizedBox(height: 4),
        const Text(
          'تصدير مباشر بصيغة طباعة رسمية (PDF / HTML) أو Excel / CSV داعم للغة العربية 100% على سطح المكتب والهاتف.',
          style: TextStyle(fontSize: 12.5, color: AkkadColors.textMuted),
        ),
        const SizedBox(height: 16),
        if (_exporting) const LinearProgressIndicator(),
        ..._catalog.map((item) {
          final key = item['key'].toString();
          final title = item['title_ar'].toString();
          return Card(
            margin: const EdgeInsets.only(bottom: 10),
            child: ListTile(
              leading: const Icon(Icons.assessment_rounded, color: AkkadColors.royalBlue),
              title: Text(title, style: const TextStyle(fontWeight: FontWeight.w700)),
              trailing: Wrap(
                spacing: 6,
                children: [
                  ElevatedButton.icon(
                    onPressed: _exporting ? null : () => _export(key, title, 'pdf'),
                    icon: const Icon(Icons.print_rounded, size: 15),
                    label: const Text('طباعة / PDF'),
                  ),
                  OutlinedButton.icon(
                    onPressed: _exporting ? null : () => _export(key, title, 'xlsx'),
                    icon: const Icon(Icons.table_view_rounded, size: 15),
                    label: const Text('Excel / CSV'),
                  ),
                ],
              ),
            ),
          );
        }),
      ],
    );
  }
}
