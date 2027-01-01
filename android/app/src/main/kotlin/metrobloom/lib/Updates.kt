package metrobloom.lib

import android.Manifest
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.media.AudioAttributes
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.core.net.toUri
import com.google.android.gms.tasks.Tasks
import com.google.firebase.messaging.FirebaseMessaging
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import java.util.concurrent.ExecutionException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.runInterruptible
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import metrobloom.MainActivity
import metrobloom.R

/** Android keeps a channel as it was first made, so a new sound needs a new name here, in the manifest and in the server's firebase.py. */
private const val ORDERS = "updates"

/** Tells people what happens with their order, also while the app is closed. Google's Firebase brings the news from our server. */
object Updates {
    private fun Context.notifications() = getSystemService(NotificationManager::class.java)

    fun open(context: Context) = context.notifications().createNotificationChannel(
        NotificationChannel(ORDERS, "Order updates", NotificationManager.IMPORTANCE_HIGH).apply {
            description = "When your order is confirmed, on its way or delivered"
            // By name, because the number of a file changes from one version of the app to the next.
            val name = context.resources.getResourceEntryName(R.raw.bloom)
            setSound("android.resource://${context.packageName}/raw/$name".toUri(), AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_NOTIFICATION).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build())
            enableVibration(true)
        },
    )

    fun on(context: Context) = context.notifications().run { areNotificationsEnabled() && getNotificationChannel(ORDERS)?.importance != NotificationManager.IMPORTANCE_NONE }

    fun clear(context: Context) = context.notifications().cancelAll()

    /** True when Android still has to ask the person. Before Android 13 notifications are on from the start. */
    fun mustAsk(context: Context) = Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED

    /** Our server learns this phone's address at Google only after someone logged in. It tries again the next time the app opens. */
    suspend fun join() {
        try {
            send(runInterruptible(Dispatchers.IO) { Tasks.await(FirebaseMessaging.getInstance().token) })
        } catch (_: ExecutionException) { // no connection, or a phone without Google
        } catch (_: Problem) {
        }
    }

    suspend fun send(address: String) { Api.post<Ok>("/me/phone", buildJsonObject { put("token", address) }) }

    fun show(context: Context, title: String?, text: String?, order: String?) {
        val open = PendingIntent.getActivity(context, order.hashCode(), Intent(context, MainActivity::class.java).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP).putExtra("order", order), PendingIntent.FLAG_IMMUTABLE)
        val note = NotificationCompat.Builder(context, ORDERS).setSmallIcon(R.drawable.note).setColor(context.getColor(R.color.orange)).setContentTitle(title).setContentText(text)
            .setStyle(NotificationCompat.BigTextStyle().bigText(text)).setContentIntent(open).setAutoCancel(true).build()
        context.notifications().notify(order, 0, note)
    }
}

class UpdatesService : FirebaseMessagingService() {
    override fun onNewToken(token: String) {
        if (Store.me != null) runBlocking { try { Updates.send(token) } catch (_: Problem) { } }
    }

    /** Only while the app is open. Otherwise Android shows the notification by itself. */
    override fun onMessageReceived(message: RemoteMessage) {
        message.notification?.let { Updates.show(this, it.title, it.body, it.tag) }
    }
}
