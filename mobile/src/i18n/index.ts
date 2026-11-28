// App text in English, Sinhala and Tamil, copied from the design prototype.
// DRAFT: the Sinhala and Tamil text must be reviewed by a native speaker before user testing.
// Verdict wording (titles, scam types, warning signs, steps) mirrors backend/app/data/templates/;
// once the app calls /app/check, those lines come from the backend reply instead of this file.
import strings from './strings.json';

export type Lang = 'en' | 'si' | 'ta';
export type StringKey = keyof typeof strings.en;
export type Strings = Record<StringKey, string>;

const tables: Record<Lang, Strings> = {
  en: strings.en,
  si: { ...strings.en, ...strings.si },
  ta: { ...strings.en, ...strings.ta },
};

export function stringsFor(lang: Lang): Strings {
  return tables[lang];
}

/** Replaces `{name}` placeholders, e.g. fill(t.step, { n: 2 }). */
export function fill(template: string, values: Record<string, string | number>): string {
  return template.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in values ? String(values[key]) : match
  );
}

export const languages: { code: Lang; native: string; latin: string }[] = [
  { code: 'si', native: 'සිංහල', latin: 'Sinhala' },
  { code: 'ta', native: 'தமிழ்', latin: 'Tamil' },
  { code: 'en', native: 'English', latin: '' },
];
