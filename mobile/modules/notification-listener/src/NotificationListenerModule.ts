import { NativeModule, requireOptionalNativeModule } from 'expo';

import type { NotificationListenerEvents } from './NotificationListener.types';

declare class NotificationListenerModule extends NativeModule<NotificationListenerEvents> {
  isAccessGranted(): boolean;
  openAccessSettings(): void;
  getWatchedPackages(): string[];
  setWatchedPackages(packages: string[]): void;
  openBatterySettings(): void;
  isIgnoringBatteryOptimizations(): boolean;
  postAlert(id: string, title: string, body: string, high: boolean): void;
  cancelAlert(id: string): void;
  areAlertsAllowed(): boolean;
  isContactLookupAllowed(): boolean;
  isSavedContact(packageName: string, sender: string | null): boolean;
  getContactSkips(): number;
  resetContactSkips(): void;
}

/** Stand-in on platforms without the Kotlin module (iPhone): every call does nothing. */
const unavailable = {
  isAccessGranted: () => false,
  openAccessSettings: () => {},
  getWatchedPackages: () => [],
  setWatchedPackages: () => {},
  openBatterySettings: () => {},
  isIgnoringBatteryOptimizations: () => false,
  postAlert: () => {},
  cancelAlert: () => {},
  areAlertsAllowed: () => false,
  isContactLookupAllowed: () => false,
  isSavedContact: () => false,
  getContactSkips: () => 0,
  resetContactSkips: () => {},
  addListener: () => ({ remove: () => {} }),
} as unknown as NotificationListenerModule;

// Android only. Loads the Kotlin module from the JSI; elsewhere the stand-in above is used, because
// requireNativeModule would throw on iPhone and crash the app (spec 003 research R8).
export default requireOptionalNativeModule<NotificationListenerModule>('NotificationListener') ??
  unavailable;
