import 'package:flutter/material.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'core/auth/auth_provider.dart';
import 'core/theme/akkad_theme.dart';
import 'features/auth/login_screen.dart';
import 'features/shell/app_shells.dart';
import 'features/splash/splash_screen.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  runApp(const ProviderScope(child: AlAkkadAccountingApp()));
}

class AlAkkadAccountingApp extends ConsumerWidget {
  const AlAkkadAccountingApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    final auth = ref.watch(authProvider);
    final themeMode = ref.watch(themeModeProvider);

    return MaterialApp(
      title: 'العقاد – النظام المحاسبي | AL AKKAD ACCOUNTING SYSTEM',
      debugShowCheckedModeBanner: false,
      locale: const Locale('ar'),
      supportedLocales: const [Locale('ar'), Locale('en')],
      localizationsDelegates: const [
        GlobalMaterialLocalizations.delegate,
        GlobalWidgetsLocalizations.delegate,
        GlobalCupertinoLocalizations.delegate,
      ],
      theme: AkkadTheme.light(),
      darkTheme: AkkadTheme.dark(),
      themeMode: themeMode,
      builder: (context, child) => Directionality(
        textDirection: TextDirection.rtl,
        child: child ?? const SizedBox.shrink(),
      ),
      home: _resolveHome(context, auth),
    );
  }

  Widget _resolveHome(BuildContext context, AuthState auth) {
    if (auth.loading) return const SplashScreen();
    if (!auth.isAuthenticated) return const LoginScreen();

    // Adaptive platform experience: dedicated Desktop shell for wide/Windows screens,
    // dedicated Touch-First Mobile shell for Android/iOS narrow screens.
    return LayoutBuilder(
      builder: (context, constraints) {
        if (constraints.maxWidth >= 920) {
          return const DesktopShell();
        }
        return const MobileShell();
      },
    );
  }
}
