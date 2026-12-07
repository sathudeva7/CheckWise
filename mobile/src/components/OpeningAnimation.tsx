import * as SplashScreen from 'expo-splash-screen';
import LottieView from 'lottie-react-native';
import { useCallback, useEffect, useRef, useState } from 'react';
import { AccessibilityInfo, Animated, StyleSheet, useWindowDimensions } from 'react-native';

import { colors } from '../theme';

// The logo draws itself once when the app opens (1.4 s), then this layer fades away. The system
// splash screen is only the same background colour, so the hand-over is not visible.
const animation = require('../../assets/opening-animation.json');

const HOLD_MS = 350; // how long the finished logo stays before the fade
const FADE_MS = 220;
const GIVE_UP_MS = 4000; // never keep the app covered if the player does not report the end

// Keep the system splash screen up until this layer is on screen. There is no screen to hold when
// the background task starts the app, so a refusal here is expected and ignored.
SplashScreen.preventAutoHideAsync().catch(() => {});

export function OpeningAnimation({ onDone }: { onDone: () => void }) {
  const { width } = useWindowDimensions();
  const opacity = useRef(new Animated.Value(1)).current;
  const leaving = useRef(false);
  // null until the phone has said whether the user asked for less motion
  const [stillOnly, setStillOnly] = useState<boolean | null>(null);

  const leave = useCallback(() => {
    if (leaving.current) return;
    leaving.current = true;
    Animated.timing(opacity, {
      toValue: 0,
      duration: FADE_MS,
      delay: HOLD_MS,
      useNativeDriver: true,
    }).start(() => onDone());
  }, [onDone, opacity]);

  useEffect(() => {
    AccessibilityInfo.isReduceMotionEnabled().then(setStillOnly, () => setStillOnly(false));
    const giveUp = setTimeout(leave, GIVE_UP_MS);
    return () => clearTimeout(giveUp);
  }, [leave]);

  // With "reduce motion" on, show the finished logo without drawing it.
  useEffect(() => {
    if (stillOnly) leave();
  }, [stillOnly, leave]);

  const size = Math.min(width * 0.78, 340);
  return (
    <Animated.View
      style={[StyleSheet.absoluteFill, styles.cover, { opacity }]}
      onLayout={() => {
        SplashScreen.hideAsync().catch(() => {});
      }}
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
    >
      {stillOnly !== null && (
        <LottieView
          source={animation}
          style={{ width: size, height: size }}
          autoPlay={!stillOnly}
          progress={stillOnly ? 1 : undefined}
          loop={false}
          onAnimationFinish={(cancelled) => {
            if (!cancelled) leave();
          }}
          onAnimationFailure={leave}
        />
      )}
    </Animated.View>
  );
}

const styles = StyleSheet.create({
  cover: { backgroundColor: colors.bg, alignItems: 'center', justifyContent: 'center' },
});
