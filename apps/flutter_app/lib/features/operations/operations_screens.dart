import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../../core/network/api_client.dart';
import '../../core/theme/akkad_theme.dart';
import '../../shared/widgets/akkad_widgets.dart';

class ArchiveScreen extends ConsumerWidget {
  const ArchiveScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return FutureBuilder(
      future: ref.read(apiClientProvider).dio.get('/attachments'),
      builder: (_, snap) {
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        final items = List<Map<String, dynamic>>.from(snap.data!.data);
        return ListView.builder(
          padding: const EdgeInsets.all(20),
          itemCount: items.length,
          itemBuilder: (_, i) => Card(
            child: ListTile(
              leading: const Icon(Icons.folder_open, color: AkkadColors.royalBlue),
              title: Text(items[i]['original_filename'].toString()),
              subtitle: Text('${items[i]['program_name']} • ${items[i]['doc_type']}'),
            ),
          ),
        );
      },
    );
  }
}

class UsersScreen extends ConsumerWidget {
  const UsersScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return FutureBuilder(
      future: ref.read(apiClientProvider).dio.get('/users'),
      builder: (_, snap) {
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        final users = List<Map<String, dynamic>>.from(snap.data!.data);
        return ListView.builder(
          padding: const EdgeInsets.all(20),
          itemCount: users.length,
          itemBuilder: (_, i) {
            final u = users[i];
            final roles = List<Map<String, dynamic>>.from(u['roles'] ?? []);
            return Card(
              child: ListTile(
                leading: const CircleAvatar(backgroundColor: AkkadColors.deepNavy, child: Icon(Icons.person, color: Colors.white)),
                title: Text(u['full_name'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text('${u['username']} • ${u['email']} • ${roles.map((r) => r['name_ar']).join(', ')}'),
              ),
            );
          },
        );
      },
    );
  }
}

class NotificationsScreen extends ConsumerWidget {
  const NotificationsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return FutureBuilder(
      future: ref.read(apiClientProvider).dio.get('/notifications'),
      builder: (_, snap) {
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        final items = List<Map<String, dynamic>>.from(snap.data!.data['items'] ?? []);
        return ListView.builder(
          padding: const EdgeInsets.all(20),
          itemCount: items.length,
          itemBuilder: (_, i) => Card(
            child: ListTile(
              leading: Icon(Icons.notifications_active, color: items[i]['severity'] == 'danger' ? AkkadColors.danger : AkkadColors.orange),
              title: Text(items[i]['title'].toString(), style: const TextStyle(fontWeight: FontWeight.w700)),
              subtitle: Text(items[i]['message'].toString()),
            ),
          ),
        );
      },
    );
  }
}

class SettingsScreen extends ConsumerWidget {
  const SettingsScreen({super.key});
  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return FutureBuilder(
      future: ref.read(apiClientProvider).dio.get('/settings'),
      builder: (_, snap) {
        if (!snap.hasData) return const Center(child: CircularProgressIndicator());
        final data = Map<String, dynamic>.from(snap.data!.data);
        final currencies = List<Map<String, dynamic>>.from(data['currencies'] ?? []);
        return ListView(
          padding: const EdgeInsets.all(20),
          children: [
            Card(
              child: Padding(
                padding: const EdgeInsets.all(20),
                child: Row(
                  children: [
                    const AkkadLogo(size: 72, variant: 'header'),
                    const SizedBox(width: 16),
                    const Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text('العقاد – النظام المحاسبي', style: TextStyle(fontSize: 18, fontWeight: FontWeight.w800, color: AkkadColors.deepNavy)),
                          Text('AL AKKAD – ACCOUNTING SYSTEM v1.0.0', style: TextStyle(color: AkkadColors.textMuted)),
                          Text('شركة العقاد للإنتاج الإعلامي والفني', style: TextStyle(color: AkkadColors.royalBlue)),
                        ],
                      ),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            Card(
              child: Column(
                children: [
                  const ListTile(title: Text('العملات المعتمدة', style: TextStyle(fontWeight: FontWeight.w800))),
                  ...currencies.map((c) => ListTile(
                        title: Text('${c['name_ar']} (${c['code']})'),
                        trailing: c['is_base'] == true ? const Chip(label: Text('العملة الأساسية')) : null,
                      )),
                ],
              ),
            ),
          ],
        );
      },
    );
  }
}
