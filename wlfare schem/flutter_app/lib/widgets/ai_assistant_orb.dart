import 'dart:math' as math;
import 'package:flutter/material.dart';
import '../theme/app_theme.dart';

enum AiOrbState { idle, listening, processing, responding, error }

class AiAssistantOrb extends StatefulWidget {
  final AiOrbState state;
  final double size;
  final bool reducedMotion;

  const AiAssistantOrb({
    super.key,
    required this.state,
    this.size = 92,
    this.reducedMotion = false,
  });

  @override
  State<AiAssistantOrb> createState() => _AiAssistantOrbState();
}

class _AiAssistantOrbState extends State<AiAssistantOrb>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 2400),
    )..repeat();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  Color _primaryColor() {
    switch (widget.state) {
      case AiOrbState.listening:
        return AppColors.aiCyan;
      case AiOrbState.processing:
        return const Color(0xFF38BDF8);
      case AiOrbState.responding:
        return AppColors.welfareGreen;
      case AiOrbState.error:
        return AppColors.errorRed;
      case AiOrbState.idle:
        return AppColors.aiTeal;
    }
  }

  IconData _centerIcon() {
    switch (widget.state) {
      case AiOrbState.listening:
        return Icons.mic;
      case AiOrbState.processing:
        return Icons.auto_awesome;
      case AiOrbState.responding:
        return Icons.verified_user;
      case AiOrbState.error:
        return Icons.wifi_off;
      case AiOrbState.idle:
        return Icons.assistant;
    }
  }

  @override
  Widget build(BuildContext context) {
    final disable = widget.reducedMotion || MediaQuery.of(context).disableAnimations;
    final color = _primaryColor();

    if (disable) {
      return Container(
        width: widget.size,
        height: widget.size,
        decoration: BoxDecoration(
          shape: BoxShape.circle,
          gradient: RadialGradient(
            colors: [color.withValues(alpha: 0.9), AppColors.deepNavy],
          ),
          boxShadow: [
            BoxShadow(color: color.withValues(alpha: 0.35), blurRadius: 16),
          ],
        ),
        child: Icon(_centerIcon(), color: Colors.white, size: widget.size * 0.36),
      );
    }

    return AnimatedBuilder(
      animation: _ctrl,
      builder: (context, _) {
        final t = _ctrl.value * 2 * math.pi;
        final pulse = widget.state == AiOrbState.listening
            ? 1.0 + 0.08 * math.sin(t * 2)
            : widget.state == AiOrbState.processing
                ? 1.0 + 0.05 * math.sin(t * 3)
                : 1.0 + 0.03 * math.sin(t);

        return SizedBox(
          width: widget.size,
          height: widget.size,
          child: CustomPaint(
            painter: _OrbPainter(phase: t, color: color, state: widget.state),
            child: Transform.scale(
              scale: pulse,
              child: Center(
                child: Icon(
                  _centerIcon(),
                  color: Colors.white,
                  size: widget.size * 0.34,
                ),
              ),
            ),
          ),
        );
      },
    );
  }
}

class _OrbPainter extends CustomPainter {
  final double phase;
  final Color color;
  final AiOrbState state;

  _OrbPainter({required this.phase, required this.color, required this.state});

  @override
  void paint(Canvas canvas, Size size) {
    final center = Offset(size.width / 2, size.height / 2);
    final r = size.width * 0.36;

    // Outer ambient halo
    final haloPaint = Paint()
      ..color = color.withValues(alpha: state == AiOrbState.listening ? 0.28 : 0.16)
      ..maskFilter = const MaskFilter.blur(BlurStyle.normal, 14);
    canvas.drawCircle(center, r * 1.28, haloPaint);

    // Rotating orbital ring
    final ringPaint = Paint()
      ..style = PaintingStyle.stroke
      ..strokeWidth = 2.0
      ..color = color.withValues(alpha: 0.65);
    canvas.drawArc(
      Rect.fromCircle(center: center, radius: r * 1.15),
      phase,
      math.pi * 1.25,
      false,
      ringPaint,
    );

    // Core gradient sphere
    final corePaint = Paint()
      ..shader = RadialGradient(
        colors: [
          Colors.white.withValues(alpha: 0.9),
          color,
          AppColors.midnightBlue,
        ],
        stops: const [0.0, 0.48, 1.0],
        center: Alignment(0.25 * math.cos(phase), 0.25 * math.sin(phase)),
      ).createShader(Rect.fromCircle(center: center, radius: r));
    canvas.drawCircle(center, r, corePaint);
  }

  @override
  bool shouldRepaint(covariant _OrbPainter old) =>
      old.phase != phase || old.color != color || old.state != state;
}

class AudioWaveformBar extends StatefulWidget {
  final bool active;
  final Color color;

  const AudioWaveformBar({
    super.key,
    required this.active,
    this.color = AppColors.aiCyan,
  });

  @override
  State<AudioWaveformBar> createState() => _AudioWaveformBarState();
}

class _AudioWaveformBarState extends State<AudioWaveformBar>
    with SingleTickerProviderStateMixin {
  late final AnimationController _ctrl;

  @override
  void initState() {
    super.initState();
    _ctrl = AnimationController(
      vsync: this,
      duration: const Duration(milliseconds: 900),
    )..repeat();
  }

  @override
  void dispose() {
    _ctrl.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    if (!widget.active) return const SizedBox.shrink();
    return AnimatedBuilder(
      animation: _ctrl,
      builder: (context, _) {
        return Row(
          mainAxisAlignment: MainAxisAlignment.center,
          children: List.generate(14, (i) {
            final h = 10.0 +
                20.0 *
                    (0.5 +
                        0.5 *
                            math.sin(_ctrl.value * 2 * math.pi + i * 0.65));
            return Container(
              margin: const EdgeInsets.symmetric(horizontal: 2.5),
              width: 4,
              height: h,
              decoration: BoxDecoration(
                color: widget.color,
                borderRadius: BorderRadius.circular(4),
              ),
            );
          }),
        );
      },
    );
  }
}
