// Screen spacing maths, kept free of React Native imports so it can be unit tested.

/**
 * Height to leave for Android's status bar.
 *
 * React Native measures it while the app starts and gets 0 when the window is not on screen yet,
 * which put the top bar under the clock. Android's own fixed value does not depend on timing, so
 * take the larger of the two.
 */
export function topInset(measured: number | null | undefined, fromSystem: number | null | undefined): number {
  return Math.max(measured ?? 0, fromSystem ?? 0) || 24;
}

/**
 * Space to add under a screen so the keyboard does not cover it.
 *
 * `fullHeight` is the screen's height with the keyboard closed and `height` its height now. Some
 * phones already shrink the screen for the keyboard: only the part still covered is added.
 */
export function keyboardPadding(keyboard: number, fullHeight: number, height: number): number {
  return Math.max(0, keyboard - Math.max(0, fullHeight - height));
}

/**
 * Where to scroll so the box being typed in sits above the keyboard, or null when it already
 * shows. Positions are in window coordinates: the scroll view's visible part ends at `viewBottom`
 * and the box ends at `fieldBottom`. `margin` leaves room for the hint line under the box.
 */
export function revealScroll(scrollY: number, viewBottom: number, fieldBottom: number, margin: number): number | null {
  const over = fieldBottom + margin - viewBottom;
  return over > 0 ? scrollY + over : null;
}
