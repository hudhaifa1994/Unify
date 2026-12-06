import 'dart:convert';
import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// Embedded Local Standalone Engine for Android / Windows / iOS.
/// Allows the mobile & desktop app to run 100% natively out-of-the-box without requiring
/// an external server, persisting all financial state in SharedPreferences while preserving
/// the exact canonical zero-double-counting accounting rules of Al Akkad Accounting System.
class LocalStandaloneEngine {
  static const String _storeKey = 'akkad_local_standalone_db_v2';

  bool _loaded = false;
  late Map<String, dynamic> _db;

  Future<void> _ensureLoaded() async {
    if (_loaded) return;
    try {
      final prefs = await SharedPreferences.getInstance();
      final raw = prefs.getString(_storeKey);
      if (raw != null && raw.isNotEmpty) {
        _db = Map<String, dynamic>.from(jsonDecode(raw) as Map);
        _loaded = true;
        return;
      }
    } catch (_) {
      // Fall back to fresh in-memory seed (e.g. unit test environment)
    }
    _db = Map<String, dynamic>.from(jsonDecode(jsonEncode(_seedInitialDb())) as Map);
    _loaded = true;
    await _persist();
  }

  Future<void> _persist() async {
    try {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setString(_storeKey, jsonEncode(_db));
    } catch (_) {
      // Safe no-op in non-platform test environments
    }
  }

  Future<void> resetDemoData() async {
    _db = Map<String, dynamic>.from(jsonDecode(jsonEncode(_seedInitialDb())) as Map);
    _loaded = true;
    await _persist();
  }

  double _num(dynamic v) => double.tryParse(v?.toString() ?? '0') ?? 0.0;
  String _fmt(double v) => v.toStringAsFixed(2);
  String _today() => DateTime.now().toIso8601String().substring(0, 10);

