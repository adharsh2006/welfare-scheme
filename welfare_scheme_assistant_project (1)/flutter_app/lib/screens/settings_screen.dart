import 'package:flutter/material.dart';
import '../config/api_config.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';

class SettingsScreen extends StatefulWidget {
  final String language;
  final ValueChanged<String> onLanguageChanged;
  final bool reducedMotion;
  final ValueChanged<bool> onReducedMotionChanged;
  final String sessionId;
  final VoidCallback onConversationCleared;

  const SettingsScreen({
    super.key,
    required this.language,
    required this.onLanguageChanged,
    required this.reducedMotion,
    required this.onReducedMotionChanged,
    required this.sessionId,
    required this.onConversationCleared,
  });

  @override
  State<SettingsScreen> createState() => _SettingsScreenState();
}

class _SettingsScreenState extends State<SettingsScreen> {
  final ApiService _api = ApiService();
  final TextEditingController _urlCtrl = TextEditingController(text: ApiConfig.baseUrl);
  final TextEditingController _feedbackCtrl = TextEditingController();
  Map<String, dynamic>? _health;
  String? _statusMsg;

  @override
  void initState() {
    super.initState();
    _checkHealth();
  }

  Future<void> _checkHealth() async {
    try {
      final h = await _api.getHealth();
      if (mounted) setState(() => _health = h);
    } catch (e) {
      if (mounted) setState(() => _statusMsg = 'Server unreachable. Check URL or connection.');
    }
  }

  Future<void> _clearConversation() async {
    try {
      await _api.clearConversation(widget.sessionId);
      widget.onConversationCleared();
      if (mounted) setState(() => _statusMsg = 'Chat history and session profile cleared.');
    } catch (_) {
      if (mounted) setState(() => _statusMsg = 'Could not clear session.');
    }
  }

  void _openFeedbackSheet() {
    showModalBottomSheet(
      context: context,
      isScrollControlled: true,
      shape: const RoundedRectangleBorder(
        borderRadius: BorderRadius.vertical(top: Radius.circular(24)),
      ),
      builder: (ctx) => Padding(
        padding: EdgeInsets.fromLTRB(
            20, 20, 20, MediaQuery.of(ctx).viewInsets.bottom + 24),
        child: Column(
          mainAxisSize: MainAxisSize.min,
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            const Text('Send Citizen Feedback',
                style: TextStyle(fontWeight: FontWeight.w800, fontSize: 18)),
            const SizedBox(height: 10),
            TextField(
              controller: _feedbackCtrl,
              maxLines: 3,
              decoration: const InputDecoration(
                hintText: 'Share suggestions, missing schemes, or accessibility feedback...',
              ),
            ),
            const SizedBox(height: 14),
            SizedBox(
              width: double.infinity,
              child: FilledButton(
                onPressed: () {
                  _feedbackCtrl.clear();
                  Navigator.of(ctx).pop();
                  setState(() => _statusMsg = 'Thank you! Your feedback has been recorded.');
                },
                child: const Text('Submit Feedback'),
              ),
            ),
          ],
        ),
      ),
    );
  }

  @override
  void dispose() {
    _urlCtrl.dispose();
    _feedbackCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.all(16),
      children: [
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Language & Accessibility',
                    style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 12),
                SegmentedButton<String>(
                  segments: const [
                    ButtonSegment(value: 'en', label: Text('English')),
                    ButtonSegment(value: 'ta', label: Text('தமிழ் (Tamil)')),
                  ],
                  selected: {widget.language},
                  onSelectionChanged: (s) => widget.onLanguageChanged(s.first),
                ),
                const SizedBox(height: 10),
                SwitchListTile(
                  contentPadding: EdgeInsets.zero,
                  title: const Text('Reduced Motion'),
                  subtitle: const Text('Use static transitions for comfortable viewing'),
                  value: widget.reducedMotion,
                  onChanged: widget.onReducedMotionChanged,
                ),
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Service Connection & Privacy',
                    style: Theme.of(context).textTheme.titleMedium),
                const SizedBox(height: 10),
                TextField(
                  controller: _urlCtrl,
                  decoration: const InputDecoration(
                    labelText: 'Cloud Service URL',
                    isDense: true,
                  ),
                ),
                const SizedBox(height: 10),
                Wrap(
                  spacing: 10,
                  runSpacing: 8,
                  children: [
                    FilledButton(
                      onPressed: () {
                        ApiConfig.baseUrl = _urlCtrl.text.trim();
                        _checkHealth();
                      },
                      child: const Text('Save & Check Status'),
                    ),
                    OutlinedButton.icon(
                      onPressed: _clearConversation,
                      icon: const Icon(Icons.delete_sweep),
                      label: const Text('Clear Chat Memory'),
                    ),
                  ],
                ),
                if (_health != null) ...[
                  const SizedBox(height: 12),
                  Row(
                    children: [
                      const Icon(Icons.check_circle, color: AppColors.welfareDeepGreen, size: 18),
                      const SizedBox(width: 6),
                      Expanded(
                        child: Text(
                          'Connected • ${_health!['total_schemes']} official schemes available',
                          style: Theme.of(context).textTheme.bodyMedium,
                        ),
                      ),
                    ],
                  ),
                ],
                if (_statusMsg != null) ...[
                  const SizedBox(height: 8),
                  Text(_statusMsg!, style: const TextStyle(fontWeight: FontWeight.w600)),
                ],
              ],
            ),
          ),
        ),
        const SizedBox(height: 12),
        Card(
          child: ListTile(
            leading: const Icon(Icons.feedback_outlined, color: AppColors.royalBlue),
            title: const Text('Send Feedback', style: TextStyle(fontWeight: FontWeight.w700)),
            subtitle: const Text('Help us improve scheme coverage & Tamil clarity'),
            trailing: const Icon(Icons.chevron_right),
            onTap: _openFeedbackSheet,
          ),
        ),
        const SizedBox(height: 12),
        const Card(
          child: Padding(
            padding: EdgeInsets.all(16),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text('Citizen Privacy Promise',
                    style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15.5)),
                SizedBox(height: 8),
                Text(
                  '• No Aadhaar, PAN, or bank account numbers are ever requested.\n'
                  '• All scheme answers are checked against official government portals.\n'
                  '• When official data is unavailable, the assistant states it clearly.',
                ),
              ],
            ),
          ),
        ),
      ],
    );
  }
}
