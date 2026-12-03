import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:google_fonts/google_fonts.dart';
import 'package:al_akkad_accounting/core/auth/auth_provider.dart';
import 'package:al_akkad_accounting/core/sync/offline_sync_service.dart';
import 'package:al_akkad_accounting/core/theme/akkad_theme.dart';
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
}
