package metrobloom

import android.graphics.Bitmap
import android.os.Build
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.ExperimentalTestApi
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.SemanticsNodeInteraction
import androidx.compose.ui.test.junit4.accessibility.enableAccessibilityChecks
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.assertIsEnabled
import androidx.compose.ui.test.assertIsNotEnabled
import androidx.compose.ui.test.hasClickAction
import androidx.compose.ui.test.hasContentDescription
import androidx.compose.ui.test.hasScrollToNodeAction
import androidx.compose.ui.test.hasSetTextAction
import androidx.compose.ui.test.hasText
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.hasScrollToIndexAction
import androidx.compose.ui.test.isFocused
import androidx.compose.ui.test.performTouchInput
import androidx.compose.ui.test.swipeLeft
import androidx.compose.ui.test.swipeUp
import androidx.compose.ui.test.onFirst
import androidx.compose.ui.test.onNodeWithContentDescription
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performScrollTo
import androidx.compose.ui.test.performScrollToNode
import androidx.compose.ui.test.performTextReplacement
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import android.content.Intent
import androidx.core.view.WindowCompat
import androidx.core.view.WindowInsetsCompat
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import metrobloom.lib.Me
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertNotEquals
import metrobloom.lib.Api
import metrobloom.lib.Store
import metrobloom.lib.Updates
import metrobloom.you.offerOwnNumber
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Rule
import org.junit.Test

/** The real app against the test server of this project (backend/tests/e2e_server.py on port 8001). First: adb reverse tcp:8001 tcp:8001 */
@OptIn(ExperimentalTestApi::class)
class ShopTest {
    @get:Rule val rule = createEmptyComposeRule()
    private val phone = InstrumentationRegistry.getInstrumentation()
    private val site = "http://127.0.0.1:8001"
    private lateinit var app: ActivityScenario<MainActivity>

    @Before fun open() {
        Api.site = site
        phone.runOnMainSync { Store.cart.forEach { Store.setQty(it.size_id, 0) }; Store.saved.forEach { Store.save(it, false) }; Store.clearSearches(); Store.forget(); Store.welcome(true) }
        offerOwnNumber = false
        if (Build.VERSION.SDK_INT >= 34) rule.enableAccessibilityChecks()
    }

    /** Most tests start in the shop, as on every opening after the first. */
    private fun shop() { app = ActivityScenario.launch(MainActivity::class.java); see("Big plants, brought home") }

    @After fun close() { if (::app.isInitialized) app.close() }

    private fun see(text: String, part: Boolean = false) = rule.waitUntil(15_000) { rule.onAllNodes(hasText(text, substring = part)).fetchSemanticsNodes().isNotEmpty() }
    private fun press(text: String): SemanticsNodeInteraction = rule.onAllNodes(hasText(text) and hasClickAction()).onFirst().performClick()
    private fun tab(name: String) { press(name); rule.waitForIdle() }
    private fun scrollTo(text: String) = rule.onAllNodes(hasScrollToNodeAction()).onFirst().performScrollToNode(hasText(text))

    /** Kept in the app's own folder, to be looked at after the run. */
    private fun picture(name: String) {
        rule.waitForIdle()
        Thread.sleep(700) // photos fade in from the server
        val to = File(phone.targetContext.getExternalFilesDir(null), "$name.png")
        to.outputStream().use { phone.uiAutomation.takeScreenshot().compress(Bitmap.CompressFormat.PNG, 90, it) }
    }

    /** What the SMS would say. */
    private fun code(number: String) = Regex("\\d{6}").find(URL("$site/test/code/$number").readText())!!.value
    private fun type(text: String) = rule.onNode(hasSetTextAction()).performTextReplacement(text)
    /** Only newer phones ask, and only until someone said yes. */
    private fun notNow(name: String) { if (Updates.mustAsk(phone.targetContext)) { see("Know when your plants come"); picture(name); press("Not now") } }
    private val newNumber = "98${(10_000_000..99_999_999).random()}"

    private fun firstTime() {
        phone.runOnMainSync { Store.welcome(false) }
        app = ActivityScenario.launch(MainActivity::class.java)
        see("Sign up or log in")
    }