  Map<String, dynamic> _seedInitialDb() {
    return {
      'next_id': 100,
      'current_user_id': 1,
      'users': [
        {
          'id': 1,
          'username': 'admin',
          'password': r'Admin@2026!',
          'email': 'admin@alakkad.media',
          'full_name': 'مدير النظام – العقاد',
          'is_superuser': true,
          'totp_enabled': false,
          'totp_secret': null,
          'roles': [
            {'code': 'system_admin', 'name_ar': 'مدير النظام'}
          ],
          'permissions': ['*'],
        },
        {
          'id': 2,
          'username': 'finance',
          'password': r'Fin@2026!',
          'email': 'finance@alakkad.media',
          'full_name': 'المدير المالي – العقاد',
          'is_superuser': false,
          'totp_enabled': false,
          'totp_secret': null,
          'roles': [
            {'code': 'financial_manager', 'name_ar': 'المدير المالي'}
          ],
          'permissions': [
            'dashboard.view',
            'programs.view',
            'budgets.view',
            'budgets.edit',
            'budgets.approve',
            'expenses.view',
            'expenses.create',
            'expenses.approve',
            'expenses.disburse',
            'team.view',
            'team.manage',
            'entitlements.approve',
            'entitlements.pay',
            'advances.view',
            'advances.create',
            'advances.approve',
            'advances.disburse',
            'advances.settle',
            'vouchers.view',
            'treasury.view',
            'treasury.manage',
            'vendors.view',
            'vendors.manage',
            'revenues.view',
            'revenues.manage',
            'reports.view',
            'notifications.view',
            'settings.view',
            'debts.view',
            'debts.create',
            'debts.pay',
          ],
        },
        {
          'id': 3,
          'username': 'auditor',
          'password': r'Audit@2026!',
          'email': 'auditor@alakkad.media',
          'full_name': 'المراجع الداخلي – العقاد',
          'is_superuser': false,
          'totp_enabled': false,
          'totp_secret': null,
          'roles': [
            {'code': 'auditor', 'name_ar': 'المراجع والمدقق'}
          ],
          'permissions': [
            'dashboard.view',
            'programs.view',
            'budgets.view',
            'expenses.view',
            'debts.view',
            'team.view',
            'advances.view',
            'vouchers.view',
            'treasury.view',
            'vendors.view',
            'revenues.view',
            'reports.view',
            'audit.view',
            'notifications.view',
            'settings.view',
          ],
        },
        {
          'id': 4,
          'username': 'prod_rahala',
          'password': r'Prod@2026!',
          'email': 'prod1@alakkad.media',
          'full_name': 'أ. طارق السالم — مدير إنتاج رحالة',
          'is_superuser': false,
          'totp_enabled': false,
          'totp_secret': null,
          'assigned_program_ids': [1],
          'roles': [
            {'code': 'program_production_manager', 'name_ar': 'مدير إنتاج برنامج', 'program_id': 1}
          ],
          'permissions': [
            'programs.view',
            'budgets.view',
            'expenses.view',
            'expenses.create',
            'debts.view',
            'debts.create',
            'notifications.view',
          ],
        },
        {
          'id': 5,
          'username': 'prod_podcast',
          'password': r'Prod@2026!',
          'email': 'prod2@alakkad.media',
          'full_name': 'أ. ماجد الحربي — مدير إنتاج البودكاست',
          'is_superuser': false,
          'totp_enabled': false,
          'totp_secret': null,
          'assigned_program_ids': [2],
          'roles': [
            {'code': 'program_production_manager', 'name_ar': 'مدير إنتاج برنامج', 'program_id': 2}
          ],
          'permissions': [
            'programs.view',
            'budgets.view',
            'expenses.view',
            'expenses.create',
            'debts.view',
            'debts.create',
            'notifications.view',
          ],
        },
      ],
      'programs': [
        {
          'id': 1,
          'code': 'AKD-2026-01',
          'name': 'رحالة – الموسم الثالث',
          'channel': 'قناة العقاد الوثائقية',
          'episodes_count': 15,
          'currency_code': 'SAR',
          'status': 'in_progress',
          'budget_status': 'approved',
          'manager_name': 'أحمد العقاد',
          'start_date': '2026-01-15',
          'description': 'سلسلة وثائقية ميدانية تستعرض التراث والعمارة.',
          'items': [
            {'budget_item_id': 11, 'category_code': 'wages', 'name_ar': 'أجور ومستحقات فريق العمل', 'approved_amount': '65000.00'},
            {'budget_item_id': 12, 'category_code': 'equipment', 'name_ar': 'تأجير معدات التصوير والإضاءة', 'approved_amount': '42000.00'},
            {'budget_item_id': 13, 'category_code': 'transport', 'name_ar': 'التنقلات والسفر والمواقع', 'approved_amount': '25000.00'},
            {'budget_item_id': 14, 'category_code': 'post', 'name_ar': 'المونتاج والجرافيكس والصوت', 'approved_amount': '15000.00'},
          ],
        },
        {
          'id': 2,
          'code': 'AKD-2026-02',
          'name': 'بودكاست حوار العقاد',
          'channel': 'منصات البث الرقمي',
          'episodes_count': 20,
          'currency_code': 'SAR',
          'status': 'in_progress',
          'budget_status': 'approved',
          'manager_name': 'سالم المنصور',
          'start_date': '2026-02-01',
          'description': 'برنامج حواري أسبوعي مع صناع المحتوى والإعلام.',
          'items': [
            {'budget_item_id': 21, 'category_code': 'wages', 'name_ar': 'أجور ومستحقات فريق العمل', 'approved_amount': '40000.00'},
            {'budget_item_id': 22, 'category_code': 'studio', 'name_ar': 'تجهيز الاستوديو والديكور', 'approved_amount': '25000.00'},
            {'budget_item_id': 23, 'category_code': 'marketing', 'name_ar': 'التسويق والإنتاج الرقمي', 'approved_amount': '15000.00'},
          ],
        },
      ],
      'vendors': [
        {'id': 1, 'code': 'VND-001', 'name': 'شركة أفق لتأجير الكاميرات', 'category': 'equipment', 'phone': '+966500112233', 'tax_number': '300112233400003'},
        {'id': 2, 'code': 'VND-002', 'name': 'مؤسسة المسار للنقل الإنتاجي', 'category': 'transport', 'phone': '+966500445566', 'tax_number': '300445566700003'},
      ],
      'expenses': [
        {
          'id': 1,
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'budget_item_id': 12,
          'budget_item_name': 'تأجير معدات التصوير والإضاءة',
          'vendor_id': 1,
          'receiver_name': 'شركة أفق لتأجير الكاميرات',
          'amount': '12500.00',
          'amount_base': '12500.00',
          'currency_code': 'SAR',
          'payment_method': 'bank_transfer',
          'expense_date': '2026-03-05',
          'episode_number': 1,
          'shooting_day': 1,
          'description': 'تأجير كاميرا RED وعدسات سينمائية للحلقة 1',
          'status': 'disbursed',
          'voucher_id': 1,
          'voucher_number': 'AKD-PV-2026-00001',
        },
        {
          'id': 2,
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'budget_item_id': 13,
          'budget_item_name': 'التنقلات والسفر والمواقع',
          'vendor_id': 2,
          'receiver_name': 'مؤسسة المسار للنقل الإنتاجي',
          'amount': '4200.00',
          'amount_base': '4200.00',
          'currency_code': 'SAR',
          'payment_method': 'cash',
          'expense_date': '2026-03-08',
          'episode_number': 2,
          'shooting_day': 2,
          'description': 'نقل فريق التصوير والمعدات للموقع الخارجي',
          'status': 'disbursed',
          'voucher_id': 2,
          'voucher_number': 'AKD-PV-2026-00002',
        },
        {
          'id': 3,
          'program_id': 2,
          'program_name': 'بودكاست حوار العقاد',
          'budget_item_id': 22,
          'budget_item_name': 'تجهيز الاستوديو والديكور',
          'vendor_id': null,
          'receiver_name': 'ورشة الإبداع للديكور',
          'amount': '8500.00',
          'amount_base': '8500.00',
          'currency_code': 'SAR',
          'payment_method': 'bank_transfer',
          'expense_date': '2026-03-10',
          'episode_number': 1,
          'shooting_day': 1,
          'description': 'تصميم خلفية وعزل صوتي لاستوديو البودكاست',
          'status': 'disbursed',
          'voucher_id': 3,
          'voucher_number': 'AKD-PV-2026-00003',
        },
      ],
      'job_roles': [
        {'id': 1, 'name_ar': 'مخرج فني', 'name_en': 'Director'},
        {'id': 2, 'name_ar': 'مدير تصوير', 'name_en': 'DOP'},
        {'id': 3, 'name_ar': 'مونتير', 'name_en': 'Editor'},
      ],
      'team_members': [
        {'id': 1, 'internal_code': 'AKD-TM-001', 'full_name': 'خالد العمري', 'phone': '+966551112233', 'default_job_role_name': 'مخرج فني'},
        {'id': 2, 'internal_code': 'AKD-TM-002', 'full_name': 'عمر السالم', 'phone': '+966554445566', 'default_job_role_name': 'مدير تصوير'},
      ],
      'entitlements': [
        {
          'id': 1,
          'code': 'ENT-2026-0001',
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'budget_item_id': 11,
          'team_member_id': 1,
          'program_team_member_id': 1,
          'team_member_name': 'خالد العمري',
          'job_role_name': 'مخرج فني',
          'currency_code': 'SAR',
          'net_amount': '30000.00',
          'paid_amount': '15000.00',
          'remaining_amount': '15000.00',
          'status': 'partially_paid',
          'due_date': '2026-05-01',
        },
        {
          'id': 2,
          'code': 'ENT-2026-0002',
          'program_id': 2,
          'program_name': 'بودكاست حوار العقاد',
          'budget_item_id': 21,
          'team_member_id': 2,
          'program_team_member_id': 2,
          'team_member_name': 'عمر السالم',
          'job_role_name': 'مدير تصوير',
          'currency_code': 'SAR',
          'net_amount': '18000.00',
          'paid_amount': '0.00',
          'remaining_amount': '18000.00',
          'status': 'approved',
          'due_date': '2026-05-15',
        },
      ],
      'advances': [
        {
          'id': 1,
          'advance_number': 'AKD-ADV-2026-0001',
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'beneficiary_name': 'خالد العمري',
          'purpose': 'عهدة مصاريف ميدانية للتصوير الخارجي',
          'amount': '10000.00',
          'settled_amount': '2500.00',
          'returned_amount': '0.00',
          'remaining_amount': '7500.00',
          'currency_code': 'SAR',
          'status': 'partially_settled',
          'advance_date': '2026-03-04',
        },
      ],
      'vouchers': [
        {
          'id': 1,
          'voucher_number': 'AKD-PV-2026-00001',
          'issue_date': '2026-03-05',
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'beneficiary_name': 'شركة أفق لتأجير الكاميرات',
          'amount': '12500.00',
          'currency_code': 'SAR',
          'payment_method': 'bank_transfer',
          'status': 'issued',
          'verification_signature': 'AKD12500SIG0001',
        },
        {
          'id': 2,
          'voucher_number': 'AKD-PV-2026-00002',
          'issue_date': '2026-03-08',
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'beneficiary_name': 'مؤسسة المسار للنقل الإنتاجي',
          'amount': '4200.00',
          'currency_code': 'SAR',
          'payment_method': 'cash',
          'status': 'issued',
          'verification_signature': 'AKD04200SIG0002',
        },
        {
          'id': 3,
          'voucher_number': 'AKD-PV-2026-00003',
          'issue_date': '2026-03-10',
          'program_id': 2,
          'program_name': 'بودكاست حوار العقاد',
          'beneficiary_name': 'ورشة الإبداع للديكور',
          'amount': '8500.00',
          'currency_code': 'SAR',
          'payment_method': 'bank_transfer',
          'status': 'issued',
          'verification_signature': 'AKD08500SIG0003',
        },
      ],
      'treasury_accounts': [
        {
          'id': 1,
          'code': 'CASH-MAIN',
          'name_ar': 'الصندوق النقدي الرئيسي – العقاد',
          'account_type': 'cashbox',
          'currency_code': 'SAR',
          'opening_balance': '250000.00',
          'total_inflow': '250000.00',
          'total_outflow': '14200.00',
          'current_balance': '235800.00',
        },
        {
          'id': 2,
          'code': 'BANK-MAIN',
          'name_ar': 'الحساب البنكي الرئيسي – شركة العقاد',
          'account_type': 'bank',
          'currency_code': 'SAR',
          'opening_balance': '1000000.00',
          'total_inflow': '1250000.00',
          'total_outflow': '36000.00',
          'current_balance': '1214000.00',
        },
      ],
      'revenues': [
        {'id': 1, 'program_id': 1, 'client_name': 'راعي البث الحصري', 'contracted': '250000.00', 'received': '250000.00'},
        {'id': 2, 'program_id': 2, 'client_name': 'رعاية المنصات الرقمية', 'contracted': '120000.00', 'received': '0.00'},
      ],
      'period_locks': [
        {'id': 1, 'period_name': 'الربع الرابع 2025', 'start_date': '2025-10-01', 'end_date': '2025-12-31', 'is_locked': true},
      ],
      'approval_rules': [
        {'id': 1, 'step_order': 1, 'description_ar': 'المستوى الأول: اعتماد المدير المالي لكافة المصروفات', 'min_amount_base': '0.00', 'required_role_code': 'financial_manager'},
        {'id': 2, 'step_order': 2, 'description_ar': 'المستوى الثاني: اعتماد المدير العام للمصروفات >= 25,000', 'min_amount_base': '25000.00', 'required_role_code': 'general_manager'},
      ],
      'program_debts': [
        {
          'id': 1,
          'code': 'AKD-DBT-2026-0001',
          'program_id': 1,
          'program_name': 'رحالة – الموسم الثالث',
          'creditor_name': 'شركة أضواء الخليج لتأجير الإضاءة',
          'debt_type': 'equipment',
          'amount': '6500.00',
          'currency_code': 'SAR',
          'amount_base': '6500.00',
          'paid_amount': '2000.00',
          'remaining_amount': '4500.00',
          'debt_date': '2026-03-09',
          'due_date': '2026-04-15',
          'status': 'partial',
          'description': 'إيجار معدات إضاءة خارجية بالأجل لتصوير الحلقات 1-5',
          'notes': '',
        },
        {
          'id': 2,
          'code': 'AKD-DBT-2026-0002',
          'program_id': 2,
          'program_name': 'بودكاست حوار العقاد',
          'creditor_name': 'استوديو الصوت الذهبي',
          'debt_type': 'location',
          'amount': '4500.00',
          'currency_code': 'SAR',
          'amount_base': '4500.00',
          'paid_amount': '0.00',
          'remaining_amount': '4500.00',
          'debt_date': '2026-03-11',
          'due_date': '2026-04-20',
          'status': 'open',
          'description': 'حجز استوديو تسجيل صوتي آجل لبرنامج البودكاست',
          'notes': '',
        },
      ],
      'notifications': [
        {'id': 1, 'category': 'system', 'title': 'الوضع المحلي جاهز للعمل', 'message': 'تعمل النسخة المحلية المستقلة على جهازك مباشرة. يمكنك الربط بخادم الشركة المركزي في أي وقت من شاشة الدخول.', 'severity': 'info', 'is_read': false},
      ],
      'audit_logs': [
        {'id': 1, 'actor_username': 'admin', 'action': 'system.init', 'summary': 'تهيئة النظام المحاسبي المحلي لشركة العقاد'},
      ],
      'backups': [
        {'id': 1, 'filename': 'akkad_local_snapshot_2026.json', 'backup_type': 'local_snapshot', 'size_bytes': 18432},
      ],
    };
  }

  int _nextId() {
    final id = (_db['next_id'] as int?) ?? 100;
    _db['next_id'] = id + 1;
    return id;
  }

  Map<String, dynamic> _currentUser() {
    final uid = _db['current_user_id'] ?? 1;
    final users = List<Map<String, dynamic>>.from(_db['users'] as List);
    return users.firstWhere((u) => u['id'] == uid, orElse: () => users.first);
  }

