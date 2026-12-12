import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../models/scheme_models.dart';
import '../theme/app_theme.dart';
import 'glass_card.dart';

/// Citizen-facing progressive answer view.
/// Strictly hides all internal NLI/FAISS/RAG/ACCEPT/REPAIR/ABSTAIN terminology.
class ProgressiveAnswerView extends StatelessWidget {
  final AskResponse response;
  final String language;
  final bool reducedMotion;

  const ProgressiveAnswerView({
    super.key,
    required this.response,
    required this.language,
    this.reducedMotion = false,
  });

  String _cleanText(String raw) {
    return raw.replaceAll(RegExp(r'\s*\[S\d+\]'), '').trim();
  }

  List<String> _extractSectionLines(String text, List<String> prefixes) {
    final lines = text.split('\n').map((e) => e.trim()).where((e) => e.isNotEmpty);
    final out = <String>[];
    for (final line in lines) {
      final low = line.toLowerCase();
      if (prefixes.any((p) => low.startsWith(p))) {
        out.add(_cleanText(line));
      }
    }
    return out;
  }

  @override
  Widget build(BuildContext context) {
    final isTa = language == 'ta';
    final displayText = (isTa && response.answerTa != null && response.answerTa!.isNotEmpty)
        ? response.answerTa!
        : response.answerEn;

    final isVerified = response.decision == 'ACCEPT' || response.decision == 'REPAIR';
    final badgeColor = isVerified ? AppColors.welfareDeepGreen : AppColors.warmAmber;
    final badgeText = isVerified
        ? (isTa ? 'அதிகாரப்பூர்வ ஆதாரத்துடன் சரிபார்க்கப்பட்டது' : 'Verified from Official Portal')
        : (isTa ? 'வரையறுக்கப்பட்ட அதிகாரப்பூர்வ தகவல்' : 'Limited Official Data — Check Portal');

    final benefitLines = _extractSectionLines(
        response.answerEn, ['financial benefits:', 'benefits:', 'subsidy:']);
    final eligibilityLines = _extractSectionLines(
        response.answerEn, ['eligibility:', 'target beneficiaries:', 'gender:', 'age:', 'income:']);
    final docLines = _extractSectionLines(
        response.answerEn, ['required documents:', '- ']);
    final stepLines = _extractSectionLines(
        response.answerEn, ['application procedure:', 'official url:']);

    return Column(
      crossAxisAlignment: CrossAxisAlignment.start,
      children: [
        // Stage 1: Direct Answer + Citizen Trust Badge
        FadeSlideIn(
          index: 0,
          reducedMotion: reducedMotion,
          child: Card(
            child: Padding(
              padding: const EdgeInsets.all(16),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  Row(
                    children: [
                      Container(
                        padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 5),
                        decoration: BoxDecoration(
                          color: badgeColor.withValues(alpha: 0.12),
                          borderRadius: BorderRadius.circular(20),
                        ),
                        child: Row(
                          mainAxisSize: MainAxisSize.min,
                          children: [
                            Icon(
                              isVerified ? Icons.verified_rounded : Icons.info_outline,
                              size: 15,
                              color: badgeColor,
                            ),
                            const SizedBox(width: 6),
                            Text(
                              badgeText,
                              style: TextStyle(
                                color: badgeColor,
                                fontWeight: FontWeight.w700,
                                fontSize: 12,
                              ),
                            ),
                          ],
                        ),
                      ),
                      if (response.usedLiveSource) ...[
                        const SizedBox(width: 8),
                        const Chip(
                          label: Text('Live Official Check', style: TextStyle(fontSize: 11)),
                          visualDensity: VisualDensity.compact,
                        ),
                      ],
                    ],
                  ),
                  const SizedBox(height: 12),
                  SelectableText(
                    _cleanText(displayText),
                    style: Theme.of(context).textTheme.bodyLarge,
                  ),
                ],
              ),
            ),
          ),
        ),

