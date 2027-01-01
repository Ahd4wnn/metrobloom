package metrobloom.you

import android.Manifest
import android.app.Activity
import androidx.activity.compose.BackHandler
import androidx.activity.compose.LocalActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.IntentSenderRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewmodel.compose.saveable
import androidx.lifecycle.viewmodel.compose.viewModel
import com.google.android.gms.auth.api.identity.GetPhoneNumberHintIntentRequest
import com.google.android.gms.auth.api.identity.Identity
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import metrobloom.Go
import metrobloom.lib.Api
import metrobloom.lib.CodeSent
import metrobloom.lib.LoggedIn
import metrobloom.lib.Me
import metrobloom.lib.Ok
import metrobloom.lib.Problem
import metrobloom.lib.Store
import metrobloom.lib.Updates
import metrobloom.look.Act
import metrobloom.look.Field
import metrobloom.look.Kind
import metrobloom.look.Link
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Title
import metrobloom.look.Top
import metrobloom.look.Type

/** Lets the phone offer its own number. The phone tests turn it off, because that list belongs to Google and covers the app. */
var offerOwnNumber = true

/**
 * Phone number, then the SMS code, then for the owner the authenticator code. Nothing is remembered until all of it is right.
 * Someone new is then asked for a name: by now they are signed up, so the question costs no sign-up.
 * The step survives a trip to the messages app, even if the phone closes this one meanwhile.
 */
private class Login(kept: SavedStateHandle) : ViewModel() {
    var step by kept.saveable { mutableIntStateOf(Store.me.let { if (it == null) 0 else if (it.name.isNullOrBlank()) NAME else UPDATES }) }
    var phone by kept.saveable { mutableStateOf("") }
    /** Only a test server tells the code. Testers then need no SMS. */
    var beta by kept.saveable { mutableStateOf<String?>(null) }
    var code by mutableStateOf("")
    var name by kept.saveable { mutableStateOf("") }
    private var token = ""

    suspend fun send() { beta = Api.post<CodeSent>("/auth/otp", buildJsonObject { put("phone", phone) }).beta_code; code = ""; step = 1 }

    suspend fun check(done: () -> Unit) = try {
        if (step == 1) {
            val r = Api.post<LoggedIn>("/auth/verify", buildJsonObject { put("phone", phone); put("code", code); put("app", true) })
            token = r.token.orEmpty()
            if (r.mfa_required) { code = ""; step = 2 } else { enter(r.user, done) }
        } else {
            if (token.isEmpty()) { code = ""; step = 0; throw Problem(0, "start_again", "Please start again with your phone number.") }
            Api.token = token
            val user = try { Api.post<LoggedIn>("/auth/totp", buildJsonObject { put("code", code) }).user } catch (e: Exception) { Api.token = null; throw e }
            enter(user, done)
        }
    } catch (p: Problem) {
        // A wrong code is cleared, so the next one can be typed at once. Without internet it stays.
        if (p.code != "offline") code = ""
        throw p
    }

    private fun enter(user: Me, done: () -> Unit) { Store.remember(token, user); if (user.name.isNullOrBlank()) { code = ""; step = NAME } else done() }

    suspend fun call(done: () -> Unit) { Store.update(Api.patch("/me", buildJsonObject { put("name", name.trim()) })); done() }
}

private const val NAME = 3
private const val UPDATES = 4

