import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:dio/dio.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:al_akkad_accounting/core/auth/auth_provider.dart';
import 'package:al_akkad_accounting/core/network/local_standalone_engine.dart';
import 'package:al_akkad_accounting/core/sync/offline_sync_service.dart';
import 'package:al_akkad_accounting/core/theme/akkad_theme.dart';
import 'package:al_akkad_accounting/features/shell/app_shells.dart';
import 'package:al_akkad_accounting/main.dart';
import 'package:al_akkad_accounting/shared/widgets/akkad_widgets.dart';

void main() {
  setUpAll(() {
    GoogleFonts.config.allowRuntimeFetching = false;
  });
  test('Official Al Akkad brand colors match specification', () {
    expect(AkkadColors.deepNavy, const Color(0xFF071D49));
    expect(AkkadColors.royalBlue, const Color(0xFF0755B8));
    expect(AkkadColors.lightBlue, const Color(0xFF6DAFFF));
    expect(AkkadColors.gold, const Color(0xFFFFC21A));
    expect(AkkadColors.orange, const Color(0xFFFF7900));
  });

  test('Money formatting works cleanly for SAR, USD, YER', () {
    expect(formatMoney('12500.5', currency: 'SAR'), '12,500.50 SAR');
    expect(formatMoney(0, currency: 'USD'), '0.00 USD');
  });

  test('AuthUser permission check enforces RBAC mirror accurately', () {
    final auditor = AuthUser(
      id: 2,
      username: 'auditor',
      fullName: 'مراجع',
      email: 'a@alakkad.media',
      isSuperuser: false,
      roles: const [{'code': 'auditor', 'name_ar': 'المراجع'}],
      permissions: const {'dashboard.view', 'reports.view', 'audit.view'},
    );
    expect(auditor.can('reports.view'), isTrue);
    expect(auditor.can('expenses.create'), isFalse);
  });

  test('PendingSyncOperation serializes and preserves idempotency key', () {
    final op = PendingSyncOperation(
      id: 'op-1',
      idempotencyKey: 'idem-uuid-123',
      endpoint: '/expenses',
      titleAr: 'طلب مصروف',
      payload: const {'amount': '500.00'},
      createdAt: '2026-12-03T10:00:00Z',
    );
    final restored = PendingSyncOperation.fromJson(op.toJson());
    expect(restored.idempotencyKey, 'idem-uuid-123');
    expect(restored.status, 'pending_sync');
  });

  test('AlAkkadAccountingApp root widget type is valid', () {
    expect(const AlAkkadAccountingApp(), isA<Widget>());
  });

  testWidgets('AkkadStatusBadge renders Arabic RTL label', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: AkkadTheme.light(),
        home: const Directionality(
          textDirection: TextDirection.rtl,
          child: Scaffold(body: AkkadStatusBadge(status: 'partially_paid')),
        ),
      ),
    );
    expect(find.text('مدفوع جزئياً'), findsOneWidget);
  });

  test('LocalStandaloneEngine supports full offline accounting workflow & balanced GL', () async {
    SharedPreferences.setMockInitialValues({});
    final engine = LocalStandaloneEngine();
    final login = await engine.handleRequest(
      RequestOptions(path: '/auth/login', method: 'POST', data: {'username': 'admin', 'password': r'Admin@2026!'}),
    );
    expect(login.statusCode, 200);
    expect(login.data['user']['username'], 'admin');

    final dash = await engine.handleRequest(RequestOptions(path: '/dashboard/summary', method: 'GET'));
    expect(dash.statusCode, 200);
    expect(dash.data['programs'], isNotEmpty);

    final exp = await engine.handleRequest(
      RequestOptions(
        path: '/expenses',
        method: 'POST',
        data: {
          'program_id': 1,
          'budget_item_id': 13,
          'amount': '1500.00',
          'receiver_name': 'فريق الإضاءة',
          'payment_method': 'cash',
          'episode_number': 3,
          'shooting_day': 2,
          'description': 'مصروف إضاءة الحلقة الثالثة',
        },
      ),
    );
    expect(exp.statusCode, 201);

    final epCost = await engine.handleRequest(RequestOptions(path: '/programs/1/episode-costing', method: 'GET'));
    expect(epCost.statusCode, 200);
    expect((epCost.data['episodes'] as List).any((e) => e['episode_number'] == 3), isTrue);

    final tb = await engine.handleRequest(RequestOptions(path: '/gl/trial-balance', method: 'GET'));
    expect(tb.statusCode, 200);
    expect(tb.data['is_balanced'], isTrue);
    expect(tb.data['totals']['total_debit'], tb.data['totals']['total_credit']);
  });

  test('Program Production Manager sees ONLY their program expenses & debts and auto-syncs to Admin', () async {
    SharedPreferences.setMockInitialValues({});
    final engine = LocalStandaloneEngine();
    final pmLogin = await engine.handleRequest(
      RequestOptions(path: '/auth/login', method: 'POST', data: {'username': 'prod_rahala', 'password': r'Prod@2026!'}),
    );
    expect(pmLogin.statusCode, 200);
    final pmUser = AuthUser.fromJson(Map<String, dynamic>.from(pmLogin.data['user'] as Map));
    expect(pmUser.isProgramScoped, isTrue);
    expect(pmUser.isProgramProductionManager, isTrue);
    expect(pmUser.assignedProgramIds, [1]);

    // Navigation strictly restricted to Expenses, Debts, and Sync Notifications
    final navKeys = buildNavItems(pmUser).map((e) => e.key).toList();
    expect(navKeys, ['expenses', 'debts', 'notifications']);

    // Programs, expenses, debts strictly scoped to Program #1
    final progs = await engine.handleRequest(RequestOptions(path: '/programs', method: 'GET'));
    expect((progs.data as List).map((p) => p['id']).toList(), [1]);

    // Cross-program debt creation MUST throw 403 Forbidden
    await expectLater(
      engine.handleRequest(
        RequestOptions(
          path: '/debts',
          method: 'POST',
          data: {'program_id': 2, 'creditor_name': 'دائن غير مصرح', 'amount': '500.00', 'description': 'ممنوع'},
        ),
      ),
      throwsA(isA<DioException>().having((e) => e.response?.statusCode, 'statusCode', 403)),
    );

    // Record a debt on Program #1 -> automatically visible to Admin + triggers sync notification
    final createdDebt = await engine.handleRequest(
      RequestOptions(
        path: '/debts',
        method: 'POST',
        data: {'program_id': 1, 'creditor_name': 'شركة الصوتيات', 'amount': '2200.00', 'description': 'تأجير ميكروفونات آجل'},
      ),
    );
    expect(createdDebt.statusCode, 201);

    await engine.handleRequest(
      RequestOptions(path: '/auth/login', method: 'POST', data: {'username': 'admin', 'password': r'Admin@2026!'}),
    );
    final adminDebts = await engine.handleRequest(RequestOptions(path: '/debts', method: 'GET'));
    expect((adminDebts.data['debts'] as List).any((d) => d['creditor_name'] == 'شركة الصوتيات'), isTrue);

    final notifs = await engine.handleRequest(RequestOptions(path: '/notifications', method: 'GET'));
    expect((notifs.data['items'] as List).any((n) => n['category'] == 'program_sync'), isTrue);
  });
}
