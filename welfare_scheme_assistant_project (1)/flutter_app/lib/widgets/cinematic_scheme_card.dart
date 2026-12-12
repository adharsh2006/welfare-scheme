import 'package:flutter/material.dart';
import '../models/scheme_models.dart';
import '../theme/app_theme.dart';
import 'category_visuals.dart';
import 'glass_card.dart';

class CinematicSchemeCard extends StatelessWidget {
  final SchemeRecord scheme;
  final VoidCallback onTap;
  final int index;
  final bool reducedMotion;

  const CinematicSchemeCard({
    super.key,
    required this.scheme,
    required this.onTap,
    this.index = 0,
    this.reducedMotion = false,
  });

  @override
  Widget build(BuildContext context) {
    final isCentral = scheme.classification == 'Central';
    final spec = CategoryVisuals.forCategory(scheme.schemeCategory);

    return FadeSlideIn(
      index: index,
      reducedMotion: reducedMotion,
      child: ScaleTapCard(
        onTap: onTap,
        reducedMotion: reducedMotion,
        child: Card(
          clipBehavior: Clip.antiAlias,
          margin: const EdgeInsets.only(bottom: 14),
          child: Column(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Hero(
                tag: 'scheme-hero-${scheme.schemeId}',
                child: Material(
                  color: Colors.transparent,
                  child: CategoryBanner(
                    category: scheme.schemeCategory,
                    height: 92,
                    child: Padding(
                      padding: const EdgeInsets.all(14),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                            decoration: BoxDecoration(
                              color: isCentral
                                  ? Colors.white.withValues(alpha: 0.22)
                                  : AppColors.warmAmber.withValues(alpha: 0.9),
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Text(
                              isCentral
                                  ? 'Central Govt'
                                  : '${scheme.stateName ?? 'State'} Govt',
                              style: TextStyle(
                                color: isCentral ? Colors.white : Colors.black87,
                                fontWeight: FontWeight.w700,
                                fontSize: 11.5,
                              ),
                            ),
                          ),
                          const Spacer(),
                          Container(
                            padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                            decoration: BoxDecoration(
                              color: Colors.black.withValues(alpha: 0.28),
                              borderRadius: BorderRadius.circular(20),
                            ),
                            child: Row(
                              mainAxisSize: MainAxisSize.min,
                              children: [
                                Icon(spec.icon, size: 13, color: Colors.white),
                                const SizedBox(width: 5),
                                Text(
                                  spec.label,
                                  style: const TextStyle(
                                    color: Colors.white,
                                    fontSize: 11.5,
                                    fontWeight: FontWeight.w600,
                                  ),
                                ),
                              ],
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ),
              Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      scheme.schemeName,
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    const SizedBox(height: 4),
                    Text(
                      scheme.ministryOrDepartment,
                      style: Theme.of(context).textTheme.bodySmall,
                    ),
                    const SizedBox(height: 10),
                    Container(
                      width: double.infinity,
                      padding: const EdgeInsets.all(10),
                      decoration: BoxDecoration(
                        color: AppColors.welfareGreen.withValues(alpha: 0.08),
                        borderRadius: BorderRadius.circular(12),
                        border: Border.all(
                          color: AppColors.welfareGreen.withValues(alpha: 0.25),
                        ),
                      ),
                      child: Row(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Icon(Icons.payments_outlined,
                              size: 18, color: AppColors.welfareDeepGreen),
                          const SizedBox(width: 8),
                          Expanded(
                            child: Text(
                              scheme.financialBenefits,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                fontSize: 13,
                                fontWeight: FontWeight.w600,
                                color: AppColors.textPrimary,
                              ),
                            ),
                          ),
                        ],
                      ),
                    ),
                    const SizedBox(height: 10),
                    Row(
                      children: [
                        Expanded(
                          child: Text(
                            scheme.targetBeneficiaries,
                            maxLines: 1,
                            overflow: TextOverflow.ellipsis,
                            style: Theme.of(context).textTheme.bodyMedium,
                          ),
                        ),
                        const SizedBox(width: 8),
                        const Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Text(
                              'Explore',
                              style: TextStyle(
                                color: AppColors.royalBlue,
                                fontWeight: FontWeight.w700,
                                fontSize: 13,
                              ),
                            ),
                            SizedBox(width: 4),
                            Icon(Icons.arrow_forward_rounded,
                                size: 16, color: AppColors.royalBlue),
                          ],
                        ),
                      ],
                    ),
                  ],
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
