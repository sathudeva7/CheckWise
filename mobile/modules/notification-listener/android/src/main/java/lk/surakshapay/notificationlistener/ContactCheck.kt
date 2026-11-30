package lk.surakshapay.notificationlistener

import android.Manifest
import android.content.Context
import android.content.pm.PackageManager

enum class Decision { NOT_ALLOWED, SAVED_CONTACT, UNKNOWN }

enum class SenderKind { NUMBER, CHOSEN_NAME, NAME, NONE }

/**
 * Is the sender of a message a saved contact? (spec 005, research R3)
 *
 * A saved contact's message is not read further. The order is: permission, a contact link on the
 * notification, a number lookup, the name rule, and otherwise UNKNOWN, which sends the message on
 * to the on-device filter of spec 003. When in doubt the answer is UNKNOWN.
 *
 * Nothing here logs, and nothing but the [Decision] is returned (FR-007).
 */
object ContactCheck {

  /**
   * Apps for which a sender shown as a name may be matched against contact names. Only an app
   * that never shows a name the sender chose for an unsaved sender may be listed, and never an
   * SMS app: an SMS sender name ("BOC", "Amma") is chosen by the sender. Empty until a phone
   * test proves an app qualifies (spec 005 tasks T005, T031).
   */
  val NAME_RULE_APPS: Set<String> = emptySet()

  fun allowed(context: Context): Boolean =
    context.checkSelfPermission(Manifest.permission.READ_CONTACTS) == PackageManager.PERMISSION_GRANTED

  fun decide(
    allowed: Boolean,
    lookup: ContactLookup,
    packageName: String,
    sender: String?,
    personUri: String?,
    nameRuleApps: Set<String> = NAME_RULE_APPS,
  ): Decision {
    if (!allowed) return Decision.NOT_ALLOWED
    return try {
      if (saved(lookup, packageName, sender, personUri, nameRuleApps)) Decision.SAVED_CONTACT
      else Decision.UNKNOWN
    } catch (e: Exception) {
      Decision.UNKNOWN
    }
  }

  private fun saved(
    lookup: ContactLookup,
    packageName: String,
    sender: String?,
    personUri: String?,
    nameRuleApps: Set<String>,
  ): Boolean {
    if (personUri != null) {
      if (personUri.startsWith("tel:", ignoreCase = true)) {
        if (numberSaved(lookup, personUri.substring(4))) return true
      } else if (lookup.linkResolves(personUri)) {
        return true
      }
    }
    return when (classify(sender)) {
      SenderKind.NUMBER -> numberSaved(lookup, sender!!)
      SenderKind.NAME -> packageName in nameRuleApps && lookup.nameSaved(clean(sender!!))
      SenderKind.CHOSEN_NAME, SenderKind.NONE -> false
    }
  }

  private fun numberSaved(lookup: ContactLookup, number: String): Boolean =
    variants(number).any { lookup.numberSaved(it) }

  fun classify(sender: String?): SenderKind {
    val s = sender?.let { clean(it) }
    if (s.isNullOrEmpty()) return SenderKind.NONE
    if (s.startsWith("~")) return SenderKind.CHOSEN_NAME
    val numberLike = s.all { it.isDigit() || it in " -()." || it == '+' } && s.lastIndexOf('+') <= 0
    return if (numberLike && s.count { it.isDigit() } >= MIN_DIGITS) SenderKind.NUMBER else SenderKind.NAME
  }

  /** One form for the ways a Sri Lankan number is written: +94 and nine digits. */
  fun normalise(number: String): String {
    val s = clean(number)
    val plus = s.startsWith("+")
    val digits = s.filter { it.isDigit() }
    return when {
      plus -> "+$digits"
      digits.startsWith("0094") && digits.length == 13 -> "+" + digits.substring(2)
      digits.startsWith("94") && digits.length == 11 -> "+$digits"
      digits.startsWith("0") && digits.length == 10 -> "+94" + digits.substring(1)
      else -> digits
    }
  }

  /** The forms to try in the lookup: the phone may hold the local or the international one. */
  private fun variants(number: String): List<String> {
    val n = normalise(number)
    val local = if (n.startsWith("+94") && n.length == 12) "0" + n.substring(3) else null
    return listOfNotNull(n, local).distinct()
  }

  /** Chat apps wrap numbers in invisible direction marks and use no-break spaces. */
  private fun clean(s: String): String =
    s.filterNot { it in INVISIBLE }.replace(' ', ' ').replace(' ', ' ').trim()

  private const val MIN_DIGITS = 7
  private const val INVISIBLE = "‎‏‪‫‬‭‮⁦⁧⁨⁩﻿"
}
