import 'package:flutter/material.dart';
import '../models/scheme_models.dart';
import '../services/api_service.dart';
import '../widgets/cinematic_scheme_card.dart';
import '../widgets/shimmer_loader.dart';
import 'scheme_detail_screen.dart';

class ExplorerScreen extends StatefulWidget {
  final String initialClassification;
  final String? initialCategory;
  final bool reducedMotion;

  const ExplorerScreen({
    super.key,
    this.initialClassification = 'All',
    this.initialCategory,
    this.reducedMotion = false,
  });

  @override
  State<ExplorerScreen> createState() => _ExplorerScreenState();
}

class _ExplorerScreenState extends State<ExplorerScreen> {
  final ApiService _api = ApiService();
  final _searchCtrl = TextEditingController();
  late String _classification;
  String? _category;
  bool _loading = true;
  List<SchemeRecord> _schemes = [];
  String? _error;

  @override
  void initState() {
    super.initState();
    _classification = widget.initialClassification;
    _category = widget.initialCategory;
    _load();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final list = await _api.listSchemes(
        classification: _classification,
        category: _category,
        search: _searchCtrl.text.trim(),
      );
      if (mounted) setState(() => _schemes = list);
    } catch (e) {
      if (mounted) setState(() => _error = 'Unable to load schemes: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _searchCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(16, 14, 16, 8),
          child: Column(
            children: [
              TextField(
                controller: _searchCtrl,
                onSubmitted: (_) => _load(),
                decoration: InputDecoration(
                  hintText: 'Search schemes, benefits, or ministries...',
                  prefixIcon: const Icon(Icons.search),
                  suffixIcon: IconButton(
                    icon: const Icon(Icons.arrow_forward),
                    onPressed: _load,
                  ),
                ),
              ),
              const SizedBox(height: 10),
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    for (final cls in ['All', 'Central', 'State'])
                      Padding(
                        padding: const EdgeInsets.only(right: 8),
                        child: ChoiceChip(
                          label: Text(cls == 'State' ? 'Tamil Nadu' : cls),
                          selected: _classification == cls,
                          onSelected: (_) {
                            setState(() => _classification = cls);
                            _load();
                          },
                        ),
                      ),
                    if (_category != null)
                      InputChip(
                        label: Text(_category!),
                        onDeleted: () {
                          setState(() => _category = null);
                          _load();
                        },
                      ),
                  ],
                ),
              ),
            ],
          ),
        ),
        Expanded(
          child: _loading
              ? const ShimmerSchemeList()
              : _error != null
                  ? Center(
                      child: Padding(
                        padding: const EdgeInsets.all(24),
                        child: Column(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            const Icon(Icons.cloud_off, size: 42),
                            const SizedBox(height: 10),
                            Text(_error!, textAlign: TextAlign.center),
                            const SizedBox(height: 12),
                            FilledButton(onPressed: _load, child: const Text('Retry')),
                          ],
                        ),
                      ),
                    )
                  : _schemes.isEmpty
                      ? const Center(child: Text('No schemes matched your filters.'))
                      : RefreshIndicator(
                          onRefresh: _load,
                          child: ListView.builder(
                            padding: const EdgeInsets.all(16),
                            itemCount: _schemes.length,
                            itemBuilder: (context, idx) {
                              final s = _schemes[idx];
                              return CinematicSchemeCard(
                                scheme: s,
                                index: idx,
                                reducedMotion: widget.reducedMotion,
                                onTap: () => Navigator.of(context).push(
                                  MaterialPageRoute(
                                    builder: (_) => SchemeDetailScreen(scheme: s),
                                  ),
                                ),
                              );
                            },
                          ),
                        ),
        ),
      ],
    );
  }
}
