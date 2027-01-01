package metrobloom.lib

import java.io.File
import java.io.IOException
import java.net.URLEncoder
import java.util.concurrent.TimeUnit
import kotlin.coroutines.CoroutineContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.channels.awaitClose
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.callbackFlow
import kotlinx.coroutines.flow.conflate
import kotlinx.coroutines.runInterruptible
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import metrobloom.BuildConfig
import okhttp3.Call
import okhttp3.Callback
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import okhttp3.Response

/** Inside this, questions are answered from the copies on the phone, and never by the server. */
object Kept : CoroutineContext.Element, CoroutineContext.Key<Kept> { override val key get() = this }

/** What went wrong, in words made for the person. */
class Problem(val status: Int, val code: String, message: String, val fields: Map<String, String> = emptyMap()) : Exception(message)

private val PUBLIC = listOf("/plants", "/categories", "/needs", "/app-banner", "/delivery-info")
private const val GENERAL = "Something went wrong. Please try again."

object Api {
    val json = Json { ignoreUnknownKeys = true }
    var site = BuildConfig.SITE
    var device = ""
    /** Where the last answers about plants are kept, so a page opens at once and also without a connection. */
    var folder: File? = null
    @Volatile var token: String? = null
    var onLoggedOut: () -> Unit = {}
    private val http = OkHttpClient.Builder().callTimeout(30, TimeUnit.SECONDS).build()

    suspend inline fun <reified T> get(path: String, vararg query: Pair<String, Any?>): T = read(path, ask("GET", path, query))
    suspend inline fun <reified T> patch(path: String, body: JsonElement): T = read(path, ask("PATCH", path, body = body))
    suspend inline fun <reified T> post(path: String, body: JsonElement = JsonObject(emptyMap()), key: String? = null): T = read(path, ask("POST", path, body = body, key = key))

    inline fun <reified T> read(path: String, text: String): T =
        try { json.decodeFromString<T>(text) } catch (e: SerializationException) { throw unreadable(path, e) }

    fun unreadable(path: String, e: Exception): Problem {
        Crash.report(e, path)
        return Problem(0, "bug", GENERAL)
    }

    suspend fun ask(method: String, path: String, query: Array<out Pair<String, Any?>> = emptyArray(), body: JsonElement? = null, key: String? = null): String {
        val url = "$site/api/v1$path".toHttpUrl().newBuilder().apply { query.forEach { (k, v) -> if (v != null) addQueryParameter(k, v.toString()) } }.build()
        // A search is different every time, and everything about a person stays on the server.
        val kept = folder?.takeIf { method == "GET" && PUBLIC.any(path::startsWith) && query.none { it.first == "q" } }?.let { File(it, URLEncoder.encode("$url", "UTF-8").takeLast(200)) }
        if (currentCoroutineContext()[Kept] != null) return withContext(Dispatchers.IO) { kept?.takeIf { it.exists() }?.readText() } ?: throw Problem(0, "not_kept", GENERAL)
        val sent = token
        val request = Request.Builder().url(url).header("User-Agent", device)
            .method(method, body?.toString()?.toRequestBody("application/json".toMediaType()))
            .apply { if (sent != null) header("Authorization", "Bearer $sent"); if (key != null) header("Idempotency-Key", key) }.build()
        try {
            return runInterruptible(Dispatchers.IO) {
                try {
                    http.newCall(request).execute().use { r -> r.body.string().also { if (!r.isSuccessful) throw problem(r.code, it); kept?.keep(it) } }
                } catch (e: IOException) {
                    throw Problem(0, "offline", "No connection. Please check your internet and try again.")
                }
            }
        } catch (p: Problem) {
            currentCoroutineContext().ensureActive() // a question that was stopped for a newer one looks like a lost connection, but is not
            // Only if the login that failed is still the one we hold.
            if (p.status == 401 && sent != null && sent == token) onLoggedOut()
            throw p
        }
    }

    /** Tells each time something about this person's orders changed, for as long as the connection holds. */
    fun live(): Flow<Unit> = callbackFlow {
        val request = Request.Builder().url("$site/api/v1/live").header("User-Agent", device).header("Authorization", "Bearer $token").build()
        // The server sends a sign of life every 20 seconds.
        val call = http.newBuilder().callTimeout(0, TimeUnit.SECONDS).readTimeout(40, TimeUnit.SECONDS).build().newCall(request)
        call.enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) { close() }
            override fun onResponse(call: Call, response: Response) {
                try {
                    response.use { r -> if (r.isSuccessful) while (true) { if ((r.body.source().readUtf8Line() ?: break).startsWith("data:")) trySend(Unit) } }
                } catch (_: IOException) { // the connection is gone, and whoever listens asks again
                } finally { close() }
            }
        })
        awaitClose { call.cancel() }
    }.conflate()

    private fun File.keep(text: String) {
        val part = File.createTempFile("new", null, parentFile?.apply { mkdirs() })
        part.writeText(text)
        part.renameTo(this)
    }

    /** Keeps one file from our server in its own folder, in place of the one before it. */
    suspend fun file(path: String, folder: File): File = runInterruptible(Dispatchers.IO) {
        val file = File(folder, path.substringAfterLast('/'))
        if (!file.exists()) {
            folder.deleteRecursively(); folder.mkdirs()
            val part = File(folder, "part")
            try {
                http.newBuilder().callTimeout(5, TimeUnit.MINUTES).build().newCall(Request.Builder().url("$site$path").build()).execute().use { r ->
                    if (!r.isSuccessful) throw problem(r.code, "")
                    part.outputStream().use { r.body.byteStream().copyTo(it) }
                }
            } catch (e: IOException) {
                throw Problem(0, "offline", "No connection. Please check your internet and try again.")
            }
            part.renameTo(file)
        }
        file
    }

    private fun problem(status: Int, text: String): Problem {
        val detail = runCatching { json.parseToJsonElement(text).jsonObject["detail"]!!.jsonObject }.getOrNull()
        val say = { k: String -> runCatching { detail?.get(k)?.jsonPrimitive?.contentOrNull }.getOrNull() }
        val fields = runCatching { detail!!["fields"]!!.jsonObject.mapValues { it.value.jsonPrimitive.content } }.getOrDefault(emptyMap())
        return Problem(status, say("code") ?: "server_error", say("message") ?: GENERAL, fields)
    }
}
