class ApiConfig {
  /// Override at build/run time with:
  /// flutter run --dart-define=API_BASE_URL=https://welfare-scheme-assistant-project.onrender.com
  static String baseUrl = const String.fromEnvironment(
    'API_BASE_URL',
    defaultValue: 'https://welfare-scheme-assistant-project.onrender.com',
  );
}
