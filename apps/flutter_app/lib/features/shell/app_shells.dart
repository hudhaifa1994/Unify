import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/sync/live_sync_provider.dart';
import '../../core/sync/offline_sync_service.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';
import '../dashboard/dashboard_screen.dart';
import '../programs/programs_screen.dart';
import '../budgets/budgets_screen.dart';
import '../debts/debts_screen.dart';
import '../expenses/expenses_screen.dart';
import '../team/team_screen.dart';
import '../advances/advances_screen.dart';
import '../vouchers/vouchers_screen.dart';
import '../reports/reports_screen.dart';
import '../treasury/treasury_screen.dart';
import '../operations/device_linking_dialog.dart';
import '../operations/operations_screens.dart';

class NavItemSpec {
  const NavItemSpec({
    required this.key,
    required this.label,
    required this.icon,
    required this.permission,
    required this.builder,
  });
  final String key;
  final String label;
  final IconData icon;
  final String permission;
  final Widget Function() builder;
}

/// Complete enterprise navigation, filtered by user's server permissions.
/// When the logged-in user is a Per-Program Production Manager (`program_production_manager`),
/// navigation is strictly limited to their assigned program's Expenses, Debts, and Sync Notifications.
List<NavItemSpec> buildNavItems(AuthUser user) {
  if (user.isProgramProductionManager) {
    return <NavItemSpec>[
      NavItemSpec(key: 'expenses', label: 'مصروفات البرنامج', icon: Icons.receipt_long_rounded, permission: 'expenses.view', builder: () => const ExpensesScreen()),
      NavItemSpec(key: 'debts', label: 'الديون والالتزامات', icon: Icons.credit_card_off_rounded, permission: 'debts.view', builder: () => const DebtsScreen()),
      NavItemSpec(key: 'notifications', label: 'إشعارات المزامنة', icon: Icons.notifications_active_rounded, permission: 'notifications.view', builder: () => const NotificationsScreen()),
    ].where((item) => user.can(item.permission)).toList();
  }
  final all = <NavItemSpec>[
    NavItemSpec(key: 'dashboard', label: 'لوحة التحكم', icon: Icons.dashboard_rounded, permission: 'dashboard.view', builder: () => const DashboardScreen()),
    NavItemSpec(key: 'programs', label: 'البرامج والمشاريع', icon: Icons.live_tv_rounded, permission: 'programs.view', builder: () => const ProgramsScreen()),
    NavItemSpec(key: 'budgets', label: 'الميزانيات', icon: Icons.account_balance_wallet_rounded, permission: 'budgets.view', builder: () => const BudgetsScreen()),
    NavItemSpec(key: 'expenses', label: 'المصروفات', icon: Icons.receipt_long_rounded, permission: 'expenses.view', builder: () => const ExpensesScreen()),
    NavItemSpec(key: 'debts', label: 'الديون والالتزامات', icon: Icons.credit_card_off_rounded, permission: 'debts.view', builder: () => const DebtsScreen()),
    NavItemSpec(key: 'team', label: 'فريق العمل والمستحقات', icon: Icons.groups_rounded, permission: 'team.view', builder: () => const TeamScreen()),
    NavItemSpec(key: 'advances', label: 'السلف والتسويات', icon: Icons.swap_horiz_rounded, permission: 'advances.view', builder: () => const AdvancesScreen()),
    NavItemSpec(key: 'vouchers', label: 'سندات الصرف', icon: Icons.description_rounded, permission: 'vouchers.view', builder: () => const VouchersScreen()),
    NavItemSpec(key: 'treasury', label: 'الخزينة والموردون والربحية', icon: Icons.account_balance_rounded, permission: 'treasury.view', builder: () => const TreasuryFinanceScreen()),
    NavItemSpec(key: 'reports', label: 'التقارير', icon: Icons.bar_chart_rounded, permission: 'reports.view', builder: () => const ReportsScreen()),
    NavItemSpec(key: 'archive', label: 'الأرشيف والمرفقات', icon: Icons.folder_copy_rounded, permission: 'attachments.view', builder: () => const ArchiveScreen()),
    NavItemSpec(key: 'users', label: 'المستخدمون والصلاحيات', icon: Icons.admin_panel_settings_rounded, permission: 'users.view', builder: () => const UsersScreen()),
    NavItemSpec(key: 'notifications', label: 'الإشعارات', icon: Icons.notifications_active_rounded, permission: 'notifications.view', builder: () => const NotificationsScreen()),
    NavItemSpec(key: 'settings', label: 'الإعدادات', icon: Icons.settings_rounded, permission: 'settings.view', builder: () => const SettingsScreen()),
  ];
  return all.where((item) => user.can(item.permission)).toList();
}

