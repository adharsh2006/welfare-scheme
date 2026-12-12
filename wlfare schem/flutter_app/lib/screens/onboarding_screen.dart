import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import '../theme/app_theme.dart';
import '../widgets/ai_assistant_orb.dart';

class OnboardingScreen extends StatefulWidget {
  final VoidCallback onFinished;
  final bool reducedMotion;

  const OnboardingScreen({
    super.key,
    required this.onFinished,
    this.reducedMotion = false,
  });

  @override
  State<OnboardingScreen> createState() => _OnboardingScreenState();
}

class _OnboardingScreenState extends State<OnboardingScreen> {
  final PageController _pageCtrl = PageController();
  int _page = 0;

  final List<Map<String, dynamic>> _slides = const [
    {
      'title': 'Ask in English or தமிழ்',
      'subtitle':
          'Get clear, step-by-step answers about Central & Tamil Nadu welfare schemes using text or voice.',
      'icon': Icons.translate_rounded,
      'accent': AppColors.aiCyan,
    },
    {
      'title': 'Guided Scheme Discovery',
      'subtitle':
          'Answer 5 quick questions about your occupation, state, and income to uncover schemes you qualify for.',
      'icon': Icons.explore_rounded,
      'accent': AppColors.welfareGreen,
    },
    {
      'title': 'Verified Official Sources',
      'subtitle':
          'Every benefit amount, age limit, and application link is checked against official government portals.',
      'icon': Icons.verified_user_rounded,
      'accent': AppColors.warmAmber,
    },
  ];

  Future<void> _complete() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool('onboarding_done', true);
    widget.onFinished();
  }

  @override
  void dispose() {
    _pageCtrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: Container(
        decoration: const BoxDecoration(
          gradient: LinearGradient(
            begin: Alignment.topCenter,
            end: Alignment.bottomCenter,
            colors: [AppColors.deepNavy, AppColors.midnightBlue],
          ),
        ),
        child: SafeArea(
          child: Column(
            children: [
              Align(
                alignment: Alignment.topRight,
                child: TextButton(
                  onPressed: _complete,
                  child: const Text('Skip', style: TextStyle(color: Colors.white70)),
                ),
              ),
              Expanded(
                child: PageView.builder(
                  controller: _pageCtrl,
                  itemCount: _slides.length,
                  onPageChanged: (i) => setState(() => _page = i),
                  itemBuilder: (context, i) {
                    final s = _slides[i];
                    return Padding(
                      padding: const EdgeInsets.symmetric(horizontal: 28),
                      child: Column(
                        mainAxisAlignment: MainAxisAlignment.center,
                        children: [
                          if (i == 0)
                            AiAssistantOrb(
                              state: AiOrbState.idle,
                              size: 112,
                              reducedMotion: widget.reducedMotion,
                            )
                          else
                            Container(
                              width: 108,
                              height: 108,
                              decoration: BoxDecoration(
                                shape: BoxShape.circle,
                                color: (s['accent'] as Color).withValues(alpha: 0.16),
                                border: Border.all(
                                  color: (s['accent'] as Color).withValues(alpha: 0.6),
                                  width: 2,
                                ),
                              ),
                              child: Icon(
                                s['icon'] as IconData,
                                size: 48,
                                color: s['accent'] as Color,
                              ),
                            ),
                          const SizedBox(height: 32),
                          Text(
                            s['title'] as String,
                            textAlign: TextAlign.center,
                            style: const TextStyle(
                              color: Colors.white,
                              fontSize: 25,
                              fontWeight: FontWeight.w800,
                            ),
                          ),
                          const SizedBox(height: 14),
                          Text(
                            s['subtitle'] as String,
                            textAlign: TextAlign.center,
                            style: TextStyle(
                              color: Colors.white.withValues(alpha: 0.8),
                              fontSize: 15.5,
                              height: 1.5,
                            ),
                          ),
                        ],
                      ),
                    );
                  },
                ),
              ),
              Padding(
                padding: const EdgeInsets.fromLTRB(24, 0, 24, 28),
                child: Row(
                  mainAxisAlignment: MainAxisAlignment.spaceBetween,
                  children: [
                    Row(
                      children: List.generate(_slides.length, (i) {
                        final active = i == _page;
                        return AnimatedContainer(
                          duration: const Duration(milliseconds: 220),
                          margin: const EdgeInsets.only(right: 8),
                          width: active ? 24 : 8,
                          height: 8,
                          decoration: BoxDecoration(
                            color: active ? AppColors.aiCyan : Colors.white30,
                            borderRadius: BorderRadius.circular(8),
                          ),
                        );
                      }),
                    ),
                    FilledButton(
                      style: FilledButton.styleFrom(
                        backgroundColor: AppColors.aiCyan,
                        foregroundColor: AppColors.deepNavy,
                      ),
                      onPressed: () {
                        if (_page < _slides.length - 1) {
                          _pageCtrl.nextPage(
                            duration: const Duration(milliseconds: 300),
                            curve: Curves.easeOutCubic,
                          );
                        } else {
                          _complete();
                        }
                      },
                      child: Text(
                        _page == _slides.length - 1 ? 'Get Started' : 'Next',
                        style: const TextStyle(fontWeight: FontWeight.w800),
                      ),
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
