import 'package:flutter/material.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class SplashScreen extends StatelessWidget {
  const SplashScreen({super.key});

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      backgroundColor: AkkadColors.deepNavy,
      body: Center(
        child: Column(
          mainAxisSize: MainAxisSize.min,
          children: [
            const AkkadLogo(size: 180, variant: 'splash'),
            const SizedBox(height: 20),
            const Text(
              'العقاد – النظام المحاسبي',
              style: TextStyle(color: AkkadColors.white, fontSize: 22, fontWeight: FontWeight.w800),
            ),
            const SizedBox(height: 6),
            const Text(
              'AL AKKAD – ACCOUNTING SYSTEM',
              style: TextStyle(color: AkkadColors.gold, fontSize: 13, letterSpacing: 1.4),
            ),
            const SizedBox(height: 28),
            const SizedBox(
              width: 28,
              height: 28,
              child: CircularProgressIndicator(color: AkkadColors.gold, strokeWidth: 2.5),
            ),
          ],
        ),
      ),
    );
  }
}
