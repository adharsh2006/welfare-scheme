import 'dart:ui';
import 'package:flutter/material.dart';

class GlassCard extends StatelessWidget {
  final Widget child;
  final EdgeInsetsGeometry padding;
  final double borderRadius;
  final Color tintColor;
  final bool enableBlur;

  const GlassCard({
    super.key,
    required this.child,
    this.padding = const EdgeInsets.all(16),
    this.borderRadius = 20,
    this.tintColor = const Color(0x22FFFFFF),
    this.enableBlur = true,
  });

  @override
  Widget build(BuildContext context) {
    final content = Container(
      padding: padding,
      decoration: BoxDecoration(
        color: tintColor,
        borderRadius: BorderRadius.circular(borderRadius),
        border: Border.all(
          color: Colors.white.withValues(alpha: 0.22),
          width: 1.0,
        ),
      ),
      child: child,
    );

    if (!enableBlur || MediaQuery.of(context).disableAnimations) {
      return ClipRRect(
        borderRadius: BorderRadius.circular(borderRadius),
        child: content,
      );
    }

    return ClipRRect(
      borderRadius: BorderRadius.circular(borderRadius),
      child: BackdropFilter(
        filter: ImageFilter.blur(sigmaX: 10, sigmaY: 10),
        child: content,
      ),
    );
  }
}

class ScaleTapCard extends StatefulWidget {
  final Widget child;
  final VoidCallback? onTap;
  final bool reducedMotion;

  const ScaleTapCard({
    super.key,
    required this.child,
    this.onTap,
    this.reducedMotion = false,
  });

  @override
  State<ScaleTapCard> createState() => _ScaleTapCardState();
}

class _ScaleTapCardState extends State<ScaleTapCard> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    final disable = widget.reducedMotion || MediaQuery.of(context).disableAnimations;
    return GestureDetector(
      onTapDown: widget.onTap == null || disable ? null : (_) => setState(() => _pressed = true),
      onTapUp: widget.onTap == null || disable ? null : (_) => setState(() => _pressed = false),
      onTapCancel: widget.onTap == null || disable ? null : () => setState(() => _pressed = false),
      onTap: widget.onTap,
      child: AnimatedScale(
        scale: _pressed ? 0.975 : 1.0,
        duration: const Duration(milliseconds: 120),
        curve: Curves.easeOutCubic,
        child: widget.child,
      ),
    );
  }
}

class FadeSlideIn extends StatelessWidget {
  final Widget child;
  final int index;
  final bool reducedMotion;

  const FadeSlideIn({
    super.key,
    required this.child,
    this.index = 0,
    this.reducedMotion = false,
  });

  @override
  Widget build(BuildContext context) {
    if (reducedMotion || MediaQuery.of(context).disableAnimations) {
      return child;
    }
    final delayMs = (index * 55).clamp(0, 330);
    return TweenAnimationBuilder<double>(
      tween: Tween(begin: 0.0, end: 1.0),
      duration: Duration(milliseconds: 280 + delayMs),
      curve: Curves.easeOutCubic,
      builder: (context, value, child) {
        return Opacity(
          opacity: value,
          child: Transform.translate(
            offset: Offset(0, (1.0 - value) * 14),
            child: child,
          ),
        );
      },
      child: child,
    );
  }
}
