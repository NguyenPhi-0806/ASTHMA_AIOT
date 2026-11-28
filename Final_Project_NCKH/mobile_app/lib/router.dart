import 'package:flutter/material.dart';
import 'package:go_router/go_router.dart';

import 'services/auth_service.dart';
import 'ui/screens/add_device/add_device_screen.dart';
import 'ui/screens/alerts/alerts_screen.dart';
import 'ui/screens/auth/forgot_password_screen.dart';
import 'ui/screens/auth/login_screen.dart';
import 'ui/screens/auth/register_screen.dart';
import 'ui/screens/device/device_detail_screen.dart';
import 'ui/screens/event/event_detail_screen.dart';
import 'ui/screens/home/home_screen.dart';
import 'ui/screens/settings/edit_profile_screen.dart';
import 'ui/screens/settings/settings_screen.dart';
import 'ui/screens/shell_screen.dart';

const Set<String> _authRoutes = {'/login', '/register', '/forgot-password'};

GoRouter buildRouter(AuthService auth) {
  final rootKey = GlobalKey<NavigatorState>();
  return GoRouter(
    navigatorKey: rootKey,
    initialLocation: '/home',
    refreshListenable: auth,
    redirect: (context, state) {
      final loc = state.matchedLocation;
      if (!auth.initialized) return loc == '/splash' ? null : '/splash';
      if (!auth.isLoggedIn) return _authRoutes.contains(loc) ? null : '/login';
      if (_authRoutes.contains(loc) || loc == '/splash') return '/home';
      return null;
    },
    routes: [
      GoRoute(path: '/splash', builder: (_, _) => const SplashScreen()),
      GoRoute(path: '/login', builder: (_, _) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, _) => const RegisterScreen()),
      GoRoute(
        path: '/forgot-password',
        builder: (_, _) => const ForgotPasswordScreen(),
      ),
      StatefulShellRoute.indexedStack(
        builder: (_, _, shell) => ShellScreen(shell: shell),
        branches: [
          StatefulShellBranch(
            routes: [
              GoRoute(path: '/home', builder: (_, _) => const HomeScreen()),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(path: '/alerts', builder: (_, _) => const AlertsScreen()),
            ],
          ),
          StatefulShellBranch(
            routes: [
              GoRoute(
                path: '/settings',
                builder: (_, _) => const SettingsScreen(),
              ),
            ],
          ),
        ],
      ),
      GoRoute(
        path: '/add-device',
        builder: (_, _) => const AddDeviceScreen(),
      ),
      GoRoute(
        path: '/profile',
        builder: (_, _) => const EditProfileScreen(),
      ),
      GoRoute(
        path: '/device/:deviceId',
        builder: (_, s) =>
            DeviceDetailScreen(deviceId: s.pathParameters['deviceId']!),
      ),
      GoRoute(
        path: '/event/:deviceId/:eventId',
        builder: (_, s) => EventDetailScreen(
          deviceId: s.pathParameters['deviceId']!,
          eventId: s.pathParameters['eventId']!,
        ),
      ),
    ],
  );
}
