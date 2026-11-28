package lk.surakshapay.notificationlistener

import android.content.Context

/** The apps whose notifications the user chose to have checked, kept in SharedPreferences. */
object WatchedApps {
  private const val PREFS = "suraksha_notification_listener"
  private const val KEY = "watched_packages"

  fun get(context: Context): Set<String> =
    context.getSharedPreferences(PREFS, Context.MODE_PRIVATE).getStringSet(KEY, emptySet())
      ?: emptySet()

  fun set(context: Context, packages: Collection<String>) {
    context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
      .edit()
      .putStringSet(KEY, packages.toSet())
      .apply()
  }

  fun contains(context: Context, packageName: String): Boolean = packageName in get(context)
}
