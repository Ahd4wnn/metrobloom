package metrobloom.shop

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.isImeVisible
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.encodeToJsonElement
import kotlinx.serialization.json.put
import metrobloom.Go
import metrobloom.lib.Address
import metrobloom.lib.Api
import metrobloom.lib.Order
import metrobloom.lib.Problem
import metrobloom.lib.Quote
import metrobloom.lib.Store
import metrobloom.lib.count
import metrobloom.lib.rupees
import metrobloom.look.Act
import metrobloom.look.Alarm
import metrobloom.look.Choice
import metrobloom.look.Fact
import metrobloom.look.Ink2
import metrobloom.look.Kind
import metrobloom.look.Loaded
import metrobloom.look.Loader
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Rule
import metrobloom.look.Title
import metrobloom.look.Top
import metrobloom.look.Trouble
import metrobloom.look.Type
import metrobloom.look.load
import metrobloom.you.AddressFields
import metrobloom.you.ForCustomers
import metrobloom.you.PINCODE
import metrobloom.you.newAddress

@Composable
fun CheckoutPage(go: Go) = Column(Modifier.fillMaxSize().imePadding()) {
    Top("Checkout", go)
    ForCustomers("Log in to order your plants", go) {
        Loaded(load("addresses", Store.me?.id) { Api.get<List<Address>>("/addresses") }) { Buy(it, go) }
    }
}

private const val NEW = 0

/** What was chosen, and the order once it is made. It survives turning the phone. */
private class Buying : ViewModel() {
    var chosen by mutableStateOf<Int?>(null)
    var added by mutableStateOf<Address?>(null)
    var order by mutableStateOf<String?>(null)
}

/** Cash at the door is the only way to pay in the app for now. */
@OptIn(ExperimentalLayoutApi::class)
@Composable
private fun Buy(saved: List<Address>, go: Go) = Column {
    val cart = Store.cart
    val buying = viewModel { Buying() }
    val act = viewModel<Act>(key = "order") { Act() }
    val typed = newAddress()
    val all = (listOfNotNull(buying.added) + saved).distinctBy { it.id }
    val to = if (buying.chosen == NEW) null else all.find { it.id == buying.chosen } ?: all.firstOrNull()
    val pincode = to?.pincode ?: typed.pincode
    val total = viewModel<Loader<Pair<String, Quote>>>(key = "total") { Loader() }
    LaunchedEffect(pincode, cart) { if (PINCODE.matches(pincode) && cart.isNotEmpty()) total.load(pincode to cart) { pincode to quote(cart, pincode) } }
    LaunchedEffect(buying.order) { buying.order?.let(go::ordered) }
    val q = total.value?.takeIf { it.first == pincode }?.second

    Column(Modifier.weight(1f).verticalScroll(rememberScrollState())) {
        Narrowed(Modifier.padding(vertical = 16.dp), gap = 16) {
            Title("Where to?", style = Type.t24)
            if (all.isNotEmpty()) Column(Modifier.selectableGroup(), Arrangement.spacedBy(8.dp)) {
                all.forEach { a -> Choice(a.line1, "${a.line2}, ${a.pincode}", a == to, { buying.chosen = a.id; act.problem = null }, Modifier.fillMaxWidth()) }
                Choice("New address", "In Bangalore", to == null, { buying.chosen = NEW; act.problem = null }, Modifier.fillMaxWidth())
            }
            if (to == null) AddressFields(typed)

            val trouble = total.problem
            Column(Modifier.fillMaxWidth().padding(top = 16.dp).semantics { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
                when {
                    !PINCODE.matches(pincode) -> Text("Enter your pincode to see the total.", color = Ink2)
                    trouble != null -> Trouble(trouble, if (trouble.code == "not_served") null else total::again)
                    q == null -> Text("Checking your pincode", color = Ink2)
                    else -> {
                        Title("When?", style = Type.t24)
                        Text(if (q.full) "Every delivery in the next 3 days is taken. Please try again tomorrow." else "In 24 to 72 hours. The shop picks the day, and we tell you as soon as it does.")
                        Title("Your order", Modifier.padding(top = 16.dp), Type.t24)
                        Column {
                            q.lines.forEach { l ->
                                val left = l.available ?: 0
                                Fact("${l.name}, ${l.label.lowercase()}" + if (l.qty > 1) " × ${l.qty}" else "", if (l.ok) rupees(l.price_paise * l.qty) else if (left > 0) "Only $left left" else "Sold out", line = false)
                            }
                            Fact("Delivery", if (q.delivery_paise == 0L) "Free" else rupees(q.delivery_paise), line = false)
                            Fact("Payment", "Cash at your door", line = false)
                        }
                        if (!q.cod_allowed) Text("Cash on delivery is for orders up to ${rupees(q.cod_limit_paise)}. Please make this order smaller.", style = Type.strong, color = Alarm)
                    }
                }
            }
        }
    }

    // The keyboard needs the room while someone types.
    if (WindowInsets.isImeVisible) return@Column
    HorizontalDivider(color = Rule)
    Narrowed(Modifier.navigationBarsPadding().padding(top = 8.dp, bottom = 16.dp), gap = 8) {
        val out = q?.unavailable?.size ?: 0
        if (q != null && out == 0) Fact("Total", rupees(q.total_paise), line = false, strong = true)
        act.problem?.takeIf { it.code != "bad_input" || typed.wrong.isNotEmpty() }?.let { Text(it.message.orEmpty(), Modifier.semantics { liveRegion = LiveRegionMode.Polite }, style = Type.strong, color = Alarm) }
        if (out > 0) MainButton("Change your cart", go::cart, Modifier.fillMaxWidth(), Kind.Primary)
        else MainButton("Place order", {
            act.run {
                val at = to ?: typed.save().also { buying.added = it; buying.chosen = it.id }
                val body = buildJsonObject { put("items", Api.json.encodeToJsonElement(cart)); put("address_id", at.id); put("payment_method", "cod"); put("expected_total_paise", q!!.total_paise) }
                // Prices, stock and free days can change while someone types.
                val o = try { Api.post<Order>("/orders", body, Store.orderKey("$body")) } catch (p: Problem) { if (p.status == 409) total.again(); throw p }
                Store.ordered(); buying.order = o.number
            }
        }, Modifier.fillMaxWidth(), Kind.Primary, enabled = q != null && !q.full && q.cod_allowed && !total.asking && !act.busy && cart.isNotEmpty())
        Text(if (out > 0) "${count(out, "plant")} in your cart cannot be delivered." else "You can cancel until the shop packs your plants.", color = Ink2, style = Type.note)
    }
}
