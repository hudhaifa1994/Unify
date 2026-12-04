import 'package:dio/dio.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

/// Program Debts & Obligations screen (الديون والالتزامات).
/// When logged in as a Per-Program Production Manager, strictly scoped to their assigned program
/// and automatically synced in real time to the Admin / Manager account.
class DebtsScreen extends ConsumerStatefulWidget {
  const DebtsScreen({super.key});

  @override
  ConsumerState<DebtsScreen> createState() => _DebtsScreenState();
}

class _DebtsScreenState extends ConsumerState<DebtsScreen> {
  List<Map<String, dynamic>> _debts = [];
  List<Map<String, dynamic>> _programs = [];
  Map<String, dynamic> _summary = {};
  int? _programFilter;
  String _statusFilter = '';
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final api = ref.read(apiClientProvider).dio;
      final params = <String>[];
      if (_programFilter != null) params.add('program_id=$_programFilter');
      if (_statusFilter.isNotEmpty) params.add('status=$_statusFilter');
      final q = params.isEmpty ? '' : '?${params.join('&')}';
      final results = await Future.wait([api.get('/debts$q'), api.get('/programs')]);
      final debtData = Map<String, dynamic>.from(results[0].data as Map);
      setState(() {
        _debts = List<Map<String, dynamic>>.from(debtData['debts'] ?? const []);
        _summary = Map<String, dynamic>.from(debtData['summary'] ?? const {});
        _programs = List<Map<String, dynamic>>.from(results[1].data as List);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  String _statusLabel(String s) {
    switch (s) {
      case 'open':
        return 'دين مفتوح';
      case 'partial':
        return 'سداد جزئي';
      case 'paid':
        return 'مسدّد بالكامل';
      case 'cancelled':
        return 'ملغي';
      default:
        return s;
    }
  }

  Color _statusColor(String s) {
    switch (s) {
      case 'paid':
        return AkkadColors.success;
      case 'partial':
        return AkkadColors.orange;
      case 'open':
        return AkkadColors.danger;
      default:
        return AkkadColors.textMuted;
    }
  }

  String _debtTypeLabel(String t) {
    switch (t) {
      case 'equipment':
        return 'معدات وتصوير';
      case 'location':
        return 'مواقع واستوديو';
      case 'crew':
        return 'طاقم وفنيون';
      case 'supplier':
        return 'مورد خارجي';
      default:
        return 'التزام عام';
    }
  }

  Future<void> _showCreateDebtDialog() async {
    if (_programs.isEmpty) return;
    final user = ref.read(authProvider).user;
    final lockedToSingle = (user?.isProgramScoped ?? false) && _programs.length == 1;
    int programId = _programs.first['id'] as int;
    String currency = _programs.first['currency_code']?.toString() ?? 'SAR';
    String debtType = 'supplier';

    final creditorCtrl = TextEditingController();
    final amountCtrl = TextEditingController();
    final dueCtrl = TextEditingController(
      text: DateTime.now().add(const Duration(days: 30)).toIso8601String().substring(0, 10),
    );
    final descCtrl = TextEditingController();
    final notesCtrl = TextEditingController();

    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('تسجيل دين / التزام جديد على البرنامج'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                if (lockedToSingle)
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(10),
                    margin: const EdgeInsets.only(bottom: 10),
                    decoration: BoxDecoration(
                      color: AkkadColors.royalBlue.withOpacity(0.1),
                      borderRadius: BorderRadius.circular(8),
                    ),
                    child: Text(
                      'البرنامج المخصص: ${_programs.first['name']}',
                      style: const TextStyle(fontWeight: FontWeight.w700, color: AkkadColors.deepNavy),
                    ),
                  )
                else
                  DropdownButtonFormField<int>(
                    value: programId,
                    decoration: const InputDecoration(labelText: 'البرنامج *'),
                    items: _programs
                        .map((p) => DropdownMenuItem(value: p['id'] as int, child: Text(p['name'].toString())))
                        .toList(),
                    onChanged: (v) {
                      if (v != null) {
                        final match = _programs.firstWhere((p) => p['id'] == v);
                        setS(() {
                          programId = v;
                          currency = match['currency_code']?.toString() ?? 'SAR';
                        });
                      }
                    },
                  ),
                const SizedBox(height: 10),
                TextField(
                  controller: creditorCtrl,
                  decoration: const InputDecoration(labelText: 'اسم الدائن / الجهة المستحقة *'),
                ),
                const SizedBox(height: 10),
                DropdownButtonFormField<String>(
                  value: debtType,
                  decoration: const InputDecoration(labelText: 'نوع الدين / الالتزام'),
                  items: const [
                    DropdownMenuItem(value: 'supplier', child: Text('مورد خارجي')),
                    DropdownMenuItem(value: 'equipment', child: Text('تأجير معدات وتصوير')),
                    DropdownMenuItem(value: 'location', child: Text('مواقع واستوديو')),
                    DropdownMenuItem(value: 'crew', child: Text('طاقم وفنيون')),
                    DropdownMenuItem(value: 'general', child: Text('التزام عام')),
                  ],
                  onChanged: (v) => setS(() => debtType = v ?? 'supplier'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: amountCtrl,
                  keyboardType: TextInputType.number,
                  decoration: InputDecoration(labelText: 'قيمة الدين ($currency) *'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: dueCtrl,
                  textDirection: TextDirection.ltr,
                  decoration: const InputDecoration(labelText: 'تاريخ الاستحقاق (YYYY-MM-DD)'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: descCtrl,
                  maxLines: 2,
                  decoration: const InputDecoration(labelText: 'البيان / سبب الدين *'),
                ),
                const SizedBox(height: 10),
                TextField(
                  controller: notesCtrl,
                  decoration: const InputDecoration(labelText: 'ملاحظات إضافية (اختياري)'),
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ ومزامنة الدين')),
          ],
        ),
      ),
    );

    if (saved == true && creditorCtrl.text.trim().isNotEmpty && amountCtrl.text.trim().isNotEmpty) {
      try {
        await ref.read(apiClientProvider).dio.post('/debts', data: {
          'program_id': programId,
          'creditor_name': creditorCtrl.text.trim(),
          'debt_type': debtType,
          'amount': amountCtrl.text.trim(),
          'currency_code': currency,
          'due_date': dueCtrl.text.trim().isNotEmpty ? dueCtrl.text.trim() : null,
          'description': descCtrl.text.trim().isNotEmpty ? descCtrl.text.trim() : 'التزام إنتاجي على البرنامج',
          'notes': notesCtrl.text.trim(),
        });
        await _load();
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(
            const SnackBar(content: Text('تم تسجيل الدين ومزامنته تلقائياً مع حساب المدير بنجاح.')),
          );
        }
      } on DioException catch (e) {
        final msg = e.response?.data is Map ? (e.response?.data['detail']?.toString() ?? 'فشل الحفظ') : 'فشل الحفظ';
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
        }
      }
    }
  }

