package lk.surakshapay.notificationlistener

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

/**
 * Spec 005 FR-007, SC-005: the app only asks "is this sender saved". Nothing from the contact
 * list (a name, a number, a list) can come back through these types.
 */
class ContactPrivacyTest {

  @Test fun theRealLookupAsksForTheIdColumnOnly() {
    assertArrayEquals(arrayOf("_id"), AndroidContactLookup.PROJECTION)
  }

  @Test fun everyLookupFunctionAnswersYesOrNo() {
    val methods = ContactLookup::class.java.declaredMethods
    assertEquals(setOf("numberSaved", "nameSaved", "linkResolves"), methods.map { it.name }.toSet())
    for (m in methods) assertEquals(m.name, Boolean::class.javaPrimitiveType, m.returnType)
  }

  @Test fun decideReturnsOnlyADecision() {
    val decide = ContactCheck::class.java.declaredMethods.first { it.name == "decide" }
    assertEquals(Decision::class.java, decide.returnType)
    assertEquals(setOf("NOT_ALLOWED", "SAVED_CONTACT", "UNKNOWN"), Decision.values().map { it.name }.toSet())
  }
}
