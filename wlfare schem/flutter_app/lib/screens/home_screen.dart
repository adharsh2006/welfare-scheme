import 'package:flutter/material.dart';
import '../models/scheme_models.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/ai_assistant_orb.dart';
import '../widgets/category_visuals.dart';
import '../widgets/cinematic_scheme_card.dart';
import '../widgets/glass_card.dart';
import '../widgets/shimmer_loader.dart';
import 'scheme_detail_screen.dart';

class HomeScreen extends StatefulWidget {
  final String language;
  final ValueChanged<String> onLanguageChanged;
  final VoidCallback onGoToAsk;
  final VoidCallback onGoToDiscover;
  final ValueChanged<String> onExploreFiltered;
  final ValueChanged<String> onExploreCategory;
  final bool reducedMotion;

  const HomeScreen({
    super.key,
    required this.language,
    required this.onLanguageChanged,
    required this.onGoToAsk,
    required this.onGoToDiscover,
    required this.onExploreFiltered,
    required this.onExploreCategory,
    this.reducedMotion = false,
  });

  @override
  State<HomeScreen> createState() => _HomeScreenState();
}

class _HomeScreenState extends State<HomeScreen> {
  final ApiService _api = ApiService();
  Map<String, dynamic>? _stats;
  List<SchemeRecord> _featured = [];
  bool _loading = true;
  String? _error;

  static const List<String> _categories = [
    'Agriculture and farmers',
    'Education and scholarships',
    'Healthcare and health insurance',
    'Women and child welfare',
    'Housing',
    'Food security',
    'Employment and skill development',
    'Entrepreneurship and MSMEs',
  ];

  @override
  void initState() {
    super.initState();
    _loadData();
  }

