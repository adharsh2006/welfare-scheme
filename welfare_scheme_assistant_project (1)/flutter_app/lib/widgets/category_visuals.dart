import 'package:flutter/material.dart';

class CategoryVisualSpec {
  final String label;
  final IconData icon;
  final Color startColor;
  final Color endColor;
  final Color accentColor;

  const CategoryVisualSpec({
    required this.label,
    required this.icon,
    required this.startColor,
    required this.endColor,
    required this.accentColor,
  });
}

class CategoryVisuals {
  static CategoryVisualSpec forCategory(String category) {
    final c = category.toLowerCase();
    if (c.contains('agri') || c.contains('farm')) {
      return const CategoryVisualSpec(
        label: 'Agriculture',
        icon: Icons.agriculture,
        startColor: Color(0xFF064E3B),
        endColor: Color(0xFF10B981),
        accentColor: Color(0xFFFBBF24),
      );
    }
    if (c.contains('edu') || c.contains('scholar')) {
      return const CategoryVisualSpec(
        label: 'Education',
        icon: Icons.school,
        startColor: Color(0xFF1E1B4B),
        endColor: Color(0xFF4F46E5),
        accentColor: Color(0xFF38BDF8),
      );
    }
    if (c.contains('health') || c.contains('insur')) {
      return const CategoryVisualSpec(
        label: 'Healthcare',
        icon: Icons.medical_services,
        startColor: Color(0xFF065F46),
        endColor: Color(0xFF0D9488),
        accentColor: Color(0xFF5EEAD4),
      );
    }
    if (c.contains('women') || c.contains('child') || c.contains('matern')) {
      return const CategoryVisualSpec(
        label: 'Women & Child',
        icon: Icons.family_restroom,
        startColor: Color(0xFF831843),
        endColor: Color(0xFFDB2777),
        accentColor: Color(0xFFFBCFE8),
      );
    }
    if (c.contains('hous')) {
      return const CategoryVisualSpec(
        label: 'Housing',
        icon: Icons.home_work,
        startColor: Color(0xFF312E81),
        endColor: Color(0xFF7C3AED),
        accentColor: Color(0xFFC4B5FD),
      );
    }
    if (c.contains('food') || c.contains('ration')) {
      return const CategoryVisualSpec(
        label: 'Food Security',
        icon: Icons.rice_bowl,
        startColor: Color(0xFF78350F),
        endColor: Color(0xFFD97706),
        accentColor: Color(0xFFFDE68A),
      );
    }
    if (c.contains('employ') || c.contains('rural') || c.contains('skill')) {
      return const CategoryVisualSpec(
        label: 'Employment',
        icon: Icons.engineering,
        startColor: Color(0xFF7C2D12),
        endColor: Color(0xFFEA580C),
        accentColor: Color(0xFFFDBA74),
      );
    }
    if (c.contains('msme') || c.contains('entrep') || c.contains('finan')) {
      return const CategoryVisualSpec(
        label: 'MSME & Finance',
        icon: Icons.storefront,
        startColor: Color(0xFF0C4A6E),
        endColor: Color(0xFF0284C7),
        accentColor: Color(0xFF7DD3FC),
      );
    }
    if (c.contains('pension') || c.contains('social')) {
      return const CategoryVisualSpec(
        label: 'Pension',
        icon: Icons.elderly,
        startColor: Color(0xFF1E293B),
        endColor: Color(0xFF475569),
        accentColor: Color(0xFF94A3B8),
      );
    }
    return const CategoryVisualSpec(
      label: 'Welfare',
      icon: Icons.account_balance,
      startColor: Color(0xFF0A192F),
      endColor: Color(0xFF15437E),
      accentColor: Color(0xFF00D2FF),
    );
  }
}

class CategoryBanner extends StatelessWidget {
  final String category;
  final double height;
  final Widget? child;

  const CategoryBanner({
    super.key,
    required this.category,
    this.height = 110,
    this.child,
  });

  @override
  Widget build(BuildContext context) {
    final spec = CategoryVisuals.forCategory(category);
    return Container(
      height: height,
      width: double.infinity,
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: [spec.startColor, spec.endColor],
        ),
      ),
      child: Stack(
        children: [
          Positioned(
            right: -18,
            top: -18,
            child: Container(
              width: 110,
              height: 110,
              decoration: BoxDecoration(
                shape: BoxShape.circle,
                color: spec.accentColor.withValues(alpha: 0.14),
              ),
            ),
          ),
          Positioned(
            right: 16,
            bottom: 10,
            child: Icon(
              spec.icon,
              size: 56,
              color: Colors.white.withValues(alpha: 0.18),
            ),
          ),
          if (child != null) child!,
        ],
      ),
    );
  }
}
