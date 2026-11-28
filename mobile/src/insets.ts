import { Platform, StatusBar } from 'react-native';

// Space for Android's status bar and gesture bar (the app draws edge to edge).
// react-native-safe-area-context would measure these exactly, but its generated C++ paths are
// longer than Windows' 260-character limit, so the Android build fails on Windows. Revisit once
// the team enables long paths (see mobile/README.md).
export function useInsets(): { top: number; bottom: number } {
  if (Platform.OS !== 'android') return { top: 44, bottom: 34 };
  return { top: StatusBar.currentHeight ?? 24, bottom: 24 };
}