  Future<void> _loadData() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final results = await Future.wait([
        _api.getStats(),
        _api.listSchemes(),
      ]);
      if (mounted) {
        setState(() {
          _stats = results[0] as Map<String, dynamic>;
          _featured = (results[1] as List<SchemeRecord>).take(4).toList();
          _loading = false;
        });
      }
    } catch (e) {
      if (mounted) {
        setState(() {
          _error = e.toString();
          _loading = false;
        });
      }
    }
  }

  @override
  Widget build(BuildContext context) {
    final isTa = widget.language == 'ta';

    return RefreshIndicator(
      onRefresh: _loadData,
      child: ListView(
        padding: EdgeInsets.zero,
        children: [
          // Cinematic Animated Hero Section
          Container(
            padding: const EdgeInsets.fromLTRB(20, 20, 20, 26),
            decoration: const BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  AppColors.deepNavy,
                  AppColors.midnightBlue,
                  AppColors.royalBlue,
                ],
              ),
              borderRadius: BorderRadius.vertical(bottom: Radius.circular(28)),
            ),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Row(
                  children: [
                    Expanded(
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Text(
                            isTa ? 'வணக்கம்!' : 'Welcome, Citizen',
                            style: TextStyle(
                              color: AppColors.aiCyan.withValues(alpha: 0.95),
                              fontWeight: FontWeight.w700,
                              fontSize: 13.5,
                            ),
                          ),
                          const SizedBox(height: 4),
                          Text(
                            isTa
                                ? 'அரசு நலத்திட்ட AI உதவியாளர்'
                                : 'Welfare Scheme AI Assistant',
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 23,
                              fontWeight: FontWeight.w800,
                              height: 1.2,
                            ),
                          ),
                        ],
                      ),
                    ),
                    SegmentedButton<String>(
                      style: ButtonStyle(
                        backgroundColor: WidgetStateProperty.resolveWith((states) {
                          if (states.contains(WidgetState.selected)) {
                            return AppColors.aiCyan;
                          }
                          return Colors.white.withValues(alpha: 0.12);
                        }),
                        foregroundColor: WidgetStateProperty.resolveWith((states) {
                          if (states.contains(WidgetState.selected)) {
                            return AppColors.deepNavy;
                          }
                          return Colors.white;
                        }),
                      ),
                      segments: const [
                        ButtonSegment(value: 'en', label: Text('EN')),
                        ButtonSegment(value: 'ta', label: Text('தமிழ்')),
                      ],
                      selected: {widget.language},
                      onSelectionChanged: (s) => widget.onLanguageChanged(s.first),
                    ),
                  ],
                ),
                const SizedBox(height: 18),
                // Signature AI Assistant Entry Card
                ScaleTapCard(
                  onTap: widget.onGoToAsk,
                  reducedMotion: widget.reducedMotion,
                  child: GlassCard(
                    padding: const EdgeInsets.all(16),
                    child: Row(
                      children: [
                        AiAssistantOrb(
                          state: AiOrbState.idle,
                          size: 64,
                          reducedMotion: widget.reducedMotion,
                        ),
                        const SizedBox(width: 14),
                        Expanded(
                          child: Column(
                            crossAxisAlignment: CrossAxisAlignment.start,
                            children: [
                              Text(
                                isTa ? 'AI உதவியாளரிடம் கேளுங்கள்' : 'Ask the AI Assistant',
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontWeight: FontWeight.w800,
                                  fontSize: 16,
                                ),
                              ),
                              const SizedBox(height: 4),
                              Text(
                                isTa
                                    ? 'குரல் அல்லது உரையில் தமிழ் / ஆங்கிலத்தில் கேளுங்கள்'
                                    : 'Voice or text • Instant official answers',
                                style: TextStyle(
                                  color: Colors.white.withValues(alpha: 0.8),
                                  fontSize: 12.5,
                                ),
                              ),
                            ],
                          ),
                        ),
                        const Icon(Icons.arrow_forward_ios_rounded,
                            color: AppColors.aiCyan, size: 18),
                      ],
                    ),
                  ),
                ),
                const SizedBox(height: 14),
                Row(
                  children: [
                    Expanded(
                      child: FilledButton.icon(
                        style: FilledButton.styleFrom(
                          backgroundColor: AppColors.welfareGreen,
                          foregroundColor: Colors.white,
                        ),
                        onPressed: widget.onGoToDiscover,
                        icon: const Icon(Icons.explore),
                        label: Text(isTa ? 'தகுதி கண்டறி' : 'Discover Schemes'),
                      ),
                    ),
                    const SizedBox(width: 10),
                    Expanded(
                      child: OutlinedButton.icon(
                        style: OutlinedButton.styleFrom(
                          foregroundColor: Colors.white,
                          side: BorderSide(color: Colors.white.withValues(alpha: 0.45)),
                        ),
                        onPressed: () => widget.onExploreFiltered('All'),
                        icon: const Icon(Icons.grid_view_rounded),
                        label: Text(isTa ? 'அனைத்து திட்டங்கள்' : 'Explore All'),
                      ),
                    ),
                  ],
                ),
              ],
            ),
          ),

          Padding(
            padding: const EdgeInsets.all(18),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                if (_stats != null)
                  FadeSlideIn(
                    index: 0,
                    reducedMotion: widget.reducedMotion,
                    child: Row(
                      children: [
                        _MetricPill(
                          label: 'Verified Schemes',
                          value: '${_stats!['total_schemes']}',
                          color: AppColors.royalBlue,
                        ),
                        const SizedBox(width: 10),
                        _MetricPill(
                          label: 'Central Govt',
                          value: '${_stats!['central_schemes']}',
                          color: AppColors.aiTeal,
                        ),
                        const SizedBox(width: 10),
                        _MetricPill(
                          label: 'Tamil Nadu',
                          value: '${_stats!['state_schemes']}',
                          color: AppColors.welfareDeepGreen,
                        ),
                      ],
                    ),
                  ),

                const SizedBox(height: 22),
                Text(
                  isTa ? 'திட்டப் பிரிவுகள்' : 'Browse by Category',
                  style: Theme.of(context).textTheme.titleLarge,
                ),
                const SizedBox(height: 12),
                GridView.builder(
                  shrinkWrap: true,
                  physics: const NeverScrollableScrollPhysics(),
                  itemCount: _categories.length,
                  gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                    crossAxisCount: 2,
                    mainAxisSpacing: 10,
                    crossAxisSpacing: 10,
                    childAspectRatio: 2.35,
                  ),
                  itemBuilder: (context, idx) {
                    final cat = _categories[idx];
                    final spec = CategoryVisuals.forCategory(cat);
                    return ScaleTapCard(
                      reducedMotion: widget.reducedMotion,
                      onTap: () => widget.onExploreCategory(cat),
                      child: Container(
                        padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 10),
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            colors: [spec.startColor, spec.endColor],
                          ),
                          borderRadius: BorderRadius.circular(16),
                        ),
                        child: Row(
                          children: [
                            Icon(spec.icon, color: Colors.white, size: 22),
                            const SizedBox(width: 10),
                            Expanded(
                              child: Text(
                                spec.label,
                                maxLines: 2,
                                overflow: TextOverflow.ellipsis,
                                style: const TextStyle(
                                  color: Colors.white,
                                  fontWeight: FontWeight.w700,
                                  fontSize: 13,
                                ),
                              ),
                            ),
                          ],
                        ),
                      ),
                    );
                  },
                ),

                const SizedBox(height: 22),
                Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Text(
                      isTa ? 'முக்கிய திட்டங்கள்' : 'Featured & Updated Schemes',
                      style: Theme.of(context).textTheme.titleLarge,
                    ),
                    TextButton(
                      onPressed: () => widget.onExploreFiltered('All'),
                      child: const Text('See All'),
                    ),
                  ],
                ),
                const SizedBox(height: 8),

                if (_loading)
                  const Column(
                    children: [
                      ShimmerBox(height: 165),
                      SizedBox(height: 12),
                      ShimmerBox(height: 165),
                    ],
                  )
                else if (_error != null)
                  Card(
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('Could not reach the cloud server',
                              style: TextStyle(fontWeight: FontWeight.bold)),
                          const SizedBox(height: 6),
                          Text('Pull down to refresh or verify backend URL in Settings.',
                              style: Theme.of(context).textTheme.bodyMedium),
                        ],
                      ),
                    ),
                  )
                else
                  ..._featured.asMap().entries.map(
                        (e) => CinematicSchemeCard(
                          scheme: e.value,
                          index: e.key,
                          reducedMotion: widget.reducedMotion,
                          onTap: () => Navigator.of(context).push(
                            MaterialPageRoute(
                              builder: (_) => SchemeDetailScreen(scheme: e.value),
                            ),
                          ),
                        ),
                      ),
              ],
            ),
          ),
        ],
      ),
    );
  }
}

class _MetricPill extends StatelessWidget {
  final String label;
  final String value;
  final Color color;

  const _MetricPill({
    required this.label,
    required this.value,
    required this.color,
  });

  @override
  Widget build(BuildContext context) {
    return Expanded(
      child: Container(
        padding: const EdgeInsets.symmetric(vertical: 12, horizontal: 10),
        decoration: BoxDecoration(
          color: Colors.white,
          borderRadius: BorderRadius.circular(16),
          border: Border.all(color: color.withValues(alpha: 0.2)),
        ),
        child: Column(
          children: [
            Text(
              value,
              style: TextStyle(
                fontSize: 20,
                fontWeight: FontWeight.w800,
                color: color,
              ),
            ),
            const SizedBox(height: 2),
            Text(
              label,
              textAlign: TextAlign.center,
              style: const TextStyle(fontSize: 11.5, color: AppColors.textSecondary),
            ),
          ],
        ),
      ),
    );
  }
}
