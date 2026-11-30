package lk.surakshapay.notificationlistener

import org.junit.Assert.assertEquals
import org.junit.Test

/** Spec 005: is the sender of a message a saved contact? Decided with a fake lookup, no phone. */
class ContactCheckTest {

  private class FakeLookup(
    val numbers: Set<String> = emptySet(),
    val names: Set<String> = emptySet(),
    val links: Set<String> = emptySet(),
    val fail: Boolean = false,
  ) : ContactLookup {
    override fun numberSaved(number: String): Boolean {
      if (fail) throw SecurityException("no access")
      return number in numbers
    }
    override fun nameSaved(displayName: String): Boolean {
      if (fail) throw SecurityException("no access")
      return displayName in names
    }
    override fun linkResolves(uri: String): Boolean {
      if (fail) throw SecurityException("no access")
      return uri in links
    }
  }

  private val sms = "com.google.android.apps.messaging"
  private val chat = "com.example.chat" // stands for an app put on the name-rule list
  private val amma = FakeLookup(numbers = setOf("0771234567"), names = setOf("Amma"))

  private fun decide(
    lookup: ContactLookup,
    sender: String?,
    pkg: String = sms,
    link: String? = null,
    allowed: Boolean = true,
    nameRuleApps: Set<String> = setOf(chat),
  ) = ContactCheck.decide(allowed, lookup, pkg, sender, link, nameRuleApps)

  // --- classify (T006) ---

  @Test fun numbersWithSpacesDashesAndPlusAreNumbers() {
    for (s in listOf("0771234567", "+94771234567", "077 123 4567", "077-123-4567", "+94 77 123 4567", "(077) 1234567")) {
      assertEquals(s, SenderKind.NUMBER, ContactCheck.classify(s))
    }
  }

  @Test fun numbersWrappedInDirectionMarksAreNumbers() {
    // Chat apps wrap numbers in invisible direction marks and use no-break spaces.
    assertEquals(SenderKind.NUMBER, ContactCheck.classify("‪+94 77 123 4567‬"))
  }

  @Test fun fewerThanSevenDigitsIsAName() {
    assertEquals(SenderKind.NAME, ContactCheck.classify("12345"))
    assertEquals(SenderKind.NAME, ContactCheck.classify("BOC"))
    assertEquals(SenderKind.NAME, ContactCheck.classify("Amma 2"))
  }

  @Test fun tildeNameIsAChosenName() {
    assertEquals(SenderKind.CHOSEN_NAME, ContactCheck.classify("~Kasun"))
    assertEquals(SenderKind.CHOSEN_NAME, ContactCheck.classify(" ~ Amma"))
  }

  @Test fun nullAndBlankAreNone() {
    assertEquals(SenderKind.NONE, ContactCheck.classify(null))
    assertEquals(SenderKind.NONE, ContactCheck.classify("   "))
  }

  // --- normalise (T006, SC-003) ---

  @Test fun theFourSriLankanFormatsGiveOneValue() {
    val forms = listOf("0771234567", "+94771234567", "077 123 4567", "94771234567")
    assertEquals(setOf("+94771234567"), forms.map { ContactCheck.normalise(it) }.toSet())
    assertEquals("+94771234567", ContactCheck.normalise("0094 77 123 4567"))
  }

  @Test fun otherNumbersKeepTheirDigits() {
    assertEquals("+447911123456", ContactCheck.normalise("+44 7911 123456"))
    assertEquals("1234567", ContactCheck.normalise("123-4567"))
  }

  // --- decide (T008) ---

  @Test fun noPermissionComesFirst() {
    assertEquals(Decision.NOT_ALLOWED, decide(amma, "0771234567", allowed = false))
    assertEquals(Decision.NOT_ALLOWED, decide(amma, "0779876543", allowed = false))
  }

  @Test fun aContactLinkThatResolvesIsASavedContact() {
    val link = "content://com.android.contacts/contacts/lookup/abc/1"
    val lookup = FakeLookup(links = setOf(link))
    assertEquals(Decision.SAVED_CONTACT, decide(lookup, "Amma", link = link))
    assertEquals(Decision.UNKNOWN, decide(lookup, "Amma", link = "content://com.android.contacts/contacts/lookup/zzz/9"))
  }

  @Test fun aTelLinkIsLookedUpAsANumber() {
    assertEquals(Decision.SAVED_CONTACT, decide(amma, "Amma", link = "tel:+94771234567"))
    assertEquals(Decision.UNKNOWN, decide(amma, "Someone", link = "tel:+94779876543"))
  }

  @Test fun aSavedNumberIsRecognisedInEveryFormat() {
    for (s in listOf("0771234567", "+94771234567", "077 123 4567", "94771234567")) {
      assertEquals(s, Decision.SAVED_CONTACT, decide(amma, s))
    }
    // The contact may also be saved in the international form.
    val international = FakeLookup(numbers = setOf("+94771234567"))
    assertEquals(Decision.SAVED_CONTACT, decide(international, "0771234567"))
  }

  @Test fun aNameCountsOnlyForAppsOnTheNameRuleList() {
    assertEquals(Decision.SAVED_CONTACT, decide(amma, "Amma", pkg = chat))
    assertEquals(Decision.UNKNOWN, decide(amma, "Amma", pkg = "com.other.chat"))
  }

  @Test fun anSmsSenderNameEqualToAContactNameIsUnknown() {
    // An SMS sender name is chosen by the sender: it never proves a saved contact.
    assertEquals(Decision.UNKNOWN, decide(amma, "Amma", pkg = sms))
    assertEquals(Decision.UNKNOWN, decide(amma, "Amma", pkg = sms, nameRuleApps = ContactCheck.NAME_RULE_APPS))
  }

  @Test fun smsAppsAreNeverOnTheNameRuleList() {
    for (pkg in listOf("com.google.android.apps.messaging", "com.samsung.android.messaging", "com.android.mms")) {
      assertEquals(false, pkg in ContactCheck.NAME_RULE_APPS)
    }
  }

  @Test fun aChosenNameIsUnknownForEveryApp() {
    val lookup = FakeLookup(names = setOf("~Amma", "Amma"))
    assertEquals(Decision.UNKNOWN, decide(lookup, "~Amma", pkg = chat))
    assertEquals(Decision.UNKNOWN, decide(lookup, "~Amma", pkg = sms))
  }

  @Test fun aLookupErrorGivesUnknown() {
    val broken = FakeLookup(fail = true)
    assertEquals(Decision.UNKNOWN, decide(broken, "0771234567"))
    assertEquals(Decision.UNKNOWN, decide(broken, "Amma", pkg = chat))
    assertEquals(Decision.UNKNOWN, decide(broken, "Amma", link = "content://com.android.contacts/contacts/lookup/abc/1"))
  }

  @Test fun aContactWithNoPhoneNumberIsUnknownForANumberSender() {
    val emailOnly = FakeLookup(names = setOf("Nimal"))
    assertEquals(Decision.UNKNOWN, decide(emailOnly, "0771234567"))
  }

  // --- unknown senders still go on (T019, US2) ---

  @Test fun unknownSendersAreUnknown() {
    assertEquals(Decision.UNKNOWN, decide(amma, "0779876543"))
    assertEquals(Decision.UNKNOWN, decide(amma, "BOC"))
    assertEquals(Decision.UNKNOWN, decide(amma, "BOC", pkg = chat))
    assertEquals(Decision.UNKNOWN, decide(amma, null))
    assertEquals(Decision.UNKNOWN, decide(amma, ""))
  }
}
