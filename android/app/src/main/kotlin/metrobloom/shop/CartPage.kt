package metrobloom.shop

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Snackbar
import androidx.compose.material3.SnackbarDuration
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.SnackbarResult
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.encodeToJsonElement
import kotlinx.serialization.json.put
import metrobloom.Go
import metrobloom.lib.Api
import metrobloom.lib.CartLine
import metrobloom.lib.Quote
import metrobloom.lib.QuoteLine
import metrobloom.lib.Store
import metrobloom.lib.qty
import metrobloom.lib.rupees
import metrobloom.look.Alarm
import metrobloom.look.Fact
import metrobloom.look.Ink
import metrobloom.look.Ink2
import metrobloom.look.Kind
import metrobloom.look.Loaded
import metrobloom.look.Loader
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Paper
import metrobloom.look.Pic
import metrobloom.look.Pull
import metrobloom.look.Rule
import metrobloom.look.Shape
import metrobloom.look.Stepper
import metrobloom.look.Title
import metrobloom.look.Top
import metrobloom.look.Type
import metrobloom.look.load

/** Prices and stock always come from the server. */
private suspend fun quote(cart: List<CartLine>): Quote = Api.post("/quote", buildJsonObject { put("pincode", null as String?); put("items", Api.json.encodeToJsonElement(cart)) })

@Composable
fun CartPage(go: Go) = Column(Modifier.fillMaxSize()) {
    Top("Your cart")
    val cart = Store.cart
    val undo = remember { SnackbarHostState() }
    val scope = rememberCoroutineScope()
    // A plant that was removed can come back for a few seconds.
    val change = { id: Int, qty: Int, name: String ->
        val before = Store.cart.qty(id)
        Store.setQty(id, qty)
        if (qty == 0) scope.launch { undo.currentSnackbarData?.dismiss(); if (undo.showSnackbar("$name removed", "Undo", duration = SnackbarDuration.Short) == SnackbarResult.ActionPerformed) Store.setQty(id, before) }
    }
    Box(Modifier.fillMaxSize()) {
        if (cart.isEmpty()) Box(Modifier.fillMaxSize(), Alignment.Center) {
            Narrowed(gap = 24) { Title("Your cart is empty", style = Type.t24); Text("Plants you add will wait here."); MainButton("See the plants", go::shop, kind = Kind.Primary) }
        } else { val loader = load("cart", cart) { quote(cart) }; Loaded(loader) { q -> Lines(q, cart, loader, change, go) } }
        SnackbarHost(undo, Modifier.align(Alignment.BottomCenter)) { Snackbar(it, shape = Shape, containerColor = Ink, contentColor = Paper, actionColor = Paper) }
    }
}

@Composable
private fun Lines(q: Quote, cart: List<CartLine>, loader: Loader<Quote>, change: (Int, Int, String) -> Unit, go: Go) = Column {
    val lines = q.lines.filter { cart.qty(it.size_id) > 0 }
    val missing = q.unavailable.filter { id -> cart.qty(id) > 0 && q.lines.none { it.size_id == id } }
    Box(Modifier.weight(1f)) {
        Pull(loader) {
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp, 0.dp, 16.dp, 16.dp)) {
                items(lines, key = { it.size_id }) { l -> Column(Modifier.animateItem()) { Plant(l, cart.qty(l.size_id), change, go) } }
                items(missing) { id ->
                    Row(Modifier.fillMaxWidth().padding(vertical = 16.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) { Text("We no longer sell this plant.", Modifier.weight(1f), textAlign = TextAlign.Start); MainButton("Remove", { Store.setQty(id, 0) }) }
                    HorizontalDivider(color = Rule)
                }
                item {
                    Column(Modifier.padding(top = 16.dp)) {
                        Fact("Plants", rupees(q.items_paise), line = false)
                        Fact("Delivery", if (q.delivery_paise == 0L) "Free" else rupees(q.delivery_paise), line = false)
                    }
                }
            }
        }
    }
    val stuck = missing.isNotEmpty() || lines.any { !it.ok }
    // The total and the way to pay stay in reach.
    HorizontalDivider(color = Rule)
    Narrowed(Modifier.padding(top = 8.dp, bottom = 16.dp), gap = 8) {
        Fact("Total", rupees(q.total_paise), line = false, strong = true)
        // ponytail: checkout is the next part of the app, so the button waits for it.
        MainButton("Checkout", { }, Modifier.fillMaxWidth(), Kind.Primary, enabled = false)
        Text(if (stuck) "Please change the plants marked above first." else "Checkout is the next part we are building.", color = Ink2, style = Type.note)
    }
}

@Composable
private fun Plant(l: QuoteLine, qty: Int, change: (Int, Int, String) -> Unit, go: Go) {
    val out = l.available == 0
    Row(Modifier.fillMaxWidth().padding(vertical = 16.dp), Arrangement.spacedBy(16.dp)) {
        Pic(l.photo, Modifier.size(88.dp, 112.dp).clip(Shape).alpha(if (out) 0.5f else 1f))
        Column(Modifier.weight(1f), Arrangement.spacedBy(8.dp)) {
            Column(Modifier.fillMaxWidth().clickable { go.plant(l.slug) }) {
                Text(l.name, style = Type.strong, textAlign = TextAlign.Start)
                Text("${l.label}, ${l.height_cm} cm", color = Ink2, style = Type.note, textAlign = TextAlign.Start)
            }
            Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
                if (out) MainButton("Remove", { change(l.size_id, 0, l.name) }, says = "Remove ${l.name}") else Stepper(l.size_id, minOf(20, l.available ?: 20), l.name, filled = false) { change(l.size_id, it, l.name) }
                val left = l.available
                Text(if (out) "Sold out" else if (left != null && left < qty) "Only $left left" else rupees(l.price_paise * qty), style = Type.strong, color = if (l.ok) Ink else Alarm)
            }
        }
    }
    HorizontalDivider(color = Rule)
}