/// Dedicated Windows Desktop Enterprise Shell (Sidebar + Breadcrumb Header + Content Workspace).
class DesktopShell extends ConsumerStatefulWidget {
  const DesktopShell({super.key});

  @override
  ConsumerState<DesktopShell> createState() => _DesktopShellState();
}

class _DesktopShellState extends ConsumerState<DesktopShell> {
  int _index = 0;
  final _searchCtrl = TextEditingController();

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  Future<void> _runGlobalSearch() async {
    final q = _searchCtrl.text.trim();
    if (q.isEmpty) return;
    try {
      final resp = await ref.read(apiClientProvider).dio.get('/search', queryParameters: {'q': q});
      final data = Map<String, dynamic>.from(resp.data as Map);
      if (!mounted) return;
      final progs = List<Map<String, dynamic>>.from(data['programs'] ?? const []);
      final exps = List<Map<String, dynamic>>.from(data['expenses'] ?? const []);
      final debts = List<Map<String, dynamic>>.from(data['debts'] ?? const []);
      final members = List<Map<String, dynamic>>.from(data['team_members'] ?? const []);
      final vouchers = List<Map<String, dynamic>>.from(data['vouchers'] ?? const []);
      await showDialog(
        context: context,
        builder: (ctx) => AlertDialog(
          title: Text('نتائج البحث الموحّد عن: "$q"'),
          content: SizedBox(
            width: 520,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('البرامج (${progs.length}): ${progs.map((e) => e['name']).join('، ')}', style: const TextStyle(fontWeight: FontWeight.w700)),
                  const Divider(),
                  Text('المصروفات (${exps.length}): ${exps.map((e) => '${e['receiver_name']} (${e['amount']})').join('، ')}'),
                  const Divider(),
                  Text('الديون (${debts.length}): ${debts.map((e) => '${e['creditor_name']} (${e['remaining_amount']})').join('، ')}'),
                  const Divider(),
                  Text('فريق العمل (${members.length}): ${members.map((e) => e['full_name']).join('، ')}'),
                  const Divider(),
                  Text('سندات الصرف (${vouchers.length}): ${vouchers.map((e) => e['voucher_number']).join('، ')}'),
                ],
              ),
            ),
          ),
          actions: [
            ElevatedButton(onPressed: () => Navigator.pop(ctx), child: const Text('إغلاق')),
          ],
        ),
      );
    } catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user!;
    final items = buildNavItems(user);
    final safeIndex = _index < items.length ? _index : 0;
    final active = items[safeIndex];

    return Scaffold(
      body: Row(
        children: [
          Container(
            width: 260,
            color: AkkadColors.deepNavy,
            child: Column(
              children: [
                Padding(
                  padding: const EdgeInsets.fromLTRB(16, 20, 16, 16),
                  child: Row(
                    children: [
                      const AkkadLogo(size: 46, variant: 'header'),
                      const SizedBox(width: 10),
                      const Expanded(
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Text('العقاد المحاسبي', style: TextStyle(color: Colors.white, fontWeight: FontWeight.w800, fontSize: 15)),
                            Text('AL AKKAD ACCOUNTING', style: TextStyle(color: AkkadColors.gold, fontSize: 10)),
                          ],
                        ),
                      ),
                    ],
                  ),
                ),
                const Divider(color: Colors.white12, height: 1),
                Expanded(
                  child: ListView.builder(
                    padding: const EdgeInsets.symmetric(vertical: 8, horizontal: 10),
                    itemCount: items.length,
                    itemBuilder: (_, idx) {
                      final item = items[idx];
                      final selected = idx == safeIndex;
                      return Container(
                        margin: const EdgeInsets.symmetric(vertical: 2),
                        decoration: BoxDecoration(
                          color: selected ? AkkadColors.royalBlue : Colors.transparent,
                          borderRadius: BorderRadius.circular(10),
                        ),
                        child: ListTile(
                          dense: true,
                          leading: Icon(item.icon, color: selected ? AkkadColors.gold : Colors.white70, size: 20),
                          title: Text(
                            item.label,
                            style: TextStyle(
                              color: selected ? Colors.white : Colors.white70,
                              fontWeight: selected ? FontWeight.w700 : FontWeight.w500,
                              fontSize: 13,
                            ),
                          ),
                          onTap: () => setState(() => _index = idx),
                        ),
                      );
                    },
                  ),
                ),
                const Divider(color: Colors.white12, height: 1),
                Container(
                  width: double.infinity,
                  padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
                  color: Colors.black26,
                  child: const Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text('تصميم وتطوير: المهندس / حذيفة الحميري', style: TextStyle(color: AkkadColors.gold, fontSize: 10.5, fontWeight: FontWeight.w700)),
                      SizedBox(height: 2),
                      Text('+967776604099  •  @h_iaa94', textDirection: TextDirection.ltr, style: TextStyle(color: Colors.white70, fontSize: 10)),
                    ],
                  ),
                ),
                ListTile(
                  leading: const CircleAvatar(backgroundColor: AkkadColors.royalBlue, child: Icon(Icons.person, color: Colors.white, size: 18)),
                  title: Text(user.fullName, style: const TextStyle(color: Colors.white, fontSize: 12), overflow: TextOverflow.ellipsis),
                  subtitle: Text(user.roles.isNotEmpty ? user.roles.first['name_ar'] : 'مستخدم', style: const TextStyle(color: AkkadColors.lightBlue, fontSize: 11)),
                  trailing: IconButton(
                    icon: const Icon(Icons.logout_rounded, color: AkkadColors.gold, size: 20),
                    tooltip: 'تسجيل الخروج',
                    onPressed: () => ref.read(authProvider.notifier).logout(),
                  ),
                ),
              ],
            ),
          ),
          Expanded(
            child: Column(
              children: [
                Container(
                  height: 62,
                  padding: const EdgeInsets.symmetric(horizontal: 24),
                  decoration: BoxDecoration(
                    color: Theme.of(context).colorScheme.surface,
                    border: const Border(bottom: BorderSide(color: AkkadColors.border)),
                  ),
                  child: Row(
                    mainAxisAlignment: MainAxisAlignment.spaceBetween,
                    children: [
                      Row(
                        children: [
                          Icon(active.icon, color: AkkadColors.royalBlue, size: 20),
                          const SizedBox(width: 8),
                          Text('العقاد المحاسبي  /  ${active.label}', style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
                        ],
                      ),
                      Row(
                        children: [
                          Builder(builder: (_) {
                            final live = ref.watch(liveSyncProvider);
                            final api = ref.watch(apiClientProvider);
                            final linked = !api.localMode && live.online;
                            return ActionChip(
                              avatar: Icon(
                                linked ? Icons.cloud_done_rounded : Icons.devices_other_rounded,
                                size: 16,
                                color: linked ? AkkadColors.success : AkkadColors.orange,
                              ),
                              label: Text(
                                linked ? 'متزامن (${live.usersCount} حساب)' : 'ربط الأجهزة',
                                style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700),
                              ),
                              onPressed: () async {
                                await showDeviceLinkingDialog(context, ref);
                                if (mounted) setState(() {});
                              },
                            );
                          }),
                          const SizedBox(width: 8),
                          SizedBox(
                            width: 240,
                            height: 38,
                            child: TextField(
                              controller: _searchCtrl,
                              onSubmitted: (_) => _runGlobalSearch(),
                              decoration: InputDecoration(
                                hintText: 'بحث موحّد: برامج، مصروفات، ديون، سندات...',
                                hintStyle: const TextStyle(fontSize: 12),
                                contentPadding: const EdgeInsets.symmetric(horizontal: 10, vertical: 0),
                                suffixIcon: IconButton(
                                  icon: const Icon(Icons.search_rounded, size: 18),
                                  onPressed: _runGlobalSearch,
                                ),
                              ),
                            ),
                          ),
                          const SizedBox(width: 10),
                          IconButton(
                            tooltip: ref.watch(themeModeProvider) == ThemeMode.dark ? 'الوضع النهاري' : 'الوضع الليلي',
                            icon: Icon(ref.watch(themeModeProvider) == ThemeMode.dark ? Icons.light_mode_rounded : Icons.dark_mode_rounded),
                            onPressed: () {
                              final cur = ref.read(themeModeProvider);
                              ref.read(themeModeProvider.notifier).state = cur == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
                            },
                          ),
                          const SizedBox(width: 8),
                          const Text('شركة العقاد للإنتاج الإعلامي والفني', style: TextStyle(fontSize: 12, color: AkkadColors.textMuted)),
                        ],
                      ),
                    ],
                  ),
                ),
                Expanded(child: active.builder()),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

/// Dedicated Touch-First Mobile Shell (Android & iOS) with Bottom Navigation, Sync Queue Status & Drawer.
class MobileShell extends ConsumerStatefulWidget {
  const MobileShell({super.key});

  @override
  ConsumerState<MobileShell> createState() => _MobileShellState();
}

class _MobileShellState extends ConsumerState<MobileShell> {
  int _selectedKeyIdx = 0;

  @override
  Widget build(BuildContext context) {
    final user = ref.watch(authProvider).user!;
    final syncState = ref.watch(offlineSyncProvider);
    final items = buildNavItems(user);
    final bottomItems = items.take(4).toList();
    final activeIdx = _selectedKeyIdx < items.length ? _selectedKeyIdx : 0;
    final active = items[activeIdx];

    return Scaffold(
      appBar: AppBar(
        title: Row(
          children: [
            const AkkadLogo(size: 32, variant: 'header'),
            const SizedBox(width: 8),
            Text(active.label, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
          ],
        ),
        actions: [
          IconButton(
            tooltip: 'ربط الأجهزة والمزامنة الجماعية',
            icon: Icon(
              ref.watch(apiClientProvider).localMode ? Icons.devices_other_rounded : Icons.cloud_done_rounded,
              color: ref.watch(apiClientProvider).localMode ? AkkadColors.gold : Colors.lightGreenAccent,
            ),
            onPressed: () async {
              await showDeviceLinkingDialog(context, ref);
              if (mounted) setState(() {});
            },
          ),
          IconButton(
            tooltip: ref.watch(themeModeProvider) == ThemeMode.dark ? 'الوضع النهاري' : 'الوضع الليلي',
            icon: Icon(
              ref.watch(themeModeProvider) == ThemeMode.dark ? Icons.light_mode_rounded : Icons.dark_mode_rounded,
              color: AkkadColors.gold,
            ),
            onPressed: () {
              final cur = ref.read(themeModeProvider);
              ref.read(themeModeProvider.notifier).state = cur == ThemeMode.dark ? ThemeMode.light : ThemeMode.dark;
            },
          ),
          if (syncState.queue.isNotEmpty)
            IconButton(
              icon: Badge(label: Text('${syncState.queue.length}'), child: const Icon(Icons.sync_rounded, color: AkkadColors.gold)),
              tooltip: 'مزامنة العمليات المعلقة',
              onPressed: () => ref.read(offlineSyncProvider.notifier).syncNow(),
            ),
        ],
      ),
      drawer: Drawer(
        child: ListView(
          padding: EdgeInsets.zero,
          children: [
            DrawerHeader(
              decoration: const BoxDecoration(color: AkkadColors.deepNavy),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                mainAxisAlignment: MainAxisAlignment.end,
                children: [
                  const AkkadLogo(size: 56, variant: 'header'),
                  const SizedBox(height: 8),
                  Text(user.fullName, style: const TextStyle(color: Colors.white, fontWeight: FontWeight.w700)),
                  Text(user.email, style: const TextStyle(color: AkkadColors.lightBlue, fontSize: 11)),
                ],
              ),
            ),
            ...items.asMap().entries.map((entry) => ListTile(
                  leading: Icon(entry.value.icon, color: AkkadColors.royalBlue),
                  title: Text(entry.value.label),
                  selected: entry.key == activeIdx,
                  onTap: () {
                    setState(() => _selectedKeyIdx = entry.key);
                    Navigator.pop(context);
                  },
                )),
            const Divider(),
            ListTile(
              leading: const Icon(Icons.logout_rounded, color: AkkadColors.danger),
              title: const Text('تسجيل الخروج'),
              onTap: () => ref.read(authProvider.notifier).logout(),
            ),
            const Divider(),
            const Padding(
              padding: EdgeInsets.symmetric(horizontal: 16, vertical: 10),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Text('تصميم وتطوير: المهندس / حذيفة الحميري', style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: AkkadColors.deepNavy)),
                  SizedBox(height: 2),
                  Text('+967776604099  •  @h_iaa94', textDirection: TextDirection.ltr, style: TextStyle(fontSize: 11, color: AkkadColors.textMuted)),
                ],
              ),
            ),
          ],
        ),
      ),
      body: Column(
        children: [
          if (syncState.queue.isNotEmpty)
            Container(
              width: double.infinity,
              color: AkkadColors.orange.withOpacity(0.14),
              padding: const EdgeInsets.symmetric(horizontal: 14, vertical: 8),
              child: Row(
                children: [
                  const Icon(Icons.cloud_off_rounded, size: 18, color: AkkadColors.orange),
                  const SizedBox(width: 8),
                  Expanded(
                    child: Text(
                      'توجد ${syncState.queue.length} عملية بانتظار المزامنة (لن تُعتمد قبل تأكيد الخادم)',
                      style: const TextStyle(fontSize: 12, color: AkkadColors.deepNavy),
                    ),
                  ),
                  TextButton(
                    onPressed: syncState.isSyncing ? null : () => ref.read(offlineSyncProvider.notifier).syncNow(),
                    child: Text(syncState.isSyncing ? 'جارٍ...' : 'مزامنة'),
                  ),
                ],
              ),
            ),
          Expanded(child: active.builder()),
        ],
      ),
      bottomNavigationBar: bottomItems.length >= 2
          ? NavigationBar(
              selectedIndex: activeIdx < bottomItems.length ? activeIdx : 0,
              onDestinationSelected: (idx) => setState(() => _selectedKeyIdx = idx),
              destinations: bottomItems
                  .map((e) => NavigationDestination(icon: Icon(e.icon), label: e.label))
                  .toList(),
            )
          : null,
    );
  }
}
