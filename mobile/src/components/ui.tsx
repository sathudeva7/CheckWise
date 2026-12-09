import { type ReactNode, useEffect, useRef, useState } from 'react';
import {
  Keyboard,
  type LayoutChangeEvent,
  type NativeScrollEvent,
  type NativeSyntheticEvent,
  Platform,
  Pressable,
  ScrollView,
  type ScrollViewInstance,
  StyleSheet,
  Text,
  TextInput,
  type StyleProp,
  type TextStyle,
  View,
  type ViewStyle,
} from 'react-native';
import { useInsets } from '../insets';
import { keyboardPadding, revealScroll } from '../layout';

import { colors, type } from '../theme';
import { Icon, type IconName } from './Icon';

// Building blocks matching the prototype's CSS classes (.btn, .card, .switch, .num, .pill …).

export function H1({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return (
    <Text accessibilityRole="header" style={[type.h1, style]}>
      {children}
    </Text>
  );
}

export function H2({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[type.h2, style]}>{children}</Text>;
}

export function Lead({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[type.lead, style]}>{children}</Text>;
}

export function Small({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[type.small, style]}>{children}</Text>;
}

export function Label({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) {
  return <Text style={[type.label, style]}>{children}</Text>;
}

/** A scrolling screen body with an optional footer pinned under it (prototype .body / .foot). */
export function Screen({
  children,
  footer,
  bodyStyle,
}: {
  children: ReactNode;
  footer?: ReactNode;
  bodyStyle?: StyleProp<ViewStyle>;
}) {
  const insets = useInsets();
  const keyboard = useKeyboardSpace(insets.bottom);
  // With the keyboard open, the gesture bar is below it and needs no room of its own.
  const bottom = keyboard.open ? 0 : insets.bottom;
  const scroll = useRef<ScrollViewInstance>(null);
  const scrollY = useRef(0);
  const viewHeight = useRef(0);

  // The screen got shorter because the keyboard opened: bring the box being typed in back into
  // view, with room for the hint under it.
  const onScrollLayout = (e: LayoutChangeEvent) => {
    const next = e.nativeEvent.layout.height;
    const shrank = next < viewHeight.current;
    viewHeight.current = next;
    if (keyboard.open && shrank) revealFocusedInput(scroll.current, scrollY.current);
  };
  const onScroll = (e: NativeSyntheticEvent<NativeScrollEvent>) => {
    scrollY.current = e.nativeEvent.contentOffset.y;
  };

  return (
    <View style={[styles.screen, { paddingBottom: keyboard.padding }]} onLayout={keyboard.onLayout}>
      <ScrollView
        ref={scroll}
        onLayout={onScrollLayout}
        onScroll={onScroll}
        scrollEventThrottle={32}
        contentContainerStyle={[styles.body, !footer && { paddingBottom: 24 + bottom }, bodyStyle]}
        keyboardShouldPersistTaps="handled"
      >
        {children}
      </ScrollView>
      {footer ? <View style={[styles.foot, { paddingBottom: 20 + bottom }]}>{footer}</View> : null}
    </View>
  );
}

function revealFocusedInput(view: ScrollViewInstance | null, scrollY: number) {
  const field = TextInput.State.currentlyFocusedInput();
  if (!view || !field) return;
  view.measureInWindow((_x, top, _w, height) => {
    field.measureInWindow((_fx, fieldTop, _fw, fieldHeight) => {
      const y = revealScroll(scrollY, top + height, fieldTop + fieldHeight, 40);
      if (y !== null) view.scrollTo({ y, animated: true });
    });
  });
}

/**
 * Android draws the app edge to edge and no longer shrinks it for the keyboard, and iPhone never
 * does, so the screen makes room itself. Screen then scrolls the box being typed in into view.
 */
function useKeyboardSpace(gestureBar: number) {
  const [keyboard, setKeyboard] = useState(0);
  const [height, setHeight] = useState(0);
  const fullHeight = useRef(0);

  useEffect(() => {
    // iPhone tells us as the keyboard starts to open, so the screen moves with it; Android only
    // once it is open.
    const ios = Platform.OS === 'ios';
    const shown = Keyboard.addListener(ios ? 'keyboardWillShow' : 'keyboardDidShow', (e) =>
      setKeyboard(e.endCoordinates.height),
    );
    const hidden = Keyboard.addListener(ios ? 'keyboardWillHide' : 'keyboardDidHide', () => setKeyboard(0));
    return () => {
      shown.remove();
      hidden.remove();
    };
  }, []);

  const onLayout = (e: LayoutChangeEvent) => {
    const next = e.nativeEvent.layout.height;
    if (keyboard === 0) fullHeight.current = next;
    setHeight(next);
  };

  // Android reports the keyboard's height without the gesture bar underneath it; iPhone's height
  // already covers the home bar.
  const open = keyboard > 0;
  const covered = open ? keyboard + (Platform.OS === 'android' ? gestureBar : 0) : 0;
  return { open, padding: keyboardPadding(covered, fullHeight.current, height), onLayout };
}

export function TopBar({
  title,
  onBack,
  backLabel,
}: {
  title?: string;
  onBack?: () => void;
  backLabel: string;
}) {
  return (
    <View style={styles.topBar}>
      {onBack ? (
        <Pressable
          onPress={onBack}
          accessibilityRole="button"
          accessibilityLabel={backLabel}
          style={styles.iconBtn}
          hitSlop={8}
        >
          <Icon name="back" />
        </Pressable>
      ) : null}
      {title ? <Text style={styles.topTitle}>{title}</Text> : null}
    </View>
  );
}

type ButtonKind = 'primary' | 'secondary' | 'acted' | 'ghost' | 'danger';

export function Button({
  label,
  onPress,
  kind = 'primary',
  icon,
  style,
  textStyle,
}: {
  label: string;
  onPress?: () => void;
  kind?: ButtonKind;
  icon?: IconName;
  style?: StyleProp<ViewStyle>;
  textStyle?: StyleProp<TextStyle>;
}) {
  const k = buttonKinds[kind];
  return (
    <Pressable
      onPress={onPress}
      accessibilityRole="button"
      style={({ pressed }) => [styles.btn, k.box, pressed && { opacity: 0.85 }, style]}
    >
      {icon ? <Icon name={icon} color={k.text.color} /> : null}
      <Text style={[styles.btnText, k.text, textStyle]}>{label}</Text>
    </Pressable>
  );
}

const buttonKinds: Record<ButtonKind, { box: ViewStyle; text: TextStyle & { color: string } }> = {
  primary: { box: { backgroundColor: colors.primary }, text: { color: colors.white } },
  secondary: {
    box: { backgroundColor: colors.white, borderWidth: 2, borderColor: colors.primary },
    text: { color: colors.primary },
  },
  acted: {
    box: {
      backgroundColor: colors.white,
      borderWidth: 2,
      borderColor: colors.dangerBorder,
      justifyContent: 'flex-start',
    },
    text: { color: colors.dangerDark, fontSize: 17 },
  },
  ghost: { box: { backgroundColor: 'transparent', minHeight: 48 }, text: { color: colors.primary } },
  danger: { box: { backgroundColor: colors.danger }, text: { color: colors.white } },
};

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  return <View style={[styles.card, style]}>{children}</View>;
}

export function Switch({
  value,
  onChange,
  label,
}: {
  value: boolean;
  onChange: (next: boolean) => void;
  label: string;
}) {
  return (
    <Pressable
      onPress={() => onChange(!value)}
      accessibilityRole="switch"
      accessibilityState={{ checked: value }}
      accessibilityLabel={label}
      hitSlop={8}
      style={[styles.switch, { backgroundColor: value ? colors.primary : colors.switchOff }]}
    >
      <View style={[styles.knob, { transform: [{ translateX: value ? 20 : 0 }] }]} />
    </Pressable>
  );
}

/** A labelled row with a switch on the right (apps list, settings). */
export function SwitchRow({
  label,
  sub,
  value,
  onChange,
}: {
  label: string;
  sub?: string;
  value: boolean;
  onChange: (next: boolean) => void;
}) {
  return (
    <View style={styles.switchRow}>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={styles.switchLabel}>{label}</Text>
        {sub ? <Small>{sub}</Small> : null}
      </View>
      <Switch value={value} onChange={onChange} label={label} />
    </View>
  );
}

export function NumBadge({ n, color = colors.primary }: { n: number | string; color?: string }) {
  return (
    <View style={[styles.num, { backgroundColor: color }]}>
      <Text style={styles.numText}>{n}</Text>
    </View>
  );
}

export function Pill({ text, bg, fg }: { text: string; bg: string; fg: string }) {
  return (
    <View style={[styles.pill, { backgroundColor: bg }]}>
      <Text style={[styles.pillText, { color: fg }]}>{text}</Text>
    </View>
  );
}

/** Icon tile + title + body (privacy screen, delete screen). */
export function InfoRow({
  icon,
  title,
  body,
  tile = true,
  color = colors.primary,
  titleColor,
  bodyColor,
}: {
  icon: IconName;
  title: string;
  body: string;
  tile?: boolean;
  color?: string;
  titleColor?: string;
  bodyColor?: string;
}) {
  return (
    <View style={styles.infoRow}>
      {tile ? (
        <View style={styles.tile}>
          <Icon name={icon} color={color} />
        </View>
      ) : (
        <View style={{ marginTop: 2 }}>
          <Icon name={icon} color={color} />
        </View>
      )}
      <View style={{ flex: 1, gap: 4 }}>
        <H2 style={titleColor ? { color: titleColor } : undefined}>{title}</H2>
        <Small style={[{ fontSize: 16, lineHeight: 24 }, bodyColor ? { color: bodyColor } : null]}>
          {body}
        </Small>
      </View>
    </View>
  );
}

/** Coloured note box with an icon (info, warnings). */
export function Note({
  icon,
  text,
  bg,
  iconColor,
  textColor = colors.text,
  border,
  bold,
}: {
  icon: IconName;
  text: string;
  bg: string;
  iconColor: string;
  textColor?: string;
  border?: string;
  bold?: boolean;
}) {
  return (
    <View style={[styles.note, { backgroundColor: bg }, border ? { borderWidth: 1, borderColor: border } : null]}>
      <Icon name={icon} color={iconColor} />
      <Text
        style={[
          type.small,
          { flex: 1, fontSize: 16, lineHeight: 24, color: textColor },
          bold && { fontWeight: '600', fontSize: 17 },
        ]}
      >
        {text}
      </Text>
    </View>
  );
}

export const styles = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  body: { paddingHorizontal: 20, paddingTop: 8, gap: 16 },
  foot: { paddingHorizontal: 20, paddingTop: 12, gap: 10, backgroundColor: colors.bg },
  topBar: {
    flexDirection: 'row',
    alignItems: 'center',
    gap: 4,
    paddingHorizontal: 12,
    paddingTop: 4,
    paddingBottom: 4,
    minHeight: 56,
    backgroundColor: colors.bg,
  },
  topTitle: { fontSize: 16, fontWeight: '600', color: colors.textMuted },
  iconBtn: { width: 48, height: 48, borderRadius: 24, alignItems: 'center', justifyContent: 'center' },
  btn: {
    flexDirection: 'row',
    alignItems: 'center',
    justifyContent: 'center',
    gap: 10,
    minHeight: 56,
    paddingVertical: 14,
    paddingHorizontal: 20,
    borderRadius: 14,
  },
  btnText: { fontSize: 18, fontWeight: '700', lineHeight: 24, textAlign: 'center', flexShrink: 1 },
  card: {
    backgroundColor: colors.card,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: 16,
    padding: 16,
    gap: 12,
  },
  switch: { width: 52, height: 32, borderRadius: 16, padding: 4 },
  knob: { width: 24, height: 24, borderRadius: 12, backgroundColor: colors.white },
  switchRow: { flexDirection: 'row', alignItems: 'center', minHeight: 60, gap: 12 },
  switchLabel: { fontSize: 18, fontWeight: '600', color: colors.text },
  num: { width: 32, height: 32, borderRadius: 16, alignItems: 'center', justifyContent: 'center' },
  numText: { color: colors.white, fontWeight: '700', fontSize: 16 },
  pill: { alignSelf: 'flex-start', paddingVertical: 4, paddingHorizontal: 10, borderRadius: 999 },
  pillText: { fontSize: 14, fontWeight: '700' },
  infoRow: { flexDirection: 'row', alignItems: 'flex-start', gap: 12 },
  tile: {
    width: 44,
    height: 44,
    borderRadius: 12,
    backgroundColor: colors.primaryTint,
    alignItems: 'center',
    justifyContent: 'center',
  },
  note: { flexDirection: 'row', alignItems: 'flex-start', gap: 12, borderRadius: 16, padding: 16 },
});
