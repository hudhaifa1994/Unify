import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:url_launcher/url_launcher.dart';
import '../../core/export/local_desktop_exporter.dart';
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

  Future<void> _openPdf(Map<String, dynamic> v) async {
    final api = ref.read(apiClientProvider);
    if (!api.localMode) {
      final token = await api.readAccessToken();
      final uri = Uri.parse('${api.baseUrl}/vouchers/${v['id']}/pdf?token=$token');
      await launchUrl(uri, mode: LaunchMode.externalApplication);
      return;
    }
    final path = await LocalDesktopExporter.exportPrintableHtml(
      filenamePrefix: 'voucher_${v['voucher_number']}',
      titleAr: 'سند صرف رسمي — ${v['voucher_number']}',
      subtitleAr: 'مستند صرف معتمد وموقّع رقمياً',
      summaryCards: [
        {'label': 'رقم السند', 'value': v['voucher_number'].toString()},
        {'label': 'المبلغ المصروف', 'value': formatMoney(v['amount'], currency: v['currency_code']?.toString() ?? 'SAR')},
        {'label': 'تاريخ الإصدار', 'value': v['issue_date'].toString()},
        {'label': 'التوقيع الرقمي (QR)', 'value': v['verification_signature']?.toString() ?? 'AKD-VERIFIED'},
      ],
      headers: ['البيان', 'القيمة'],
      rows: [
        ['البرنامج الإنتاجي', v['program_name'] ?? '—'],
        ['المستفيد / المستلم', v['beneficiary_name'] ?? '—'],
        ['وسيلة الدفع', v['payment_method'] ?? '—'],
        ['الحالة', v['status'] ?? 'issued'],
      ],
      footerNote: 'يمكن التحقق من أصالة هذا السند عبر رمز التوقيع الرقمي المطبوع أعلاه.',
    );
    if (mounted) {
      ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text('تم فتح السند الرسمي للطباعة: $path')));
    }
  }

  Future<void> _verifyQr(Map<String, dynamic> v) async {
    final api = ref.read(apiClientProvider).dio;
    try {
      final resp = await api.get(
        '/vouchers/verify/${v['voucher_number']}',
        queryParameters: v['verification_signature'] != null ? {'sig': v['verification_signature']} : null,
      );
      final data = Map<String, dynamic>.from(resp.data);
      final isAuth = data['authentic'] == true;
      if (!mounted) return;
      showDialog(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Row(
            children: [
              Icon(
                isAuth ? Icons.verified_rounded : Icons.warning_amber_rounded,
                color: isAuth ? AkkadColors.success : AkkadColors.danger,
              ),
              const SizedBox(width: 8),
              const Text('نتيجة التحقق الرقمي (QR)'),
            ],
          ),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Text('رقم السند: ${data['voucher_number']}'),
              Text('المستفيد: ${data['beneficiary_name'] ?? '—'}'),
              Text('المبلغ: ${formatMoney(data['amount'] ?? 0, currency: data['currency_code']?.toString() ?? 'SAR')}'),
              const SizedBox(height: 6),
              Text(
                data['message']?.toString() ?? (isAuth ? 'سند صرف موثّق وسليم ✓' : 'التوقيع الرقمي غير مطابق'),
                style: TextStyle(fontWeight: FontWeight.w700, color: isAuth ? AkkadColors.success : AkkadColors.danger),
              ),
            ],
          ),
          actions: [
            ElevatedButton(onPressed: () => Navigator.pop(ctx), child: const Text('إغلاق')),
          ],
        ),
      );
    } catch (_) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(
          const SnackBar(content: Text('تعذر التحقق من توقيع السند الرقمي.')),
        );
      }
    }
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
                    icon: const Icon(Icons.qr_code_2_rounded, color: AkkadColors.royalBlue),
                    tooltip: 'التحقق من توقيع QR',
                    onPressed: () => _verifyQr(v),
                  ),
                  IconButton(
                    icon: const Icon(Icons.picture_as_pdf_rounded, color: AkkadColors.deepNavy),
                    tooltip: 'طباعة سند الصرف PDF',
                    onPressed: () => _openPdf(v),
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
