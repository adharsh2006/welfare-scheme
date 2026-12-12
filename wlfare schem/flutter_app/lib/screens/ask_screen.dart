import 'package:flutter/material.dart';
import '../models/scheme_models.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/ai_assistant_orb.dart';
import '../widgets/glass_card.dart';
import '../widgets/progressive_answer_view.dart';

class AskScreen extends StatefulWidget {
  final String language;
  final ValueChanged<String> onLanguageChanged;
  final String sessionId;
  final bool reducedMotion;

  const AskScreen({
    super.key,
    required this.language,
    required this.onLanguageChanged,
    required this.sessionId,
    this.reducedMotion = false,
  });

  @override
  State<AskScreen> createState() => _AskScreenState();
}

class _AskScreenState extends State<AskScreen> {
  final ApiService _api = ApiService();
  final TextEditingController _controller = TextEditingController();
  final ScrollController _scrollCtrl = ScrollController();

  String? _classFilter;
  AiOrbState _orbState = AiOrbState.idle;
  bool _voiceListening = false;
  final List<Map<String, dynamic>> _messages = [];
  String? _errorMsg;

  static const List<String> _enSuggestions = [
    'What is the PM-KISAN annual benefit for farmers?',
    'Am I eligible for Pudhumai Penn scholarship in Tamil Nadu?',
    'How much rice and wheat is given under NFSA?',
    'What are the benefits under MGNREGA?',
  ];

  static const List<String> _taSuggestions = [
    'விவசாயிகளுக்கான PM-KISAN உதவித்தொகை எவ்வளவு?',
    'புதுமைப் பெண் திட்டம் தகுதி மற்றும் நன்மைகள் என்ன?',
    'தமிழ்நாடு முதலமைச்சர் மருத்துவக் காப்பீடு வருமான வரம்பு என்ன?',
  ];

  Future<void> _submit([String? presetQuery]) async {
    final q = (presetQuery ?? _controller.text).trim();
    if (q.isEmpty) return;

    if (presetQuery == null) _controller.clear();
    setState(() {
      _messages.add({'role': 'user', 'text': q});
      _orbState = AiOrbState.processing;
      _voiceListening = false;
      _errorMsg = null;
    });

    try {
      final res = await _api.askQuestion(
        query: q,
        targetLanguage: widget.language,
        classificationFilter: _classFilter,
        sessionId: widget.sessionId,
      );
      if (!mounted) return;
      setState(() {
        _orbState = AiOrbState.responding;
        _messages.add({'role': 'assistant', 'response': res});
      });
      Future.delayed(const Duration(milliseconds: 120), () {
        if (_scrollCtrl.hasClients) {
          _scrollCtrl.animateTo(
            _scrollCtrl.position.maxScrollExtent,
            duration: const Duration(milliseconds: 350),
            curve: Curves.easeOutCubic,
          );
        }
      });
    } catch (e) {
      if (!mounted) return;
      setState(() {
        _orbState = AiOrbState.error;
        _errorMsg = 'Unable to connect right now. Please check your internet or Settings.';
      });
    }
  }

  void _toggleVoiceAssistant() {
    setState(() {
      _voiceListening = !_voiceListening;
      _orbState = _voiceListening ? AiOrbState.listening : AiOrbState.idle;
    });
  }

  @override
  void dispose() {
    _controller.dispose();
    _scrollCtrl.dispose();
    super.dispose();
  }

  String _orbStatusLabel(bool isTa) {
    switch (_orbState) {
      case AiOrbState.listening:
        return isTa ? 'கேட்டுக்கொண்டிருக்கிறேன்...' : 'Listening for your question...';
      case AiOrbState.processing:
        return isTa ? 'அதிகாரப்பூர்வ ஆதாரங்களைச் சரிபார்க்கிறேன்...' : 'Checking official government sources...';
      case AiOrbState.responding:
        return isTa ? 'சரிபார்க்கப்பட்ட பதில் தயார்' : 'Verified response ready';
      case AiOrbState.error:
        return isTa ? 'இணைப்பு கிடைக்கவில்லை' : 'Connection unavailable';
      case AiOrbState.idle:
        return isTa ? 'நலத்திட்டங்கள் பற்றி கேளுங்கள்' : 'Ready to help with welfare schemes';
    }
  }

