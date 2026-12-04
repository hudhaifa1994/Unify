import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class ProgramsScreen extends ConsumerStatefulWidget {
  const ProgramsScreen({super.key, this.initialMode = 'programs'});
  final String initialMode;

  @override
  ConsumerState<ProgramsScreen> createState() => _ProgramsScreenState();
}

class _ProgramsScreenState extends ConsumerState<ProgramsScreen> {
  List<Map<String, dynamic>> _programs = [];
  String _search = '';
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    setState(() => _loading = true);
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/programs');
      setState(() {
        _programs = List<Map<String, dynamic>>.from(resp.data);
        _loading = false;
      });
    } catch (_) {
      setState(() => _loading = false);
    }
  }

  Future<void> _showCreateProgramDialog() async {
    final nameCtrl = TextEditingController();
    final codeCtrl = TextEditingController();
    final channelCtrl = TextEditingController(text: 'قناة العقاد');
    final epCtrl = TextEditingController(text: '15');
    final wagesCtrl = TextEditingController(text: '50000');
    final equipCtrl = TextEditingController(text: '30000');
    final transCtrl = TextEditingController(text: '20000');
    final postCtrl = TextEditingController(text: '15000');
    String currency = 'SAR';

    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setS) => AlertDialog(
          title: const Text('إنشاء برنامج إنتاجي جديد'),
          content: SingleChildScrollView(
            child: Column(
              mainAxisSize: MainAxisSize.min,
              children: [
                TextField(controller: nameCtrl, decoration: const InputDecoration(labelText: 'اسم البرنامج *')),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(child: TextField(controller: codeCtrl, decoration: const InputDecoration(labelText: 'الرمز (اختياري)'))),
                    const SizedBox(width: 8),
                    Expanded(
                      child: DropdownButtonFormField<String>(
                        value: currency,
                        decoration: const InputDecoration(labelText: 'العملة'),
                        items: const [
                          DropdownMenuItem(value: 'SAR', child: Text('SAR — ريال سعودي')),
                          DropdownMenuItem(value: 'USD', child: Text('USD — دولار أمريكي')),
                          DropdownMenuItem(value: 'YER', child: Text('YER — ريال يمني')),
                        ],
                        onChanged: (v) => setS(() => currency = v ?? 'SAR'),
                      ),
                    ),
                  ],
                ),
                const SizedBox(height: 10),
                Row(
                  children: [
                    Expanded(child: TextField(controller: channelCtrl, decoration: const InputDecoration(labelText: 'القناة / المنصة'))),
                    const SizedBox(width: 8),
                    Expanded(child: TextField(controller: epCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'عدد الحلقات'))),
                  ],
                ),
                const Divider(height: 22),
                const Align(
                  alignment: Alignment.centerRight,
                  child: Text('بنود الميزانية الأولية:', style: TextStyle(fontWeight: FontWeight.w700, fontSize: 12.5)),
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(child: TextField(controller: wagesCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'أجور الفريق'))),
                    const SizedBox(width: 8),
                    Expanded(child: TextField(controller: equipCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المعدات والتصوير'))),
                  ],
                ),
                const SizedBox(height: 8),
                Row(
                  children: [
                    Expanded(child: TextField(controller: transCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'التنقلات والمواقع'))),
                    const SizedBox(width: 8),
                    Expanded(child: TextField(controller: postCtrl, keyboardType: TextInputType.number, decoration: const InputDecoration(labelText: 'المونتاج والصوت'))),
                  ],
                ),
              ],
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
            ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ البرنامج')),
          ],
        ),
      ),
    );

    if (ok == true && nameCtrl.text.trim().isNotEmpty) {
      final api = ref.read(apiClientProvider);
      if (api.localMode) {
        await api.dio.post('/programs', data: {
          'name': nameCtrl.text.trim(),
          'code': codeCtrl.text.trim(),
          'channel': channelCtrl.text.trim(),
          'episodes_count': int.tryParse(epCtrl.text.trim()) ?? 15,
          'currency_code': currency,
          'wages_budget': wagesCtrl.text.trim(),
          'equipment_budget': equipCtrl.text.trim(),
          'transport_budget': transCtrl.text.trim(),
          'post_budget': postCtrl.text.trim(),
        });
      } else {
        List<Map<String, dynamic>> cats = [];
        try {
          final cResp = await api.dio.get('/budgets/categories');
          cats = List<Map<String, dynamic>>.from(cResp.data);
        } catch (_) {}
        final catByCode = {for (final c in cats) c['code'].toString(): c['id']};
        final budgetItems = <Map<String, dynamic>>[];
        if (catByCode['wages'] != null) budgetItems.add({'category_id': catByCode['wages'], 'approved_amount': wagesCtrl.text.trim()});
        if (catByCode['transport'] != null) budgetItems.add({'category_id': catByCode['transport'], 'approved_amount': transCtrl.text.trim()});
        if (catByCode['post_production'] != null) budgetItems.add({'category_id': catByCode['post_production'], 'approved_amount': postCtrl.text.trim()});
        await api.dio.post('/programs', data: {
          'code': codeCtrl.text.trim().isNotEmpty ? codeCtrl.text.trim() : 'AKD-${DateTime.now().millisecondsSinceEpoch % 10000}',
          'name': nameCtrl.text.trim(),
          'channel': channelCtrl.text.trim(),
          'episodes_count': int.tryParse(epCtrl.text.trim()) ?? 15,
          'currency_code': currency,
          'budget_items': budgetItems,
        });
      }
      await _load();
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(const SnackBar(content: Text('تم إنشاء البرنامج واعتماد بنود ميزانيته بنجاح.')));
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user;
    final filtered = _programs
        .where((p) =>
            _search.trim().isEmpty ||
            '${p['name']} ${p['code']} ${p['channel']}'.toLowerCase().contains(_search.trim().toLowerCase()))
        .toList();

    return Scaffold(
      backgroundColor: Colors.transparent,
      floatingActionButton: user?.can('programs.create') == true
          ? FloatingActionButton.extended(
              onPressed: _showCreateProgramDialog,
              backgroundColor: AkkadColors.royalBlue,
              foregroundColor: Colors.white,
              icon: const Icon(Icons.add_rounded),
              label: const Text('برنامج جديد'),
            )
          : null,
      body: Column(
        children: [
          Padding(
            padding: const EdgeInsets.fromLTRB(20, 14, 20, 4),
            child: TextField(
              decoration: const InputDecoration(
                prefixIcon: Icon(Icons.search_rounded),
                hintText: 'ابحث باسم البرنامج أو الرمز أو القناة...',
              ),
              onChanged: (v) => setState(() => _search = v),
            ),
          ),
          Expanded(
            child: _loading
                ? const Center(child: CircularProgressIndicator())
                : RefreshIndicator(
                    onRefresh: _load,
                    child: ListView.builder(
                      padding: const EdgeInsets.all(20),
                      itemCount: filtered.length,
                      itemBuilder: (_, idx) {
                        final p = filtered[idx];
                        final fin = Map<String, dynamic>.from(p['financials'] ?? {});
                        final cur = p['currency_code'].toString();
                        return Card(
                          margin: const EdgeInsets.only(bottom: 12),
                          child: ListTile(
                            contentPadding: const EdgeInsets.all(16),
                            title: Row(
                              children: [
                                Expanded(child: Text(p['name'].toString(), style: const TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.deepNavy))),
                                AkkadStatusBadge(status: p['status'].toString()),
                              ],
                            ),
                            subtitle: Padding(
                              padding: const EdgeInsets.only(top: 8),
                              child: Column(
                                crossAxisAlignment: CrossAxisAlignment.start,
                                children: [
                                  Text('${p['code']} • ${p['channel'] ?? '—'} • ${p['episodes_count']} حلقة'),
                                  const SizedBox(height: 6),
                                  Wrap(
                                    spacing: 16,
                                    runSpacing: 4,
                                    children: [
                                      Text('الميزانية: ${formatMoney(fin['approved_budget'], currency: cur)}'),
                                      Text('المصروف الفعلي: ${formatMoney(fin['actual_spent'], currency: cur)}', style: const TextStyle(color: AkkadColors.royalBlue)),
                                      Text('الالتزامات: ${formatMoney(fin['committed_unpaid'], currency: cur)}', style: const TextStyle(color: AkkadColors.orange)),
                                      Text('المتاح للالتزام: ${formatMoney(fin['remaining_available_for_commitment'], currency: cur)}', style: const TextStyle(color: AkkadColors.success, fontWeight: FontWeight.w700)),
                                    ],
                                  ),
                                ],
                              ),
                            ),
                            onTap: () => Navigator.of(context).push(
                              MaterialPageRoute(builder: (_) => ProgramDetailScreen(programId: p['id'] as int, programName: p['name'].toString())),
                            ),
                          ),
                        );
                      },
                    ),
                  ),
          ),
        ],
      ),
    );
  }
}

