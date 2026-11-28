/** App configuration. `EXPO_PUBLIC_` variables are inlined at build time (see `.env.example`). */
export const API_URL = (process.env.EXPO_PUBLIC_API_URL ?? 'http://localhost:8000').replace(/\/+$/, '');

/** The app gives up on a check after this long (spec 002 FR-018; contracts/app-api.md). */
export const CHECK_TIMEOUT_MS = 15_000;

/** Longest text the server accepts (spec 002 FR-014). */
export const MAX_TEXT_LENGTH = 4000;
