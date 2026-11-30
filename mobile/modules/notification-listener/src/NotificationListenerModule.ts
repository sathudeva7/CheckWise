import { NativeModule, requireNativeModule } from 'expo';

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

// Android only. Loads the Kotlin module from the JSI.
export default requireNativeModule<NotificationListenerModule>('NotificationListener');
