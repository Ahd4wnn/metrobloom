package metrobloom.shop

import android.content.Intent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import metrobloom.Go
import metrobloom.lib.Api
import metrobloom.lib.Care
import metrobloom.lib.Info
import metrobloom.lib.Light
import metrobloom.lib.Plant
import metrobloom.lib.Plants
import metrobloom.lib.Size
import metrobloom.lib.Store
import metrobloom.lib.Water
import metrobloom.lib.pick
import metrobloom.lib.qty
import metrobloom.lib.rupees
import metrobloom.look.Choice
import metrobloom.look.Fact
import metrobloom.look.Ground
import metrobloom.look.Heart
import metrobloom.look.HeightPicture
import metrobloom.look.Icons
import metrobloom.look.Ink
import metrobloom.look.Ink2
import metrobloom.look.Kind
import metrobloom.look.Loaded
import metrobloom.look.Loader
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Paper
import metrobloom.look.Pic
import metrobloom.look.PlantRow
import metrobloom.look.Press
import metrobloom.look.RowTitle
import metrobloom.look.Rule
import metrobloom.look.Shape
import metrobloom.look.Shapes
import metrobloom.look.Stepper
import metrobloom.look.Title
import metrobloom.look.Together
import metrobloom.look.Top
import metrobloom.look.Trouble
import metrobloom.look.Type
import metrobloom.look.columns
import metrobloom.look.flies
import metrobloom.look.load
import metrobloom.look.most
import metrobloom.look.wide

class Offer(val plant: Plant, val info: Info? = null, val more: List<Plant> = emptyList())

private suspend fun offer(slug: String) = coroutineScope {
    val info = async { Api.get<Info>("/delivery-info") }
    val p = Api.get<Plant>("/plants/$slug")
    val near = Api.get<Plants>("/plants", "category" to p.categories.firstOrNull()?.slug)
    val rest = if (near.total > 4) emptyList() else Api.get<Plants>("/plants").plants
    Offer(p, info.await(), (near.plants + rest).distinctBy { it.id }.filter { it.id != p.id }.sortedByDescending { it.light == p.light }.take(6))
}

@Composable
fun PlantPage(slug: String, from: String, go: Go) = Column {
    val loader = load("plant", Unit) { offer(slug) }
    // A plant that was pressed on a card opens at once with what the card knew. The server fills in the rest.
    val o = loader.value ?: go.known[slug]?.let { Offer(it) }
    val context = LocalContext.current
    Top("", go) {
        o?.plant?.let { p ->
            Press(Icons.share, "Share ${p.name}", {
                val words = Intent(Intent.ACTION_SEND).setType("text/plain").putExtra(Intent.EXTRA_TEXT, "${p.name} https://metrobloom.in/p/${p.slug}")
                context.startActivity(Intent.createChooser(words, null))
            })
            Heart(p)
        }
    }
    if (o == null) Loaded(loader, waiting = { Shapes(1, 1) }) { } else Offer(o, from, go, loader)
}

