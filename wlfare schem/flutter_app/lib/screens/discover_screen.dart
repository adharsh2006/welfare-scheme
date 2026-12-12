import 'package:flutter/material.dart';
import '../services/api_service.dart';
import '../theme/app_theme.dart';
import '../widgets/glass_card.dart';
import 'discovery_results_screen.dart';

class DiscoverScreen extends StatefulWidget {
  final bool reducedMotion;
  const DiscoverScreen({super.key, this.reducedMotion = false});

  @override
  State<DiscoverScreen> createState() => _DiscoverScreenState();
}

class _DiscoverScreenState extends State<DiscoverScreen> {
  final ApiService _api = ApiService();
  final _ageCtrl = TextEditingController(text: '25');
  final _goalCtrl = TextEditingController();

  int _step = 0; // Steps 0..4 -> Step 6 is DiscoveryResultsScreen
  String _gender = 'Female';
  String _state = 'Tamil Nadu';
  String _ruralUrban = 'Rural';
  String _occupation = 'Farmer';
  double _annualIncome = 120000;
  bool _disability = false;
  bool _loading = false;
  String? _error;

  static const List<Map<String, dynamic>> _occupations = [
    {'label': 'Farmer', 'icon': Icons.agriculture},
    {'label': 'Student', 'icon': Icons.school},
    {'label': 'Street Vendor', 'icon': Icons.storefront},
    {'label': 'Artisan', 'icon': Icons.handyman},
    {'label': 'Worker', 'icon': Icons.engineering},
    {'label': 'Entrepreneur', 'icon': Icons.business_center},
  ];

