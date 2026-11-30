package lk.surakshapay.notificationlistener

import android.content.Context
import android.net.Uri
import android.provider.ContactsContract

/**
 * The only way to the phone's contacts (spec 005 FR-007). Every question is answered with yes or
 * no: no name, number or list ever comes back.
 */
interface ContactLookup {
  fun numberSaved(number: String): Boolean
  fun nameSaved(displayName: String): Boolean
  /** True when `uri` is a link into the phone's contacts that still points to a contact. */
  fun linkResolves(uri: String): Boolean
}

class AndroidContactLookup(private val context: Context) : ContactLookup {

  override fun numberSaved(number: String): Boolean =
    exists(Uri.withAppendedPath(ContactsContract.PhoneLookup.CONTENT_FILTER_URI, Uri.encode(number)), null, null)

  override fun nameSaved(displayName: String): Boolean =
    exists(
      ContactsContract.Contacts.CONTENT_URI,
      "${ContactsContract.Contacts.DISPLAY_NAME} = ?",
      arrayOf(displayName)
    )

  override fun linkResolves(uri: String): Boolean {
    val parsed = Uri.parse(uri)
    if (parsed.scheme != "content" || parsed.authority != ContactsContract.AUTHORITY) return false
    return exists(parsed, null, null)
  }

  private fun exists(uri: Uri, selection: String?, args: Array<String>?): Boolean =
    context.contentResolver.query(uri, PROJECTION, selection, args, null)?.use { it.moveToFirst() }
      ?: false

  companion object {
    /** The only column ever asked for: the row id. Fixed by ContactPrivacyTest. */
    val PROJECTION = arrayOf("_id")
  }
}
