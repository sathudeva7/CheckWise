// Colours and type sizes from the design prototype (docs/design/app-prototype/Main.dc.html).

export const colors = {
  primary: '#0B4F9C',
  primaryTint: '#E8F0FB',
  text: '#101828',
  textBody: '#344054',
  textMuted: '#475467',
  textFaint: '#667085',
  bg: '#F5F7FA',
  card: '#FFFFFF',
  border: '#D0D5DD',
  divider: '#EAECF0',
  quoteBg: '#F2F4F7',
  danger: '#B42318',
  dangerDark: '#912018',
  dangerBorder: '#D92D20',
  dangerTint: '#FEF3F2',
  emergency: '#7A271A',
  okBg: '#ECFDF3',
  okBorder: '#ABEFC6',
  okText: '#067647',
  okDark: '#054F31',
  okSub: '#085D3A',
  offBg: '#FEF3F2',
  offBorder: '#FECDCA',
  offSub: '#7A271A',
  noteBg: '#FFFAEB',
  noteBorder: '#FEDF89',
  noteText: '#7A2E0E',
  noteIcon: '#B54708',
  switchOff: '#98A2B3',
  white: '#FFFFFF',
} as const;

export const type = {
  h1: { fontSize: 26, lineHeight: 35, fontWeight: '700' as const, color: colors.text },
  h2: { fontSize: 19, lineHeight: 27, fontWeight: '700' as const, color: colors.text },
  lead: { fontSize: 17, lineHeight: 27, color: colors.textBody },
  small: { fontSize: 14, lineHeight: 22, color: colors.textMuted },
  label: {
    fontSize: 13,
    fontWeight: '700' as const,
    letterSpacing: 0.4,
    color: colors.textMuted,
  },
} as const;

export type Risk = 'high' | 'medium' | 'low';

/** Verdict banner colours by risk (prototype screens 10–12). */
export const riskStyle: Record<Risk, { bg: string; fg: string; pillBg: string; pillFg: string }> = {
  high: { bg: '#B42318', fg: '#FFFFFF', pillBg: '#FEE4E2', pillFg: '#912018' },
  medium: { bg: '#FEF0C7', fg: '#7A2E0E', pillBg: '#FEF0C7', pillFg: '#7A2E0E' },
  low: { bg: '#EAECF0', fg: '#344054', pillBg: '#EAECF0', pillFg: '#344054' },
};