@Composable
private fun Offer(o: Offer, from: String, go: Go, loader: Loader<Offer>) {
    val p = o.plant
    var at by rememberSaveable { mutableIntStateOf(p.sizes.indexOf(pick(p.sizes)).coerceAtLeast(0)) }
    val size = p.sizes.getOrNull(at) ?: p.sizes.firstOrNull()
    if (size == null) { Box(Modifier.fillMaxSize(), Alignment.Center) { Text("This plant is not for sale now.") }; return }

    val words = @Composable { m: Modifier ->
        Column(m, Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                Title(p.name)
                if (p.fact.isNotEmpty()) Text(p.fact, color = Ink2)
            }
            p.sizes.withIndex().chunked(if (columns() == 1) 1 else if (p.sizes.size % 3 == 0) 3 else 2).forEach { row ->
                Together(row, row.size, gap = 8) { (i, s), box -> Choice(s.label, if (s.available == 0) "Sold out" else "${s.height_cm} cm", i == at, { at = i }, if (p.sizes.size == 1) box.widthIn(max = 200.dp) else box) }
            }
            o.info?.let { info ->
                val fee = if (info.free_delivery_from_paise?.let { size.price_paise >= it } == true) 0 else info.delivery_fee_paise
                Column {
                    Fact("Delivery", "${if (fee == 0L) "Free" else rupees(fee)}, in 24 to 72 hours")
                    Fact("Payment", if (!info.online) "Cash at your door" else if (size.price_paise + fee <= info.cod_limit_paise) "Online or cash at your door" else "Online only above ${rupees(info.cod_limit_paise)}")
                    Fact("Arrives", "${size.height_cm} cm tall, pot included" + if (p.arrives.isEmpty()) "" else ". ${p.arrives}")
                    Fact("Damaged?", "A new plant or a refund, at your door")
                }
            }
        }
    }
    Column(Modifier.fillMaxSize()) {
        Column(Modifier.weight(1f).verticalScroll(rememberScrollState()), horizontalAlignment = Alignment.CenterHorizontally) {
            loader.problem?.let { Trouble(it, loader::again, Modifier.padding(16.dp)) }
            if (wide()) Row(Modifier.padding(32.dp, 8.dp), Arrangement.spacedBy(32.dp)) { Photos(p, from, size.height_cm, Modifier.weight(1f)); words(Modifier.weight(1f)) }
            else { Photos(p, from, size.height_cm, Modifier); words(Modifier.padding(16.dp, 16.dp, 16.dp, 0.dp)) }

            if (p.description.isNotEmpty()) Narrowed(Modifier.padding(top = 32.dp)) { Text(p.description) }
            Narrowed(Modifier.padding(top = 40.dp), gap = 16) {
                Title("What it needs", style = Type.t24)
                val needs = listOf("Light" to Light[p.light], "Water" to Water[p.water], "Care" to Care[p.difficulty], "Cats and dogs" to if (p.pet_safe) "Safe for pets" else "Not safe to chew")
                val two = minOf(columns(), 2)
                needs.chunked(two).forEach { row ->
                    Together(row, two, gap = 8) { (name, text), m ->
                        Column(m.background(Ground, Shape).padding(8.dp, 16.dp).semantics(mergeDescendants = true) { }, horizontalAlignment = Alignment.CenterHorizontally) { Text(name, color = Ink2, style = Type.note); Text(text.orEmpty(), style = Type.strong) }
                    }
                }
            }
            Narrowed(Modifier.padding(top = 40.dp), gap = 16) {
                Title("Its first month with you", style = Type.t24)
                listOf(
                    "Day 1" to "Water it well and put it where it will live. Avoid moving it again.",
                    "Week 1" to "A few leaves may yellow or drop. It is getting used to your home.",
                    "Month 1" to "Water only when the top of the soil feels dry. Wait before you feed it.",
                ).forEach { (name, text) -> Column(Modifier.widthIn(max = 320.dp), horizontalAlignment = Alignment.CenterHorizontally) { Text(name, style = Type.strong); Text(text, color = Ink2) } }
            }
            if (o.more.isNotEmpty()) {
                RowTitle("You may also like", modifier = Modifier.padding(top = 40.dp, bottom = 8.dp))
                PlantRow(o.more, "more", go)
            }
            Spacer(Modifier.height(32.dp))
        }
        Buy(size, p.name, go)
    }
}

/** The price and the button stay in reach while the page moves. In the cart, the button becomes the way there. */
@Composable
private fun Buy(size: Size, name: String, go: Go) = Column(Modifier.background(Paper)) {
    HorizontalDivider(color = Rule)
    val feel = LocalHapticFeedback.current
    val parts = @Composable { m: Modifier ->
        if (Store.cart.qty(size.id) > 0) { Stepper(size.id, most(size), name, m, filled = false); MainButton("View cart", go::cart, m, Kind.Primary) }
        else {
            Text(rupees(size.price_paise), m.semantics { liveRegion = LiveRegionMode.Polite }, style = Type.title)
            val gone = size.available == 0
            MainButton(if (gone) "Sold out" else "Add to cart", { feel.performHapticFeedback(HapticFeedbackType.Confirm); Store.add(size.id) }, m, Kind.Primary, !gone)
        }
    }
    Box(Modifier.fillMaxWidth().navigationBarsPadding().padding(16.dp, 8.dp), Alignment.Center) {
        if (columns() == 1) Column(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) { parts(Modifier.fillMaxWidth()) }
        else Row(Modifier.widthIn(max = 560.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) { parts(Modifier.weight(1f)) }
    }
}

/** Swipe through the photos. The last one shows how tall the chosen size is. */
@Composable
private fun Photos(p: Plant, from: String, cm: Int, modifier: Modifier) = Column(modifier) {
    val views = p.photos.indices.map { listOf("Whole plant", "Close up").getOrElse(it) { i -> "Photo ${i + 1}" } } + "Height"
    val pager = rememberPagerState { views.size }
    val scope = rememberCoroutineScope()
    HorizontalPager(pager, if (LocalDensity.current.fontScale > 1.5f) Modifier.fillMaxWidth().height(520.dp) else Modifier.fillMaxWidth().aspectRatio(1f)) { i ->
        if (i == p.photos.size) HeightPicture(cm, Modifier.fillMaxSize())
        else Pic(p.photos[i], (if (i == 0) Modifier.flies("$from/${p.slug}") else Modifier).fillMaxSize(), large = true, says = "${p.name}, ${views[i].lowercase()}")
    }
    views.withIndex().chunked(if (columns() == 1) 2 else 4).forEach { row ->
        Together(row, row.size, gap = 0) { (i, name), m ->
            val on = pager.currentPage == i
            Box(m.heightIn(min = 48.dp).selectable(on, role = Role.Tab) { scope.launch { pager.animateScrollToPage(i) } }, Alignment.Center) {
                Text(name, Modifier.padding(4.dp), style = if (on) Type.strong else Type.body, color = if (on) Ink else Ink2)
                HorizontalDivider(Modifier.align(Alignment.BottomCenter), if (on) 3.dp else 1.dp, if (on) Ink else Rule)
            }
        }
    }
}
