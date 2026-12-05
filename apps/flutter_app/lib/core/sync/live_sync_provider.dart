import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../auth/auth_provider.dart';
import '../network/api_client.dart';

class LiveSyncState {
  const LiveSyncState({
    this.isRemote = false,
    this.online = false,
    this.syncVersion = '',
    this.usersCount = 0,
    this.programsCount = 0,
    this.unreadNotifications = 0,
    this.linkCode = '',
    this.lanLinkCodes = const [],
    this.lastCheckedAt,
  });

  final bool isRemote;
  final bool online;
  final String syncVersion;
  final int usersCount;
  final int programsCount;
  final int unreadNotifications;
  final String linkCode;
  final List<Map<String, dynamic>> lanLinkCodes;
  final DateTime? lastCheckedAt;
}

/// Real-time background heartbeat that keeps all linked devices synchronized with
/// the central server (new accounts, programs, expenses, debts, and sync notifications).
class LiveSyncNotifier extends StateNotifier<LiveSyncState> {
  LiveSyncNotifier(this._api, this._isAuthenticated) : super(const LiveSyncState()) {
    if (_isAuthenticated) {
      refreshNow();
      _timer = Timer.periodic(const Duration(seconds: 15), (_) => refreshNow());
    }
  }

  final AkkadApiClient _api;
  final bool _isAuthenticated;
  Timer? _timer;

  Future<void> refreshNow() async {
    if (!_isAuthenticated) return;
    if (_api.localMode) {
      state = LiveSyncState(
        isRemote: false,
        online: false,
        lastCheckedAt: DateTime.now(),
      );
      return;
    }
    try {
      final resp = await _api.dio.get('/sync/status');
      final data = Map<String, dynamic>.from(resp.data as Map);
      final counts = Map<String, dynamic>.from((data['counts'] as Map?) ?? const {});
      state = LiveSyncState(
        isRemote: true,
        online: true,
        syncVersion: data['sync_version']?.toString() ?? '',
        usersCount: int.tryParse(counts['users']?.toString() ?? '0') ?? 0,
        programsCount: int.tryParse(counts['programs']?.toString() ?? '0') ?? 0,
        unreadNotifications: int.tryParse(data['unread_notifications']?.toString() ?? '0') ?? 0,
        linkCode: data['link_code']?.toString() ?? AkkadApiClient.encodeLinkCode(_api.baseUrl),
        lanLinkCodes: List<Map<String, dynamic>>.from(data['lan_link_codes'] ?? const []),
        lastCheckedAt: DateTime.now(),
      );
    } catch (_) {
      state = LiveSyncState(
        isRemote: true,
        online: false,
        linkCode: AkkadApiClient.encodeLinkCode(_api.baseUrl),
        lastCheckedAt: DateTime.now(),
      );
    }
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }
}

final liveSyncProvider = StateNotifierProvider<LiveSyncNotifier, LiveSyncState>((ref) {
  final api = ref.watch(apiClientProvider);
  final auth = ref.watch(authProvider);
  return LiveSyncNotifier(api, auth.isAuthenticated);
});
