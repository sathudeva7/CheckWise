package lk.surakshapay.notificationlistener

import android.content.Context

/**
 * How many messages were skipped because their sender is a saved contact (spec 005 FR-014).
 * One number: no text, sender, app or time. "Delete my data" resets it.
 */
object ContactSkips {
  private const val PREFS = "suraksha_notification_listener"
  private const val KEY = "contact_skips"

  fun get(context: Context): Int =
    context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getInt(KEY, 0)

  @Synchronized
  fun add(context: Context) {
    val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    prefs.edit().putInt(KEY, prefs.getInt(KEY, 0) + 1).apply()
  }

  fun reset(context: Context) {
    context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(KEY).apply()
  }
}
