package lk.surakshapay.notificationlistener

import android.content.Context
import android.content.Intent
import android.os.Bundle
import android.util.Log
import com.facebook.react.HeadlessJsTaskService
import com.facebook.react.bridge.Arguments
import com.facebook.react.jstasks.HeadlessJsTaskConfig

/**
 * Runs the JavaScript task `SurakshaIncoming` for one message, or a retry, whether the app is
 * open, in the background or swiped away (spec 003 research R1). React Native starts the app's
 * JavaScript without a screen if it is not running. The message is passed in the intent and is
 * not kept here; JavaScript decides what happens to it.
 */
class IncomingMessageTaskService : HeadlessJsTaskService() {

  override fun getTaskConfig(intent: Intent?): HeadlessJsTaskConfig? {
    val extras = intent?.extras ?: return null
    return HeadlessJsTaskConfig(TASK_NAME, Arguments.fromBundle(extras), TIMEOUT_MS, true)
  }

  companion object {
    const val TASK_NAME = "SurakshaIncoming"
    private const val TIMEOUT_MS = 30_000L
    private const val TAG = "SurakshaTask"

    fun start(context: Context, extras: Bundle) {
      try {
        context.startService(Intent(context, IncomingMessageTaskService::class.java).putExtras(extras))
        acquireWakeLockNow(context)
      } catch (e: IllegalStateException) {
        // Android refused to start a service from the background. Should not happen while the
        // listener is bound; logged so it shows up in testing.
        Log.w(TAG, "could not start the background task", e)
      }
    }
  }
}
