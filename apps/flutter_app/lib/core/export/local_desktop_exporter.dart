import 'dart:convert';
import 'dart:io';
import 'package:flutter/foundation.dart';
import 'package:url_launcher/url_launcher.dart';

/// Native Desktop & Local Exporter for Al Akkad Accounting System.
/// Works 100% offline in Local Standalone Mode on Windows, macOS, Linux, and Mobile:
/// - Writes UTF-8 BOM CSV files (100% Arabic-safe in Microsoft Excel).
/// - Writes official Arabic RTL Printable HTML/PDF-ready documents (Vouchers, Trial Balance,
///   Executive Reports, Program Debts & Expenses) and opens them directly for 1-click printing.
class LocalDesktopExporter {
  static Future<Directory> _exportDir() async {
    Directory base;
    if (!kIsWeb && Platform.isWindows) {
      final profile = Platform.environment['USERPROFILE'];
      if (profile != null && profile.isNotEmpty) {
        base = Directory('$profile\\Documents\\AlAkkadAccounting\\Exports');
      } else {
        base = Directory('${Directory.systemTemp.path}\\AlAkkadExports');
      }
    } else {
      base = Directory('${Directory.systemTemp.path}/al_akkad_exports');
    }
    if (!await base.exists()) {
      await base.create(recursive: true);
    }
    return base;
  }

  static String _escHtml(dynamic v) => (v ?? '')
      .toString()
      .replaceAll('&', '&amp;')
      .replaceAll('<', '&lt;')
      .replaceAll('>', '&gt;')
      .replaceAll('"', '&quot;');

  static String _escCsv(dynamic v) {
    final s = (v ?? '').toString().replaceAll('"', '""');
    return '"$s"';
  }

  /// Writes a UTF-8 BOM CSV file (opens cleanly in Excel with full Arabic RTL support) and opens it.
  static Future<String> exportCsv({
    required String filenamePrefix,
    required List<String> headers,
    required List<List<dynamic>> rows,
    bool openAfterSave = true,
  }) async {
    final dir = await _exportDir();
    final ts = DateTime.now().toIso8601String().replaceAll(':', '-').substring(0, 19);
    final file = File('${dir.path}${Platform.pathSeparator}${filenamePrefix}_$ts.csv');
    final buf = StringBuffer('\uFEFF'); // UTF-8 BOM for Excel Arabic compatibility
    buf.writeln(headers.map(_escCsv).join(','));
    for (final row in rows) {
      buf.writeln(row.map(_escCsv).join(','));
    }
    await file.writeAsString(buf.toString(), encoding: utf8);
    if (openAfterSave) {
      await launchUrl(Uri.file(file.path), mode: LaunchMode.externalApplication);
    }
    return file.path;
  }

  /// Writes a full JSON backup snapshot to the user's Documents/AlAkkadAccounting/Exports folder.
  static Future<String> exportJsonFile({
    required String filenamePrefix,
    required Map<String, dynamic> data,
    bool openFolder = false,
  }) async {
    final dir = await _exportDir();
    final ts = DateTime.now().toIso8601String().replaceAll(':', '-').substring(0, 19);
    final file = File('${dir.path}${Platform.pathSeparator}${filenamePrefix}_$ts.json');
    await file.writeAsString(const JsonEncoder.withIndent('  ').convert(data), encoding: utf8);
    if (openFolder) {
      await launchUrl(Uri.file(dir.path), mode: LaunchMode.externalApplication);
    }
    return file.path;
  }

