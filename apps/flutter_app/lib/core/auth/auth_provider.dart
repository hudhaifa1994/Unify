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
  });

  final int id;
  final String username;
  final String fullName;
  final String email;
  final bool isSuperuser;
  final List<Map<String, dynamic>> roles;
  final Set<String> permissions;

  bool can(String permissionCode) => isSuperuser || permissions.contains('*') || permissions.contains(permissionCode);

  factory AuthUser.fromJson(Map<String, dynamic> json) {
    return AuthUser(
      id: json['id'] as int,
      username: json['username'] as String,
      fullName: json['full_name'] as String,
      email: json['email'] as String,
      isSuperuser: (json['is_superuser'] as bool?) ?? false,
      roles: List<Map<String, dynamic>>.from(json['roles'] ?? const []),
      permissions: Set<String>.from(json['permissions'] ?? const []),
    );
  }
}

class AuthState {
  const AuthState({this.user, this.loading = false, this.error});
  final AuthUser? user;
  final bool loading;
  final String? error;
  bool get isAuthenticated => user != null;
}

class AuthNotifier extends StateNotifier<AuthState> {
  AuthNotifier(this._api) : super(const AuthState(loading: true)) {
    restoreSession();
  }

  final AkkadApiClient _api;

  Future<void> restoreSession() async {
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

  Future<bool> login(String username, String password, {String deviceName = 'Flutter App'}) async {
    state = const AuthState(loading: true);
    try {
      final resp = await _api.dio.post('/auth/login', data: {
        'username': username.trim(),
        'password': password,
        'device_name': deviceName,
      });
      await _api.saveTokens(resp.data['access_token'], resp.data['refresh_token']);
      state = AuthState(user: AuthUser.fromJson(resp.data['user']), loading: false);
      return true;
    } catch (e) {
      state = AuthState(loading: false, error: 'فشل تسجيل الدخول. تحقق من اسم المستخدم وكلمة المرور.');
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