/// Complete 8-Tab Program Workspace (Section 11.3):
/// نظرة عامة | الميزانية | المصروفات | فريق العمل | المستحقات والدفعات | السلف والتسويات | المستندات | التقارير
class ProgramDetailScreen extends ConsumerStatefulWidget {
  const ProgramDetailScreen({super.key, required this.programId, required this.programName});
  final int programId;
  final String programName;

  @override
  ConsumerState<ProgramDetailScreen> createState() => _ProgramDetailScreenState();
}

class _ProgramDetailScreenState extends ConsumerState<ProgramDetailScreen> with SingleTickerProviderStateMixin {
  late final TabController _tabCtrl;
  Map<String, dynamic>? _detail;
  Map<String, dynamic>? _teamData;
  Map<String, dynamic>? _episodeCosting;
  List<Map<String, dynamic>> _expenses = [];
  List<Map<String, dynamic>> _advances = [];
  List<Map<String, dynamic>> _attachments = [];
  bool _loading = true;

  @override
  void initState() {
    super.initState();
    _tabCtrl = TabController(length: 9, vsync: this);
    _loadAll();
  }

  Future<void> _loadAll() async {
    final dio = ref.read(apiClientProvider).dio;
    try {
      final results = await Future.wait([
        dio.get('/programs/${widget.programId}'),
        dio.get('/team/program/${widget.programId}'),
        dio.get('/expenses', queryParameters: {'program_id': widget.programId}),
        dio.get('/advances', queryParameters: {'program_id': widget.programId}),
        dio.get('/attachments', queryParameters: {'program_id': widget.programId}),
        dio.get('/programs/${widget.programId}/episode-costing'),
      ]);
      if (mounted) {
        setState(() {
          _detail = Map<String, dynamic>.from(results[0].data);
          _teamData = Map<String, dynamic>.from(results[1].data);
          _expenses = List<Map<String, dynamic>>.from(results[2].data);
          _advances = List<Map<String, dynamic>>.from(results[3].data);
          _attachments = List<Map<String, dynamic>>.from(results[4].data);
          _episodeCosting = Map<String, dynamic>.from(results[5].data);
          _loading = false;
        });
      }
    } catch (_) {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _tabCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final fin = Map<String, dynamic>.from(_detail?['financials'] ?? {});
    final cur = (_detail?['currency_code'] ?? 'SAR').toString();
    final items = List<Map<String, dynamic>>.from(fin['items'] ?? []);
    final members = List<Map<String, dynamic>>.from(_teamData?['members'] ?? []);
    final entitlements = List<Map<String, dynamic>>.from(_teamData?['entitlements'] ?? []);

    return Scaffold(
      appBar: AppBar(
        title: Text(widget.programName),
        bottom: TabBar(
          controller: _tabCtrl,
          isScrollable: true,
          indicatorColor: AkkadColors.gold,
          labelColor: Colors.white,
          unselectedLabelColor: Colors.white70,
          tabs: const [
            Tab(text: 'نظرة عامة'),
            Tab(text: 'الميزانية'),
            Tab(text: 'تكلفة الحلقات والتصوير'),
            Tab(text: 'المصروفات'),
            Tab(text: 'فريق العمل'),
            Tab(text: 'المستحقات والدفعات'),
            Tab(text: 'السلف والتسويات'),
            Tab(text: 'المستندات'),
            Tab(text: 'التقارير'),
          ],
        ),
      ),
      body: _loading
          ? const Center(child: CircularProgressIndicator())
          : TabBarView(
              controller: _tabCtrl,
              children: [
                // 1. Overview
                ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    AkkadKpiCard(label: 'الميزانية المعتمدة', value: formatMoney(fin['approved_budget'], currency: cur), icon: Icons.account_balance_wallet),
                    AkkadKpiCard(label: 'المصروف الفعلي', value: formatMoney(fin['actual_spent'], currency: cur), icon: Icons.payments, accent: AkkadColors.royalBlue),
                    AkkadKpiCard(label: 'المستحقات والالتزامات غير المدفوعة', value: formatMoney(fin['committed_unpaid'], currency: cur), icon: Icons.pending_actions, accent: AkkadColors.orange),
                    AkkadKpiCard(label: 'المتاح للالتزامات الجديدة', value: formatMoney(fin['remaining_available_for_commitment'], currency: cur), icon: Icons.savings, accent: AkkadColors.success),
                  ],
                ),
                // 2. Budget Items
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: items.length,
                  itemBuilder: (_, i) {
                    final it = items[i];
                    return Card(
                      child: ListTile(
                        title: Text(it['name_ar'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text('المعتمد: ${formatMoney(it['approved_amount'], currency: cur)} • المصروف: ${formatMoney(it['actual_spent'], currency: cur)} • الالتزامات: ${formatMoney(it['committed_unpaid'], currency: cur)}'),
                        trailing: Text(formatMoney(it['remaining_available_for_commitment'], currency: cur), style: const TextStyle(fontWeight: FontWeight.w800, color: AkkadColors.deepNavy)),
                      ),
                    );
                  },
                ),
                // 3. Episode & Shooting-Day Costing
                ListView(
                  padding: const EdgeInsets.all(16),
                  children: [
                    AkkadKpiCard(
                      label: 'الميزانية المخططة لكل حلقة',
                      value: formatMoney(_episodeCosting?['planned_budget_per_episode'] ?? 0, currency: cur),
                      icon: Icons.movie_creation_rounded,
                    ),
                    AkkadKpiCard(
                      label: 'مصروفات عامة غير مرتبطة بحلقة',
                      value: formatMoney(_episodeCosting?['unassigned_cost'] ?? 0, currency: cur),
                      icon: Icons.category_rounded,
                      accent: AkkadColors.orange,
                    ),
                    const SizedBox(height: 8),
                    const Text('تفاصيل الحلقات', style: TextStyle(fontWeight: FontWeight.w800)),
                    ...List<Map<String, dynamic>>.from(_episodeCosting?['episodes'] ?? const []).map((ep) => Card(
                          child: ListTile(
                            leading: CircleAvatar(
                              backgroundColor: ep['over_budget'] == true ? AkkadColors.danger : AkkadColors.success,
                              child: Text('#${ep['episode_number']}', style: const TextStyle(color: Colors.white, fontSize: 12, fontWeight: FontWeight.w700)),
                            ),
                            title: Text('الحلقة #${ep['episode_number']} — الفعلي: ${formatMoney(ep['actual_cost'], currency: cur)}', style: const TextStyle(fontWeight: FontWeight.w700)),
                            subtitle: Text('المخطط: ${formatMoney(ep['planned_budget'], currency: cur)} • الانحراف: ${formatMoney(ep['variance'], currency: cur)}'),
                            trailing: Text(
                              ep['over_budget'] == true ? 'تجاوز' : 'ضمن الميزانية',
                              style: TextStyle(
                                color: ep['over_budget'] == true ? AkkadColors.danger : AkkadColors.success,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ),
                        )),
                    const SizedBox(height: 10),
                    const Text('أيام التصوير', style: TextStyle(fontWeight: FontWeight.w800)),
                    ...List<Map<String, dynamic>>.from(_episodeCosting?['shooting_days'] ?? const []).map((sd) => Card(
                          child: ListTile(
                            leading: const Icon(Icons.videocam_rounded, color: AkkadColors.royalBlue),
                            title: Text('يوم التصوير #${sd['shooting_day']}'),
                            subtitle: Text('عدد المصروفات: ${sd['expenses_count']}'),
                            trailing: Text(formatMoney(sd['actual_cost'], currency: cur), style: const TextStyle(fontWeight: FontWeight.w800)),
                          ),
                        )),
                  ],
                ),
                // 4. Expenses
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: _expenses.length,
                  itemBuilder: (_, i) {
                    final e = _expenses[i];
                    return Card(
                      child: ListTile(
                        title: Text('${e['receiver_name']} — ${formatMoney(e['amount'], currency: e['currency_code'])}'),
                        subtitle: Text('${e['expense_date']} • ${e['budget_item_name']} • ${e['description']}'),
                        trailing: AkkadStatusBadge(status: e['status'].toString()),
                      ),
                    );
                  },
                ),
                // 4. Team Members
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: members.length,
                  itemBuilder: (_, i) {
                    final m = members[i];
                    return Card(
                      child: ListTile(
                        leading: const CircleAvatar(backgroundColor: AkkadColors.deepNavy, child: Icon(Icons.person, color: Colors.white)),
                        title: Text(m['full_name'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text('${m['job_role_name']} • ${m['internal_code']}'),
                        trailing: AkkadStatusBadge(status: m['status'].toString()),
                      ),
                    );
                  },
                ),
                // 5. Entitlements & Payments
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: entitlements.length,
                  itemBuilder: (_, i) {
                    final e = entitlements[i];
                    return Card(
                      child: ListTile(
                        title: Text('${e['team_member_name']} (${e['code']})', style: const TextStyle(fontWeight: FontWeight.w700)),
                        subtitle: Text('الإجمالي: ${formatMoney(e['net_amount'], currency: e['currency_code'])} • المدفوع: ${formatMoney(e['paid_amount'], currency: e['currency_code'])} • المتبقي: ${formatMoney(e['remaining_amount'], currency: e['currency_code'])}'),
                        trailing: AkkadStatusBadge(status: e['status'].toString()),
                      ),
                    );
                  },
                ),
                // 6. Advances
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: _advances.length,
                  itemBuilder: (_, i) {
                    final a = _advances[i];
                    return Card(
                      child: ListTile(
                        title: Text('${a['advance_number']} — ${a['beneficiary_name']}'),
                        subtitle: Text('المبلغ: ${formatMoney(a['amount'], currency: a['currency_code'])} • المتبقي: ${formatMoney(a['remaining_amount'], currency: a['currency_code'])}'),
                        trailing: AkkadStatusBadge(status: a['status'].toString()),
                      ),
                    );
                  },
                ),
                // 7. Attachments
                ListView.builder(
                  padding: const EdgeInsets.all(16),
                  itemCount: _attachments.length,
                  itemBuilder: (_, i) {
                    final a = _attachments[i];
                    return Card(
                      child: ListTile(
                        leading: const Icon(Icons.attach_file, color: AkkadColors.royalBlue),
                        title: Text(a['original_filename'].toString()),
                        subtitle: Text('${a['doc_type']} • ${a['size_bytes']} بايت'),
                      ),
                    );
                  },
                ),
                // 8. Program Reports Shortcut
                Center(
                  child: Column(
                    mainAxisSize: MainAxisSize.min,
                    children: [
                      const Icon(Icons.picture_as_pdf_rounded, size: 48, color: AkkadColors.royalBlue),
                      const SizedBox(height: 12),
                      Text('تقارير برنامج ${widget.programName}', style: const TextStyle(fontWeight: FontWeight.w800)),
                      const SizedBox(height: 6),
                      Text('تكلفة الحلقة الفعلية: ${formatMoney(fin['cost_per_episode'], currency: cur)}'),
                    ],
                  ),
                ),
              ],
            ),
    );
  }
}