  Future<void> _showPayDebtDialog(Map<String, dynamic> debt) async {
    final amtCtrl = TextEditingController(text: debt['remaining_amount']?.toString() ?? '0');
    final notesCtrl = TextEditingController();
    String method = 'bank_transfer';

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: Text('سداد دين: ${debt['creditor_name']}'),
          content: Column(
            mainAxisSize: MainAxisSize.min,
            children: [
              Text('المتبقي للسداد: ${formatMoney(debt['remaining_amount'], currency: debt['currency_code']?.toString() ?? 'SAR')}'),
              const SizedBox(height: 12),
              TextField(
                controller: amtCtrl,
                keyboardType: TextInputType.number,
                decoration: InputDecoration(labelText: 'مبلغ الدفعة (${debt['currency_code']}) *'),
              ),
              const SizedBox(height: 10),
              DropdownButtonFormField<String>(
                value: method,
                decoration: const InputDecoration(labelText: 'وسيلة السداد'),
                items: const [
                  DropdownMenuItem(value: 'bank_transfer', child: Text('تحويل بنكي')),
                  DropdownMenuItem(value: 'cash', child: Text('نقداً من الصندوق')),
                  DropdownMenuItem(value: 'check', child: Text('شيك')),
                ],
                onChanged: (v) => setS(() => method = v ?? 'bank_transfer'),
              ),
              const SizedBox(height: 10),
              TextField(controller: notesCtrl, decoration: const InputDecoration(labelText: 'ملاحظات السداد')),
            ],
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('تأكيد السداد وإصدار سند')),
          ],
        ),
      ),
    );

    if (ok == true && amtCtrl.text.trim().isNotEmpty) {
      try {
        final resp = await ref.read(apiClientProvider).dio.post('/debts/${debt['id']}/pay', data: {
          'amount': amtCtrl.text.trim(),
          'payment_method': method,
          'notes': notesCtrl.text.trim(),
        });
        await _load();
        if (mounted) {
          final vNo = resp.data is Map ? resp.data['voucher_number'] : '';
          ScaffoldMessenger.of(context).showSnackBar(
            SnackBar(content: Text('تم السداد وإصدار السند الرسمي $vNo بنجاح.')),
          );
        }
      } on DioException catch (e) {
        final msg = e.response?.data is Map ? (e.response?.data['detail']?.toString() ?? 'فشل السداد') : 'فشل السداد';
        if (mounted) {
          ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(msg)));
        }
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    final canCreate = user?.can('debts.create') ?? false;
    final canPay = user?.can('debts.pay') ?? false;
    final isScoped = user?.isProgramScoped ?? false;

    return RefreshIndicator(
      onRefresh: _load,
      child: ListView(
        padding: const EdgeInsets.all(20),
        children: [
          if (isScoped)
            Container(
              padding: const EdgeInsets.all(14),
              margin: const EdgeInsets.only(bottom: 16),
              decoration: BoxDecoration(
                color: AkkadColors.royalBlue.withOpacity(0.1),
                borderRadius: BorderRadius.circular(12),
                border: Border.all(color: AkkadColors.royalBlue.withOpacity(0.3)),
              ),
              child: Row(
                children: [
                  const Icon(Icons.sync_rounded, color: AkkadColors.royalBlue),
                  const SizedBox(width: 10),
                  Expanded(
                    child: Text(
                      'حساب مدير إنتاج مخصص للبرنامج: ${user!.assignedProgramNames.isNotEmpty ? user.assignedProgramNames : 'البرنامج المعيّن'} — أي دين تُسجّله يُزامَن تلقائياً وبشكل فوري مع حساب المدير.',
                      style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w600, color: AkkadColors.deepNavy),
                    ),
                  ),
                ],
              ),
            ),
          Row(
            mainAxisAlignment: MainAxisAlignment.spaceBetween,
            children: [
              const Expanded(
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text('الديون والالتزامات المالية', style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800)),
                    SizedBox(height: 2),
                    Text(
                      'متابعة الديون الآجلة على البرامج مع مزامنة تلقائية لحساب المدير وإصدار سند عند السداد',
                      style: TextStyle(fontSize: 12, color: AkkadColors.textMuted),
                    ),
                  ],
                ),
              ),
              if (canCreate)
                ElevatedButton.icon(
                  onPressed: _showCreateDebtDialog,
                  icon: const Icon(Icons.add_rounded, size: 18),
                  label: const Text('تسجيل دين جديد'),
                ),
            ],
          ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 12,
            runSpacing: 12,
            children: [
              SizedBox(
                width: 220,
                child: AkkadKpiCard(
                  label: 'إجمالي الديون المفتوحة',
                  value: formatMoney(_summary['total_open_debts_base'] ?? 0, currency: 'SAR'),
                  icon: Icons.credit_card_off_rounded,
                  accent: AkkadColors.danger,
                ),
              ),
              SizedBox(
                width: 220,
                child: AkkadKpiCard(
                  label: 'إجمالي المبالغ المسددة',
                  value: formatMoney(_summary['total_paid_base'] ?? 0, currency: 'SAR'),
                  icon: Icons.check_circle_rounded,
                  accent: AkkadColors.success,
                ),
              ),
              SizedBox(
                width: 220,
                child: AkkadKpiCard(
                  label: 'عدد السجلات',
                  value: '${_summary['count'] ?? _debts.length}',
                  icon: Icons.receipt_rounded,
                  accent: AkkadColors.royalBlue,
                ),
              ),
            ],
          ),
          const SizedBox(height: 16),
          Wrap(
            spacing: 8,
            runSpacing: 8,
            children: [
              ChoiceChip(
                label: const Text('الكل'),
                selected: _statusFilter == '',
                onSelected: (_) {
                  setState(() => _statusFilter = '');
                  _load();
                },
              ),
              ChoiceChip(
                label: const Text('مفتوح'),
                selected: _statusFilter == 'open',
                onSelected: (_) {
                  setState(() => _statusFilter = 'open');
                  _load();
                },
              ),
              ChoiceChip(
                label: const Text('سداد جزئي'),
                selected: _statusFilter == 'partial',
                onSelected: (_) {
                  setState(() => _statusFilter = 'partial');
                  _load();
                },
              ),
              ChoiceChip(
                label: const Text('مسدّد بالكامل'),
                selected: _statusFilter == 'paid',
                onSelected: (_) {
                  setState(() => _statusFilter = 'paid');
                  _load();
                },
              ),
              if (!isScoped && _programs.length > 1)
                DropdownButton<int?>(
                  value: _programFilter,
                  hint: const Text('كل البرامج'),
                  items: [
                    const DropdownMenuItem<int?>(value: null, child: Text('كل البرامج')),
                    ..._programs.map((p) => DropdownMenuItem<int?>(value: p['id'] as int, child: Text(p['name'].toString()))),
                  ],
                  onChanged: (v) {
                    setState(() => _programFilter = v);
                    _load();
                  },
                ),
            ],
          ),
          const SizedBox(height: 16),
          if (_loading)
            const Center(child: Padding(padding: EdgeInsets.all(32), child: CircularProgressIndicator()))
          else if (_debts.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(32),
                child: Center(child: Text('لا توجد ديون مسجلة ضمن هذا النطاق حالياً.')),
              ),
            )
          else
            ..._debts.map((d) {
              final status = d['status']?.toString() ?? 'open';
              final curr = d['currency_code']?.toString() ?? 'SAR';
              final canSettle = canPay && status != 'paid' && status != 'cancelled';
              return Card(
                margin: const EdgeInsets.only(bottom: 12),
                child: Padding(
                  padding: const EdgeInsets.all(14),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Row(
                        children: [
                          Expanded(
                            child: Column(
                              crossAxisAlignment: CrossAxisAlignment.start,
                              children: [
                                Text(
                                  d['creditor_name']?.toString() ?? '',
                                  style: const TextStyle(fontWeight: FontWeight.w800, fontSize: 15),
                                ),
                                const SizedBox(height: 2),
                                Text(
                                  '${d['code'] ?? ''} • ${d['program_name'] ?? ''} • ${_debtTypeLabel(d['debt_type']?.toString() ?? 'general')}',
                                  style: const TextStyle(fontSize: 12, color: AkkadColors.textMuted),
                                ),
                              ],
                            ),
                          ),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
                            decoration: BoxDecoration(
                              color: _statusColor(status).withOpacity(0.12),
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Text(
                              _statusLabel(status),
                              style: TextStyle(color: _statusColor(status), fontWeight: FontWeight.w700, fontSize: 11.5),
                            ),
                          ),
                        ],
                      ),
                      const SizedBox(height: 8),
                      Text(d['description']?.toString() ?? '', style: const TextStyle(fontSize: 13)),
                      const Divider(height: 20),
                      Wrap(
                        spacing: 18,
                        runSpacing: 6,
                        children: [
                          Text('قيمة الدين: ${formatMoney(d['amount'], currency: curr)}', style: const TextStyle(fontWeight: FontWeight.w700)),
                          Text('المدفوع: ${formatMoney(d['paid_amount'], currency: curr)}', style: const TextStyle(color: AkkadColors.success)),
                          Text('المتبقي: ${formatMoney(d['remaining_amount'], currency: curr)}', style: const TextStyle(color: AkkadColors.danger, fontWeight: FontWeight.w800)),
                          if (d['due_date'] != null) Text('الاستحقاق: ${d['due_date']}', style: const TextStyle(fontSize: 12)),
                        ],
                      ),
                      if (canSettle) ...[
                        const SizedBox(height: 10),
                        Align(
                          alignment: Alignment.centerLeft,
                          child: OutlinedButton.icon(
                            onPressed: () => _showPayDebtDialog(d),
                            icon: const Icon(Icons.payments_rounded, size: 16),
                            label: const Text('سداد دفعة وإصدار سند'),
                          ),
                        ),
                      ],
                    ],
                  ),
                ),
              );
            }),
        ],
      ),
    );
  }
}