  List<int>? _allowedProgramIds([Map<String, dynamic>? user]) {
    final u = user ?? _currentUser();
    if (u['is_superuser'] == true) return null;
    final assigned = u['assigned_program_ids'];
    if (assigned is List && assigned.isNotEmpty) {
      return assigned.map((e) => int.parse(e.toString())).toList();
    }
    return null;
  }

  void _pushSyncNotification({
    required String title,
    required String message,
    required int programId,
  }) {
    final list = _db['notifications'] as List;
    list.insert(0, {
      'id': _nextId(),
      'category': 'program_sync',
      'program_id': programId,
      'title': title,
      'message': message,
      'severity': 'info',
      'is_read': false,
    });
  }

  Map<String, dynamic> _publicUser(Map<String, dynamic> u) {
    final allowed = _allowedProgramIds(u);
    final progs = List<Map<String, dynamic>>.from(_db['programs'] as List);
    final assignedProgs = allowed == null
        ? <Map<String, dynamic>>[]
        : progs
            .where((p) => allowed.contains(p['id']))
            .map((p) => {'id': p['id'], 'code': p['code'], 'name': p['name'], 'currency_code': p['currency_code']})
            .toList();
    return {
      'id': u['id'],
      'username': u['username'],
      'email': u['email'],
      'full_name': u['full_name'],
      'is_superuser': u['is_superuser'],
      'totp_enabled': u['totp_enabled'] == true,
      'is_program_scoped': allowed != null,
      'assigned_program_ids': allowed ?? const <int>[],
      'assigned_programs': assignedProgs,
      'roles': u['roles'],
      'permissions': u['permissions'],
    };
  }

  Map<String, dynamic> _computeProgramFinancials(Map<String, dynamic> p) {
    final pid = p['id'];
    final items = List<Map<String, dynamic>>.from(p['items'] as List);
    final expenses = List<Map<String, dynamic>>.from(_db['expenses'] as List)
        .where((e) => e['program_id'] == pid && e['status'] == 'disbursed')
        .toList();
    final entitlements = List<Map<String, dynamic>>.from(_db['entitlements'] as List)
        .where((e) => e['program_id'] == pid && !['cancelled', 'unapproved'].contains(e['status']))
        .toList();
    final advances = List<Map<String, dynamic>>.from(_db['advances'] as List)
        .where((a) => a['program_id'] == pid && ['disbursed', 'partially_settled'].contains(a['status']))
        .toList();

    double totalApproved = 0;
    double totalSpent = 0;
    double totalCommitted = 0;
    final enrichedItems = <Map<String, dynamic>>[];

    for (final it in items) {
      final biId = it['budget_item_id'];
      final approved = _num(it['approved_amount']);
      final spent = expenses.where((e) => e['budget_item_id'] == biId).fold(0.0, (s, e) => s + _num(e['amount']));
      final entPaid = entitlements.where((e) => e['budget_item_id'] == biId).fold(0.0, (s, e) => s + _num(e['paid_amount']));
      final actualSpent = spent + entPaid;
      final committed = entitlements.where((e) => e['budget_item_id'] == biId).fold(0.0, (s, e) => s + _num(e['remaining_amount']));
      final remainingAvail = approved - actualSpent - committed;

      totalApproved += approved;
      totalSpent += actualSpent;
      totalCommitted += committed;

      enrichedItems.add({
        'budget_item_id': biId,
        'category_code': it['category_code'],
        'name_ar': it['name_ar'],
        'approved_amount': _fmt(approved),
        'actual_spent': _fmt(actualSpent),
        'committed_unpaid': _fmt(committed),
        'reserved_advances': '0.00',
        'remaining_cash_budget': _fmt(approved - actualSpent),
        'remaining_available_for_commitment': _fmt(remainingAvail),
      });
    }

    final outstandingAdv = advances.fold(0.0, (s, a) => s + _num(a['remaining_amount']));
    final eps = ((p['episodes_count'] as int?) ?? 1).clamp(1, 9999);
    final pct = totalApproved > 0 ? (totalSpent / totalApproved) * 100.0 : 0.0;

    return {
      'approved_budget': _fmt(totalApproved),
      'actual_spent': _fmt(totalSpent),
      'committed_unpaid': _fmt(totalCommitted),
      'outstanding_advances': _fmt(outstandingAdv),
      'remaining_cash_budget': _fmt(totalApproved - totalSpent),
      'remaining_available_for_commitment': _fmt(totalApproved - totalSpent - totalCommitted - outstandingAdv),
      'budget_per_episode': _fmt(totalApproved / eps),
      'cost_per_episode': _fmt(totalSpent / eps),
      'spent_percent': double.parse(pct.toStringAsFixed(1)),
      'items': enrichedItems,
    };
  }

  Map<String, dynamic> _computeEpisodeCosting(Map<String, dynamic> p) {
    final fin = _computeProgramFinancials(p);
    final eps = ((p['episodes_count'] as int?) ?? 1).clamp(1, 9999);
    final plannedPerEp = _num(fin['approved_budget']) / eps;
    final exps = List<Map<String, dynamic>>.from(_db['expenses'] as List)
        .where((e) => e['program_id'] == p['id'] && e['status'] == 'disbursed')
        .toList();

    final byEp = <int, Map<String, dynamic>>{};
    final byDay = <int, Map<String, dynamic>>{};
    double unassigned = 0;
    int unassignedCount = 0;

    for (final e in exps) {
      final amt = _num(e['amount']);
      final epNo = e['episode_number'] as int?;
      final dayNo = e['shooting_day'] as int?;
      if (epNo != null) {
        final b = byEp.putIfAbsent(epNo, () => {'cost': 0.0, 'count': 0});
        b['cost'] = (b['cost'] as double) + amt;
        b['count'] = (b['count'] as int) + 1;
      } else {
        unassigned += amt;
        unassignedCount += 1;
      }
      if (dayNo != null) {
        final d = byDay.putIfAbsent(dayNo, () => {'cost': 0.0, 'count': 0});
        d['cost'] = (d['cost'] as double) + amt;
        d['count'] = (d['count'] as int) + 1;
      }
    }

    final epKeys = byEp.keys.toList()..sort();
    final dayKeys = byDay.keys.toList()..sort();
    return {
      'program_id': p['id'],
      'program_name': p['name'],
      'currency_code': p['currency_code'],
      'episodes_count': eps,
      'approved_budget': fin['approved_budget'],
      'planned_budget_per_episode': _fmt(plannedPerEp),
      'total_actual_spent': fin['actual_spent'],
      'unassigned_cost': _fmt(unassigned),
      'unassigned_count': unassignedCount,
      'episodes': epKeys.map((k) {
        final actual = byEp[k]!['cost'] as double;
        return {
          'episode_number': k,
          'planned_budget': _fmt(plannedPerEp),
          'actual_cost': _fmt(actual),
          'variance': _fmt(plannedPerEp - actual),
          'over_budget': actual > plannedPerEp,
          'expenses_count': byEp[k]!['count'],
        };
      }).toList(),
      'shooting_days': dayKeys.map((k) {
        return {
          'shooting_day': k,
          'actual_cost': _fmt(byDay[k]!['cost'] as double),
          'expenses_count': byDay[k]!['count'],
        };
      }).toList(),
    };
  }

