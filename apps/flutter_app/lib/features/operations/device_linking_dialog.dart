import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/sync/live_sync_provider.dart';
import '../../core/theme/akkad_theme.dart';

/// Opens the Multi-Device Linking & Real-Time Account Sync Hub dialog.
/// Allows the Manager to link all Windows Desktop, Android & iOS devices to a single
/// Central Company Server using a 1-tap `AKKAD-LINK://` code so any newly created account
/// is immediately available on every linked device.
Future<void> showDeviceLinkingDialog(BuildContext context, WidgetRef ref) async {
  final api = ref.read(apiClientProvider);
  final auth = ref.read(authProvider);
  final live = ref.read(liveSyncProvider);

  final inputCtrl = TextEditingController(text: api.localMode ? '' : api.baseUrl);
  bool testing = false;
  bool pushing = false;
  String? statusMsg;
  bool statusOk = false;

  await showDialog<void>(
    context: context,
    builder: (ctx) => StatefulBuilder(
      builder: (ctx, setS) {
        final currentLinkCode = !api.localMode
            ? (live.linkCode.isNotEmpty ? live.linkCode : AkkadApiClient.encodeLinkCode(api.baseUrl))
            : '';

        return AlertDialog(
          title: const Row(
            children: [
              Icon(Icons.devices_rounded, color: AkkadColors.royalBlue),
              SizedBox(width: 8),
              Expanded(child: Text('ربط الأجهزة والمزامنة الفورية للحسابات')),
            ],
          ),
          content: SizedBox(
            width: 540,
            child: SingleChildScrollView(
              child: Column(
                mainAxisSize: MainAxisSize.min,
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Container(
                    width: double.infinity,
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: api.localMode ? AkkadColors.orange.withOpacity(0.12) : AkkadColors.success.withOpacity(0.12),
                      borderRadius: BorderRadius.circular(10),
                      border: Border.all(
                        color: api.localMode ? AkkadColors.orange.withOpacity(0.4) : AkkadColors.success.withOpacity(0.4),
                      ),
                    ),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          api.localMode
                              ? 'الحالة الحالية: وضع محلي منفصل (هذا الجهاز فقط)'
                              : 'الحالة الحالية: مربوط بالخادم المركزي ✓ (مزامنة تلقائية لجميع الأجهزة)',
                          style: TextStyle(
                            fontWeight: FontWeight.w800,
                            color: api.localMode ? AkkadColors.deepNavy : AkkadColors.success,
                          ),
                        ),
                        const SizedBox(height: 4),
                        Text(
                          api.localMode
                              ? 'لربط جميع الأجهزة بحيث يظهر أي حساب يضيفه المدير تلقائياً في هواتف وأجهزة الموظفين، أدخل رابط خادم الشركة أو الصق كود الربط AKKAD-LINK أدناه.'
                              : 'الخادم المتصل: ${api.baseUrl}${live.usersCount > 0 ? ' • ${live.usersCount} حساب متزامن • ${live.programsCount} برنامج' : ''}',
                          style: const TextStyle(fontSize: 12),
                        ),
                      ],
                    ),
                  ),
                  const SizedBox(height: 14),
                  const Text(
                    '1) ربط هذا الجهاز بالخادم المركزي (لصق رابط السيرفر أو كود AKKAD-LINK):',
                    style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                  ),
                  const SizedBox(height: 8),
                  TextField(
                    controller: inputCtrl,
                    textDirection: TextDirection.ltr,
                    decoration: const InputDecoration(
                      labelText: 'رابط خادم الشركة أو كود AKKAD-LINK://...',
                      hintText: 'https://al-akkad-api.onrender.com/api/v1  أو  http://192.168.1.10:8000',
                      prefixIcon: Icon(Icons.link_rounded),
                    ),
                  ),
                  const SizedBox(height: 10),
                  Wrap(
                    spacing: 8,
                    runSpacing: 8,
                    children: [
                      ElevatedButton.icon(
                        onPressed: testing
                            ? null
                            : () async {
                                setS(() {
                                  testing = true;
                                  statusMsg = null;
                                });
                                final res = await api.testRemoteServer(inputCtrl.text);
                                if (res['ok'] == true) {
                                  await api.setBaseUrl(res['api_base_url'].toString());
                                  await ref.read(liveSyncProvider.notifier).refreshNow();
                                  setS(() {
                                    testing = false;
                                    statusOk = true;
                                    final c = (res['counts'] as Map?) ?? const {};
                                    statusMsg = 'تم الربط بنجاح بالخادم المركزي ✓ (${c['users'] ?? 0} مستخدم، ${c['programs'] ?? 0} برنامج). أي حساب يضيفه المدير سيظهر الآن تلقائياً على هذا الجهاز!';
                                  });
                                } else {
                                  setS(() {
                                    testing = false;
                                    statusOk = false;
                                    statusMsg = res['error']?.toString() ?? 'تعذر الاتصال بالخادم.';
                                  });
                                }
                              },
                        icon: testing
                            ? const SizedBox(width: 15, height: 15, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : const Icon(Icons.cloud_done_rounded, size: 16),
                        label: const Text('اختبار الاتصال والربط الفوري'),
                      ),
                      if (!api.localMode)
                        OutlinedButton.icon(
                          onPressed: () async {
                            await api.setLocalMode(true);
                            await ref.read(liveSyncProvider.notifier).refreshNow();
                            setS(() {
                              statusOk = true;
                              statusMsg = 'تم التحويل إلى الوضع المحلي المنفصل.';
                            });
                          },
                          icon: const Icon(Icons.offline_bolt_rounded, size: 16),
                          label: const Text('العودة للوضع المحلي'),
                        ),
                    ],
                  ),
                  if (statusMsg != null) ...[
                    const SizedBox(height: 10),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: (statusOk ? AkkadColors.success : AkkadColors.danger).withOpacity(0.1),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: Text(
                        statusMsg!,
                        style: TextStyle(
                          fontSize: 12,
                          fontWeight: FontWeight.w600,
                          color: statusOk ? AkkadColors.success : AkkadColors.danger,
                        ),
                      ),
                    ),
                  ],
                  if (!api.localMode && currentLinkCode.isNotEmpty) ...[
                    const Divider(height: 24),
                    const Text(
                      '2) كود ربط الأجهزة السريع (أرسله لباقي الأجهزة والهواتف للربط بضغطة واحدة):',
                      style: TextStyle(fontWeight: FontWeight.w700, fontSize: 13),
                    ),
                    const SizedBox(height: 8),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: AkkadColors.deepNavy.withOpacity(0.06),
                        borderRadius: BorderRadius.circular(8),
                      ),
                      child: SelectableText(
                        currentLinkCode,
                        textDirection: TextDirection.ltr,
                        style: const TextStyle(fontSize: 11.5, fontFamily: 'monospace', fontWeight: FontWeight.w700),
                      ),
                    ),
                    const SizedBox(height: 8),
                    Wrap(
                      spacing: 8,
                      runSpacing: 8,
                      children: [
                        ElevatedButton.icon(
                          onPressed: () async {
                            final msg =
                                'كود ربط نظام العقاد المحاسبي:\n$currentLinkCode\n\nافتح تطبيق العقاد (ويندوز أو أندرويد) ← اضغط «ربط الأجهزة» ← الصق الكود واضغط ربط فوري.';
                            await Clipboard.setData(ClipboardData(text: msg));
                            if (ctx.mounted) {
                              ScaffoldMessenger.of(ctx).showSnackBar(
                                const SnackBar(content: Text('تم نسخ كود الربط مع التعليمات — يمكنك إرساله عبر واتساب لباقي الأجهزة!')),
                              );
                            }
                          },
                          icon: const Icon(Icons.copy_rounded, size: 15),
                          label: const Text('نسخ كود الربط للمشاركة'),
                        ),
                        if (auth.user?.can('users.manage') == true)
                          OutlinedButton.icon(
                            onPressed: pushing
                                ? null
                                : () async {
                                    setS(() => pushing = true);
                                    try {
                                      final res = await api.pushLocalSnapshotToRemote();
                                      await ref.read(liveSyncProvider.notifier).refreshNow();
                                      setS(() {
                                        pushing = false;
                                        statusOk = true;
                                        statusMsg =
                                            'تمت مزامنة ورفع البيانات المحلية للخادم المركزي ✓ (${res['merged_users']} حساب جديد، ${res['merged_programs']} برنامج، ${res['merged_debts']} دين) — متاحة الآن على جميع الأجهزة!';
                                      });
                                    } catch (e) {
                                      setS(() {
                                        pushing = false;
                                        statusOk = false;
                                        statusMsg = 'تعذر رفع البيانات المحلية: $e';
                                      });
                                    }
                                  },
                            icon: pushing
                                ? const SizedBox(width: 14, height: 14, child: CircularProgressIndicator(strokeWidth: 2))
                                : const Icon(Icons.cloud_upload_rounded, size: 15),
                            label: const Text('رفع الحسابات المحلية للخادم'),
                          ),
                      ],
                    ),
                    if (live.lanLinkCodes.isNotEmpty) ...[
                      const SizedBox(height: 10),
                      const Text('روابط الشبكة المحلية (Wi-Fi المكتب):', style: TextStyle(fontSize: 12, fontWeight: FontWeight.w700)),
                      ...live.lanLinkCodes.map(
                        (item) => ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          leading: const Icon(Icons.wifi_rounded, size: 18, color: AkkadColors.royalBlue),
                          title: Text(item['url'].toString(), textDirection: TextDirection.ltr, style: const TextStyle(fontSize: 12)),
                          trailing: IconButton(
                            icon: const Icon(Icons.copy_rounded, size: 16),
                            tooltip: 'نسخ كود شبكة المكتب',
                            onPressed: () async {
                              await Clipboard.setData(ClipboardData(text: item['link_code'].toString()));
                              if (ctx.mounted) {
                                ScaffoldMessenger.of(ctx).showSnackBar(const SnackBar(content: Text('تم نسخ كود شبكة المكتب!')));
                              }
                            },
                          ),
                        ),
                      ),
                    ],
                  ],
                ],
              ),
            ),
          ),
          actions: [
            TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('إغلاق')),
          ],
        );
      },
    ),
  );
}
