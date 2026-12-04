import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../network/api_client.dart';

class AuthUser {
  const AuthUser({
    required this.id,
    required this.username,
    required this.fullName,
    required this.email,
    required this.isSuperuser,
    required this.roles,
    required this.permissions,
    this.isProgramScoped = false,
    this.assignedProgramIds = const [],
    this.assignedPrograms = const [],
  });

  final int id;
  final String username;
  final String fullName;
  final String email;
  final bool isSuperuser;
  final List<Map<String, dynamic>> roles;
  final Set<String> permissions;
  final bool isProgramScoped;
  final List<int> assignedProgramIds;
  final List<Map<String, dynamic>> assignedPrograms;

  bool can(String permissionCode) => isSuperuser || permissions.contains('*') || permissions.contains(permissionCode);

  /// True when the user is a Program Production Manager scoped strictly to their assigned program(s)
  /// (sees ONLY their assigned program's Expenses and Debts pages + sync notifications).
  bool get isProgramProductionManager =>
      isProgramScoped && roles.any((r) => r['code'] == 'program_production_manager');

  String get assignedProgramNames =>
      assignedPrograms.map((p) => p['name']?.toString() ?? '').where((s) => s.isNotEmpty).join('، ');

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    return AuthUser(
      id: json['id'] as int,
      username: json['username'] as String,
      fullName: json['full_name'] as String,
      email: json['email'] as String,
      isSuperuser: (json['is_superuser'] as bool?) ?? false,
      roles: List<Map<String, dynamic>>.from(json['roles'] ?? const []),
      permissions: Set<String>.from(json['permissions'] ?? const []),
      isProgramScoped: (json['is_program_scoped'] as bool?) ?? false,
      assignedProgramIds: (json['assigned_program_ids'] as List? ?? const []).map((e) => int.parse(e.toString())).toList(),
      assignedPrograms: List<Map<String, dynamic>>.from(json['assigned_programs'] ?? const []),
    );
  }
}

class AuthState {
  const AuthState({this.user, this.loading = false, this.error, this.needs2fa = false});
  final AuthUser? user;
  final bool loading;
  final String? error;
  final bool needs2fa;
  bool get isAuthenticated => user != null;
}

class AuthNotifier extends StateNotifier<AuthState> {
  AuthNotifier(this._api) : super(const AuthState(loading: true)) {
    restoreSession();
  }

  final AkkadApiClient _api;

  Future<void> restoreSession() async {
    await _api.loadSavedBaseUrl();
    final token = await _api.readAccessToken();
    if (token == null || token.isEmpty) {
      state = const AuthState(loading: false);
      return;
    }
    try {
      final resp = await _api.dio.get('/auth/me');
      state = AuthState(user: AuthUser.fromJson(resp.data), loading: false);
    } catch (_) {
      await _api.clearTokens();
      state = const AuthState(loading: false);
    }
  }

  Future<bool> login(String username, String password, {String? totpCode, String deviceName = 'Flutter App'}) async {
    state = AuthState(loading: true, needs2fa: state.needs2fa);
    try {
      final payload = <String, dynamic>{
        'username': username.trim(),
        'password': password,
        'device_name': deviceName,
      };
      if (totpCode != null && totpCode.trim().isNotEmpty) {
        payload['totp_code'] = totpCode.trim();
      }
      final resp = await _api.dio.post('/auth/login', data: payload);
      await _api.saveTokens(resp.data['access_token'], resp.data['refresh_token']);
      state = AuthState(user: AuthUser.fromJson(resp.data['user']), loading: false, needs2fa: false);
      return true;
    } on DioException catch (e) {
      final detail = e.response?.data is Map ? (e.response?.data['detail']?.toString() ?? '') : '';
      if (e.response?.statusCode == 403 && detail.contains('2FA_REQUIRED')) {
        state = const AuthState(
          loading: false,
          needs2fa: true,
          error: 'الحساب محمي بالمصادقة الثنائية (2FA). أدخل الرمز السداسي من تطبيق Authenticator.',
        );
        return false;
      }
      state = AuthState(
        loading: false,
        needs2fa: state.needs2fa,
        error: detail.isNotEmpty ? detail : 'فشل تسجيل الدخول. تحقق من اسم المستخدم وكلمة المرور.',
      );
      return false;
    } catch (_) {
      state = AuthState(loading: false, needs2fa: state.needs2fa, error: 'فشل تسجيل الدخول. تحقق من الاتصال بالخادم.');
      return false;
    }
  }

  Future<void> logout() async {
    final refresh = await _api.readRefreshToken();
    if (refresh != null) {
      try {
        await _api.dio.post('/auth/logout', data: {'refresh_token': refresh});
      } catch (_) {}
    }
    await _api.clearTokens();
    state = const AuthState(loading: false);
  }
}

final authProvider = StateNotifierProvider<AuthNotifier, AuthState>((ref) {
  return AuthNotifier(ref.watch(apiClientProvider));
});
