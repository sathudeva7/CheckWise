import Constants from 'expo-constants';
import { Platform, StatusBar } from 'react-native';

import { topInset } from './layout';

// Space for Android's status bar and gesture bar (the app draws edge to edge).
// react-native-safe-area-context would measure these exactly, but its generated C++ paths are
// longer than Windows' 260-character limit, so the Android build fails on Windows. Revisit once
// the team enables long paths (see mobile/README.md).
export function useInsets(): { top: number; bottom: number } {
  if (Platform.OS !== 'android') return { top: 44, bottom: 34 };
  return { top: topInset(StatusBar.currentHeight, Constants.statusBarHeight), bottom: 24 };
}
