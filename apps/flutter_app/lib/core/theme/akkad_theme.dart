import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:google_fonts/google_fonts.dart';

/// Reactive ThemeMode provider for Light / Dark enterprise mode switching.
final themeModeProvider = StateProvider<ThemeMode>((ref) => ThemeMode.light);

/// Official AL AKKAD Brand Color System (derived strictly from Section 4.2 & official logo).
class AkkadColors {
  AkkadColors._();

  static const Color deepNavy = Color(0xFF071D49);      // الكحلي العميق - الهوية الأساسية والرؤوس
  static const Color royalBlue = Color(0xFF0755B8);     // الأزرق الملكي - الأزرار والعناصر التفاعلية
  static const Color lightBlue = Color(0xFF6DAFFF);     // الأزرق الفاتح - الرسوم والمؤشرات
  static const Color gold = Color(0xFFFFC21A);          // الذهبي - التمييز والعناصر المهمة
  static const Color orange = Color(0xFFFF7900);        // البرتقالي - التنبيهات والإجراءات البارزة
  static const Color white = Color(0xFFFFFFFF);         // الأبيض - البطاقات والخلفيات
  static const Color pageBg = Color(0xFFF3F6FA);        // الرمادي الفاتح - خلفيات الصفحات
  static const Color textDark = Color(0xFF26364B);      // الرمادي الداكن - النصوص الأساسية
  static const Color textMuted = Color(0xFF64748B);
  static const Color border = Color(0xFFE2E8F0);
  static const Color success = Color(0xFF15803D);
  static const Color danger = Color(0xFFDC2626);
}

class AkkadTheme {
  static ThemeData light() {
    final baseText = GoogleFonts.cairoTextTheme().apply(
      bodyColor: AkkadColors.textDark,
      displayColor: AkkadColors.deepNavy,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.light,
      scaffoldBackgroundColor: AkkadColors.pageBg,
      colorScheme: const ColorScheme.light(
        primary: AkkadColors.royalBlue,
        onPrimary: AkkadColors.white,
        secondary: AkkadColors.deepNavy,
        onSecondary: AkkadColors.white,
        tertiary: AkkadColors.gold,
        error: AkkadColors.danger,
        surface: AkkadColors.white,
        onSurface: AkkadColors.textDark,
      ),
      textTheme: baseText,
      appBarTheme: const AppBarTheme(
        backgroundColor: AkkadColors.deepNavy,
        foregroundColor: AkkadColors.white,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardTheme(
        color: AkkadColors.white,
        elevation: 0.5,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: AkkadColors.border),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AkkadColors.royalBlue,
          foregroundColor: AkkadColors.white,
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: AkkadColors.white,
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AkkadColors.border),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AkkadColors.border),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AkkadColors.royalBlue, width: 1.6),
        ),
      ),
    );
  }

  static ThemeData dark() {
    const darkBg = Color(0xFF0B1220);
    const darkSurface = Color(0xFF131D33);
    const darkBorder = Color(0xFF24324D);
    const darkInk = Color(0xFFE2E8F0);

    final baseText = GoogleFonts.cairoTextTheme(ThemeData.dark().textTheme).apply(
      bodyColor: darkInk,
      displayColor: Colors.white,
    );

    return ThemeData(
      useMaterial3: true,
      brightness: Brightness.dark,
      scaffoldBackgroundColor: darkBg,
      colorScheme: const ColorScheme.dark(
        primary: AkkadColors.lightBlue,
        onPrimary: AkkadColors.deepNavy,
        secondary: AkkadColors.gold,
        onSecondary: AkkadColors.deepNavy,
        tertiary: AkkadColors.gold,
        error: Color(0xFFF87171),
        surface: darkSurface,
        onSurface: darkInk,
      ),
      textTheme: baseText,
      appBarTheme: const AppBarTheme(
        backgroundColor: AkkadColors.deepNavy,
        foregroundColor: AkkadColors.white,
        elevation: 0,
        centerTitle: false,
      ),
      cardTheme: CardTheme(
        color: darkSurface,
        elevation: 0.5,
        shape: RoundedRectangleBorder(
          borderRadius: BorderRadius.circular(14),
          side: const BorderSide(color: darkBorder),
        ),
      ),
      elevatedButtonTheme: ElevatedButtonThemeData(
        style: ElevatedButton.styleFrom(
          backgroundColor: AkkadColors.royalBlue,
          foregroundColor: AkkadColors.white,
          padding: const EdgeInsets.symmetric(horizontal: 18, vertical: 12),
          shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(10)),
        ),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: const Color(0xFF0D1628),
        border: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: darkBorder),
        ),
        enabledBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: darkBorder),
        ),
        focusedBorder: OutlineInputBorder(
          borderRadius: BorderRadius.circular(10),
          borderSide: const BorderSide(color: AkkadColors.gold, width: 1.6),
        ),
      ),
    );
  }
}
