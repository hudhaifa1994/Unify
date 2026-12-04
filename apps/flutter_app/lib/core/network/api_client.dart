import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:uuid/uuid.dart';
import 'local_standalone_engine.dart';

const String kDefaultApiBaseUrl = String.fromEnvironment(
  'AKKAD_API_URL',
  defaultValue: 'http://localhost:8000/api/v1',
);

final apiClientProvider = Provider<AkkadApiClient>((ref) {
  return AkkadApiClient(baseUrl: kDefaultApiBaseUrl);
});

/// Central HTTP client with automatic Bearer JWT injection, Refresh Token rotation,
/// Idempotency-Key generation, and an embedded Local Standalone Engine so the APK works
/// immediately on any Android phone even before connecting to a remote company server.
class AkkadApiClient {
  AkkadApiClient({required this.baseUrl})
      : _dio = Dio(
          BaseOptions(
            baseUrl: baseUrl,
            connectTimeout: const Duration(seconds: 15),
            receiveTimeout: const Duration(seconds: 30),
            headers: {'Accept': 'application/json'},
          ),
        ) {
    _dio.interceptors.add(
      InterceptorsWrapper(
        onRequest: (options, handler) async {
          if (localMode) {
            try {
              final resp = await _localEngine.handleRequest(options);
              return handler.resolve(resp);
            } on DioException catch (e) {
              return handler.reject(e);
            }
          }
          final token = await _storage.read(key: 'access_token');
          if (token != null && token.isNotEmpty) {
            options.headers['Authorization'] = 'Bearer $token';
            options.headers['X-Akkad-Token'] = token;
          }
          handler.next(options);
        },
        onError: (err, handler) async {
          if (!localMode && err.response?.statusCode == 401 && !err.requestOptions.path.contains('/auth/')) {
            final refreshed = await _tryRefresh();
            if (refreshed) {
              final token = await _storage.read(key: 'access_token');
              err.requestOptions.headers['Authorization'] = 'Bearer $token';
              err.requestOptions.headers['X-Akkad-Token'] = token;
              final retry = await _dio.fetch(err.requestOptions);
              return handler.resolve(retry);
            }
          }
          handler.next(err);
        },
      ),
    );
  }

  String baseUrl;
  bool localMode = kDefaultApiBaseUrl.contains('localhost') || kDefaultApiBaseUrl.contains('127.0.0.1');
  final Dio _dio;
  final FlutterSecureStorage _storage = const FlutterSecureStorage();
  final LocalStandaloneEngine _localEngine = LocalStandaloneEngine();
  final Uuid _uuid = const Uuid();

  Dio get dio => _dio;

  Future<String> loadSavedBaseUrl() async {
    try {
      final savedMode = await _storage.read(key: 'akkad_local_mode');
      final saved = await _storage.read(key: 'custom_api_base_url');
      if (saved != null && saved.trim().isNotEmpty) {
        baseUrl = saved.trim();
        _dio.options.baseUrl = baseUrl;
      }
      if (savedMode == 'remote') {
        localMode = false;
      } else if (savedMode == 'local') {
        localMode = true;
      }
    } catch (_) {
      // keep defaults
    }
    return baseUrl;
  }

  Future<void> setLocalMode(bool enabled) async {
    localMode = enabled;
    try {
      await _storage.write(key: 'akkad_local_mode', value: enabled ? 'local' : 'remote');
    } catch (_) {}
  }

  Future<void> setBaseUrl(String newUrl) async {
    final cleaned = newUrl.trim().replaceAll(RegExp(r'/+$'), '');
    if (cleaned.isEmpty) return;
    baseUrl = cleaned;
    _dio.options.baseUrl = cleaned;
    localMode = false;
    try {
      await _storage.write(key: 'custom_api_base_url', value: cleaned);
      await _storage.write(key: 'akkad_local_mode', value: 'remote');
    } catch (_) {}
  }

  Future<void> saveTokens(String access, String refresh) async {
    await _storage.write(key: 'access_token', value: access);
    await _storage.write(key: 'refresh_token', value: refresh);
  }

  Future<void> clearTokens() async {
    await _storage.delete(key: 'access_token');
    await _storage.delete(key: 'refresh_token');
  }

  Future<String?> readAccessToken() => _storage.read(key: 'access_token');
  Future<String?> readRefreshToken() => _storage.read(key: 'refresh_token');

  String newIdempotencyKey() => _uuid.v4();

  Future<bool> _tryRefresh() async {
    final refresh = await _storage.read(key: 'refresh_token');
    if (refresh == null || refresh.isEmpty) return false;
    try {
      final resp = await Dio(BaseOptions(baseUrl: baseUrl)).post(
        '/auth/refresh',
        data: {'refresh_token': refresh},
      );
      if (resp.statusCode == 200) {
        await saveTokens(resp.data['access_token'], resp.data['refresh_token']);
        return true;
      }
    } catch (_) {
      await clearTokens();
    }
    return false;
  }

  Future<Response<dynamic>> postIdempotent(
    String path, {
    required Map<String, dynamic> data,
    String? idempotencyKey,
  }) {
    final key = idempotencyKey ?? newIdempotencyKey();
    return _dio.post(
      path,
      data: data,
      options: Options(headers: {'Idempotency-Key': key}),
    );
  }
}
