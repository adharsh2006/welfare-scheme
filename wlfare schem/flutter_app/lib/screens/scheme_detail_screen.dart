import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../models/scheme_models.dart';
import '../theme/app_theme.dart';
import '../widgets/category_visuals.dart';

class SchemeDetailScreen extends StatelessWidget {
  final SchemeRecord scheme;

  const SchemeDetailScreen({super.key, required this.scheme});

  @override
  Widget build(BuildContext context) {
    final isCentral = scheme.classification == 'Central';

    return Scaffold(
      body: CustomScrollView(
        slivers: [
          SliverAppBar(
            expandedHeight: 210,
            pinned: true,
            backgroundColor: AppColors.deepNavy,
            flexibleSpace: FlexibleSpaceBar(
              title: Text(
                scheme.schemeShortName ?? scheme.schemeName,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w800),
              ),
              background: Hero(
                tag: 'scheme-hero-${scheme.schemeId}',
                child: Material(
                  color: Colors.transparent,
                  child: Stack(
                    fit: StackFit.expand,
                    children: [
                      CategoryBanner(category: scheme.schemeCategory, height: 210),
                      Container(
                        decoration: BoxDecoration(
                          gradient: LinearGradient(
                            begin: Alignment.topCenter,
                            end: Alignment.bottomCenter,
                            colors: [
                              Colors.black.withValues(alpha: 0.12),
                              Colors.black.withValues(alpha: 0.65),
                            ],
                          ),
                        ),
                      ),
                      Positioned(
                        left: 16,
                        bottom: 52,
                        right: 16,
                        child: Column(
                          crossAxisAlignment: CrossAxisAlignment.start,
                          children: [
                            Chip(
                              label: Text(
                                isCentral
                                    ? 'Central Government'
                                    : '${scheme.stateName ?? 'State'} Government',
                                style: const TextStyle(fontSize: 11.5, fontWeight: FontWeight.w700),
                              ),
                            ),
                            const SizedBox(height: 4),
                            Text(
                              scheme.schemeName,
                              maxLines: 2,
                              overflow: TextOverflow.ellipsis,
                              style: const TextStyle(
                                color: Colors.white,
                                fontSize: 18,
                                fontWeight: FontWeight.w800,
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
          SliverPadding(
            padding: const EdgeInsets.all(16),
            sliver: SliverList(
              delegate: SliverChildListDelegate([
                Text(
                  '${scheme.ministryOrDepartment} • ${scheme.schemeCategory}',
                  style: Theme.of(context).textTheme.bodyMedium,
                ),
                const SizedBox(height: 14),

                // Prominent Benefit Card
                Card(
                  color: AppColors.welfareGreen.withValues(alpha: 0.08),
                  child: Padding(
                    padding: const EdgeInsets.all(16),
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        const Row(
                          children: [
                            Icon(Icons.payments, color: AppColors.welfareDeepGreen),
                            SizedBox(width: 8),
                            Text('Financial & Key Benefits',
                                style: TextStyle(fontWeight: FontWeight.w800, fontSize: 16)),
                          ],
                        ),
                        const SizedBox(height: 8),
                        SelectableText(scheme.financialBenefits,
                            style: Theme.of(context).textTheme.bodyLarge),
                      ],
                    ),
                  ),
                ),

                if (scheme.tamilSummary != null && scheme.tamilSummary!.isNotEmpty) ...[
                  const SizedBox(height: 10),
                  Card(
                    color: AppColors.aiSky.withValues(alpha: 0.08),
                    child: Padding(
                      padding: const EdgeInsets.all(16),
                      child: Column(
                        crossAxisAlignment: CrossAxisAlignment.start,
                        children: [
                          const Text('தமிழ் சுருக்கம்',
                              style: TextStyle(fontWeight: FontWeight.w800, fontSize: 15)),
                          const SizedBox(height: 6),
                          SelectableText(scheme.tamilSummary!,
                              style: Theme.of(context).textTheme.bodyLarge),
                        ],
                      ),
                    ),
                  ),
                ],

                const SizedBox(height: 10),
                Card(
                  child: Column(
                    children: [
                      ExpansionTile(
                        initiallyExpanded: true,
                        leading: const Icon(Icons.checklist_rtl, color: AppColors.royalBlue),
                        title: const Text('Eligibility Criteria',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 14),
                        children: [
                          _InfoRow('Target Beneficiaries', scheme.targetBeneficiaries),
                          _InfoRow('Gender', scheme.genderEligibility),
                          _InfoRow('Age Limit', scheme.ageRequirements),
                          _InfoRow('Income Limit', scheme.incomeRequirements),
                          _InfoRow('Caste / Category', scheme.casteCategoryRequirements),
                          _InfoRow('Education', scheme.educationRequirements),
                          _InfoRow('Occupation', scheme.occupationRequirements),
                          _InfoRow('Location', scheme.ruralUrbanRequirements),
                        ],
                      ),
                      ExpansionTile(
                        leading: const Icon(Icons.folder_copy_outlined, color: AppColors.aiTeal),
                        title: const Text('Required Documents Checklist',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 14),
                        children: scheme.requiredDocuments.isEmpty
                            ? [const Text('Check official portal for document list.')]
                            : scheme.requiredDocuments
                                .map((d) => ListTile(
                                      dense: true,
                                      contentPadding: EdgeInsets.zero,
                                      leading: const Icon(Icons.check_box_outlined,
                                          size: 18, color: AppColors.welfareDeepGreen),
                                      title: SelectableText(d),
                                    ))
                                .toList(),
                      ),
                      ExpansionTile(
                        leading: const Icon(Icons.format_list_numbered, color: AppColors.warmAmber),
                        title: const Text('How to Apply & Timeline',
                            style: TextStyle(fontWeight: FontWeight.w700)),
                        childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 14),
                        children: [
                          _InfoRow('Application Steps', scheme.applicationProcedure),
                          _InfoRow('Deadline', scheme.applicationDeadline),
                          _InfoRow('Last Verified', scheme.lastVerifiedDate),
                        ],
                      ),
                    ],
                  ),
                ),

                const SizedBox(height: 16),
                if (scheme.officialSourceUrl.startsWith('http'))
                  FilledButton.icon(
                    onPressed: () => launchUrl(Uri.parse(scheme.officialSourceUrl)),
                    icon: const Icon(Icons.open_in_new),
                    label: const Text('Open Official Government Portal'),
                  ),
                if (scheme.applicationUrl.startsWith('http') &&
                    scheme.applicationUrl != scheme.officialSourceUrl) ...[
                  const SizedBox(height: 10),
                  OutlinedButton.icon(
                    onPressed: () => launchUrl(Uri.parse(scheme.applicationUrl)),
                    icon: const Icon(Icons.launch),
                    label: const Text('Go to Application Page'),
                  ),
                ],
                const SizedBox(height: 24),
              ]),
            ),
          ),
        ],
      ),
    );
  }
}

class _InfoRow extends StatelessWidget {
  final String label;
  final String value;
  const _InfoRow(this.label, this.value);

  @override
  Widget build(BuildContext context) {
    return Padding(
      padding: const EdgeInsets.only(bottom: 8),
      child: Row(
        crossAxisAlignment: CrossAxisAlignment.start,
        children: [
          SizedBox(
            width: 130,
            child: Text(label,
                style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 13)),
          ),
          Expanded(
            child: SelectableText(value, style: const TextStyle(fontSize: 13.5)),
          ),
        ],
      ),
    );
  }
}
