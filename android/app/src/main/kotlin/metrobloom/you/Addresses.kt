package metrobloom.you

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.autofill.ContentType
import androidx.compose.ui.semantics.contentType
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.input.KeyboardCapitalization
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.createSavedStateHandle
import androidx.lifecycle.viewmodel.compose.saveable
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import metrobloom.Go
import metrobloom.lib.Address
import metrobloom.lib.Api
import metrobloom.lib.Problem
import metrobloom.lib.Store
import metrobloom.lib.phone
import metrobloom.look.Act
import metrobloom.look.Field
import metrobloom.look.Ink2
import metrobloom.look.Kind
import metrobloom.look.Loaded
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Rule
import metrobloom.look.Title
import metrobloom.look.Top
import metrobloom.look.Trouble
import metrobloom.look.Type
import metrobloom.look.load

private class Ask(val key: String, val label: String, val most: Int, val fills: ContentType? = null, val keyboard: KeyboardType = KeyboardType.Text, val needed: Boolean = true)

private val ASKS = listOf(
    Ask("name", "Full name", 60, ContentType.PersonFullName),
    Ask("phone", "Phone for delivery", 20, ContentType.PhoneNumber, KeyboardType.Phone),
    Ask("line1", "House and street", 120, ContentType.AddressStreet),
    Ask("line2", "Area", 120, ContentType.AddressLocality),
    Ask("pincode", "Pincode", 6, ContentType.PostalCode, KeyboardType.Number),
    Ask("landmark", "Landmark (optional)", 120, needed = false),
)
val PINCODE = Regex("[1-9][0-9]{5}")

/** An address while it is being typed. It survives a trip to another app. */
class NewAddress(kept: SavedStateHandle) : ViewModel() {
    var typed by kept.saveable { mutableStateOf(mapOf("name" to Store.me?.name.orEmpty(), "phone" to Store.me?.phone?.let(::phone).orEmpty())) }
    var wrong by mutableStateOf(emptyMap<String, String>())
    /** Goes up each time it could not be saved, so the page can show where. */
    var tries by mutableIntStateOf(0); private set
    val pincode get() = typed["pincode"].orEmpty()

    suspend fun save(): Address = try {
        wrong = ASKS.filter { it.needed && typed[it.key].isNullOrBlank() }.associate { it.key to "Please fill this in." }
        if ("pincode" !in wrong && !PINCODE.matches(pincode)) wrong += "pincode" to "A pincode has 6 digits."
        if (wrong.isNotEmpty()) throw Problem(0, "bad_input", "Please check the address.", wrong)
        Api.post("/addresses", buildJsonObject { ASKS.forEach { put(it.key, typed[it.key].orEmpty().trim()) } })
    } catch (p: Problem) { wrong = p.fields; tries++; throw p }
}

@Composable
fun newAddress() = viewModel { NewAddress(createSavedStateHandle()) }

@Composable
fun AddressFields(a: NewAddress) = Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(16.dp)) {
    ASKS.forEach { ask ->
        val here = remember { BringIntoViewRequester() }
        LaunchedEffect(a.tries) { if (a.tries > 0 && a.wrong.isNotEmpty() && ask == ASKS.first { it.key in a.wrong }) here.bringIntoView() }
        Field(
            ask.label, a.typed[ask.key].orEmpty(), { v -> a.typed += ask.key to (if (ask.key == "pincode") v.filter { it in '0'..'9' } else v).take(ask.most); a.wrong -= ask.key },
            Modifier.bringIntoViewRequester(here).fillMaxWidth().semantics { ask.fills?.let { contentType = it } }, error = a.wrong[ask.key],
            options = KeyboardOptions(if (ask.keyboard == KeyboardType.Text) KeyboardCapitalization.Words else KeyboardCapitalization.None, keyboardType = ask.keyboard, imeAction = if (ask == ASKS.last()) ImeAction.Done else ImeAction.Next),
        )
    }
}

@Composable
fun AddressesPage(go: Go) = Column(Modifier.fillMaxSize().imePadding()) {
    Top("Your addresses", go)
    ForCustomers("Log in to see your addresses", go) {
        val loader = load("addresses", Store.me?.id) { Api.get<List<Address>>("/addresses") }
        val act = viewModel<Act>(key = "change") { Act() }
        val a = newAddress()
        var adding by rememberSaveable { mutableStateOf(false) }
        Loaded(loader) { all ->
            Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
                Narrowed(Modifier.padding(vertical = 16.dp), gap = 24) {
                    if (all.isNotEmpty()) Column {
                        all.forEach { one ->
                            Row(Modifier.fillMaxWidth().padding(vertical = 16.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
                                Column(Modifier.weight(1f)) {
                                    Text("${one.name}, ${phone(one.phone)}", style = Type.strong, textAlign = TextAlign.Start)
                                    Text("${one.line1}, ${one.line2}, ${one.pincode}", color = Ink2, textAlign = TextAlign.Start)
                                }
                                MainButton("Remove", { act.run { Api.ask("DELETE", "/addresses/${one.id}"); loader.again() } }, enabled = !act.busy, says = "Remove ${one.line1}")
                            }
                            HorizontalDivider(color = Rule)
                        }
                    } else if (!adding) { Title("No saved addresses yet", style = Type.t24); Text("Add one now, or when you order.") }
                    if (adding) AddressFields(a)
                    act.problem?.takeIf { it.code != "bad_input" || a.wrong.isNotEmpty() }?.let { Trouble(it, null) }
                    if (adding) {
                        MainButton("Save address", { act.run { a.save(); a.typed -= setOf("line1", "line2", "pincode", "landmark"); adding = false; loader.again() } }, Modifier.fillMaxWidth(), Kind.Primary, enabled = !act.busy)
                        MainButton("Not now", { adding = false; act.problem = null }, Modifier.fillMaxWidth())
                    } else MainButton("Add an address", { adding = true }, Modifier.fillMaxWidth())
                }
            }
        }
    }
}
