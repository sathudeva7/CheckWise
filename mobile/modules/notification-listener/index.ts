import type { CapturedNotification } from './src/NotificationListener.types';
import NotificationListenerModule from './src/NotificationListenerModule';

export type { CapturedNotification } from './src/NotificationListener.types';

/** True when the user has turned on Notification access for Suraksha-Pay. */
export function isAccessGranted(): boolean {
  return NotificationListenerModule.isAccessGranted();
}

/** Opens Android's Notification access screen. */
export function openAccessSettings(): void {
  NotificationListenerModule.openAccessSettings();
}

export function getWatchedPackages(): string[] {
  return NotificationListenerModule.getWatchedPackages();
}

/** Only notifications from these apps are passed on; all others are dropped by the service. */
export function setWatchedPackages(packages: string[]): void {
  NotificationListenerModule.setWatchedPackages(packages);
}

/** Opens Android's battery optimisation list (prototype screen 6). */
export function openBatterySettings(): void {
  NotificationListenerModule.openBatterySettings();
}

export function isIgnoringBatteryOptimizations(): boolean {
  return NotificationListenerModule.isIgnoringBatteryOptimizations();
}

/**
 * Posts the app's own alert. `high` shows a heads-up alert; otherwise it is a quiet notification.
 * Tapping it opens suraksha-pay://alert/<id>.
 */
export function postAlert(id: string, title: string, body: string, high: boolean): void {
  NotificationListenerModule.postAlert(id, title, body, high);
}

/** Removes an alert or notice that is still showing. */
export function cancelAlert(id: string): void {
  NotificationListenerModule.cancelAlert(id);
}

/** False when the user blocked the app's notifications: alerts cannot appear. */
export function areAlertsAllowed(): boolean {
  return NotificationListenerModule.areAlertsAllowed();
}

export type Subscription = ReturnType<typeof NotificationListenerModule.addListener>;

export function addNotificationListener(
  listener: (event: CapturedNotification) => void
): Subscription {
  return NotificationListenerModule.addListener('onNotification', listener);
}
