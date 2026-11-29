package lk.surakshapay.notificationlistener

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.os.Build

/**
 * The app's own alerts (prototype screens 8 and 9).
 *
 * High risk uses a high-importance channel, so Android shows a heads-up alert over the message.
 * Medium risk uses a low-importance channel: a quiet notification. Low risk never alerts.
 * Tapping an alert opens `suraksha-pay://alert/<id>`, which the app turns into the verdict screen.
 */
object ScamAlerts {
  private const val CHANNEL_HIGH = "scam_high"
  private const val CHANNEL_MEDIUM = "scam_medium"

  fun post(context: Context, id: String, title: String, body: String, high: Boolean) {
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    ensureChannels(manager)

    val open = Intent(Intent.ACTION_VIEW, Uri.parse("suraksha-pay://alert/$id"))
      .setPackage(context.packageName)
      .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP)
    val pending = PendingIntent.getActivity(
      context,
      id.hashCode(),
      open,
      PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    )

    val builder = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      Notification.Builder(context, if (high) CHANNEL_HIGH else CHANNEL_MEDIUM)
    } else {
      @Suppress("DEPRECATION")
      Notification.Builder(context).setPriority(
        if (high) Notification.PRIORITY_HIGH else Notification.PRIORITY_LOW
      )
    }
    val notification = builder
      .setSmallIcon(android.R.drawable.ic_dialog_alert)
      .setContentTitle(title)
      .setContentText(body)
      .setStyle(Notification.BigTextStyle().bigText(body))
      .setCategory(Notification.CATEGORY_MESSAGE)
      .setColor(if (high) 0xFFB42318.toInt() else 0xFFB54708.toInt())
      .setContentIntent(pending)
      .setAutoCancel(true)
      .build()
    manager.notify(id.hashCode(), notification)
  }

  /** Removes an alert or notice that is still showing (for example "could not check"). */
  fun cancel(context: Context, id: String) {
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    manager.cancel(id.hashCode())
  }

  /** False when the user blocked the app's notifications, so alerts cannot appear. */
  fun allowed(context: Context): Boolean {
    val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
    return manager.areNotificationsEnabled()
  }

  private fun ensureChannels(manager: NotificationManager) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) return
    if (manager.getNotificationChannel(CHANNEL_HIGH) == null) {
      manager.createNotificationChannel(
        NotificationChannel(CHANNEL_HIGH, "Scam warnings", NotificationManager.IMPORTANCE_HIGH).apply {
          description = "Shown when a new message is very likely a scam"
        }
      )
    }
    if (manager.getNotificationChannel(CHANNEL_MEDIUM) == null) {
      manager.createNotificationChannel(
        NotificationChannel(CHANNEL_MEDIUM, "Be careful", NotificationManager.IMPORTANCE_LOW).apply {
          description = "Shown quietly when a new message has a warning sign"
        }
      )
    }
  }
}
