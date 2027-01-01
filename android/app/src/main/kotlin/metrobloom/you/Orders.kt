package metrobloom.you

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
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
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import androidx.lifecycle.viewmodel.compose.viewModel
import metrobloom.Go
import metrobloom.lib.Api
import metrobloom.lib.Order
import metrobloom.lib.Refund
import metrobloom.lib.Store
import metrobloom.lib.date
import metrobloom.lib.day
import metrobloom.lib.hours
import metrobloom.lib.phone
import metrobloom.lib.qty
import metrobloom.lib.rupees
import metrobloom.lib.stamp
import metrobloom.lib.time
import metrobloom.look.Act
import metrobloom.look.Fact
import metrobloom.look.Ground
import metrobloom.look.Icons
import metrobloom.look.Ink
import metrobloom.look.Ink2
import metrobloom.look.Ink3
import metrobloom.look.Kind
import metrobloom.look.Live
import metrobloom.look.Loaded
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Pic
import metrobloom.look.Pull
import metrobloom.look.Rule
import metrobloom.look.Shape
import metrobloom.look.Title
import metrobloom.look.Top
import metrobloom.look.Track
import metrobloom.look.Trouble
import metrobloom.look.Type
import metrobloom.look.load

/** A page about someone's own orders. A login can also end while the page is open. */
@Composable
fun ForCustomers(say: String, go: Go, page: @Composable () -> Unit) {
    val me = Store.me
    if (me?.role == "customer") return page()
    Box(Modifier.fillMaxSize(), Alignment.Center) {
        Narrowed(gap = 24) {
            if (me == null) { Title(say, style = Type.t24); Text("We text you a code, so there is no password to remember."); MainButton("Sign up or log in", go::login, kind = Kind.Primary) }
            else { Title("This is a work account", style = Type.t24); Text("To order plants, log out and log in with another phone number."); MainButton("Your account", go::account) }
        }
    }
}

private val SAY = mapOf(
    "awaiting_payment" to "Waiting for payment", "placed" to "Placed", "confirmed" to "Confirmed", "packed" to "Packed", "out_for_delivery" to "On the way",
    "delivered" to "Delivered", "delivery_failed" to "Not delivered", "rejected" to "Cancelled by the shop", "cancelled" to "Cancelled",
)
private val STAGES = listOf("placed", "confirmed", "packed", "out_for_delivery", "delivered")

@Composable
fun OrdersPage(go: Go) = Column(Modifier.fillMaxSize()) {
    Top("Your orders", go)
    ForCustomers("Log in to see your orders", go) {
        val loader = load("orders", Store.me?.id) { Api.get<List<Order>>("/orders") }
        Live(loader)
        Loaded(loader) { orders ->
            if (orders.isEmpty()) Box(Modifier.fillMaxSize(), Alignment.Center) {
                Narrowed(gap = 24) { Title("No orders yet", style = Type.t24); Text("Your first plant will show up here."); MainButton("See the plants", go::shop, kind = Kind.Primary) }
            } else Pull(loader) { LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 16.dp)) { items(orders, key = { it.number }) { OneOrder(it) { go.order(it.number) } } } }
        }
    }
}

@Composable
private fun OneOrder(o: Order, open: () -> Unit) {
    val coming = o.slot?.takeIf { o.status in STAGES.subList(1, 4) }
    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = open).padding(vertical = 16.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
        Pic(o.items.firstOrNull()?.photo, Modifier.size(64.dp, 80.dp).clip(Shape))
        Column(Modifier.weight(1f)) {
            Text(SAY[o.status] ?: o.status, style = Type.t20, textAlign = TextAlign.Start)
            Text(if (o.status == "placed") "In 24 to 72 hours" else if (coming != null) "${day(coming.starts_at)}, ${hours(coming)}" else date(o.times.delivered_at ?: o.times.closed_at ?: o.times.created_at), color = Ink2, textAlign = TextAlign.Start)
            Text("${o.number}, ${rupees(o.total_paise)}", color = Ink2, textAlign = TextAlign.Start)
        }
        Icon(Icons.next, null, tint = Ink3)
    }
    HorizontalDivider(color = Rule)
}

private fun headline(o: Order): Pair<String, String> {
    val arriving = o.slot?.let { "Arriving ${day(it.starts_at)}, ${hours(it)}" }.orEmpty()
    return when (o.status) {
        "placed" -> "Your order is placed" to "It comes in 24 to 72 hours. We tell you the day when the shop confirms it."
        "confirmed" -> "The shop has your order" to arriving
        "packed" -> "Your plants are packed" to arriving
        "out_for_delivery" -> "Your plants are on the way" to o.slot?.let { "Arriving by ${time(it.ends_at)}" }.orEmpty()
        "delivered" -> "Your plants are home" to o.times.delivered_at?.let { "Delivered ${day(it)}, ${time(it)}" }.orEmpty()
        "delivery_failed" -> "We could not deliver" to "The shop will call you with a new time."
        "rejected" -> "The shop could not send this" to o.reason.orEmpty()
        "cancelled" -> "This order is cancelled" to if (o.received_paise > 0) "We are sending your money back." else "Nothing was charged."
        else -> (SAY[o.status] ?: o.status) to ""
    }
}

private fun say(r: Refund) = rupees(r.amount_paise).let { when (r.status) { "requested" -> "We are checking your refund of $it."; "processing" -> "Your refund of $it is on its way."; "paid" -> "We refunded $it."; else -> "We could not refund this: ${r.decision_reason.orEmpty()}" } }