  /// Generates an official Arabic RTL Printable Report / Voucher document (Print or Save as PDF).
  static Future<String> exportPrintableHtml({
    required String filenamePrefix,
    required String titleAr,
    required String subtitleAr,
    required List<Map<String, String>> summaryCards,
    required List<String> headers,
    required List<List<dynamic>> rows,
    String? footerNote,
    bool openAfterSave = true,
  }) async {
    final dir = await _exportDir();
    final ts = DateTime.now().toIso8601String().replaceAll(':', '-').substring(0, 19);
    final file = File('${dir.path}${Platform.pathSeparator}${filenamePrefix}_$ts.html');

    final cardsHtml = summaryCards
        .map(
          (c) =>
              '<div class="kpi"><div class="kpi-l">${_escHtml(c['label'])}</div><div class="kpi-v">${_escHtml(c['value'])}</div></div>',
        )
        .join();
    final thHtml = headers.map((h) => '<th>${_escHtml(h)}</th>').join();
    final trHtml = rows
        .map((r) => '<tr>${r.map((cell) => '<td>${_escHtml(cell)}</td>').join()}</tr>')
        .join();

    final html = '''<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8">
<title>${_escHtml(titleAr)} — العقاد المحاسبي</title>
<style>
  body { font-family: "Segoe UI", Tahoma, Arial, sans-serif; margin: 28px; color: #0F172A; background: #fff; }
  .header { background: linear-gradient(135deg, #071D49, #0755B8); color: #fff; padding: 20px 24px; border-radius: 12px; display: flex; justify-content: space-between; align-items: center; }
  .brand h1 { margin: 0; font-size: 20px; }
  .brand p { margin: 4px 0 0; font-size: 12px; color: #FFC21A; }
  .meta { text-align: left; font-size: 12px; }
  .print-btn { background: #FFC21A; color: #071D49; border: none; padding: 8px 18px; border-radius: 8px; font-weight: 700; cursor: pointer; margin-top: 8px; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; margin: 18px 0; }
  .kpi { border: 1px solid #CBD5E1; border-right: 4px solid #0755B8; border-radius: 10px; padding: 12px; background: #F8FAFC; }
  .kpi-l { font-size: 12px; color: #475569; }
  .kpi-v { font-size: 17px; font-weight: 800; color: #071D49; margin-top: 4px; }
  table { width: 100%; border-collapse: collapse; margin-top: 14px; font-size: 13px; }
  th { background: #071D49; color: #fff; padding: 10px 8px; text-align: right; }
  td { border-bottom: 1px solid #E2E8F0; padding: 9px 8px; }
  tr:nth-child(even) td { background: #F8FAFC; }
  .sigs { display: grid; grid-template-columns: repeat(3, 1fr); gap: 20px; margin-top: 36px; text-align: center; font-size: 12.5px; }
  .sig-box { border-top: 1px dashed #64748B; padding-top: 8px; }
  .footer { margin-top: 28px; padding-top: 12px; border-top: 2px solid #E2E8F0; display: flex; justify-content: space-between; font-size: 11.5px; color: #475569; }
  @media print { .no-print { display: none; } body { margin: 12px; } }
</style>
</head>
<body>
  <div class="header">
    <div class="brand">
      <h1>${_escHtml(titleAr)}</h1>
      <p>شركة العقاد للإنتاج الإعلامي والفني — ${_escHtml(subtitleAr)}</p>
    </div>
    <div class="meta">
      <div>تاريخ الإصدار: ${DateTime.now().toIso8601String().substring(0, 16).replaceAll('T', ' ')}</div>
      <button class="print-btn no-print" onclick="window.print()">طباعة / حفظ كـ PDF</button>
    </div>
  </div>
  ${summaryCards.isNotEmpty ? '<div class="kpis">$cardsHtml</div>' : ''}
  <table>
    <thead><tr>$thHtml</tr></thead>
    <tbody>$trHtml</tbody>
  </table>
  ${footerNote != null ? '<p style="margin-top:14px;font-size:12.5px;color:#334155;">${_escHtml(footerNote)}</p>' : ''}
  <div class="sigs">
    <div class="sig-box">إعداد المحاسب / مدير الإنتاج</div>
    <div class="sig-box">اعتماد المدير المالي</div>
    <div class="sig-box">اعتماد المدير العام — الختم الرسمي</div>
  </div>
  <div class="footer">
    <div>نظام العقاد المحاسبي الاحترافي v1.2.0</div>
    <div>تصميم وتطوير: المهندس / حذيفة الحميري &nbsp;•&nbsp; +967776604099 &nbsp;•&nbsp; @h_iaa94</div>
  </div>
</body>
</html>''';

    await file.writeAsString(html, encoding: utf8);
    if (openAfterSave) {
      await launchUrl(Uri.file(file.path), mode: LaunchMode.externalApplication);
    }
    return file.path;
  }
}