  @override
  Widget build(BuildContext context) {
    final isTa = widget.language == 'ta';
    final suggestions = isTa ? _taSuggestions : _enSuggestions;

    return Column(
      children: [
        // Signature AI Orb Stage
        Container(
          width: double.infinity,
          padding: const EdgeInsets.fromLTRB(16, 14, 16, 16),
          decoration: const BoxDecoration(
            gradient: LinearGradient(
              begin: Alignment.topLeft,
              end: Alignment.bottomRight,
              colors: [AppColors.deepNavy, AppColors.midnightBlue],
            ),
            borderRadius: BorderRadius.vertical(bottom: Radius.circular(24)),
          ),
          child: Column(
            children: [
              Row(
                children: [
                  AiAssistantOrb(
                    state: _orbState,
                    size: 62,
                    reducedMotion: widget.reducedMotion,
                  ),
                  const SizedBox(width: 12),
                  Expanded(
                    child: Column(
                      crossAxisAlignment: CrossAxisAlignment.start,
                      children: [
                        Text(
                          isTa ? 'குடிமக்கள் AI உதவியாளர்' : 'Citizen AI Assistant',
                          style: const TextStyle(
                            color: Colors.white,
                            fontWeight: FontWeight.w800,
                            fontSize: 16,
                          ),
                        ),
                        const SizedBox(height: 3),
                        Text(
                          _orbStatusLabel(isTa),
                          style: TextStyle(
                            color: AppColors.aiCyan.withValues(alpha: 0.92),
                            fontSize: 12.5,
                            fontWeight: FontWeight.w500,
                          ),
                        ),
                      ],
                    ),
                  ),
                  SegmentedButton<String>(
                    style: ButtonStyle(
                      backgroundColor: WidgetStateProperty.resolveWith((s) =>
                          s.contains(WidgetState.selected)
                              ? AppColors.aiCyan
                              : Colors.white12),
                      foregroundColor: WidgetStateProperty.resolveWith((s) =>
                          s.contains(WidgetState.selected)
                              ? AppColors.deepNavy
                              : Colors.white),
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
              if (_voiceListening) ...[
                const SizedBox(height: 12),
                const AudioWaveformBar(active: true),
                const SizedBox(height: 8),
                Wrap(
                  spacing: 8,
                  children: [
                    ActionChip(
                      label: const Text('Tap to simulate: "PM-KISAN eligibility"'),
                      onPressed: () => _submit('PM-KISAN eligibility and benefits'),
                    ),
                    ActionChip(
                      label: const Text('Stop Voice'),
                      onPressed: _toggleVoiceAssistant,
                    ),
                  ],
                ),
              ],
            ],
          ),
        ),

        // Conversation Feed
        Expanded(
          child: ListView(
            controller: _scrollCtrl,
            padding: const EdgeInsets.all(16),
            children: [
              // Scope Filter Chips
              SingleChildScrollView(
                scrollDirection: Axis.horizontal,
                child: Row(
                  children: [
                    ChoiceChip(
                      label: const Text('All (Central First)'),
                      selected: _classFilter == null,
                      onSelected: (_) => setState(() => _classFilter = null),
                    ),
                    const SizedBox(width: 8),
                    ChoiceChip(
                      label: const Text('Central Govt'),
                      selected: _classFilter == 'Central',
                      onSelected: (_) => setState(() => _classFilter = 'Central'),
                    ),
                    const SizedBox(width: 8),
                    ChoiceChip(
                      label: const Text('Tamil Nadu'),
                      selected: _classFilter == 'State',
                      onSelected: (_) => setState(() => _classFilter = 'State'),
                    ),
                  ],
                ),
              ),
              const SizedBox(height: 14),

              if (_messages.isEmpty) ...[
                Text(
                  isTa ? 'பரிந்துரைக்கப்பட்ட கேள்விகள்' : 'Suggested Questions',
                  style: Theme.of(context).textTheme.titleMedium,
                ),
                const SizedBox(height: 10),
                ...suggestions.asMap().entries.map(
                      (e) => FadeSlideIn(
                        index: e.key,
                        reducedMotion: widget.reducedMotion,
                        child: Padding(
                          padding: const EdgeInsets.only(bottom: 8),
                          child: ScaleTapCard(
                            onTap: () => _submit(e.value),
                            reducedMotion: widget.reducedMotion,
                            child: Card(
                              child: ListTile(
                                leading: const Icon(Icons.auto_awesome, color: AppColors.aiSky),
                                title: Text(e.value, style: const TextStyle(fontSize: 14)),
                                trailing: const Icon(Icons.arrow_forward_ios, size: 15),
                              ),
                            ),
                          ),
                        ),
                      ),
                    ),
              ],

              ..._messages.map((msg) {
                if (msg['role'] == 'user') {
                  return Align(
                    alignment: Alignment.centerRight,
                    child: Container(
                      margin: const EdgeInsets.only(bottom: 12, left: 40),
                      padding: const EdgeInsets.symmetric(horizontal: 16, vertical: 12),
                      decoration: BoxDecoration(
                        gradient: const LinearGradient(
                          colors: [AppColors.royalBlue, AppColors.midnightBlue],
                        ),
                        borderRadius: BorderRadius.circular(18),
                      ),
                      child: Text(
                        msg['text'] as String,
                        style: const TextStyle(color: Colors.white, fontSize: 14.5),
                      ),
                    ),
                  );
                }
                final res = msg['response'] as AskResponse;
                return Padding(
                  padding: const EdgeInsets.only(bottom: 16),
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      ProgressiveAnswerView(
                        response: res,
                        language: widget.language,
                        reducedMotion: widget.reducedMotion,
                      ),
                      if (res.followUpQuestions.isNotEmpty) ...[
                        const SizedBox(height: 8),
                        Wrap(
                          spacing: 8,
                          runSpacing: 6,
                          children: res.followUpQuestions
                              .map((fq) => ActionChip(
                                    avatar: const Icon(Icons.chat_bubble_outline, size: 15),
                                    label: Text(fq, style: const TextStyle(fontSize: 12.5)),
                                    onPressed: () {
                                      _controller.text = fq;
                                    },
                                  ))
                              .toList(),
                        ),
                      ],
                    ],
                  ),
                );
              }),

              if (_orbState == AiOrbState.processing)
                const Padding(
                  padding: EdgeInsets.symmetric(vertical: 16),
                  child: Center(child: CircularProgressIndicator()),
                ),

              if (_errorMsg != null)
                Card(
                  color: AppColors.errorRed.withValues(alpha: 0.08),
                  child: Padding(
                    padding: const EdgeInsets.all(14),
                    child: Text(_errorMsg!, style: const TextStyle(color: AppColors.errorRed)),
                  ),
                ),
            ],
          ),
        ),

        // Input Composer Bar
        Container(
          padding: const EdgeInsets.fromLTRB(12, 8, 12, 12),
          decoration: const BoxDecoration(
            color: Colors.white,
            border: Border(top: BorderSide(color: AppColors.borderLight)),
          ),
          child: Row(
            children: [
              IconButton.filledTonal(
                onPressed: _toggleVoiceAssistant,
                icon: Icon(_voiceListening ? Icons.mic_off : Icons.mic),
                tooltip: 'Voice Assistant',
              ),
              const SizedBox(width: 8),
              Expanded(
                child: TextField(
                  controller: _controller,
                  textInputAction: TextInputAction.send,
                  onSubmitted: (_) => _submit(),
                  decoration: InputDecoration(
                    hintText: isTa
                        ? 'உங்கள் கேள்வியைத் தட்டச்சு செய்யுங்கள்...'
                        : 'Ask about eligibility, benefits, documents...',
                    isDense: true,
                    contentPadding: const EdgeInsets.symmetric(horizontal: 14, vertical: 12),
                  ),
                ),
              ),
              const SizedBox(width: 8),
              IconButton.filled(
                onPressed: _orbState == AiOrbState.processing ? null : () => _submit(),
                icon: const Icon(Icons.send_rounded),
                tooltip: 'Send',
              ),
            ],
          ),
        ),
      ],
    );
  }
}