  Map<String, dynamic> _computeTrialBalance() {
    final accounts = {
      '1110': {'name': 'الصندوق النقدي', 'type': 'asset', 'dr': 0.0, 'cr': 0.0},
      '1120': {'name': 'الحسابات البنكية', 'type': 'asset', 'dr': 0.0, 'cr': 0.0},
      '1210': {'name': 'ذمم السلف والعهد', 'type': 'asset', 'dr': 0.0, 'cr': 0.0},
      '2110': {'name': 'مستحقات فريق العمل الدائنة', 'type': 'liability', 'dr': 0.0, 'cr': 0.0},
      '3100': {'name': 'رأس المال والأرصدة الافتتاحية', 'type': 'equity', 'dr': 0.0, 'cr': 0.0},
      '4100': {'name': 'إيرادات البرامج والرعايات', 'type': 'revenue', 'dr': 0.0, 'cr': 0.0},
      '5100': {'name': 'تكاليف الإنتاج والمصروفات التشغيلية', 'type': 'expense', 'dr': 0.0, 'cr': 0.0},
      '5200': {'name': 'أجور ومستحقات فريق العمل', 'type': 'expense', 'dr': 0.0, 'cr': 0.0},
    };
    int entriesCount = 0;

    void post(String drCode, String crCode, double amt) {
      if (amt <= 0) return;
      accounts[drCode]!['dr'] = (accounts[drCode]!['dr'] as double) + amt;
      accounts[crCode]!['cr'] = (accounts[crCode]!['cr'] as double) + amt;
      entriesCount++;
    }

    for (final acc in List<Map<String, dynamic>>.from(_db['treasury_accounts'] as List)) {
      post(acc['account_type'] == 'cashbox' ? '1110' : '1120', '3100', _num(acc['opening_balance']));
    }
    for (final e in List<Map<String, dynamic>>.from(_db['expenses'] as List).where((x) => x['status'] == 'disbursed')) {
      post('5100', e['payment_method'] == 'cash' ? '1110' : '1120', _num(e['amount']));
    }
    for (final ent in List<Map<String, dynamic>>.from(_db['entitlements'] as List).where((x) => x['status'] != 'cancelled')) {
      post('5200', '2110', _num(ent['net_amount']));
      post('2110', '1120', _num(ent['paid_amount']));
    }
    for (final adv in List<Map<String, dynamic>>.from(_db['advances'] as List)) {
      post('1210', '1110', _num(adv['amount']));
      post('1110', '1210', _num(adv['returned_amount']));
    }
    for (final rev in List<Map<String, dynamic>>.from(_db['revenues'] as List)) {
      post('1120', '4100', _num(rev['received']));
    }

    double totDr = 0, totCr = 0, totNetDr = 0, totNetCr = 0;
    final rows = <Map<String, dynamic>>[];
    accounts.forEach((code, v) {
      final dr = v['dr'] as double;
      final cr = v['cr'] as double;
      final net = dr - cr;
      final netDr = net > 0 ? net : 0.0;
      final netCr = net < 0 ? -net : 0.0;
      totDr += dr;
      totCr += cr;
      totNetDr += netDr;
      totNetCr += netCr;
      rows.add({
        'account_code': code,
        'account_name_ar': v['name'],
        'account_type': v['type'],
        'total_debit': _fmt(dr),
        'total_credit': _fmt(cr),
        'net_debit': _fmt(netDr),
        'net_credit': _fmt(netCr),
      });
    });

    return {
      'base_currency': 'SAR',
      'is_balanced': _fmt(totDr) == _fmt(totCr),
      'totals': {
        'total_debit': _fmt(totDr),
        'total_credit': _fmt(totCr),
        'total_net_debit': _fmt(totNetDr),
        'total_net_credit': _fmt(totNetCr),
      },
      'trial_balance': rows,
      'journal_entries_count': entriesCount,
    };
  }

