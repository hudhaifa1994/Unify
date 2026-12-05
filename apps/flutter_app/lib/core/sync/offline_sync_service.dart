import 'dart:convert';
import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:uuid/uuid.dart';
import '../network/api_client.dart';

/// Represents a locally queued financial request while offline.
/// NEVER shown as approved or disbursed until confirmed by the central server (Section 10).
class PendingSyncOperation {
  PendingSyncOperation({
    required this.id,
    required this.idempotencyKey,
    required this.endpoint,
    required this.titleAr,
    required this.payload,
    required this.createdAt,
    this.status = 'pending_sync', // pending_sync | syncing | conflict | failed
    this.errorMessage,
  });

  final String id;
  final String idempotencyKey;
  final String endpoint;
  final String titleAr;
  final Map<String, dynamic> payload;
  final String createdAt;
  String status;
  String? errorMessage;

  Map<String, dynamic> toJson() => {
        'id': id,
        'idempotency_key': idempotencyKey,
        'endpoint': endpoint,
        'title_ar': titleAr,
        'payload': payload,
        'created_at': createdAt,
        'status': status,
        'error_message': errorMessage,
      };

  factory PendingSyncOperation.fromJson(Map<String, dynamic> json) => PendingSyncOperation(
        id: json['id'] as String,
        idempotencyKey: json['idempotency_key'] as String,
        endpoint: json['endpoint'] as String,
        titleAr: json['title_ar'] as String,
        payload: Map<String, dynamic>.from(json['payload'] as Map),
        createdAt: json['created_at'] as String,
        status: (json['status'] as String?) ?? 'pending_sync',
        errorMessage: json['error_message'] as String?,
      );
}

class SyncState {
  const SyncState({this.queue = const [], this.isSyncing = false, this.lastSyncedAt});
  final List<PendingSyncOperation> queue;
  final bool isSyncing;
  final String? lastSyncedAt;
}

class OfflineSyncNotifier extends StateNotifier<SyncState> {
  OfflineSyncNotifier(this._api) : super(const SyncState()) {
    loadQueue();
  }

  static const _queueKey = 'akkad_offline_sync_queue_v1';
  static const _cachePrefix = 'akkad_read_cache_';
  final AkkadApiClient _api;
  final Uuid _uuid = const Uuid();

  Future<void> loadQueue() async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString(_queueKey);
    if (raw == null) return;
    final list = (jsonDecode(raw) as List).map((e) => PendingSyncOperation.fromJson(Map<String, dynamic>.from(e))).toList();
    state = SyncState(queue: list, lastSyncedAt: state.lastSyncedAt);
  }

  Future<void> _persist(List<PendingSyncOperation> items) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString(_queueKey, jsonEncode(items.map((e) => e.toJson()).toList()));
  }

  /// Cache read-only authorized data for offline viewing.
  Future<void> cacheReadData(String key, dynamic data) async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setString('$_cachePrefix$key', jsonEncode(data));
  }

  Future<dynamic> readCachedData(String key) async {
    final prefs = await SharedPreferences.getInstance();
    final raw = prefs.getString('$_cachePrefix$key');
    return raw != null ? jsonDecode(raw) : null;
  }

  /// Enqueue a financial operation with a deterministic Idempotency-Key so retries NEVER duplicate transactions.
  Future<PendingSyncOperation> enqueue({
    required String endpoint,
    required String titleAr,
    required Map<String, dynamic> payload,
  }) async {
    final op = PendingSyncOperation(
      id: _uuid.v4(),
      idempotencyKey: _uuid.v4(),
      endpoint: endpoint,
      titleAr: titleAr,
      payload: payload,
      createdAt: DateTime.now().toIso8601String(),
    );
    final updated = [...state.queue, op];
    await _persist(updated);
    state = SyncState(queue: updated, isSyncing: state.isSyncing, lastSyncedAt: state.lastSyncedAt);
    return op;
  }

  /// Flush pending operations sequentially against central API using Idempotency-Key & conflict detection.
  Future<int> syncNow() async {
    if (state.isSyncing || state.queue.isEmpty) return 0;
    state = SyncState(queue: state.queue, isSyncing: true, lastSyncedAt: state.lastSyncedAt);

    final remaining = <PendingSyncOperation>[];
    int syncedCount = 0;

    for (final op in state.queue) {
      try {
        op.status = 'syncing';
        await _api.postIdempotent(op.endpoint, data: op.payload, idempotencyKey: op.idempotencyKey);
        syncedCount++;
      } on DioException catch (e) {
        final code = e.response?.statusCode;
        if (code == 409 || code == 400 || code == 403) {
          op.status = 'conflict';
          op.errorMessage = e.response?.data is Map ? (e.response?.data['detail']?.toString() ?? 'تعارض مع الخادم') : 'تعارض مع الخادم';
        } else {
          op.status = 'pending_sync';
          op.errorMessage = 'تعذر الاتصال بالخادم — ستُعاد المحاولة تلقائياً';
        }
        remaining.add(op);
      } catch (e) {
        op.status = 'failed';
        op.errorMessage = e.toString();
        remaining.add(op);
      }
    }

    await _persist(remaining);
    state = SyncState(
      queue: remaining,
      isSyncing: false,
      lastSyncedAt: DateTime.now().toIso8601String(),
    );
    return syncedCount;
  }
}

final offlineSyncProvider = StateNotifierProvider<OfflineSyncNotifier, SyncState>((ref) {
  return OfflineSyncNotifier(ref.watch(apiClientProvider));
});