        // Stage 2: Prominent Benefits Card
        if (benefitLines.isNotEmpty)
          FadeSlideIn(
            index: 1,
            reducedMotion: reducedMotion,
            child: Card(
              color: AppColors.welfareGreen.withValues(alpha: 0.08),
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Row(
                      children: [
                        Icon(Icons.payments, color: AppColors.welfareDeepGreen, size: 18),
                        SizedBox(width: 8),
                        Text('Key Benefits',
                            style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14.5)),
                      ],
                    ),
                    const SizedBox(height: 6),
                    ...benefitLines.map((b) => Padding(
                          padding: const EdgeInsets.only(bottom: 4),
                          child: SelectableText(b, style: const TextStyle(fontSize: 13.5)),
                        )),
                  ],
                ),
              ),
            ),
          ),

        // Stage 3: Expandable Eligibility, Documents Checklist & Application Steps
        if (eligibilityLines.isNotEmpty || docLines.isNotEmpty || stepLines.isNotEmpty)
          FadeSlideIn(
            index: 2,
            reducedMotion: reducedMotion,
            child: Card(
              child: Column(
                children: [
                  if (eligibilityLines.isNotEmpty)
                    ExpansionTile(
                      leading: const Icon(Icons.checklist_rtl, color: AppColors.royalBlue),
                      title: const Text('Eligibility Conditions',
                          style: TextStyle(fontWeight: FontWeight.w700)),
                      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                      children: eligibilityLines
                          .map((e) => ListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                leading: const Icon(Icons.check_circle_outline,
                                    size: 18, color: AppColors.welfareDeepGreen),
                                title: SelectableText(e, style: const TextStyle(fontSize: 13.5)),
                              ))
                          .toList(),
                    ),
                  if (docLines.isNotEmpty)
                    ExpansionTile(
                      leading: const Icon(Icons.folder_copy_outlined, color: AppColors.aiTeal),
                      title: const Text('Required Documents Checklist',
                          style: TextStyle(fontWeight: FontWeight.w700)),
                      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                      children: docLines
                          .map((d) => ListTile(
                                dense: true,
                                contentPadding: EdgeInsets.zero,
                                leading: const Icon(Icons.description_outlined,
                                    size: 18, color: AppColors.royalBlue),
                                title: SelectableText(d.replaceFirst('- ', ''),
                                    style: const TextStyle(fontSize: 13.5)),
                              ))
                          .toList(),
                    ),
                  if (stepLines.isNotEmpty)
                    ExpansionTile(
                      leading: const Icon(Icons.format_list_numbered, color: AppColors.warmAmber),
                      title: const Text('How to Apply',
                          style: TextStyle(fontWeight: FontWeight.w700)),
                      childrenPadding: const EdgeInsets.fromLTRB(16, 0, 16, 12),
                      children: stepLines.asMap().entries.map((entry) {
                        return ListTile(
                          dense: true,
                          contentPadding: EdgeInsets.zero,
                          leading: CircleAvatar(
                            radius: 12,
                            backgroundColor: AppColors.royalBlue,
                            child: Text('${entry.key + 1}',
                                style: const TextStyle(color: Colors.white, fontSize: 11)),
                          ),
                          title: SelectableText(entry.value,
                              style: const TextStyle(fontSize: 13.5)),
                        );
                      }).toList(),
                    ),
                ],
              ),
            ),
          ),

        // Stage 4: Official Source References
        if (response.sources.isNotEmpty)
          FadeSlideIn(
            index: 3,
            reducedMotion: reducedMotion,
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Official Government Sources',
                        style: TextStyle(fontWeight: FontWeight.bold, fontSize: 14)),
                    const SizedBox(height: 8),
                    ...response.sources.map((s) {
                      final url = (s['official_source_url'] ?? '').toString();
                      return ListTile(
                        dense: true,
                        contentPadding: EdgeInsets.zero,
                        leading: const Icon(Icons.account_balance, color: AppColors.royalBlue, size: 18),
                        title: Text(s['scheme_name'] ?? '',
                            style: const TextStyle(fontWeight: FontWeight.w600, fontSize: 13.5)),
                        subtitle: Text('${s['classification']} • Verified ${s['last_verified_date']}',
                            style: const TextStyle(fontSize: 12)),
                        trailing: url.startsWith('http')
                            ? IconButton(
                                icon: const Icon(Icons.open_in_new, size: 18),
                                tooltip: 'Open Official Portal',
                                onPressed: () => launchUrl(Uri.parse(url)),
                              )
                            : null,
                      );
                    }),
                  ],
                ),
              ),
            ),
          ),
      ],
    );
  }
}
