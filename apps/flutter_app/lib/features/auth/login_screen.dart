import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/auth/auth_provider.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class LoginScreen extends ConsumerStatefulWidget {
  const LoginScreen({super.key});

  @override
  ConsumerState<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends ConsumerState<LoginScreen> {
  final _userCtrl = TextEditingController(text: 'admin');
  final _passCtrl = TextEditingController(text: r'Admin@2026!');
  final _totpCtrl = TextEditingController();
  bool _obscure = true;

  @override
  void dispose() {
    _userCtrl.dispose();
    _passCtrl.dispose();
    _totpCtrl.dispose();
    super.dispose();
  }

  Future<void> _submit() async {
    if (_userCtrl.text.trim().isEmpty || _passCtrl.text.isEmpty) return;
    await ref.read(authProvider.notifier).login(
          _userCtrl.text,
          _passCtrl.text,
          totpCode: _totpCtrl.text.trim().isNotEmpty ? _totpCtrl.text.trim() : null,
        );
  }

  Future<void> _showServerConfigDialog() async {
    final api = ref.read(apiClientProvider);
    final urlCtrl = TextEditingController(text: api.baseUrl);
    final saved = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('إعدادات رابط خادم الشركة (API Server)'),
        content: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text(
              'أدخل رابط واجهة البرمجة لخادم شركة العقاد (مثال: https://accounting.alakkad-media.com/api/v1):',
              style: TextStyle(fontSize: 12),
            ),
            const SizedBox(height: 10),
            TextField(
              controller: urlCtrl,
              textDirection: TextDirection.ltr,
              decoration: const InputDecoration(
                labelText: 'Server API Base URL',
                hintText: 'https://accounting.alakkad-media.com/api/v1',
              ),
            ),
          ],
        ),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('إلغاء')),
          ElevatedButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('حفظ الرابط')),
        ],
      ),
    );
    if (saved == true && urlCtrl.text.trim().isNotEmpty) {
      await api.setBaseUrl(urlCtrl.text.trim());
      if (mounted) {
        setState(() {});
        ScaffoldMessenger.of(context).showSnackBar(
          SnackBar(content: Text('تم التحويل إلى الخادم المركزي: ${api.baseUrl}')),
        );
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final auth = ref.watch(authProvider);
    final api = ref.watch(apiClientProvider);
    return Scaffold(
      backgroundColor: AkkadColors.deepNavy,
      body: Center(
        child: SingleChildScrollView(
          padding: const EdgeInsets.all(24),
          child: ConstrainedBox(
            constraints: const BoxConstraints(maxWidth: 420),
            child: Card(
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(18)),
              child: Padding(
                padding: const EdgeInsets.all(28),
                child: Column(
                  mainAxisSize: MainAxisSize.min,
                  children: [
                    const AkkadLogo(size: 132, variant: 'login'),
                    const SizedBox(height: 12),
                    const Text(
                      'العقاد – النظام المحاسبي',
                      style: TextStyle(fontSize: 20, fontWeight: FontWeight.w800, color: AkkadColors.deepNavy),
                    ),
                    const SizedBox(height: 4),
                    const Text(
                      'شركة العقاد للإنتاج الإعلامي والفني',
                      style: TextStyle(fontSize: 13, color: AkkadColors.textMuted),
                    ),
                    const SizedBox(height: 22),
                    TextField(
                      controller: _userCtrl,
                      decoration: const InputDecoration(
                        labelText: 'اسم المستخدم أو البريد الإلكتروني',
                        prefixIcon: Icon(Icons.person_outline),
                      ),
                    ),
                    const SizedBox(height: 14),
                    TextField(
                      controller: _passCtrl,
                      obscureText: _obscure,
                      onSubmitted: (_) => _submit(),
                      decoration: InputDecoration(
                        labelText: 'كلمة المرور',
                        prefixIcon: const Icon(Icons.lock_outline),
                        suffixIcon: IconButton(
                          icon: Icon(_obscure ? Icons.visibility : Icons.visibility_off),
                          onPressed: () => setState(() => _obscure = !_obscure),
                        ),
                      ),
                    ),
                    if (auth.needs2fa) ...[
                      const SizedBox(height: 14),
                      TextField(
                        controller: _totpCtrl,
                        keyboardType: TextInputType.number,
                        maxLength: 6,
                        onSubmitted: (_) => _submit(),
                        decoration: const InputDecoration(
                          labelText: 'رمز المصادقة الثنائية (2FA — 6 أرقام)',
                          prefixIcon: Icon(Icons.verified_user_outlined),
                          counterText: '',
                        ),
                      ),
                    ],
                    if (auth.error != null) ...[
                      const SizedBox(height: 12),
                      Text(auth.error!, style: const TextStyle(color: AkkadColors.danger, fontSize: 12)),
                    ],
                    const SizedBox(height: 20),
                    SizedBox(
                      width: double.infinity,
                      child: ElevatedButton(
                        onPressed: auth.loading ? null : _submit,
                        child: auth.loading
                            ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white))
                            : const Text('تسجيل الدخول الآمن'),
                      ),
                    ),
                    const SizedBox(height: 12),
                    SwitchListTile(
                      dense: true,
                      contentPadding: EdgeInsets.zero,
                      title: Text(
                        api.localMode ? 'الوضع المحلي المباشر (يعمل بدون خادم)' : 'متصل بخادم الشركة المركزي',
                        style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700),
                      ),
                      subtitle: Text(
                        api.localMode ? 'بياناتك محفوظة على هاتفك وتعمل فوراً' : api.baseUrl,
                        style: const TextStyle(fontSize: 11, color: AkkadColors.textMuted),
                      ),
                      value: api.localMode,
                      onChanged: (v) async {
                        await api.setLocalMode(v);
                        if (mounted) setState(() {});
                      },
                    ),
                    TextButton.icon(
                      onPressed: _showServerConfigDialog,
                      icon: const Icon(Icons.dns_rounded, size: 16),
                      label: const Text('إعداد رابط خادم الشركة (Server URL)', style: TextStyle(fontSize: 12)),
                    ),
                    const Divider(),
                    Wrap(
                      spacing: 6,
                      runSpacing: 6,
                      alignment: WrapAlignment.center,
                      children: [
                        ActionChip(
                          label: const Text('المدير العام', style: TextStyle(fontSize: 11)),
                          onPressed: () {
                            _userCtrl.text = 'admin';
                            _passCtrl.text = r'Admin@2026!';
                          },
                        ),
                        ActionChip(
                          label: const Text('المدير المالي', style: TextStyle(fontSize: 11)),
                          onPressed: () {
                            _userCtrl.text = 'finance';
                            _passCtrl.text = r'Fin@2026!';
                          },
                        ),
                        ActionChip(
                          label: const Text('مدير إنتاج برنامج 1', style: TextStyle(fontSize: 11)),
                          onPressed: () {
                            _userCtrl.text = 'prod_rahala';
                            _passCtrl.text = r'Prod@2026!';
                          },
                        ),
                      ],
                    ),
                    const SizedBox(height: 10),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 8),
                      decoration: BoxDecoration(
                        color: AkkadColors.deepNavy.withOpacity(0.05),
                        borderRadius: BorderRadius.circular(10),
                      ),
                      child: const Column(
                        children: [
                          Text(
                            'تصميم وتطوير: المهندس / حذيفة الحميري',
                            style: TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700, color: AkkadColors.deepNavy),
                          ),
                          SizedBox(height: 2),
                          Text(
                            '+967776604099  •  @h_iaa94',
                            textDirection: TextDirection.ltr,
                            style: TextStyle(fontSize: 11, color: AkkadColors.textMuted),
                          ),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
          ),
        ),
      ),
    );
  }
}
