package metrobloom

import java.io.File
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.launch
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import metrobloom.lib.Api
import metrobloom.lib.CartLine
import metrobloom.lib.Kept
import metrobloom.lib.Need
import metrobloom.lib.Ok
import metrobloom.lib.Problem
import metrobloom.lib.Size
import metrobloom.lib.Slot
import metrobloom.lib.day
import metrobloom.lib.hours
import metrobloom.lib.time
import metrobloom.lib.phone
import metrobloom.lib.pick
import metrobloom.lib.rupees
import metrobloom.lib.with
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Before
import org.junit.Test

class WordsTest {
    private fun size(id: Int, left: Int?) = Size(id, "S$id", 10 * id, 100, left)

    @Test fun `money is written the Indian way`() {
        assertEquals("₹0", rupees(0))
        assertEquals("₹449", rupees(44900))
        assertEquals("₹1,599", rupees(159900))
        assertEquals("₹1,23,456.50", rupees(12345650))
        assertEquals("₹1,00,00,000.05", rupees(100000000_5))
    }

    @Test fun `days and times are those of India`() {
        assertEquals("Friday 1 January", day("2026-12-31T20:30:00Z")); assertEquals("2 am", time("2026-12-31T20:30:00Z"))
        assertEquals("3:14 pm", time("2027-01-01T15:14:09.123456+05:30")); assertEquals("10 am to 1 pm", hours(Slot("2027-01-01T04:30:00Z", "2027-01-01T07:30:00Z")))
    }

    @Test fun `a phone number is easy to read`() = assertEquals("98450 12345", phone("+919845012345"))

    @Test fun `a card shows the middle size, or the first that can be bought`() {
        assertEquals(2, pick(listOf(size(1, 3), size(2, 3), size(3, 3)))?.id)
        assertEquals(2, pick(listOf(size(1, null), size(2, null)))?.id)
        assertEquals(3, pick(listOf(size(1, 0), size(2, 0), size(3, 1)))?.id)
        assertEquals(2, pick(listOf(size(1, 0), size(2, 0)))?.id)
        assertEquals(1, pick(listOf(size(1, 0)))?.id)
        assertNull(pick(emptyList()))
    }

    @Test fun `the cart adds, stops at 20 and drops at 0`() {
        val one = emptyList<CartLine>().with(7, 1)
        assertEquals(listOf(CartLine(7, 1)), one)
        assertEquals(listOf(CartLine(7, 20), CartLine(8, 2)), one.with(8, 2).with(7, 21))
        assertEquals(emptyList<CartLine>(), one.with(7, 0))
    }
}

class ApiTest {
    private val server = MockWebServer()
    private var loggedOut = 0

    @Before fun start() { server.start(); Api.site = server.url("/").toString().trimEnd('/'); Api.device = "test"; Api.token = "abc"; Api.onLoggedOut = { loggedOut++; Api.token = null } }
    @After fun stop() { server.close(); Api.token = null }

    private fun answer(code: Int, body: String) = server.enqueue(MockResponse.Builder().code(code).body(body).build())
    private fun problem(work: suspend () -> Unit): Problem = runBlocking { try { work(); error("nothing went wrong") } catch (p: Problem) { p } }

    @Test fun `asks the right address with the login, and ignores what it does not know`() = runBlocking<Unit> {
        answer(200, """{"ok":true,"city":"Bangalore"}""")
        assertEquals(Ok(true), Api.get<Ok>("/pincodes/560038", "q" to "a b", "page" to null))
        val r = server.takeRequest()
        assertEquals("/api/v1/pincodes/560038?q=a%20b", r.target)
        assertEquals("Bearer abc", r.headers["Authorization"])
    }

    @Test fun `sends a body`() = runBlocking<Unit> {
        answer(200, """{"ok":true}""")
        Api.post<Ok>("/auth/otp", buildJsonObject { put("phone", "1") })
        assertEquals("""{"phone":"1"}""", server.takeRequest().body?.utf8())
    }

    @Test fun `a question that is stopped is not a lost connection`() = runBlocking<Unit> {
        server.enqueue(MockResponse.Builder().headersDelay(5, TimeUnit.SECONDS).body("{}").build())
        var said: Problem? = null
        val job = launch(Dispatchers.IO) { try { Api.get<Ok>("/slow") } catch (p: Problem) { said = p } }
        server.takeRequest(); job.cancelAndJoin()
        assertNull(said)
    }

    @Test fun `an order carries its key, and says which field is wrong`() {
        answer(422, """{"detail":{"code":"bad_input","message":"Please check what you entered.","fields":{"phone":"That is not a phone number."}}}""")
        val p = problem { Api.post<Ok>("/orders", key = "abcdefgh") }
        assertEquals("abcdefgh", server.takeRequest().headers["Idempotency-Key"]); assertEquals(mapOf("phone" to "That is not a phone number."), p.fields)
    }

    @Test fun `the server's own words reach the person`() {
        answer(422, """{"detail":{"code":"wrong_code","message":"That code is not right."}}""")
        val p = problem { Api.get<Ok>("/x") }
        assertEquals("wrong_code" to "That code is not right.", p.code to p.message)
        assertEquals(0, loggedOut)
    }

    @Test fun `plants are kept on the phone, searches and personal things are not`() = runBlocking<Unit> {
        Api.folder = File.createTempFile("kept", "").apply { delete() }
        try {
            answer(200, "[]"); answer(200, "[]"); answer(200, """{"ok":true}""")
            Api.get<List<Need>>("/needs"); Api.get<List<Need>>("/plants", "q" to "fern"); Api.get<Ok>("/me")
            withContext(Kept) { assertEquals(emptyList<Need>(), Api.get<List<Need>>("/needs")) }
            val none: suspend (suspend () -> Unit) -> Unit = { work -> assertEquals("not_kept", problem { withContext(Kept) { work() } }.code) }
            none { Api.get<List<Need>>("/plants", "q" to "fern") }; none { Api.get<Ok>("/me") }; none { Api.get<List<Need>>("/categories") }; none { Api.post<Ok>("/quote") }
            assertEquals(3, server.requestCount) // the kept ones never asked
        } finally { Api.folder?.deleteRecursively(); Api.folder = null }
    }

    @Test fun `an answer nobody can read becomes a general message`() {
        answer(502, "<html>Bad gateway</html>")
        assertEquals("Something went wrong. Please try again.", problem { Api.get<Ok>("/x") }.message)
        answer(500, """{"detail":"text"}""")
        assertEquals("server_error", problem { Api.get<Ok>("/x") }.code)
        answer(200, """{"ok":"maybe"}""")
        answer(200, "{}") // the crash report it sends
        assertEquals("bug", problem { Api.get<Ok>("/x") }.code)
    }

    @Test fun `a login that ended is forgotten once`() {
        answer(401, """{"detail":{"code":"login_needed","message":"Please log in."}}""")
        answer(401, """{"detail":{"code":"login_needed","message":"Please log in."}}""")
        assertEquals(401, problem { Api.get<Ok>("/x") }.status)
        assertEquals(401, problem { Api.get<Ok>("/x") }.status)
        assertEquals(1, loggedOut)
    }

    @Test fun `no connection says so`() {
        server.close()
        assertEquals("offline", problem { Api.get<Ok>("/x") }.code)
    }
}