  Future<void> _submitDiscovery() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final profile = <String, dynamic>{
        'age': int.tryParse(_ageCtrl.text.trim()) ?? 25,
        'gender': _gender,
        'state': _state,
        'rural_urban': _ruralUrban,
        'occupation': _occupation,
        'student_status': _occupation == 'Student',
        'annual_family_income_inr': _annualIncome,
        'disability_status': _disability,
      };
      if (_goalCtrl.text.trim().isNotEmpty) {
        profile['free_text_goal'] = _goalCtrl.text.trim();
      }
      final res = await _api.discoverSchemes(profile);
      if (!mounted) return;
      Navigator.of(context).push(
        MaterialPageRoute(
          builder: (_) => DiscoveryResultsScreen(
            centralMatches: res['central'] ?? [],
            stateMatches: res['state'] ?? [],
          ),
        ),
      );
    } catch (e) {
      if (mounted) setState(() => _error = 'Could not load matches: $e');
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  void dispose() {
    _ageCtrl.dispose();
    _goalCtrl.dispose();
    super.dispose();
  }

  Widget _buildStepContent() {
    switch (_step) {
      case 0:
        return Column(
          key: const ValueKey('step0'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Step 1 of 5 • Personal Basics',
                style: TextStyle(color: AppColors.aiSky, fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Text('Tell us a bit about yourself',
                style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 16),
            TextField(
              controller: _ageCtrl,
              keyboardType: TextInputType.number,
              decoration: const InputDecoration(
                labelText: 'Age (Years)',
                prefixIcon: Icon(Icons.cake_outlined),
              ),
            ),
            const SizedBox(height: 18),
            Text('Gender', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 10),
            Row(
              children: ['Female', 'Male', 'Other'].map((g) {
                final selected = _gender == g;
                return Expanded(
                  child: Padding(
                    padding: const EdgeInsets.only(right: 8),
                    child: ScaleTapCard(
                      reducedMotion: widget.reducedMotion,
                      onTap: () => setState(() => _gender = g),
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 200),
                        padding: const EdgeInsets.symmetric(vertical: 16),
                        decoration: BoxDecoration(
                          color: selected ? AppColors.royalBlue : Colors.white,
                          borderRadius: BorderRadius.circular(16),
                          border: Border.all(
                            color: selected ? AppColors.royalBlue : AppColors.borderLight,
                          ),
                        ),
                        child: Center(
                          child: Text(
                            g,
                            style: TextStyle(
                              color: selected ? Colors.white : AppColors.textPrimary,
                              fontWeight: FontWeight.w700,
                            ),
                          ),
                        ),
                      ),
                    ),
                  ),
                );
              }).toList(),
            ),
          ],
        );

      case 1:
        return Column(
          key: const ValueKey('step1'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Step 2 of 5 • State & Location',
                style: TextStyle(color: AppColors.aiSky, fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Text('Where do you reside?',
                style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 16),
            DropdownButtonFormField<String>(
              value: _state,
              decoration: const InputDecoration(
                labelText: 'State / UT',
                prefixIcon: Icon(Icons.map_outlined),
              ),
              items: const [
                DropdownMenuItem(value: 'Tamil Nadu', child: Text('Tamil Nadu')),
                DropdownMenuItem(value: 'All India', child: Text('Other State (Central Schemes)')),
              ],
              onChanged: (v) => setState(() => _state = v ?? 'Tamil Nadu'),
            ),
            const SizedBox(height: 18),
            Text('Area Type', style: Theme.of(context).textTheme.titleMedium),
            const SizedBox(height: 10),
            Row(
              children: [
                {'label': 'Rural', 'icon': Icons.cottage_outlined},
                {'label': 'Urban', 'icon': Icons.location_city_outlined},
              ].map((loc) {
                final lbl = loc['label'] as String;
                final selected = _ruralUrban == lbl;
                return Expanded(
                  child: Padding(
                    padding: const EdgeInsets.only(right: 10),
                    child: ScaleTapCard(
                      reducedMotion: widget.reducedMotion,
                      onTap: () => setState(() => _ruralUrban = lbl),
                      child: AnimatedContainer(
                        duration: const Duration(milliseconds: 200),
                        padding: const EdgeInsets.symmetric(vertical: 20),
                        decoration: BoxDecoration(
                          color: selected ? AppColors.royalBlue : Colors.white,
                          borderRadius: BorderRadius.circular(18),
                          border: Border.all(
                            color: selected ? AppColors.royalBlue : AppColors.borderLight,
                          ),
                        ),
                        child: Column(
                          children: [
                            Icon(loc['icon'] as IconData,
                                size: 30, color: selected ? Colors.white : AppColors.royalBlue),
                            const SizedBox(height: 8),
                            Text(
                              lbl,
                              style: TextStyle(
                                color: selected ? Colors.white : AppColors.textPrimary,
                                fontWeight: FontWeight.w700,
                              ),
                            ),
                          ],
                        ),
                      ),
                    ),
                  ),
                );
              }).toList(),
            ),
          ],
        );

      case 2:
        return Column(
          key: const ValueKey('step2'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Step 3 of 5 • Occupation',
                style: TextStyle(color: AppColors.aiSky, fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Text('What describes your work?',
                style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 16),
            GridView.builder(
              shrinkWrap: true,
              physics: const NeverScrollableScrollPhysics(),
              itemCount: _occupations.length,
              gridDelegate: const SliverGridDelegateWithFixedCrossAxisCount(
                crossAxisCount: 2,
                mainAxisSpacing: 10,
                crossAxisSpacing: 10,
                childAspectRatio: 1.85,
              ),
              itemBuilder: (context, i) {
                final item = _occupations[i];
                final lbl = item['label'] as String;
                final selected = _occupation == lbl;
                return ScaleTapCard(
                  reducedMotion: widget.reducedMotion,
                  onTap: () => setState(() => _occupation = lbl),
                  child: AnimatedContainer(
                    duration: const Duration(milliseconds: 200),
                    padding: const EdgeInsets.all(12),
                    decoration: BoxDecoration(
                      color: selected ? AppColors.royalBlue : Colors.white,
                      borderRadius: BorderRadius.circular(16),
                      border: Border.all(
                        color: selected ? AppColors.royalBlue : AppColors.borderLight,
                      ),
                    ),
                    child: Column(
                      mainAxisAlignment: MainAxisAlignment.center,
                      children: [
                        Icon(item['icon'] as IconData,
                            color: selected ? Colors.white : AppColors.royalBlue),
                        const SizedBox(height: 6),
                        Text(
                          lbl,
                          style: TextStyle(
                            color: selected ? Colors.white : AppColors.textPrimary,
                            fontWeight: FontWeight.w700,
                          ),
                        ),
                      ],
                    ),
                  ),
                );
              },
            ),
          ],
        );

      case 3:
        return Column(
          key: const ValueKey('step3'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Step 4 of 5 • Income & Support',
                style: TextStyle(color: AppColors.aiSky, fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Text('Household income range',
                style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      'Annual Family Income: ₹${_annualIncome.toInt()}',
                      style: Theme.of(context).textTheme.titleMedium,
                    ),
                    Slider(
                      value: _annualIncome,
                      min: 30000,
                      max: 1200000,
                      divisions: 24,
                      label: '₹${_annualIncome.toInt()}',
                      onChanged: (v) => setState(() => _annualIncome = v),
                    ),
                    Wrap(
                      spacing: 8,
                      children: [60000.0, 150000.0, 300000.0, 800000.0].map((amt) {
                        return ActionChip(
                          label: Text('₹${(amt / 1000).toInt()}K'),
                          onPressed: () => setState(() => _annualIncome = amt),
                        );
                      }).toList(),
                    ),
                  ],
                ),
              ),
            ),
            const SizedBox(height: 12),
            SwitchListTile(
              value: _disability,
              onChanged: (v) => setState(() => _disability = v),
              title: const Text('Person with Disability (PwD) priority'),
              shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(16)),
              tileColor: Colors.white,
            ),
          ],
        );

      default:
        return Column(
          key: const ValueKey('step4'),
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text('Step 5 of 5 • Goal & Review',
                style: TextStyle(color: AppColors.aiSky, fontWeight: FontWeight.w700)),
            const SizedBox(height: 6),
            Text('Ready to match schemes',
                style: Theme.of(context).textTheme.headlineMedium),
            const SizedBox(height: 14),
            TextField(
              controller: _goalCtrl,
              decoration: const InputDecoration(
                labelText: 'Optional Goal (e.g., education, housing, pension)',
                prefixIcon: Icon(Icons.flag_outlined),
              ),
            ),
            const SizedBox(height: 16),
            Card(
              child: Padding(
                padding: const EdgeInsets.all(16),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    const Text('Profile Summary',
                        style: TextStyle(fontWeight: FontWeight.bold, fontSize: 15)),
                    const Divider(),
                    Text('Age: ${_ageCtrl.text} • Gender: $_gender'),
                    Text('Location: $_state ($_ruralUrban)'),
                    Text('Occupation: $_occupation'),
                    Text('Annual Family Income: ₹${_annualIncome.toInt()}'),
                  ],
                ),
              ),
            ),
            if (_error != null) ...[
              const SizedBox(height: 10),
              Text(_error!, style: const TextStyle(color: AppColors.errorRed)),
            ],
          ],
        );
    }
  }

  @override
  Widget build(BuildContext context) {
    final progress = (_step + 1) / 5.0;

    return Column(
      children: [
        Padding(
          padding: const EdgeInsets.fromLTRB(18, 16, 18, 8),
          child: Column(
            children: [
              ClipRRect(
                borderRadius: BorderRadius.circular(10),
                child: LinearProgressIndicator(
                  value: progress,
                  minHeight: 8,
                  backgroundColor: AppColors.borderLight,
                  color: AppColors.welfareGreen,
                ),
              ),
            ],
          ),
        ),
        Expanded(
          child: SingleChildScrollView(
            padding: const EdgeInsets.all(18),
            child: AnimatedSwitcher(
              duration: Duration(milliseconds: widget.reducedMotion ? 0 : 260),
              child: _buildStepContent(),
            ),
          ),
        ),
        Container(
          padding: const EdgeInsets.fromLTRB(18, 10, 18, 16),
          decoration: const BoxDecoration(
            color: Colors.white,
            border: Border(top: BorderSide(color: AppColors.borderLight)),
          ),
          child: Row(
            children: [
              if (_step > 0)
                OutlinedButton(
                  onPressed: () => setState(() => _step--),
                  child: const Text('Previous'),
                ),
              const Spacer(),
              if (_step < 4)
                FilledButton(
                  onPressed: () => setState(() => _step++),
                  child: const Text('Next Step'),
                )
              else
                FilledButton.icon(
                  style: FilledButton.styleFrom(backgroundColor: AppColors.welfareGreen),
                  onPressed: _loading ? null : _submitDiscovery,
                  icon: _loading
                      ? const SizedBox(
                          width: 16,
                          height: 16,
                          child: CircularProgressIndicator(strokeWidth: 2, color: Colors.white),
                        )
                      : const Icon(Icons.auto_awesome),
                  label: Text(_loading ? 'Matching...' : 'Find Eligible Schemes'),
                ),
            ],
          ),
        ),
      ],
    );
  }
}