@Composable
fun OrderPage(number: String, go: Go) = Column(Modifier.fillMaxSize()) {
    Top("Order $number", go)
    ForCustomers("Log in to see your order", go) {
        val loader = load("order", number) { Api.get<Order>("/orders/$number") }
        Live(loader)
        Loaded(loader) { o -> Pull(loader) { Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) { Whole(o, loader::again, go) } } }
    }
}

@Composable
private fun Whole(o: Order, again: () -> Unit, go: Go) = Narrowed(Modifier.padding(top = 16.dp, bottom = 32.dp), gap = 24) {
    val (title, line) = headline(o)
    val call = LocalUriHandler.current.let { web -> { number: String -> runCatching { web.openUri("tel:$number") }; Unit } }
    val stage = STAGES.indexOf(o.status)
    Column(Modifier.semantics(mergeDescendants = true) { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) { Title(title); if (line.isNotEmpty()) Text(line) }
    o.code?.let { code ->
        Column(Modifier.fillMaxWidth().background(Ground, Shape).padding(16.dp, 24.dp), Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
            Text("Give this code to ${o.rider?.name ?: "our delivery person"} at your door")
            Text(code, Modifier.semantics { contentDescription = code.toList().joinToString(" ") }, style = Type.title.copy(letterSpacing = 0.24.em))
            o.rider_phone?.let { MainButton("Call ${o.rider?.name.orEmpty()}".trim(), { call(it) }, Modifier.fillMaxWidth()) }
        }
    }
    if (stage >= 0) Steps(o, stage)
    o.refunds.forEach { Text(say(it), style = Type.strong) }
    Column {
        HorizontalDivider(color = Rule)
        o.items.forEach { Fact("${it.name}, ${it.label.lowercase()}" + if (it.qty > 1) " × ${it.qty}" else "", rupees(it.price_paise * it.qty), line = false) }
        Fact("Delivery", if (o.delivery_paise == 0L) "Free" else rupees(o.delivery_paise), line = false)
        Fact(if (o.payment_method != "cod" || o.status in listOf("cancelled", "rejected")) "Total" else if (o.status == "delivered") "Paid in cash" else "Cash at your door", rupees(o.total_paise), line = false, strong = true)
        HorizontalDivider(color = Rule)
    }
    o.address?.let { Text("To ${o.customer_name}, ${it.line1}, ${it.line2} ${it.pincode}", color = Ink2) }
    val act = viewModel<Act>(key = "cancel") { Act() }
    act.problem?.let { Trouble(it, null) }
    if (o.can_cancel) {
        var sure by rememberSaveable { mutableStateOf(false) }
        if (!sure) MainButton("Cancel order", { sure = true }, Modifier.fillMaxWidth())
        else {
            val here = remember { BringIntoViewRequester() }
            LaunchedEffect(Unit) { here.bringIntoView() }
            Column(Modifier.bringIntoViewRequester(here).fillMaxWidth().background(Ground, Shape).padding(16.dp, 24.dp), Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
                Title("Cancel this order?", style = Type.t24)
                MainButton("Keep it", { sure = false }, Modifier.fillMaxWidth(), Kind.Dark)
                MainButton("Yes, cancel", { act.run { try { Api.post<Order>("/orders/${o.number}/cancel") } finally { sure = false; again() } } }, Modifier.fillMaxWidth(), enabled = !act.busy)
            }
        }
    }
    if (o.status in listOf("delivered", "cancelled", "rejected")) MainButton("Order again", { o.items.forEach { Store.setQty(it.size_id, Store.cart.qty(it.size_id) + it.qty) }; go.cart() }, Modifier.fillMaxWidth(), Kind.Primary)
    if (o.shop_phone != null && (o.refund_until != null || stage in 0..3 || o.status == "delivery_failed")) Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
        Text(if (o.refund_until != null) "Something wrong with your plants? Call the shop by ${time(o.refund_until)}, ${day(o.refund_until)}." else "Need help with this order?", color = Ink2)
        MainButton("Call ${phone(o.shop_phone)}", { call(o.shop_phone) }, Modifier.fillMaxWidth())
    }
}

/** Where the order is. A filled dot is done. */
@Composable
private fun Steps(o: Order, stage: Int) = Column(Modifier.fillMaxWidth()) {
    val at = o.times.run { listOf(placed_at, confirmed_at, packed_at, out_at, delivered_at) }
    STAGES.forEachIndexed { i, s ->
        val done = i <= stage
        Row(
            Modifier.fillMaxWidth().heightIn(min = 40.dp).semantics(mergeDescendants = true) { }.drawBehind {
                val x = 8.dp.toPx(); val r = 6.dp.toPx(); val y = size.height / 2
                if (i > 0) drawLine(if (done) Ink else Rule, Offset(x, 0f), Offset(x, y - r), 2.dp.toPx())
                if (i < 4) drawLine(if (i < stage) Ink else Rule, Offset(x, y + r), Offset(x, size.height), 2.dp.toPx())
                if (done) drawCircle(Ink, r, Offset(x, y)) else drawCircle(Track, r - 1.dp.toPx(), Offset(x, y), style = Stroke(2.dp.toPx()))
            }.padding(start = 32.dp, top = 8.dp, bottom = 8.dp), Arrangement.SpaceBetween, Alignment.CenterVertically,
        ) {
            Text(SAY.getValue(s), style = if (i == stage) Type.strong else Type.body, color = if (done) Ink else Ink2)
            Text(at[i]?.takeIf { done }?.let(::stamp) ?: if (done) "" else "To come", color = Ink2)
        }
    }
}