  /// Main request dispatcher invoked by Dio Interceptor when Local Standalone Mode is active.
  Future<Response<dynamic>> handleRequest(RequestOptions opts) async {
    await _ensureLoaded();
    final method = opts.method.toUpperCase();
    final uri = Uri.parse(opts.path);
    final path = uri.path.startsWith('/') ? uri.path : '/${uri.path}';
    final query = {...uri.queryParameters, ...opts.queryParameters.map((k, v) => MapEntry(k, v?.toString() ?? ''))};
    final body = opts.data is Map ? Map<String, dynamic>.from(opts.data as Map) : <String, dynamic>{};

    Response<dynamic> ok(dynamic data, [int code = 200]) =>
        Response(requestOptions: opts, statusCode: code, data: data);

    Response<dynamic> err(int code, String detail) => throw DioException(
          requestOptions: opts,
          response: Response(requestOptions: opts, statusCode: code, data: {'detail': detail}),
          type: DioExceptionType.badResponse,
        );

    // --- Multi-Device Sync Ping/Status (Local Mode Fallback) ---
    if (method == 'GET' && (path == '/sync/ping' || path == '/sync/status')) {
      final users = (_db['users'] as List).length;
      final progs = (_db['programs'] as List).length;
      final exps = (_db['expenses'] as List).length;
      final debts = ((_db['program_debts'] as List?) ?? const []).length;
      final unread = List<Map<String, dynamic>>.from(_db['notifications'] as List).where((n) => n['is_read'] != true).length;
      return ok({
        'status': 'local',
        'version': '1.3.0',
        'sync_version': 'local-$users-$progs-$exps-$debts',
        'counts': {'users': users, 'programs': progs, 'expenses': exps, 'debts': debts},
        'unread_notifications': unread,
      });
    }

    // --- Auth ---
    if (method == 'POST' && path == '/auth/login') {
      final uname = (body['username'] ?? '').toString().trim().toLowerCase();
      final pwd = (body['password'] ?? '').toString();
      final users = List<Map<String, dynamic>>.from(_db['users'] as List);
      final match = users.where((u) => u['username'].toString().toLowerCase() == uname || u['email'].toString().toLowerCase() == uname).toList();
      if (match.isEmpty || match.first['password'] != pwd) {
        return err(401, 'اسم المستخدم أو كلمة المرور غير صحيحة.');
      }
      final u = match.first;
      if (u['totp_enabled'] == true && (body['totp_code'] == null || body['totp_code'].toString().trim().length != 6)) {
        return err(403, '2FA_REQUIRED');
      }
      _db['current_user_id'] = u['id'];
      await _persist();
      return ok({
        'access_token': 'local-akkad-token-${u['id']}',
        'refresh_token': 'local-akkad-refresh-${u['id']}',
        'token_type': 'bearer',
        'expires_in': 86400,
        'user': _publicUser(u),
      });
    }
    if (method == 'GET' && path == '/auth/me') {
      return ok(_publicUser(_currentUser()));
    }
    if (method == 'POST' && path == '/auth/logout') {
      return ok({'message': 'تم تسجيل الخروج.'});
    }
    if (method == 'POST' && path == '/auth/change-password') {
      final u = _currentUser();
      if (body['current_password'] != u['password']) return err(400, 'كلمة المرور الحالية غير صحيحة.');
      u['password'] = body['new_password'].toString();
      await _persist();
      return ok({'message': 'تم تغيير كلمة المرور بنجاح.'});
    }
    if (method == 'POST' && path == '/auth/2fa/setup') {
      final u = _currentUser();
      u['totp_secret'] = 'AKKAD2FALOCALKEY2026';
      await _persist();
      return ok({'secret': u['totp_secret'], 'otpauth_uri': 'otpauth://totp/AlAkkad:${u['username']}?secret=${u['totp_secret']}', 'totp_enabled': false});
    }
    if (method == 'POST' && path == '/auth/2fa/enable') {
      final u = _currentUser();
      u['totp_enabled'] = true;
      await _persist();
      return ok({'totp_enabled': true});
    }
    if (method == 'POST' && path == '/auth/2fa/disable') {
      final u = _currentUser();
      u['totp_enabled'] = false;
      u['totp_secret'] = null;
      await _persist();
      return ok({'totp_enabled': false});
    }

    // --- Dashboard ---
    if (method == 'GET' && path == '/dashboard/summary') {
      final programs = List<Map<String, dynamic>>.from(_db['programs'] as List);
      double totBudget = 0, totSpent = 0, totCommit = 0, totAvail = 0, totAdv = 0;
      final progCards = <Map<String, dynamic>>[];
      for (final p in programs) {
        final fin = _computeProgramFinancials(p);
        totBudget += _num(fin['approved_budget']);
        totSpent += _num(fin['actual_spent']);
        totCommit += _num(fin['committed_unpaid']);
        totAvail += _num(fin['remaining_available_for_commitment']);
        totAdv += _num(fin['outstanding_advances']);
        progCards.add({
          'id': p['id'],
          'code': p['code'],
          'name': p['name'],
          'currency_code': p['currency_code'],
          'approved_budget': fin['approved_budget'],
          'actual_spent': fin['actual_spent'],
          'remaining_available_for_commitment': fin['remaining_available_for_commitment'],
          'spent_percent': fin['spent_percent'],
        });
      }
      final teamPaid = List<Map<String, dynamic>>.from(_db['entitlements'] as List).fold(0.0, (s, e) => s + _num(e['paid_amount']));
      final pendingCount = List<Map<String, dynamic>>.from(_db['expenses'] as List).where((e) => e['status'] == 'pending_approval').length;
      return ok({
        'base_currency': 'SAR',
        'kpis': {
          'total_approved_budget': _fmt(totBudget),
          'total_actual_spent': _fmt(totSpent),
          'total_committed_unpaid_entitlements': _fmt(totCommit),
          'total_remaining_available_for_commitment': _fmt(totAvail),
          'total_team_paid': _fmt(teamPaid),
          'total_outstanding_advances': _fmt(totAdv),
          'pending_approvals_count': pendingCount,
          'overdue_entitlements_count': 0,
        },
        'alerts': [
          {'severity': 'info', 'message': 'التطبيق يعمل بالوضع المحلي المباشر على الهاتف — جميع بياناتك محفوظة على الجهاز.'}
        ],
        'programs': progCards,
      });
    }

    // --- Programs & Episode Costing ---
    if (method == 'GET' && path == '/programs') {
      final allowed = _allowedProgramIds();
      final list = List<Map<String, dynamic>>.from(_db['programs'] as List)
          .where((p) => allowed == null || allowed.contains(p['id']))
          .map((p) => {...p, 'financials': _computeProgramFinancials(p)})
          .toList();
      return ok(list);
    }
    if (method == 'POST' && path == '/programs') {
      final id = _nextId();
      final code = (body['code']?.toString().trim().isNotEmpty == true)
          ? body['code'].toString().trim()
          : 'AKD-2026-${id.toString().padLeft(2, '0')}';
      final rawItems = body['items'] is List ? List<Map<String, dynamic>>.from(body['items'] as List) : <Map<String, dynamic>>[];
      final items = rawItems.isNotEmpty
          ? rawItems
              .map((it) => {
                    'budget_item_id': _nextId(),
                    'category_code': it['category_code'] ?? 'general',
                    'name_ar': it['name_ar'] ?? 'بند ميزانية',
                    'approved_amount': _fmt(_num(it['approved_amount'])),
                  })
              .toList()
          : [
              {'budget_item_id': _nextId(), 'category_code': 'wages', 'name_ar': 'أجور ومستحقات فريق العمل', 'approved_amount': _fmt(_num(body['wages_budget'] ?? 50000))},
              {'budget_item_id': _nextId(), 'category_code': 'equipment', 'name_ar': 'تأجير معدات التصوير والإضاءة', 'approved_amount': _fmt(_num(body['equipment_budget'] ?? 30000))},
              {'budget_item_id': _nextId(), 'category_code': 'transport', 'name_ar': 'التنقلات والسفر والمواقع', 'approved_amount': _fmt(_num(body['transport_budget'] ?? 20000))},
              {'budget_item_id': _nextId(), 'category_code': 'post', 'name_ar': 'المونتاج والجرافيكس والصوت', 'approved_amount': _fmt(_num(body['post_budget'] ?? 15000))},
            ];
      final prog = {
        'id': id,
        'code': code,
        'name': body['name'] ?? 'برنامج جديد',
        'channel': body['channel'] ?? 'قناة العقاد',
        'episodes_count': int.tryParse(body['episodes_count']?.toString() ?? '15') ?? 15,
        'currency_code': body['currency_code'] ?? 'SAR',
        'status': body['status'] ?? 'in_progress',
        'budget_status': 'approved',
        'manager_name': body['manager_name'] ?? _currentUser()['full_name'],
        'start_date': body['start_date'] ?? _today(),
        'description': body['description'] ?? '',
        'items': items,
      };
      (_db['programs'] as List).add(prog);
      (_db['audit_logs'] as List).insert(0, {
        'id': _nextId(),
        'actor_username': _currentUser()['username'],
        'action': 'program.create',
        'summary': 'إنشاء البرنامج الجديد: ${prog['name']} (${prog['code']})',
      });
      await _persist();
      return ok({...prog, 'financials': _computeProgramFinancials(prog)}, 201);
    }
    final progEpMatch = RegExp(r'^/programs/(\d+)/episode-costing$').firstMatch(path);
    if (method == 'GET' && progEpMatch != null) {
      final pid = int.parse(progEpMatch.group(1)!);
      final p = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((x) => x['id'] == pid);
      return ok(_computeEpisodeCosting(p));
    }
    final progIdMatch = RegExp(r'^/programs/(\d+)$').firstMatch(path);
    if (method == 'GET' && progIdMatch != null) {
      final pid = int.parse(progIdMatch.group(1)!);
      final p = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((x) => x['id'] == pid);
      return ok({...p, 'financials': _computeProgramFinancials(p)});
    }

    // --- Budgets ---
    final budProgMatch = RegExp(r'^/budgets/program/(\d+)$').firstMatch(path);
    if (method == 'GET' && budProgMatch != null) {
      final pid = int.parse(budProgMatch.group(1)!);
      final p = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((x) => x['id'] == pid);
      final fin = _computeProgramFinancials(p);
      return ok({
        'program_id': p['id'],
        'program_name': p['name'],
        'currency_code': p['currency_code'],
        'budget_status': p['budget_status'] ?? 'approved',
        'items': fin['items'],
      });
    }
    if (method == 'POST' && RegExp(r'^/budgets/program/(\d+)/approve$').hasMatch(path)) {
      return ok({'status': 'approved'});
    }
    final budItemMatch = RegExp(r'^/budgets/items/(\d+)$').firstMatch(path);
    if (method == 'PATCH' && budItemMatch != null) {
      final biId = int.parse(budItemMatch.group(1)!);
      for (final p in List<Map<String, dynamic>>.from(_db['programs'] as List)) {
        for (final it in List<Map<String, dynamic>>.from(p['items'] as List)) {
          if (it['budget_item_id'] == biId) {
            it['approved_amount'] = _fmt(_num(body['approved_amount']));
          }
        }
      }
      await _persist();
      return ok({'updated': true});
    }
    if (method == 'POST' && (path == '/budgets/transfers' || RegExp(r'^/budgets/program/(\d+)/transfer$').hasMatch(path))) {
      final fromId = body['from_budget_item_id'] ?? body['from_item_id'];
      final toId = body['to_budget_item_id'] ?? body['to_item_id'];
      final amt = _num(body['amount']);
      for (final p in List<Map<String, dynamic>>.from(_db['programs'] as List)) {
        for (final it in List<Map<String, dynamic>>.from(p['items'] as List)) {
          if (it['budget_item_id'] == fromId) it['approved_amount'] = _fmt(_num(it['approved_amount']) - amt);
          if (it['budget_item_id'] == toId) it['approved_amount'] = _fmt(_num(it['approved_amount']) + amt);
        }
      }
      (_db['audit_logs'] as List).insert(0, {
        'id': _nextId(),
        'actor_username': _currentUser()['username'],
        'action': 'budget.transfer',
        'summary': 'مناقلة ميزانية بمبلغ ${_fmt(amt)} — ${body['reason'] ?? ''}',
      });
      await _persist();
      return ok({'status': 'transferred'}, 201);
    }

    // --- Expenses ---
    if (method == 'GET' && path == '/expenses') {
      final allowed = _allowedProgramIds();
      var list = List<Map<String, dynamic>>.from(_db['expenses'] as List);
      if (allowed != null) {
        if ((query['program_id'] ?? '').isNotEmpty && !allowed.contains(int.tryParse(query['program_id']!))) {
          return err(403, 'لا تملك صلاحية الاطلاع على مصروفات هذا البرنامج.');
        }
        list = list.where((e) => allowed.contains(e['program_id'])).toList();
      }
      if ((query['status'] ?? '').isNotEmpty) list = list.where((e) => e['status'] == query['status']).toList();
      if ((query['program_id'] ?? '').isNotEmpty) list = list.where((e) => e['program_id'].toString() == query['program_id']).toList();
      return ok(list.reversed.toList());
    }
    if (method == 'POST' && path == '/expenses') {
      final allowed = _allowedProgramIds();
      final pid = body['program_id'] as int;
      if (allowed != null && !allowed.contains(pid)) {
        return err(403, 'غير مصرح لك بتسجيل مصروفات على برنامج غير مخصص لك.');
      }
      final id = _nextId();
      final biId = body['budget_item_id'] as int;
      final prog = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((p) => p['id'] == pid);
      final bi = List<Map<String, dynamic>>.from(prog['items'] as List).firstWhere((x) => x['budget_item_id'] == biId);
      final amt = _num(body['amount']);
      final vId = _nextId();
      final vNo = 'AKD-PV-2026-${vId.toString().padLeft(5, '0')}';
      final exp = {
        'id': id,
        'program_id': pid,
        'program_name': prog['name'],
        'budget_item_id': biId,
        'budget_item_name': bi['name_ar'],
        'vendor_id': body['vendor_id'],
        'receiver_name': body['receiver_name'] ?? 'مستلم',
        'amount': _fmt(amt),
        'amount_base': _fmt(amt),
        'currency_code': body['currency_code'] ?? prog['currency_code'],
        'payment_method': body['payment_method'] ?? 'cash',
        'expense_date': _today(),
        'episode_number': body['episode_number'],
        'shooting_day': body['shooting_day'],
        'description': body['description'] ?? '',
        'status': 'disbursed',
        'voucher_id': vId,
        'voucher_number': vNo,
      };
      (_db['expenses'] as List).add(exp);
      (_db['vouchers'] as List).add({
        'id': vId,
        'voucher_number': vNo,
        'issue_date': _today(),
        'program_id': pid,
        'program_name': prog['name'],
        'beneficiary_name': exp['receiver_name'],
        'amount': _fmt(amt),
        'currency_code': exp['currency_code'],
        'payment_method': exp['payment_method'],
        'status': 'issued',
        'verification_signature': 'AKD${vId}SIGLOCAL',
      });
      final accs = List<Map<String, dynamic>>.from(_db['treasury_accounts'] as List);
      final acc = accs.firstWhere((a) => a['account_type'] == (exp['payment_method'] == 'cash' ? 'cashbox' : 'bank'), orElse: () => accs.first);
      acc['total_outflow'] = _fmt(_num(acc['total_outflow']) + amt);
      acc['current_balance'] = _fmt(_num(acc['current_balance']) - amt);
      final actor = _currentUser();
      _pushSyncNotification(
        title: 'مزامنة تلقائية — مصروف جديد على «${prog['name']}»',
        message: 'سجّل ${actor['full_name']} مصروفاً لصالح «${exp['receiver_name']}» بمبلغ ${_fmt(amt)} ${exp['currency_code']}.',
        programId: pid,
      );
      await _persist();
      return ok(exp, 201);
    }

    // --- Program Debts & Obligations (Per-Program Production Manager & Auto-Sync) ---
    if (method == 'GET' && path == '/debts') {
      final allowed = _allowedProgramIds();
      var list = List<Map<String, dynamic>>.from((_db['program_debts'] as List?) ?? const []);
      if (allowed != null) {
        if ((query['program_id'] ?? '').isNotEmpty && !allowed.contains(int.tryParse(query['program_id']!))) {
          return err(403, 'لا تملك صلاحية الاطلاع على ديون هذا البرنامج.');
        }
        list = list.where((d) => allowed.contains(d['program_id'])).toList();
      }
      if ((query['program_id'] ?? '').isNotEmpty) list = list.where((d) => d['program_id'].toString() == query['program_id']).toList();
      if ((query['status'] ?? '').isNotEmpty) list = list.where((d) => d['status'] == query['status']).toList();
      final totalOpen = list.where((d) => d['status'] != 'paid' && d['status'] != 'cancelled').fold(0.0, (s, d) => s + _num(d['remaining_amount']));
      final totalPaid = list.fold(0.0, (s, d) => s + _num(d['paid_amount']));
      return ok({
        'debts': list.reversed.toList(),
        'summary': {
          'total_open_debts_base': _fmt(totalOpen),
          'total_paid_base': _fmt(totalPaid),
          'count': list.length,
        },
      });
    }
    if (method == 'POST' && path == '/debts') {
      final allowed = _allowedProgramIds();
      final pid = body['program_id'] as int;
      if (allowed != null && !allowed.contains(pid)) {
        return err(403, 'غير مصرح لك بتسجيل ديون على برنامج غير مخصص لك.');
      }
      final id = _nextId();
      final prog = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((p) => p['id'] == pid);
      final amt = _num(body['amount']);
      final curr = body['currency_code']?.toString() ?? prog['currency_code']?.toString() ?? 'SAR';
      final debt = {
        'id': id,
        'code': 'AKD-DBT-2026-${id.toString().padLeft(4, '0')}',
        'program_id': pid,
        'program_name': prog['name'],
        'creditor_name': body['creditor_name'] ?? '',
        'debt_type': body['debt_type'] ?? 'supplier',
        'amount': _fmt(amt),
        'currency_code': curr,
        'amount_base': _fmt(amt),
        'paid_amount': '0.00',
        'remaining_amount': _fmt(amt),
        'debt_date': _today(),
        'due_date': body['due_date'],
        'status': 'open',
        'description': body['description'] ?? '',
        'notes': body['notes'] ?? '',
      };
      _db['program_debts'] ??= <dynamic>[];
      (_db['program_debts'] as List).add(debt);
      final actor = _currentUser();
      _pushSyncNotification(
        title: 'مزامنة تلقائية — دين جديد على «${prog['name']}»',
        message: 'سجّل ${actor['full_name']} ديناً لصالح «${debt['creditor_name']}» بمبلغ ${_fmt(amt)} $curr.',
        programId: pid,
      );
      await _persist();
      return ok(debt, 201);
    }
    final debtPayMatch = RegExp(r'^/debts/(\d+)/pay$').firstMatch(path);
    if (method == 'POST' && debtPayMatch != null) {
      final id = int.parse(debtPayMatch.group(1)!);
      final debts = List<Map<String, dynamic>>.from((_db['program_debts'] as List?) ?? const []);
      final debt = debts.firstWhere((d) => d['id'] == id);
      final payAmt = _num(body['amount']);
      final rem = _num(debt['remaining_amount']);
      if (payAmt <= 0 || payAmt > rem + 0.001) return err(400, 'مبلغ السداد غير صالح أو يتجاوز المتبقي.');
      final newPaid = _num(debt['paid_amount']) + payAmt;
      final newRem = (rem - payAmt).clamp(0.0, double.infinity);
      debt['paid_amount'] = _fmt(newPaid);
      debt['remaining_amount'] = _fmt(newRem);
      debt['status'] = newRem <= 0.001 ? 'paid' : 'partial';
      final vId = _nextId();
      final vNo = 'AKD-PV-2026-${vId.toString().padLeft(5, '0')}';
      (_db['vouchers'] as List).add({
        'id': vId,
        'voucher_number': vNo,
        'issue_date': _today(),
        'program_id': debt['program_id'],
        'program_name': debt['program_name'],
        'beneficiary_name': debt['creditor_name'],
        'amount': _fmt(payAmt),
        'currency_code': debt['currency_code'],
        'payment_method': body['payment_method'] ?? 'bank_transfer',
        'status': 'issued',
        'verification_signature': 'AKD${vId}SIGLOCAL',
      });
      await _persist();
      return ok({'debt': debt, 'voucher_number': vNo});
    }
    final expActMatch = RegExp(r'^/expenses/(\d+)/(approve|disburse|reverse)$').firstMatch(path);
    if (method == 'POST' && expActMatch != null) {
      final id = int.parse(expActMatch.group(1)!);
      final action = expActMatch.group(2)!;
      final exp = List<Map<String, dynamic>>.from(_db['expenses'] as List).firstWhere((e) => e['id'] == id);
      exp['status'] = action == 'approve' ? 'approved' : (action == 'disburse' ? 'disbursed' : 'reversed');
      await _persist();
      return ok(exp);
    }

    // --- Team & Entitlements ---
    if (method == 'GET' && path == '/team/members') return ok(_db['team_members']);
    if (method == 'GET' && path == '/team/job-roles') return ok(_db['job_roles']);
    if (method == 'GET' && path == '/team/entitlements') return ok(_db['entitlements']);
    if (method == 'POST' && path == '/team/members') {
      final id = _nextId();
      final m = {
        'id': id,
        'internal_code': 'AKD-TM-${id.toString().padLeft(3, '0')}',
        'full_name': body['full_name'] ?? '',
        'phone': body['phone'] ?? '',
        'default_job_role_name': 'عضو فريق',
      };
      (_db['team_members'] as List).add(m);
      await _persist();
      return ok(m, 201);
    }
    if (method == 'POST' && path == '/team/assignments') {
      final id = _nextId();
      final pid = body['program_id'] as int;
      final mid = body['team_member_id'] as int;
      final rid = body['job_role_id'] as int?;
      final prog = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((p) => p['id'] == pid);
      final member = List<Map<String, dynamic>>.from(_db['team_members'] as List).firstWhere((m) => m['id'] == mid);
      final roles = List<Map<String, dynamic>>.from(_db['job_roles'] as List);
      final role = roles.firstWhere((r) => r['id'] == rid, orElse: () => roles.first);
      final wagesItem = List<Map<String, dynamic>>.from(prog['items'] as List).first;
      final qty = _num(body['quantity'] ?? 1);
      final rate = _num(body['unit_rate'] ?? 0);
      final net = qty * rate;
      final ent = {
        'id': id,
        'assignment_id': id,
        'code': 'AKD-ENT-2026-${id.toString().padLeft(4, '0')}',
        'program_id': pid,
        'program_name': prog['name'],
        'budget_item_id': wagesItem['budget_item_id'],
        'team_member_id': mid,
        'team_member_name': member['full_name'],
        'job_role_name': role['name_ar'],
        'contract_type': body['contract_type'] ?? 'fixed',
        'currency_code': body['currency_code'] ?? prog['currency_code'],
        'net_amount': _fmt(net),
        'paid_amount': '0.00',
        'remaining_amount': _fmt(net),
        'status': 'approved',
        'due_date': body['due_date'] ?? _today(),
      };
      (_db['entitlements'] as List).add(ent);
      (_db['audit_logs'] as List).insert(0, {
        'id': _nextId(),
        'actor_username': _currentUser()['username'],
        'action': 'team.assign',
        'summary': 'تعيين ${member['full_name']} (${role['name_ar']}) على برنامج ${prog['name']} بمستحق ${_fmt(net)}',
      });
      await _persist();
      return ok(ent, 201);
    }
    final teamProgMatch = RegExp(r'^/team/program/(\d+)$').firstMatch(path);
    if (method == 'GET' && teamProgMatch != null) {
      final pid = int.parse(teamProgMatch.group(1)!);
      final ents = List<Map<String, dynamic>>.from(_db['entitlements'] as List).where((e) => e['program_id'] == pid).toList();
      final members = ents.map((e) => {'full_name': e['team_member_name'], 'job_role_name': e['job_role_name'], 'internal_code': e['code'], 'status': 'active'}).toList();
      return ok({'members': members, 'entitlements': ents});
    }
    final entApproveMatch = RegExp(r'^/team/entitlements/(\d+)/approve$').firstMatch(path);
    if (method == 'POST' && entApproveMatch != null) {
      final id = int.parse(entApproveMatch.group(1)!);
      final ent = List<Map<String, dynamic>>.from(_db['entitlements'] as List).firstWhere((e) => e['id'] == id);
      ent['status'] = 'approved';
      await _persist();
      return ok(ent);
    }
    final entPayMatch = RegExp(r'^/team/entitlements/(\d+)/pay$').firstMatch(path);
    if (method == 'POST' && entPayMatch != null) {
      final id = int.parse(entPayMatch.group(1)!);
      final amt = _num(body['amount']);
      final ent = List<Map<String, dynamic>>.from(_db['entitlements'] as List).firstWhere((e) => e['id'] == id);
      final newPaid = _num(ent['paid_amount']) + amt;
      final newRem = (_num(ent['net_amount']) - newPaid).clamp(0.0, 999999999.0);
      ent['paid_amount'] = _fmt(newPaid);
      ent['remaining_amount'] = _fmt(newRem);
      ent['status'] = newRem <= 0 ? 'paid' : 'partially_paid';
      final vId = _nextId();
      (_db['vouchers'] as List).add({
        'id': vId,
        'voucher_number': 'AKD-PV-2026-${vId.toString().padLeft(5, '0')}',
        'issue_date': _today(),
        'program_id': ent['program_id'],
        'program_name': ent['program_name'],
        'beneficiary_name': ent['team_member_name'],
        'amount': _fmt(amt),
        'currency_code': ent['currency_code'],
        'payment_method': body['payment_method'] ?? 'bank_transfer',
        'status': 'issued',
        'verification_signature': 'AKD${vId}SIGPAY',
      });
      await _persist();
      return ok(ent);
    }

    // --- Advances ---
    if (method == 'GET' && path == '/advances') {
      var list = List<Map<String, dynamic>>.from(_db['advances'] as List);
      if ((query['program_id'] ?? '').isNotEmpty) list = list.where((a) => a['program_id'].toString() == query['program_id']).toList();
      return ok(list);
    }
    if (method == 'POST' && path == '/advances') {
      final id = _nextId();
      final pid = body['program_id'] as int;
      final prog = List<Map<String, dynamic>>.from(_db['programs'] as List).firstWhere((p) => p['id'] == pid);
      final amt = _num(body['amount']);
      final adv = {
        'id': id,
        'advance_number': 'AKD-ADV-2026-${id.toString().padLeft(4, '0')}',
        'program_id': pid,
        'program_name': prog['name'],
        'beneficiary_name': body['beneficiary_name'] ?? '',
        'purpose': body['purpose'] ?? '',
        'amount': _fmt(amt),
        'settled_amount': '0.00',
        'returned_amount': '0.00',
        'remaining_amount': _fmt(amt),
        'currency_code': body['currency_code'] ?? prog['currency_code'],
        'status': 'disbursed',
        'advance_date': _today(),
      };
      (_db['advances'] as List).add(adv);
      await _persist();
      return ok(adv, 201);
    }
    final advActMatch = RegExp(r'^/advances/(\d+)/(approve|disburse|settle)$').firstMatch(path);
    if (method == 'POST' && advActMatch != null) {
      final id = int.parse(advActMatch.group(1)!);
      final action = advActMatch.group(2)!;
      final adv = List<Map<String, dynamic>>.from(_db['advances'] as List).firstWhere((a) => a['id'] == id);
      if (action == 'approve') adv['status'] = 'approved';
      if (action == 'disburse') adv['status'] = 'disbursed';
      if (action == 'settle') {
        final amt = _num(body['amount']);
        final rem = (_num(adv['remaining_amount']) - amt).clamp(0.0, 999999999.0);
        if (body['settlement_type'] == 'cash_return') {
          adv['returned_amount'] = _fmt(_num(adv['returned_amount']) + amt);
        } else {
          adv['settled_amount'] = _fmt(_num(adv['settled_amount']) + amt);
        }
        adv['remaining_amount'] = _fmt(rem);
        adv['status'] = rem <= 0 ? 'fully_settled' : 'partially_settled';
      }
      await _persist();
      return ok(adv);
    }

    // --- Vouchers & QR Verification ---
    if (method == 'GET' && path == '/vouchers') return ok((_db['vouchers'] as List).reversed.toList());
    final verMatch = RegExp(r'^/vouchers/verify/(.+)$').firstMatch(path);
    if (method == 'GET' && verMatch != null) {
      final vNo = Uri.decodeComponent(verMatch.group(1)!);
      final matches = List<Map<String, dynamic>>.from(_db['vouchers'] as List).where((v) => v['voucher_number'] == vNo).toList();
      if (matches.isEmpty) return ok({'found': false, 'authentic': false, 'voucher_number': vNo, 'message': 'السند غير مسجل.'});
      final v = matches.first;
      final sigOk = query['sig'] == null || query['sig'] == v['verification_signature'];
      return ok({
        'found': true,
        'authentic': sigOk,
        'voucher_number': v['voucher_number'],
        'beneficiary_name': v['beneficiary_name'],
        'amount': v['amount'],
        'currency_code': v['currency_code'],
        'message': sigOk ? 'سند صرف رسمي صحيح ومعتمد في نظام العقاد المحاسبي.' : 'التوقيع الرقمي غير مطابق.',
      });
    }

    // --- Treasury, Vendors, P&L, Governance & GL Trial Balance ---
    if (method == 'GET' && path == '/treasury/accounts') {
      final accs = List<Map<String, dynamic>>.from(_db['treasury_accounts'] as List);
      final totalLiq = accs.fold(0.0, (s, a) => s + _num(a['current_balance']));
      return ok({'accounts': accs, 'summary': {'base_currency': 'SAR', 'total_liquidity': _fmt(totalLiq)}});
    }
    if (method == 'POST' && (path == '/treasury/transfers' || path == '/treasury/transfer')) {
      final fromId = body['from_account_id'];
      final toId = body['to_account_id'];
      final amt = _num(body['amount']);
      final accs = List<Map<String, dynamic>>.from(_db['treasury_accounts'] as List);
      final from = accs.firstWhere((a) => a['id'] == fromId);
      final to = accs.firstWhere((a) => a['id'] == toId);
      from['current_balance'] = _fmt(_num(from['current_balance']) - amt);
      from['total_outflow'] = _fmt(_num(from['total_outflow']) + amt);
      to['current_balance'] = _fmt(_num(to['current_balance']) + amt);
      to['total_inflow'] = _fmt(_num(to['total_inflow']) + amt);
      await _persist();
      return ok({'transferred': true}, 201);
    }
    if (method == 'POST' && path == '/revenues') {
      final id = _nextId();
      final pid = body['program_id'] as int;
      final amt = _num(body['amount']);
      final received = body['collected_immediately'] == true ? amt : 0.0;
      final rev = {
        'id': id,
        'program_id': pid,
        'client_name': body['client_name'] ?? 'جهة بث',
        'revenue_type': body['revenue_type'] ?? 'sponsorship',
        'contracted': _fmt(amt),
        'received': _fmt(received),
        'status': received > 0 ? 'received' : 'contracted',
      };
      (_db['revenues'] as List).add(rev);
      if (received > 0) {
        final accs = List<Map<String, dynamic>>.from(_db['treasury_accounts'] as List);
        final bank = accs.firstWhere((a) => a['account_type'] == 'bank', orElse: () => accs.first);
        bank['total_inflow'] = _fmt(_num(bank['total_inflow']) + received);
        bank['current_balance'] = _fmt(_num(bank['current_balance']) + received);
      }
      await _persist();
      return ok(rev, 201);
    }
    if (method == 'POST' && path == '/governance/period-locks') {
      final id = _nextId();
      final lock = {
        'id': id,
        'period_name': body['period_name'] ?? 'فترة مالية مقفلة',
        'start_date': body['start_date'] ?? _today(),
        'end_date': body['end_date'] ?? _today(),
        'is_locked': true,
      };
      (_db['period_locks'] as List).insert(0, lock);
      await _persist();
      return ok(lock, 201);
    }
    if (method == 'GET' && path == '/vendors') {
      final exps = List<Map<String, dynamic>>.from(_db['expenses'] as List);
      final vendors = List<Map<String, dynamic>>.from(_db['vendors'] as List).map((v) {
        final vExps = exps.where((e) => e['vendor_id'] == v['id'] && e['status'] == 'disbursed').toList();
        return {
          ...v,
          'transactions_count': vExps.length,
          'total_paid_base': _fmt(vExps.fold(0.0, (s, e) => s + _num(e['amount']))),
        };
      }).toList();
      return ok(vendors);
    }
    if (method == 'POST' && path == '/vendors') {
      final id = _nextId();
      final v = {
        'id': id,
        'code': 'VND-${id.toString().padLeft(3, '0')}',
        'name': body['name'] ?? '',
        'category': body['category'] ?? 'general',
        'phone': body['phone'] ?? '',
        'tax_number': body['tax_number'] ?? '',
      };
      (_db['vendors'] as List).add(v);
      await _persist();
      return ok(v, 201);
    }
    if (method == 'GET' && path == '/revenues/pnl') {
      final progs = List<Map<String, dynamic>>.from(_db['programs'] as List);
      final revs = List<Map<String, dynamic>>.from(_db['revenues'] as List);
      final rows = progs.map((p) {
        final fin = _computeProgramFinancials(p);
        final contracted = revs.where((r) => r['program_id'] == p['id']).fold(0.0, (s, r) => s + _num(r['contracted']));
        final spent = _num(fin['actual_spent']);
        final profit = contracted - spent;
        final margin = contracted > 0 ? (profit / contracted) * 100.0 : 0.0;
        return {
          'program_id': p['id'],
          'program_name': p['name'],
          'contracted_revenue_base': _fmt(contracted),
          'actual_spent_base': _fmt(spent),
          'projected_net_profit_base': _fmt(profit),
          'profit_margin_pct': margin.toStringAsFixed(1),
        };
      }).toList();
      return ok({'programs': rows, 'totals': {'base_currency': 'SAR'}});
    }
    if (method == 'GET' && path == '/governance/period-locks') return ok(_db['period_locks']);
    if (method == 'GET' && path == '/governance/approval-rules') return ok(_db['approval_rules']);
    if (method == 'GET' && path == '/gl/trial-balance') return ok(_computeTrialBalance());

    // --- Reports, Search, Users, Roles, Backups ---
    if (method == 'GET' && path == '/reports/catalog') {
      return ok([
        {'key': 'executive_summary', 'title_ar': 'التقرير التنفيذي المالي الشامل'},
        {'key': 'programs_budgets', 'title_ar': 'تقرير البرامج والميزانيات مقابل المصروف الفعلي'},
        {'key': 'expenses_ledger', 'title_ar': 'تقرير سجل المصروفات التفصيلي'},
        {'key': 'program_debts', 'title_ar': 'تقرير الديون والالتزامات القائمة على البرامج'},
        {'key': 'team_entitlements', 'title_ar': 'تقرير مستحقات ومدفوعات فريق العمل'},
        {'key': 'advances_settlements', 'title_ar': 'تقرير السلف والتسويات القائمة'},
        {'key': 'trial_balance', 'title_ar': 'تقرير ميزان المراجعة والأستاذ العام (GL)'},
      ]);
    }
    if (method == 'GET' && path == '/search') {
      final q = (query['q'] ?? '').trim().toLowerCase();
      final allowed = _allowedProgramIds();
      bool match(dynamic v) => v != null && v.toString().toLowerCase().contains(q);
      final progs = List<Map<String, dynamic>>.from(_db['programs'] as List)
          .where((p) => (allowed == null || allowed.contains(p['id'])) && (match(p['name']) || match(p['code'])))
          .toList();
      final exps = List<Map<String, dynamic>>.from(_db['expenses'] as List)
          .where((e) => (allowed == null || allowed.contains(e['program_id'])) && (match(e['receiver_name']) || match(e['description']) || match(e['program_name'])))
          .toList();
      final debts = List<Map<String, dynamic>>.from((_db['program_debts'] as List?) ?? const [])
          .where((d) => (allowed == null || allowed.contains(d['program_id'])) && (match(d['creditor_name']) || match(d['description']) || match(d['code'])))
          .toList();
      final members = List<Map<String, dynamic>>.from(_db['team_members'] as List)
          .where((m) => match(m['full_name']) || match(m['internal_code']))
          .toList();
      final vouchers = List<Map<String, dynamic>>.from(_db['vouchers'] as List)
          .where((v) => match(v['voucher_number']) || match(v['beneficiary_name']))
          .toList();
      return ok({
        'query': query['q'] ?? '',
        'programs': progs,
        'expenses': exps,
        'debts': debts,
        'team_members': members,
        'vouchers': vouchers,
      });
    }
    if (method == 'GET' && path == '/attachments') return ok([]);
    if (method == 'GET' && path == '/roles') {
      return ok([
        {'id': 1, 'code': 'system_admin', 'name_ar': 'مدير النظام'},
        {'id': 2, 'code': 'general_manager', 'name_ar': 'المدير العام'},
        {'id': 3, 'code': 'financial_manager', 'name_ar': 'المدير المالي'},
        {'id': 4, 'code': 'program_production_manager', 'name_ar': 'مدير إنتاج برنامج (المصروفات والديون فقط)'},
        {'id': 5, 'code': 'auditor', 'name_ar': 'المراجع والمدقق'},
      ]);
    }
    if (method == 'GET' && path == '/users') {
      return ok(List<Map<String, dynamic>>.from(_db['users'] as List).map((u) => {..._publicUser(u), 'is_active': true}).toList());
    }
    if (method == 'POST' && path == '/users') {
      final uname = (body['username'] ?? '').toString().trim();
      final existing = List<Map<String, dynamic>>.from(_db['users'] as List)
          .any((u) => u['username'].toString().toLowerCase() == uname.toLowerCase());
      if (uname.isEmpty || existing) return err(400, 'اسم المستخدم مستخدم مسبقاً أو غير صالح.');
      final id = _nextId();
      final roleCode = body['role_code']?.toString() ?? 'program_production_manager';
      final pid = body['program_id'] != null ? int.tryParse(body['program_id'].toString()) : null;
      final isPm = roleCode == 'program_production_manager';
      final isAdmin = roleCode == 'system_admin';
      final roleNameMap = {
        'system_admin': 'مدير النظام',
        'general_manager': 'المدير العام',
        'financial_manager': 'المدير المالي',
        'program_production_manager': 'مدير إنتاج برنامج',
        'auditor': 'المراجع والمدقق',
      };
      final perms = isAdmin
          ? ['*']
          : isPm
              ? ['programs.view', 'budgets.view', 'expenses.view', 'expenses.create', 'debts.view', 'debts.create', 'notifications.view']
              : [
                  'dashboard.view', 'programs.view', 'budgets.view', 'expenses.view', 'expenses.create',
                  'debts.view', 'debts.create', 'debts.pay', 'team.view', 'advances.view', 'vouchers.view',
                  'treasury.view', 'vendors.view', 'revenues.view', 'reports.view', 'notifications.view', 'settings.view',
                ];
      final newUser = {
        'id': id,
        'username': uname,
        'password': body['password']?.toString() ?? r'Prod@2026!',
        'email': body['email']?.toString() ?? '$uname@alakkad.media',
        'full_name': body['full_name']?.toString() ?? uname,
        'is_superuser': isAdmin,
        'totp_enabled': false,
        'totp_secret': null,
        if (pid != null) 'assigned_program_ids': [pid],
        'roles': [
          {'code': roleCode, 'name_ar': roleNameMap[roleCode] ?? roleCode, if (pid != null) 'program_id': pid}
        ],
        'permissions': perms,
      };
      (_db['users'] as List).add(newUser);
      (_db['audit_logs'] as List).insert(0, {
        'id': _nextId(),
        'actor_username': _currentUser()['username'],
        'action': 'user.create',
        'summary': 'إنشاء مستخدم جديد: ${newUser['full_name']} (${roleNameMap[roleCode] ?? roleCode})',
      });
      await _persist();
      return ok({..._publicUser(newUser), 'is_active': true}, 201);
    }
    if (method == 'GET' && path == '/approvals') return ok([]);
    if (method == 'GET' && path == '/audit-logs') return ok(_db['audit_logs']);
    if (method == 'GET' && path == '/notifications') {
      final list = List<Map<String, dynamic>>.from(_db['notifications'] as List);
      final unread = list.where((n) => n['is_read'] != true).length;
      return ok({'unread_count': unread, 'items': list});
    }
    if (method == 'POST' && path == '/notifications/read-all') {
      for (final n in List<Map<String, dynamic>>.from(_db['notifications'] as List)) {
        n['is_read'] = true;
      }
      await _persist();
      return ok({'ok': true});
    }
    final notifReadMatch = RegExp(r'^/notifications/(\d+)/read$').firstMatch(path);
    if (method == 'POST' && notifReadMatch != null) {
      final nid = int.parse(notifReadMatch.group(1)!);
      for (final n in List<Map<String, dynamic>>.from(_db['notifications'] as List)) {
        if (n['id'] == nid) n['is_read'] = true;
      }
      await _persist();
      return ok({'ok': true});
    }
    if (method == 'GET' && path == '/settings') {
      return ok({
        'currencies': [
          {'code': 'SAR', 'name_ar': 'ريال سعودي', 'is_base': true},
          {'code': 'USD', 'name_ar': 'دولار أمريكي', 'is_base': false},
          {'code': 'YER', 'name_ar': 'ريال يمني', 'is_base': false},
        ],
      });
    }
    if (method == 'GET' && path == '/backups/export') {
      return ok(Map<String, dynamic>.from(jsonDecode(jsonEncode(_db)) as Map));
    }
    if (method == 'POST' && path == '/backups/import') {
      if (body['users'] is List && body['programs'] is List) {
        _db = Map<String, dynamic>.from(jsonDecode(jsonEncode(body)) as Map);
        await _persist();
        return ok({'restored': true});
      }
      return err(400, 'ملف النسخة الاحتياطية غير صالح.');
    }
    if (method == 'GET' && path == '/backups') return ok(_db['backups']);
    if (method == 'POST' && path == '/backups') {
      final id = _nextId();
      final b = {'id': id, 'filename': 'akkad_local_backup_${_today()}_$id.json', 'backup_type': 'local_snapshot', 'size_bytes': jsonEncode(_db).length};
      (_db['backups'] as List).insert(0, b);
      await _persist();
      return ok(b, 201);
    }

    return ok({});
  }
}
