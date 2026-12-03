import 'package:flutter/material.dart';
import 'package:intl/intl.dart';
import '../../core/theme/akkad_theme.dart';

String formatMoney(dynamic value, {String currency = 'SAR'}) {
  final num parsed = num.tryParse(value?.toString() ?? '0') ?? 0;
  final formatted = NumberFormat('#,##0.00', 'en_US').format(parsed);
  return '$formatted $currency';
}

/// Official AL AKKAD Logo widget — always renders the exact untouched PNG derived asset.
class AkkadLogo extends StatelessWidget {
  const AkkadLogo({super.key, this.size = 48, this.variant = 'header'});
  final double size;
  final String variant; // splash | login | header | report

  String get _assetPath {
    switch (variant) {
      case 'splash':
        return 'assets/branding/logo_splash_1024.png';
      case 'login':
        return 'assets/branding/logo_login_512.png';
      case 'report':
        return 'assets/branding/logo_report_256.png';
      default:
        return 'assets/branding/logo_header_128.png';
    }
  }

  @override
  Widget build(BuildContext context) {
    return Image.asset(
      _assetPath,
      width: size,
      height: size,
      fit: BoxFit.contain,
      filterQuality: FilterQuality.high,
    );
  }
}

class AkkadKpiCard extends StatelessWidget {
  const AkkadKpiCard({
    super.key,
    required this.label,
    required this.value,
    required this.icon,
    this.accent = AkkadColors.royalBlue,
    this.subtitle,
  });

  final String label;
  final String value;
  final IconData icon;
  final Color accent;
  final String? subtitle;

  @override
  Widget build(BuildContext context) {
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(16),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Expanded(
                  child: Text(
                    label,
                    style: const TextStyle(fontSize: 12, color: AkkadColors.textMuted, fontWeight: FontWeight.w600),
                    overflow: TextOverflow.ellipsis,
                  ),
                ),
                Container(
                  padding: const EdgeInsets.all(8),
                  decoration: BoxDecoration(
                    color: accent.withOpacity(0.12),
                    borderRadius: BorderRadius.circular(10),
                  ),
                  child: Icon(icon, size: 18, color: accent),
                ),
              ],
            ),
            const SizedBox(height: 10),
            Text(
              value,
              style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: AkkadColors.deepNavy),
            ),
            if (subtitle != null) ...[
              const SizedBox(height: 4),
              Text(subtitle!, style: const TextStyle(fontSize: 11, color: AkkadColors.textMuted)),
            ],
          ],
        ),
      ),
    );
  }
}

class AkkadStatusBadge extends StatelessWidget {
  const AkkadStatusBadge({super.key, required this.status});
  final String status;

  static const Map<String, (String, Color)> _map = {
    'planning': ('قيد التخطيط', AkkadColors.textMuted),
    'pending_approval': ('بانتظار الاعتماد', AkkadColors.orange),
    'approved': ('معتمد', AkkadColors.royalBlue),
    'in_progress': ('قيد التنفيذ', AkkadColors.royalBlue),
    'on_hold': ('متوقف', AkkadColors.orange),
    'completed': ('مكتمل', AkkadColors.success),
    'archived': ('مؤرشف', AkkadColors.textMuted),
    'disbursed': ('مصروف فعلياً', AkkadColors.success),
    'partially_paid': ('مدفوع جزئياً', AkkadColors.orange),
    'paid': ('مدفوع بالكامل', AkkadColors.success),
    'overdue': ('متأخر', AkkadColors.danger),
    'cancelled': ('ملغى', AkkadColors.danger),
    'reversed': ('معكوس محاسبياً', AkkadColors.danger),
    'rejected': ('مرفوض', AkkadColors.danger),
    'partially_settled': ('مسوّى جزئياً', AkkadColors.orange),
    'fully_settled': ('مسوّى بالكامل', AkkadColors.success),
    'issued': ('صادر ومعتمد', AkkadColors.success),
    'unapproved': ('غير معتمد', AkkadColors.textMuted),
    'new': ('جديدة', AkkadColors.royalBlue),
  };

  @override
  Widget build(BuildContext context) {
    final entry = _map[status] ?? (status, AkkadColors.textMuted);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 4),
      decoration: BoxDecoration(
        color: entry.$2.withOpacity(0.12),
        borderRadius: BorderRadius.circular(20),
      ),
      child: Text(
        entry.$1,
        style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: entry.$2),
      ),
    );
  }
}
