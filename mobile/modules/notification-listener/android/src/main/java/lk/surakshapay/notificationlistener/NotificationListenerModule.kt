package lk.surakshapay.notificationlistener

import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.PowerManager
import android.provider.Settings
import expo.modules.kotlin.exception.Exceptions
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import java.lang.ref.WeakReference

/** JavaScript API: requireNativeModule('NotificationListener'). */
class NotificationListenerModule : Module() {
  private val context: Context
    get() = appContext.reactContext ?: throw Exceptions.ReactContextLost()

  override fun definition() = ModuleDefinition {
    Name("NotificationListener")

    Events(EVENT_NOTIFICATION)

    OnStartObserving {
      val module = WeakReference(this@NotificationListenerModule)
      NotificationBridge.setListener { payload ->
        module.get()?.sendEvent(EVENT_NOTIFICATION, payload)
      }
    }

    OnStopObserving {
      NotificationBridge.setListener(null)
    }

    /** True when the user has turned on Notification access for this app. */
    Function("isAccessGranted") {
      val enabled = Settings.Secure.getString(
        context.contentResolver,
        "enabled_notification_listeners"
      ) ?: ""
      val ours = ComponentName(context, SurakshaNotificationListenerService::class.java)
      enabled.split(":").any { ComponentName.unflattenFromString(it) == ours }
    }

    /** Opens Android's Notification access screen; Android does the switching. */
    Function("openAccessSettings") {
      val intent = Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      context.startActivity(intent)
    }

    Function("getWatchedPackages") {
      WatchedApps.get(context).toList()
    }

    Function("setWatchedPackages") { packages: List<String> ->
      WatchedApps.set(context, packages)
    }

    /** Opens Android's battery optimisation list, where the user lets Suraksha-Pay keep running. */
    Function("openBatterySettings") {
      val intent = Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      context.startActivity(intent)
    }

    Function("isIgnoringBatteryOptimizations") {
      val power = context.getSystemService(Context.POWER_SERVICE) as PowerManager
      power.isIgnoringBatteryOptimizations(context.packageName)
    }

    /** Posts the app's own scam alert; `high` = heads-up alert, otherwise a quiet notification. */
    Function("postAlert") { id: String, title: String, body: String, high: Boolean ->
      ScamAlerts.post(context, id, title, body, high)
    }

    Function("cancelAlert") { id: String ->
      ScamAlerts.cancel(context, id)
    }

    Function("areAlertsAllowed") {
      ScamAlerts.allowed(context)
    }

    /** True when the app may ask the phone whether a sender is a saved contact (spec 005). */
    Function("isContactLookupAllowed") {
      ContactCheck.allowed(context)
    }

    /**
     * Judges a stored sender again (a message waiting for a retry). Answers yes or no only;
     * false when the lookup is not allowed.
     */
    Function("isSavedContact") { packageName: String, sender: String? ->
      ContactCheck.decide(
        ContactCheck.allowed(context),
        AndroidContactLookup(context),
        packageName,
        sender,
        null
      ) == Decision.SAVED_CONTACT
    }

    /** Messages skipped because their sender is a saved contact: a count, nothing else. */
    Function("getContactSkips") {
      ContactSkips.get(context)
    }

    Function("resetContactSkips") {
      ContactSkips.reset(context)
    }
  }

  companion object {
    const val EVENT_NOTIFICATION = "onNotification"
  }
}