    @Test fun signing_up_the_first_time_it_opens() {
        firstTime(); picture("w1-first")
        type("12"); press("Continue"); rule.waitUntil(10_000) { rule.onAllNodes(SemanticsMatcher.keyIsDefined(SemanticsProperties.Error)).fetchSemanticsNodes().isNotEmpty() }; picture("w2-wrong")
        type(newNumber); rule.onNode(hasSetTextAction()).performClick(); Thread.sleep(1200); picture("w3-keyboard")
        press("Continue"); see("Enter the code"); picture("w4-code")
        app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("Sign up or log in"); see(newNumber)
        press("Continue"); see("Enter the code")
        app.recreate(); see("Test version. Your code is ${code(newNumber)}.")
        val right = code(newNumber)
        type(if (right == "000000") "111111" else "000000"); see("That code is not right. Please check it and try again."); picture("w5-wrong-code"); assertNull(Store.me)
        press("Send a new code"); rule.waitUntil(10_000) { code(newNumber) != right }
        type(code(newNumber)) // the sixth digit sends it
        see("What is your name?"); assertEquals("+91$newNumber", Store.me?.phone); picture("w7-name")
        app.recreate(); see("What is your name?"); type(" Meenakshi "); press("Continue"); notNow("w8-updates")
        see("Big plants, brought home"); assertEquals("Meenakshi", Store.me?.name)
        app.recreate(); see("Big plants, brought home")
    }

    @Test fun signing_up_can_wait_even_without_a_connection() {
        firstTime(); Api.site = "http://127.0.0.1:1" // then wait for the keyboard, which moves the button
        type(newNumber); Thread.sleep(1200); press("Continue")
        see("No connection. Please check your internet and try again."); picture("w6-offline")
        Api.site = site
        press("Look around first"); see("Big plants, brought home"); assertNull(Store.me)
    }

    private fun says(text: String) = rule.onAllNodes(hasContentDescription(text)).onFirst()
    private fun seeSays(text: String) = rule.waitUntil(15_000) { rule.onAllNodes(hasContentDescription(text)).fetchSemanticsNodes().isNotEmpty() }

    @Test fun buying_from_a_category_to_the_cart() {
        shop(); picture("1-home")
        rule.onAllNodes(hasText("Fruit trees") and hasClickAction()).onFirst().performScrollTo().performClick()
        see("2 plants"); picture("2-category")
        press("Lemon tree"); see("Delivery"); picture("3-plant")
        press("Large"); see("₹1,599")
        rule.onAllNodes(hasScrollToIndexAction()).onFirst().performTouchInput { swipeLeft() }; rule.waitForIdle(); picture("4-swiped")
        press("Height"); rule.waitForIdle(); rule.onNodeWithContentDescription("Drawn to scale: a plant of 120 cm next to a person of 165 cm.").assertIsDisplayed(); picture("5-height")
        press("Add to cart"); see("View cart"); says("One more Lemon tree").performClick(); picture("6-added")
        rule.onNodeWithText("What it needs").performScrollTo(); picture("7-needs")
        press("View cart"); see("₹3,247"); picture("8-cart") // 2 x 1,599 + 49
        rule.onNodeWithText("Checkout").assertIsEnabled()
        says("One less Lemon tree").performClick(); see("₹1,648")
        // What is in the cart is still there after the app was closed.
        app.recreate(); see("₹1,648")
        says("Remove Lemon tree").performClick(); see("Lemon tree removed"); picture("9-undo")
        press("Undo"); see("₹1,648")
        says("Remove Lemon tree").performClick(); see("Your cart is empty")
    }

    @Test fun adding_from_a_card() {
        shop()
        scrollTo("Not sure what to pick?"); says("Add Lemon tree, choose a size").performScrollTo().performClick()
        see("Choose a size"); says("Add Lemon tree, Medium, 90 cm").performClick(); seeSays("One more Lemon tree"); picture("c1-sizes")
        press("Done"); rule.waitUntil(5_000) { rule.onAllNodes(hasText("Choose a size")).fetchSemanticsNodes().isEmpty() }
        says("Add Marigold, Small, 30 cm").performScrollTo().performClick(); seeSays("1 of Marigold")
        see("2 plants"); picture("c2-bar")
        press("View cart"); see("₹1,097") // 899 + 149 + 49
    }

