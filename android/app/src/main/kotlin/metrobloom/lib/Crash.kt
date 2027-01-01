package metrobloom.lib

import android.content.Context
import java.io.File
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put

/** Sends crashes to the Crashes page. A crash that closes the app is kept in a file and sent the next time it opens. */
object Crash {
    var place = ""
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)

    fun watch(context: Context) {
        val file = File(context.noBackupFilesDir, "crash.json")
        if (file.exists()) {
            val last = runCatching { Api.json.parseToJsonElement(file.readText()).jsonObject }.getOrNull()
            file.delete()
            if (last != null) send(last)
        }
        val before = Thread.getDefaultUncaughtExceptionHandler()
        Thread.setDefaultUncaughtExceptionHandler { thread, e ->
            runCatching { file.writeText(words(e, place).toString()) }
            before?.uncaughtException(thread, e)
        }
    }

    fun report(e: Throwable, place: String) = send(words(e, place))

    private fun words(e: Throwable, place: String) = buildJsonObject {
        put("source", "android")
        put("title", "${e.javaClass.simpleName}: ${e.message.orEmpty().lineSequence().first()}".take(300))
        put("place", place.ifEmpty { "app" }.take(200))
        // Only code, newest call first. Values that were being used are left out.
        put("detail", generateSequence(e) { it.cause }.take(5).joinToString("\n\nBefore that:\n") { it.stackTrace.take(40).joinToString("\n") }.take(8000))
    }

    private fun send(body: JsonObject) { scope.launch { runCatching { Api.ask("POST", "/crashes", body = body) } } }
}
