package metrobloom.you

import android.Manifest
import android.app.Activity
import android.content.Intent
import android.provider.Settings
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.viewmodel.compose.viewModel
import metrobloom.Go
import metrobloom.lib.Api
import metrobloom.lib.Me
import metrobloom.lib.Ok
import metrobloom.lib.Problem
import metrobloom.lib.Store
import metrobloom.lib.Updates
import metrobloom.lib.phone
import metrobloom.look.Act
import metrobloom.look.Ground
import metrobloom.look.Icons
import metrobloom.look.Kind
import metrobloom.look.Line
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Shape
import metrobloom.look.Title
import metrobloom.look.Top
import metrobloom.look.Trouble
import metrobloom.look.Type

@Composable
fun AccountPage(go: Go) = Column(Modifier.fillMaxSize()) {
    Top("Your account")
    val me = Store.me
    val act = viewModel<Act>(key = "account") { Act() }
    val web = LocalUriHandler.current
    // The name or job may have changed, or the login may have ended.
    LaunchedEffect(me?.id) { if (me != null) try { Store.update(Api.get<Me>("/me")) } catch (_: Problem) { } }
    Column(Modifier.verticalScroll(rememberScrollState())) {
        Narrowed(Modifier.padding(vertical = 16.dp), gap = 24) {
            if (me == null) Column(Modifier.fillMaxWidth().background(Ground, Shape).padding(16.dp, 24.dp), Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
                Title("Join MetroBloom", style = Type.t24)
                Text("Sign up with your phone number. We text you a code, so there is no password to remember.")
                MainButton("Sign up or log in", go::login, Modifier.fillMaxWidth(), Kind.Primary)
            } else Column(Modifier.fillMaxWidth().background(Ground, Shape).padding(16.dp, 24.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                me.name?.let { Title(it, style = Type.t24) }
                Text(phone(me.phone), style = if (me.name == null) Type.t24 else Type.body)
                if (me.role != "customer") Text("Your work screens are not in the app yet. Please use the website for now.", Modifier.padding(top = 16.dp))
            }
            Column {
                if (me?.role == "customer") { Line("Your orders", go::orders, icon = Icons.box); Line("Your addresses", go::addresses, icon = Icons.pin) }
                Line("Saved plants", go::saved, icon = Icons.heart, note = Store.saved.size.takeIf { it > 0 }?.toString())
                if (me != null) OrderUpdates()
                listOf("delivery" to "Delivery", "refunds" to "Refunds", "privacy" to "Privacy", "terms" to "Terms", "contact" to "Contact").forEach { (page, name) ->
                    Line(name, { runCatching { web.openUri("${Api.site}/policies/$page") } })
                }
            }
            act.problem?.let { Trouble(it, null) }
            if (me != null) MainButton("Log out", { act.run { try { Api.post<Ok>("/auth/logout") } catch (p: Problem) { if (p.status != 401) throw p }; Store.forget() } }, Modifier.fillMaxWidth(), enabled = !act.busy)
            // People who work here ask the owner, as on the website.
            if (me?.role == "customer") Leaving(act)
        }
    }
}

/** Google Play asks that an account can be deleted where it was made. */
@Composable
private fun Leaving(act: Act) {
    var sure by rememberSaveable { mutableStateOf(false) }
    if (!sure) return MainButton("Delete account", { sure = true }, Modifier.fillMaxWidth(), enabled = !act.busy)
    val here = remember { BringIntoViewRequester() }
    LaunchedEffect(Unit) { here.bringIntoView() } // it opens at the end of the page, often below the screen
    Column(Modifier.bringIntoViewRequester(here).fillMaxWidth().background(Ground, Shape).padding(16.dp, 24.dp), Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
        Title("Delete your account?", style = Type.t24)
        Text("This removes your name, phone and addresses, and cannot be undone. It works once your open orders are finished.")
        MainButton("Keep it", { sure = false }, Modifier.fillMaxWidth(), Kind.Dark)
        MainButton("Delete for good", { act.run { Api.ask("DELETE", "/me"); Store.forget() } }, Modifier.fillMaxWidth(), enabled = !act.busy)
    }
}

/** Android asks once. After a no, only the phone's own settings can change it. */
@Composable
private fun OrderUpdates() {
    val context = LocalContext.current
    var on by remember { mutableStateOf(Updates.on(context)) }
    LifecycleResumeEffect(Unit) { on = Updates.on(context); onPauseOrDispose { } }
    val settings = { context.startActivity(Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS).putExtra(Settings.EXTRA_APP_PACKAGE, context.packageName)) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { yes ->
        on = Updates.on(context)
        if (!yes && (context as? Activity)?.shouldShowRequestPermissionRationale(Manifest.permission.POST_NOTIFICATIONS) == false) settings()
    }
    Line("Order updates", { if (Updates.mustAsk(context)) ask.launch(Manifest.permission.POST_NOTIFICATIONS) else settings() }, icon = Icons.bell, note = if (on) "On" else "Off")
}
