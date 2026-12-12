import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';
import '../models/scheme_models.dart';

class DiscoveryResultsScreen extends StatelessWidget {
  final List<DiscoveryMatch> centralMatches;
  final List<DiscoveryMatch> stateMatches;

  const DiscoveryResultsScreen({
    super.key,
    required this.centralMatches,
    required this.stateMatches,
  });

  Color _statusColor(String status, ColorScheme cs) {
    switch (status) {
      case 'LIKELY_ELIGIBLE':
        return Colors.green.shade700;
      case 'POTENTIALLY_ELIGIBLE':
        return Colors.orange.shade800;
      case 'NOT_ELIGIBLE':
        return cs.error;
      default:
        return Colors.blueGrey.shade700;
    }
  }

  Widget _buildMatchCard(BuildContext context, DiscoveryMatch m) {
    final cs = Theme.of(context).colorScheme;
    final color = _statusColor(m.status, cs);

    return Card(
      margin: const EdgeInsets.only(bottom: 12),
      child: Padding(
        padding: const EdgeInsets.all(14),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Row(
              children: [
                Chip(
                  label: Text(
                    m.classification == 'Central'
                        ? 'Central Govt'
                        : 'State (${m.stateName ?? 'TN'})',
                    style: const TextStyle(fontSize: 12),
                  ),
                ),
                const SizedBox(width: 8),
                Expanded(
                  child: Text(
                    m.statusLabel,
                    style: TextStyle(fontWeight: FontWeight.bold, color: color),
                  ),
                ),
              ],
            ),
            const SizedBox(height: 6),
            Text(
              m.schemeName,
              style: Theme.of(context)
                  .textTheme
                  .titleMedium
                  ?.copyWith(fontWeight: FontWeight.bold),
            ),
            Text(
              '${m.ministry} • ${m.schemeCategory}',
              style: Theme.of(context).textTheme.bodySmall,
            ),
            const SizedBox(height: 8),
            Text('Benefit: ${m.mainBenefit}'),
            if (m.satisfiedConditions.isNotEmpty) ...[
              const SizedBox(height: 8),
              Wrap(
                spacing: 6,
                runSpacing: 4,
                children: m.satisfiedConditions
                    .map((c) => Chip(
                          backgroundColor: Colors.green.shade50,
                          label: Text('✓ $c', style: const TextStyle(fontSize: 11)),
                        ))
                    .toList(),
              ),
            ],
            if (m.missingInformation.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                'Missing info to confirm: ${m.missingInformation.join(', ')}',
                style: TextStyle(fontSize: 12, color: Colors.orange.shade900),
              ),
            ],
            if (m.unmetConditions.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                'Unmet criteria: ${m.unmetConditions.join('; ')}',
                style: TextStyle(fontSize: 12, color: cs.error),
              ),
            ],
            if (m.unknownConditions.isNotEmpty) ...[
              const SizedBox(height: 6),
              Text(
                'Official unknown fields: ${m.unknownConditions.join('; ')}',
                style: Theme.of(context).textTheme.bodySmall,
              ),
            ],
            const SizedBox(height: 8),
            Row(
              mainAxisAlignment: MainAxisAlignment.spaceBetween,
              children: [
                Text(
                  'Verified: ${m.lastVerifiedDate}',
                  style: Theme.of(context).textTheme.bodySmall,
                ),
                if (m.supportingOfficialSource.startsWith('http'))
                  TextButton.icon(
                    onPressed: () => launchUrl(Uri.parse(m.supportingOfficialSource)),
                    icon: const Icon(Icons.open_in_new, size: 16),
                    label: const Text('Official Source'),
                  ),
              ],
            ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Discovery Results')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          Text(
            'Central Government Schemes (${centralMatches.length})',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 8),
          if (centralMatches.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(14),
                child: Text('No Central schemes matched your profile.'),
              ),
            )
          else
            ...centralMatches.map((m) => _buildMatchCard(context, m)),
          const SizedBox(height: 16),
          Text(
            'State Schemes — Tamil Nadu (${stateMatches.length})',
            style: Theme.of(context).textTheme.titleMedium?.copyWith(fontWeight: FontWeight.bold),
          ),
          const SizedBox(height: 8),
          if (stateMatches.isEmpty)
            const Card(
              child: Padding(
                padding: EdgeInsets.all(14),
                child: Text('No State schemes matched your profile.'),
              ),
            )
          else
            ...stateMatches.map((m) => _buildMatchCard(context, m)),
        ],
      ),
    );
  }
}