    @Test fun home_page_to_the_end() {
        shop()
        scrollTo("Not sure what to pick?"); picture("h1-middle")
        rule.onAllNodes(hasText("I forget to water") and hasClickAction()).onFirst().performScrollTo().performClick()
        see("Happy with water every 2 to 3 weeks."); picture("h2-shortcut")
        // The tab that is already open goes back to its first page.
        press("Shop"); scrollTo("Under ₹500"); picture("h3-end")
        press("Shop"); rule.waitUntil(5_000) { rule.onAllNodes(hasText("Big plants, brought home")).fetchSemanticsNodes().isNotEmpty() }
    }

    @Test fun tabs_remember_where_you_were() {
        shop()
        rule.onAllNodes(hasText("Fruit trees") and hasClickAction()).onFirst().performScrollTo().performClick(); see("2 plants")
        tab("Cart"); see("Your cart is empty"); tab("Shop"); see("2 plants")
        app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("Big plants, brought home")
    }

    @Test fun searching() {
        shop(); press("Search for a plant")
        rule.waitUntil(5_000) { rule.onAllNodes(hasSetTextAction() and isFocused()).fetchSemanticsNodes().isNotEmpty() }; picture("s1-search")
        type("lemon"); see("1 plant"); picture("s2-found")
        press("Lemon tree"); see("Delivery")
        app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("1 plant")
        type("50% \"off\" & more"); see("No plant matches \"50% \"off\" & more\". Try another name."); picture("s3-none")
        says("Clear").performClick(); see("Your last searches"); see("lemon"); picture("s4-last")
        press("lemon"); see("1 plant")
    }

    @Test fun saving_a_plant() {
        shop()
        rule.onAllNodes(hasScrollToNodeAction()).onFirst().performTouchInput { swipeUp(centerY + 300f, centerY - 300f) }; says("Save Lemon tree").performScrollTo().performClick(); seeSays("Saved, Lemon tree")
        tab("Account"); press("Saved plants"); see("Lemon tree"); picture("v1-saved")
        says("Saved, Lemon tree").performClick(); see("No saved plants yet"); picture("v2-none")
    }

    @Test fun logging_in_later_and_out() {
        shop(); tab("Account"); picture("a1-account"); press("Sign up or log in")
        see("We text you a code. No password to remember."); picture("a2-phone")
        type(newNumber); press("Continue"); see("Enter the code"); picture("a3-code")
        see("Test version. Your code is ${code(newNumber)}."); press("Use this code"); see("What is your name?"); press("Not now"); notNow("a6-updates"); see("Your account"); see("Order updates"); see("${newNumber.take(5)} ${newNumber.drop(5)}"); picture("a4-logged-in")
        press("Log out"); rule.waitUntil(10_000) { Store.me == null }
        assertNull(Api.token)
    }

    @Test fun deleting_the_account() {
        shop(); tab("Account"); press("Sign up or log in"); type(newNumber); press("Continue"); see("Enter the code"); press("Use this code"); see("What is your name?"); press("Not now"); notNow("a6-updates"); see("Order updates")
        rule.onNodeWithText("Delete account").performScrollTo().performClick(); see("Delete your account?"); Thread.sleep(1200); picture("a5-delete"); press("Keep it"); see("Delete account"); rule.onNodeWithText("Delete account").performScrollTo().performClick(); see("Delete for good"); rule.waitForIdle(); press("Delete for good")
        see("Join MetroBloom"); assertNull(Api.token)
    }

    private fun ask(path: String, token: String? = null, body: String? = null) = (URL("$site$path").openConnection() as HttpURLConnection).run {
        if (token != null) setRequestProperty("Authorization", "Bearer $token")
        if (body != null) { requestMethod = "POST"; doOutput = true; setRequestProperty("Content-Type", "application/json"); outputStream.use { it.write(body.toByteArray()) } }
        inputStream.bufferedReader().readText()
    }
    private val people by lazy { JSONObject(ask("/test/people")) }
    private fun work(who: String, path: String, body: String = "{}") = ask("/api/v1$path", people.getJSONObject(who).getString("token"), body)
    private fun fill(label: String, text: String) = rule.onNode(hasContentDescription(label) and hasSetTextAction()).performScrollTo().performTextReplacement(text)
    private fun online() = assertEquals(0, rule.onAllNodes(hasText("You are offline.")).fetchSemanticsNodes().size)
    private fun hideKeyboard() { app.onActivity { WindowCompat.getInsetsController(it.window, it.window.decorView).hide(WindowInsetsCompat.Type.ime()) }; Thread.sleep(700); rule.waitForIdle() }
    private fun customer(): String = JSONObject(ask("/test/customer", body = "{}")).run { getString("token").also { t -> phone.runOnMainSync { Store.remember(t, Me(0, "Ananya", "+91${getString("phone")}", "customer")) } } }
    private fun orders(token: String) = JSONArray(ask("/api/v1/orders", token))
    private fun sizeOf(slug: String, label: String) = JSONObject(ask("/api/v1/plants/$slug")).getJSONArray("sizes").run { (0 until length()).map(::getJSONObject).first { it.getString("label") == label }.getInt("id") }

