import 'dart:async';
import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../theme/app_theme.dart';
import '../widgets/ai_assistant_orb.dart';

class SplashScreen extends StatefulWidget {
  final Widget nextScreen;
  final bool reducedMotion;

  const SplashScreen({
    super.key,
    required this.nextScreen,
    this.reducedMotion = false,
  });

  @override
  State<SplashScreen> createState() => _SplashScreenState();
}

class _SplashScreenState extends State<SplashScreen>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 1300),
    )..forward();

    Timer(Duration(milliseconds: widget.reducedMotion ? 500 : 1350), () {
      if (!mounted) return;
      Navigator.of(context).pushReplacement(
        PageRouteBuilder(
          transitionDuration: const Duration(milliseconds: 420),
          pageBuilder: (_, __, ___) => widget.nextScreen,
          transitionsBuilder: (_, anim, __, child) {
            return FadeTransition(opacity: anim, child: child);
          },
        ),
      );
    });
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      body: AnimatedBuilder(
        animation: _ctrl,
        builder: (context, _) {
          final t = _ctrl.value;
          return Container(
            width: double.infinity,
            height: double.infinity,
            decoration: BoxDecoration(
              gradient: LinearGradient(
                begin: Alignment.topLeft,
                end: Alignment.bottomRight,
                colors: [
                  AppColors.deepNavy,
                  Color.lerp(AppColors.midnightBlue, AppColors.royalBlue, t)!,
                ],
              ),
            ),
            child: Stack(
              children: [
                Positioned(
                  top: 80 + 18 * math.sin(t * math.pi),
                  left: -30,
                  child: Container(
                    width: 180,
                    height: 180,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: AppColors.aiCyan.withValues(alpha: 0.09),
                    ),
                  ),
                ),
                Positioned(
                  bottom: 100 - 16 * math.cos(t * math.pi),
                  right: -40,
                  child: Container(
                    width: 220,
                    height: 220,
                    decoration: BoxDecoration(
                      shape: BoxShape.circle,
                      color: AppColors.welfareGreen.withValues(alpha: 0.09),
                    ),
                  ),
                ),
                Center(
                  child: Opacity(
                    opacity: Curves.easeOut.transform(t.clamp(0.0, 1.0)),
                    child: Transform.scale(
                      scale: 0.88 + 0.12 * Curves.easeOutBack.transform(t),
                      child: Column(
                        mainAxisSize: MainAxisSize.min,
                        children: [
                          AiAssistantOrb(
                            state: AiOrbState.idle,
                            size: 108,
                            reducedMotion: widget.reducedMotion,
                          ),
                          const SizedBox(height: 24),
                          const Text(
                            'Citizen Welfare AI',
                            style: TextStyle(
                              color: Colors.white,
                              fontSize: 26,
                              fontWeight: FontWeight.w800,
                              letterSpacing: 0.3,
                            ),
                          ),
                          const SizedBox(height: 8),
                          Text(
                            'அரசு நலத்திட்ட வழிகாட்டி • Official & Bilingual',
                            style: TextStyle(
                              color: Colors.white.withValues(alpha: 0.78),
                              fontSize: 13.5,
                            ),
                          ),
                        ],
                      ),
                    ),
                  ),
                ),
              ],
            ),
          );
        },
      ),
    );
  }
}