/** Signing up and logging in are the same thing, so nobody has to know which one they need. */
@Composable
fun LoginForm(leave: () -> Unit, skip: (() -> Unit)? = null) {
    val login = viewModel { Login(createSavedStateHandle()) }
    val context = LocalContext.current
    val done = { if (Updates.mustAsk(context)) login.step = UPDATES else leave() }
    if (login.step == UPDATES) return AskForUpdates(leave)
    val act = viewModel<Act>(key = "login") { Act() }
    val first = login.step == 0
    val send = { act.run(login::send) }
    val check = { act.run { login.check(done) } }
    val another = { act.problem = null; login.step = 0 }
    val named = { if (login.name.isNotBlank()) act.run { login.call(done) } }
    BackHandler(!first) { if (login.step == NAME) done() else another() }
    val (title, say) = when (login.step) {
        0 -> "Sign up or log in" to "We text you a code. No password to remember."
        1 -> "Enter the code" to (login.beta?.let { "Test version. Your code is $it." } ?: "We sent 6 digits to ${login.phone}.")
        NAME -> "What is your name?" to "So we know who the plants are for."
        else -> "One more code" to "Open your authenticator app and enter its 6 digits."
    }
    Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) { Title(title); Text(say) }
    val center = Type.t20.copy(textAlign = TextAlign.Center)
    if (first) Field(
        "Your phone number", login.phone, { login.phone = it.take(16); act.problem = null }, Modifier.padding(top = 16.dp).then(ownNumber { login.phone = it; send() }).semantics { contentType = ContentType.PhoneNumber },
        hint = "Your phone number", showLabel = false, error = act.problem?.message, style = center,
        options = KeyboardOptions(keyboardType = KeyboardType.Phone, imeAction = ImeAction.Go), actions = KeyboardActions(onGo = { send() }),
    ) else {
        val focus = remember { FocusRequester() }
        LaunchedEffect(login.step) { focus.requestFocus() }
        if (login.step == NAME) Field(
            "Your name", login.name, { login.name = it.take(60); act.problem = null }, Modifier.padding(top = 16.dp).focusRequester(focus).semantics { contentType = ContentType.PersonFullName },
            hint = "Your name", showLabel = false, error = act.problem?.message, style = center,
            options = KeyboardOptions(capitalization = KeyboardCapitalization.Words, imeAction = ImeAction.Done), actions = KeyboardActions(onDone = { named() }),
        ) else Field(
            "6-digit code", login.code, { login.code = it.filter(Char::isDigit).take(6); act.problem = null; if (login.code.length == 6) check() },
            Modifier.padding(top = 16.dp).focusRequester(focus).semantics { if (login.step == 1) contentType = ContentType.SmsOtpCode },
            hint = "6-digit code", showLabel = false, error = act.problem?.message, style = if (login.code.isEmpty()) center else center.copy(letterSpacing = 0.24.em),
            options = KeyboardOptions(keyboardType = KeyboardType.Number, imeAction = ImeAction.Go), actions = KeyboardActions(onGo = { if (login.code.length == 6) check() }),
        )
    }
    MainButton("Continue", when (login.step) { 0 -> send; NAME -> named; else -> check }, Modifier.padding(top = 8.dp).fillMaxWidth(), Kind.Primary, enabled = !act.busy && when (login.step) { 0 -> true; NAME -> login.name.isNotBlank(); else -> login.code.length == 6 })
    login.beta?.let { if (login.step == 1) MainButton("Use this code", { login.code = it; check() }, Modifier.fillMaxWidth(), enabled = !act.busy) }
    FlowRow(horizontalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterHorizontally)) {
        if (first && skip != null) Link("Look around first", skip)
        if (login.step == NAME) Link("Not now", done)
        if (login.step == 1) { Link("Send a new code", send); Link("Use another number", another) }
    }
}

/** Says what the notifications are for before Android asks, because Android asks only once or twice. */
@Composable
private fun AskForUpdates(leave: () -> Unit) {
    BackHandler(onBack = leave)
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { leave() }
    Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
        Title("Know when your plants come"); Text("We tell you the day, when they leave the shop and when they arrive. No adverts.")
    }
    MainButton("Turn on notifications", { ask.launch(Manifest.permission.POST_NOTIFICATIONS) }, Modifier.padding(top = 24.dp).fillMaxWidth(), Kind.Primary)
    Link("Not now", leave)
}

/** One press on the field, one press on your own number, and the code is on its way. Phones without Google simply show the keyboard. */
@Composable
private fun ownNumber(chosen: (String) -> Unit): Modifier {
    val activity = LocalActivity.current ?: return Modifier
    val google = remember(activity) { Identity.getSignInClient(activity) }
    var offered by remember { mutableStateOf(!offerOwnNumber) }
    val ask = rememberLauncherForActivityResult(ActivityResultContracts.StartIntentSenderForResult()) { r ->
        if (r.resultCode == Activity.RESULT_OK) runCatching { google.getPhoneNumberFromIntent(r.data) }.getOrNull()?.let { chosen(it.removePrefix("+91")) }
    }
    return Modifier.onFocusChanged {
        if (it.hasFocus && !offered) {
            offered = true
            google.getPhoneNumberHintIntent(GetPhoneNumberHintIntentRequest.builder().build()).addOnSuccessListener { sheet -> runCatching { ask.launch(IntentSenderRequest.Builder(sheet).build()) } }
        }
    }
}

@Composable
fun LoginPage(go: Go) = Column(Modifier.fillMaxSize().imePadding()) {
    Top("", go)
    Column(Modifier.verticalScroll(rememberScrollState())) { Narrowed(Modifier.padding(vertical = 24.dp), gap = 8) { LoginForm(go::back) } }
}