    @Test fun ordering_with_cash_and_following_it_home() {
        sizeOf("lemon-tree", "Medium").let { id -> phone.runOnMainSync { Store.add(id) } }
        shop(); tab("Cart"); see("₹948"); Thread.sleep(700); press("Checkout") // 899 + 49
        // Logging in comes first, and then the checkout is there.
        see("Sign up or log in"); type(newNumber); press("Continue"); see("Enter the code"); press("Use this code"); see("What is your name?"); type("Meenakshi"); press("Continue"); notNow("k0-updates")
        see("Where to?"); see("Enter your pincode to see the total."); hideKeyboard(); picture("k1-address"); rule.onNodeWithText("Place order").assertIsNotEnabled()
        fill("Pincode", "999999"); see("We do not deliver to 999999 yet."); hideKeyboard(); picture("k2-not-here")
        fill("Pincode", "560038"); hideKeyboard(); see("Cash at your door"); see("₹948")
        press("Place order"); see("Please fill this in."); see("Please check the address."); picture("k3-missing")
        fill("House and street", "12, 4th Cross"); fill("Area", "Indiranagar"); hideKeyboard(); picture("k4-filled")
        // The answer gets lost, and pressing again makes no second order.
        Api.site = "http://127.0.0.1:1"; press("Place order"); see("No connection. Please check your internet and try again."); picture("k5-offline"); Api.site = site
        press("Place order"); see("Your order is placed"); picture("k6-placed")
        val token = Api.token!!; val all = orders(token); assertEquals(1, all.length()); assertEquals(0, Store.cart.size)
        val n = all.getJSONObject(0).getString("number"); assertEquals("cod", all.getJSONObject(0).getString("payment_method"))
        // Each step of the shop shows by itself.
        work("Meera", "/staff/orders/$n/confirm"); see("The shop has your order"); picture("k7-confirmed")
        work("Meera", "/staff/orders/$n/pack"); see("Your plants are packed"); assertEquals(0, rule.onAllNodes(hasText("Cancel order")).fetchSemanticsNodes().size)
        work("Meera", "/staff/orders/$n/assign", """{"rider_id": ${people.getJSONObject("Ravi").getInt("id")}}"""); work("Ravi", "/delivery/orders/$n/start"); see("Your plants are on the way")
        val code = orders(token).getJSONObject(0).getString("code"); see(code); see("Call Ravi"); picture("k8-on-the-way")
        work("Ravi", "/delivery/orders/$n/complete", """{"code": "$code", "cash_paise": 94800}"""); see("Your plants are home"); see("Paid in cash"); picture("k9-home"); online()
        rule.onNodeWithText("Order again").performScrollTo(); press("Order again"); see("Your cart"); see("₹948")
    }

