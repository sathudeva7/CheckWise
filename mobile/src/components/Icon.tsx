import Svg, { Circle, Path, Rect } from 'react-native-svg';

import { colors } from '../theme';

// Line icons from the design prototype (24×24, 2px stroke).
export type IconName =
  | 'shield'
  | 'settings'
  | 'back'
  | 'bell'
  | 'phone'
  | 'cloud'
  | 'lock'
  | 'info'
  | 'battery'
  | 'warning'
  | 'clipboard'
  | 'chevron'
  | 'file'
  | 'share'
  | 'call'
  | 'check'
  | 'trash'
  | 'spinner';

type Props = { name: IconName; size?: number; color?: string };

export function Icon({ name, size = 24, color = colors.text }: Props) {
  const stroke = {
    stroke: color,
    strokeWidth: 2,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    fill: 'none',
  };
  return (
    <Svg width={size} height={size} viewBox="0 0 24 24">
      {shapes(name, stroke)}
    </Svg>
  );
}

function shapes(name: IconName, s: Record<string, string | number>) {
  switch (name) {
    case 'shield':
      return (
        <>
          <Path d="M12 3l8 3v6c0 5-3.5 8.5-8 9-4.5-.5-8-4-8-9V6l8-3z" {...s} />
          <Path d="M9 12l2 2 4-4" {...s} />
        </>
      );
    case 'settings':
      return (
        <>
          <Path d="M4 7h10" {...s} />
          <Path d="M18 7h2" {...s} />
          <Circle cx="16" cy="7" r="2" {...s} />
          <Path d="M4 17h4" {...s} />
          <Path d="M12 17h8" {...s} />
          <Circle cx="10" cy="17" r="2" {...s} />
        </>
      );
    case 'back':
      return <Path d="M15 18l-6-6 6-6" {...s} />;
    case 'bell':
      return (
        <>
          <Path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4l2-2z" {...s} />
          <Path d="M10 21h4" {...s} />
        </>
      );
    case 'phone':
      return (
        <>
          <Rect x="7" y="2" width="10" height="20" rx="2" {...s} />
          <Path d="M11 18h2" {...s} />
        </>
      );
    case 'cloud':
      return <Path d="M7 18a4 4 0 0 1 0-8 5 5 0 0 1 9.6-1.5A4 4 0 1 1 17 18H7z" {...s} />;
    case 'lock':
      return (
        <>
          <Rect x="5" y="11" width="14" height="10" rx="2" {...s} />
          <Path d="M8 11V7a4 4 0 0 1 8 0v4" {...s} />
        </>
      );
    case 'info':
      return (
        <>
          <Circle cx="12" cy="12" r="9" {...s} />
          <Path d="M12 11v5" {...s} />
          <Path d="M12 8h.01" {...s} />
        </>
      );
    case 'battery':
      return (
        <>
          <Rect x="2" y="7" width="17" height="10" rx="2" {...s} />
          <Path d="M22 11v2" {...s} />
          <Path d="M6 10v4" {...s} />
          <Path d="M10 10v4" {...s} />
          <Path d="M14 10v4" {...s} />
        </>
      );
    case 'warning':
      return (
        <>
          <Path d="M12 3L2 21h20L12 3z" {...s} />
          <Path d="M12 10v5" {...s} />
          <Path d="M12 18h.01" {...s} />
        </>
      );
    case 'clipboard':
      return (
        <>
          <Rect x="6" y="4" width="12" height="17" rx="2" {...s} />
          <Path d="M9 4h6v3H9z" {...s} />
        </>
      );
    case 'chevron':
      return <Path d="M9 6l6 6-6 6" {...s} />;
    case 'file':
      return (
        <>
          <Path d="M14 3H6v18h12V7l-4-4z" {...s} />
          <Path d="M14 3v4h4" {...s} />
          <Path d="M9 13h6" {...s} />
          <Path d="M9 17h6" {...s} />
        </>
      );
    case 'share':
      return (
        <>
          <Path d="M4 12v7a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-7" {...s} />
          <Path d="M16 6l-4-4-4 4" {...s} />
          <Path d="M12 2v13" {...s} />
        </>
      );
    case 'call':
      return (
        <Path
          d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2z"
          {...s}
        />
      );
    case 'check':
      return <Path d="M5 12l5 5 9-10" {...s} />;
    case 'trash':
      return (
        <>
          <Path d="M4 7h16" {...s} />
          <Path d="M9 7V4h6v3" {...s} />
          <Path d="M6 7l1 14h10l1-14" {...s} />
        </>
      );
    case 'spinner':
      return <Path d="M12 3a9 9 0 1 1-9 9" {...s} />;
  }
}
