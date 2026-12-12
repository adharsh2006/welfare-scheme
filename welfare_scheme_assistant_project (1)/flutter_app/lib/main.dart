import 'package:flutter/material.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'screens/admin_screen.dart';
import 'screens/ask_screen.dart';
import 'screens/discover_screen.dart';
import 'screens/explorer_screen.dart';
import 'screens/home_screen.dart';
import 'screens/onboarding_screen.dart';
import 'screens/settings_screen.dart';
import 'screens/splash_screen.dart';
import 'theme/app_theme.dart';

void main() {
  runApp(const WelfareSchemeApp());
}

class WelfareSchemeApp extends StatefulWidget {
  const WelfareSchemeApp({super.key});

  @override
  State<WelfareSchemeApp> createState() => _WelfareSchemeAppState();
}

class _WelfareSchemeAppState extends State<WelfareSchemeApp> {
  bool _ready = false;
  bool _onboardingDone = true;
  bool _reducedMotion = false;

  @override
  void initState() {
    super.initState();
    _initPrefs();
  }

  Future<void> _initPrefs() async {
    final prefs = await SharedPreferences.getInstance();
    if (!mounted) return;
    setState(() {
      _onboardingDone = prefs.getBool('onboarding_done') ?? false;
      _reducedMotion = prefs.getBool('reduced_motion') ?? false;
      _ready = true;
    });
  }

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'Citizen Welfare AI',
      debugShowCheckedModeBanner: false,
      theme: AppTheme.lightTheme(),
      home: !_ready
          ? const Scaffold(body: Center(child: CircularProgressIndicator()))
          : SplashScreen(
              reducedMotion: _reducedMotion,
              nextScreen: _AppRoot(
                initialOnboardingDone: _onboardingDone,
                reducedMotion: _reducedMotion,
                onReducedMotionChanged: (v) async {
                  final prefs = await SharedPreferences.getInstance();
                  await prefs.setBool('reduced_motion', v);
                  if (mounted) setState(() => _reducedMotion = v);
                },
              ),
            ),
    );
  }
}

class _AppRoot extends StatefulWidget {
  final bool initialOnboardingDone;
  final bool reducedMotion;
  final ValueChanged<bool> onReducedMotionChanged;

  const _AppRoot({
    required this.initialOnboardingDone,
    required this.reducedMotion,
    required this.onReducedMotionChanged,
  });

  @override
  State<_AppRoot> createState() => _AppRootState();
}

class _AppRootState extends State<_AppRoot> {
  late bool _showOnboarding;

  @override
  void initState() {
    super.initState();
    _showOnboarding = !widget.initialOnboardingDone;
  }

  @override
  Widget build(BuildContext context) {
    if (_showOnboarding) {
      return OnboardingScreen(
        reducedMotion: widget.reducedMotion,
        onFinished: () => setState(() => _showOnboarding = false),
      );
    }
    return MainShell(
      reducedMotion: widget.reducedMotion,
      onReducedMotionChanged: widget.onReducedMotionChanged,
    );
  }
}

class MainShell extends StatefulWidget {
  final bool reducedMotion;
  final ValueChanged<bool> onReducedMotionChanged;

  const MainShell({
    super.key,
    required this.reducedMotion,
    required this.onReducedMotionChanged,
  });

  @override
  State<MainShell> createState() => _MainShellState();
}

class _MainShellState extends State<MainShell> {
  int _index = 0;
  String _language = 'en';
  String _explorerFilter = 'All';
  String? _explorerCategory;
  String _sessionId = 'session-${DateTime.now().millisecondsSinceEpoch}';

  void _resetSession() {
    setState(() {
      _sessionId = 'session-${DateTime.now().millisecondsSinceEpoch}';
    });
  }

  @override
  Widget build(BuildContext context) {
    final pages = [
      HomeScreen(
        language: _language,
        onLanguageChanged: (l) => setState(() => _language = l),
        onGoToAsk: () => setState(() => _index = 1),
        onGoToDiscover: () => setState(() => _index = 2),
        onExploreFiltered: (f) => setState(() {
          _explorerFilter = f;
          _explorerCategory = null;
          _index = 3;
        }),
        onExploreCategory: (cat) => setState(() {
          _explorerFilter = 'All';
          _explorerCategory = cat;
          _index = 3;
        }),
        reducedMotion: widget.reducedMotion,
      ),
      AskScreen(
        language: _language,
        onLanguageChanged: (l) => setState(() => _language = l),
        sessionId: _sessionId,
        reducedMotion: widget.reducedMotion,
      ),
      DiscoverScreen(reducedMotion: widget.reducedMotion),
      ExplorerScreen(
        key: ValueKey('$_explorerFilter|$_explorerCategory'),
        initialClassification: _explorerFilter,
        initialCategory: _explorerCategory,
        reducedMotion: widget.reducedMotion,
      ),
      const AdminScreen(),
      SettingsScreen(
        language: _language,
        onLanguageChanged: (l) => setState(() => _language = l),
        reducedMotion: widget.reducedMotion,
        onReducedMotionChanged: widget.onReducedMotionChanged,
        sessionId: _sessionId,
        onConversationCleared: _resetSession,
      ),
    ];

    return Scaffold(
      appBar: AppBar(
        title: const Text('Citizen Welfare AI'),
      ),
      body: AnimatedSwitcher(
        duration: Duration(milliseconds: widget.reducedMotion ? 0 : 220),
        child: KeyedSubtree(
          key: ValueKey(_index),
          child: pages[_index],
        ),
      ),
      bottomNavigationBar: NavigationBar(
        selectedIndex: _index,
        onDestinationSelected: (i) => setState(() => _index = i),
        destinations: const [
          NavigationDestination(icon: Icon(Icons.home_rounded), label: 'Home'),
          NavigationDestination(icon: Icon(Icons.auto_awesome), label: 'Assistant'),
          NavigationDestination(icon: Icon(Icons.explore_rounded), label: 'Discover'),
          NavigationDestination(icon: Icon(Icons.grid_view_rounded), label: 'Schemes'),
          NavigationDestination(icon: Icon(Icons.admin_panel_settings), label: 'Admin'),
          NavigationDestination(icon: Icon(Icons.settings_rounded), label: 'Settings'),
        ],
      ),
    );
  }
}