    @Test fun saved_addresses_cancelling_and_the_notification() {
        val token = customer(); shop(); tab("Account"); picture("o0-account"); press("Your orders"); see("No orders yet"); picture("o1-none"); app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("Your account"); Thread.sleep(500)
        press("Your addresses"); see("No saved addresses yet"); press("Add an address"); fill("House and street", "7, Church Street"); fill("Area", "Indiranagar"); fill("Pincode", "56003"); hideKeyboard()
        rule.onNodeWithText("Save address").performScrollTo(); press("Save address"); see("A pincode has 6 digits."); picture("o2-short"); fill("Pincode", "560038"); hideKeyboard(); rule.onNodeWithText("Save address").performScrollTo(); press("Save address"); see("7, Church Street, Indiranagar, 560038"); picture("o3-saved")
        sizeOf("lemon-tree", "Medium").let { id -> phone.runOnMainSync { Store.add(id) } }
        tab("Cart"); press("Checkout"); see("7, Church Street"); see("₹948"); picture("o4-checkout")
        press("Place order"); see("Your order is placed"); val n = orders(token).getJSONObject(0).getString("number")
        rule.onNodeWithText("Cancel order").performScrollTo(); press("Cancel order"); see("Cancel this order?"); rule.waitForIdle(); rule.onNodeWithText("Yes, cancel").assertIsDisplayed(); picture("o5-sure"); press("Yes, cancel"); see("This order is cancelled"); see("Nothing was charged."); picture("o6-cancelled"); online()
        // Going back never leads to the finished checkout.
        app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("Your cart is empty")
        tab("Account"); see("Your addresses"); tab("Account"); see("Your account"); Thread.sleep(500); press("Your orders"); see("Cancelled"); picture("o7-list"); app.close()
        // What Android does when someone presses the notification.
        app = ActivityScenario.launch(Intent(phone.targetContext, MainActivity::class.java).putExtra("order", n)); see("This order is cancelled"); see("Order $n")
        app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("Your account"); press("Your addresses"); see("7, Church Street, Indiranagar, 560038"); says("Remove 7, Church Street").performClick(); see("No saved addresses yet")
    }

    @Test fun the_next_person_sees_nothing_of_the_last_one() {
        val first = customer(); ask("/api/v1/addresses", first, """{"name": "Ananya", "phone": "9800000000", "line1": "7, Church Street", "line2": "Indiranagar", "pincode": "560038"}""")
        sizeOf("lemon-tree", "Medium").let { id -> phone.runOnMainSync { Store.add(id) } }
        shop(); tab("Cart"); press("Checkout"); see("₹948"); Thread.sleep(700); press("Place order"); see("Your order is placed")
        tab("Account"); rule.onNodeWithText("Log out").performScrollTo(); press("Log out"); see("Join MetroBloom")
        phone.runOnMainSync { Store.add(1) }; tab("Cart"); see("Your cart"); press("Checkout"); see("Sign up or log in"); type(newNumber); press("Continue"); see("Enter the code"); press("Use this code"); see("What is your name?"); type("Rahul"); press("Continue"); notNow("q0-updates")
        see("Where to?"); assertEquals(0, rule.onAllNodes(hasText("7, Church Street")).fetchSemanticsNodes().size); picture("q1-next")
        // Leaving in the middle of the checkout clears what was typed there too.
        fill("House and street", "99, Secret Lane"); hideKeyboard(); phone.runOnMainSync { Store.forget() }; see("Your cart"); press("Checkout"); see("Sign up or log in")
        customer(); app.onActivity { it.onBackPressedDispatcher.onBackPressed() }; see("Where to?"); assertEquals(0, rule.onAllNodes(hasText("99, Secret Lane")).fetchSemanticsNodes().size)
    }

    @Test fun a_plant_that_sold_out_is_caught_before_the_order() {
        customer(); shop(); val size = sizeOf("lemon-tree", "Medium")
        ask("/test/stock/$size/1", body = "{}")
        try {
            phone.runOnMainSync { Store.setQty(size, 3) }; tab("Cart"); press("Checkout"); see("Where to?"); fill("Pincode", "560038"); hideKeyboard()
            see("Only 1 left"); see("1 plant in your cart cannot be delivered."); picture("p1-sold-out"); press("Change your cart"); see("Your cart")
        } finally { ask("/test/stock/$size/5000", body = "{}") }
    }

    @Test fun the_same_order_keeps_its_key() = phone.runOnMainSync {
        val a = Store.orderKey("one"); assertEquals(a, Store.orderKey("one")); assertNotEquals(a, Store.orderKey("two"))
        val b = Store.orderKey("one"); Store.ordered(); assertNotEquals(b, Store.orderKey("one")) // buying the same again later is a new order
    }

    @Test fun no_connection_and_trying_again() {
        shop()
        Api.site = "http://127.0.0.1:1" // nothing listens here
        rule.onAllNodes(hasText("Fruit trees") and hasClickAction()).onFirst().performScrollTo().performClick()
        see("No connection. Please check your internet and try again."); picture("n1-offline")
        Api.site = site
        press("Try again"); see("Lemon tree")
    }
}
