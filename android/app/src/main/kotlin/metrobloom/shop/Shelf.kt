package metrobloom.shop

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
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
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.delay
import metrobloom.Go
import metrobloom.lib.Api
import metrobloom.lib.Category
import metrobloom.lib.Plant
import metrobloom.lib.Plants
import metrobloom.lib.Problem
import metrobloom.lib.Shortcuts
import metrobloom.lib.Store
import metrobloom.lib.count
import metrobloom.look.Field
import metrobloom.look.Flower
import metrobloom.look.Icons
import metrobloom.look.Ink2
import metrobloom.look.Kind
import metrobloom.look.Line
import metrobloom.look.Link
import metrobloom.look.Loaded
import metrobloom.look.Loader
import metrobloom.look.MainButton
import metrobloom.look.Narrowed
import metrobloom.look.Orange
import metrobloom.look.Pill
import metrobloom.look.PlantCard
import metrobloom.look.Press
import metrobloom.look.Pull
import metrobloom.look.Shapes
import metrobloom.look.Title
import metrobloom.look.Together
import metrobloom.look.Top
import metrobloom.look.Type
import metrobloom.look.columns
import metrobloom.look.load

class Shelf(val title: String, val intro: String, val found: Plants, val byPlace: Boolean)

data class Ask(val category: String? = null, val need: String? = null, val place: String? = null, val q: String? = null, val page: Int = 1)

private val Places = listOf(null to "Anywhere", "balcony" to "Balcony", "terrace" to "Terrace", "garden" to "Garden")

/** Scrolling down adds a page to what is there. Anything else starts again. */
suspend fun shelf(a: Ask, before: Shelf?) = coroutineScope {
    val categories = async { Api.get<List<Category>>("/categories") }
    val more = a.page > 1 && before != null
    val got = (if (more) a.page..a.page else 1..a.page).map { page -> async { Api.get<Plants>("/plants", "category" to a.category, "need" to a.need, "place" to a.place, "q" to a.q, "page" to page) } }.map { it.await() }
    val plants = (if (more) before.found.plants else emptyList()) + got.flatMap { it.plants }
    val category = categories.await().find { it.slug == a.category }
    val need = Shortcuts.find { it.id == a.need }
    Shelf(category?.name ?: need?.name.orEmpty(), category?.intro ?: need?.let { "${it.note}." }.orEmpty(), got.last().copy(plants = plants.distinctBy { it.id }), category != null && (a.place != null || plants.any { it.places.isNotEmpty() }))
}

/** One category, or one shortcut such as "Little sunlight". */
@Composable
fun ShelfPage(category: String?, need: String?, go: Go) = Column {
    var place by rememberSaveable { mutableStateOf<String?>(null) }
    val loader: Loader<Shelf> = viewModel(key = "shelf") { Loader() }
    Top(loader.value?.title.orEmpty(), go)
    Found(Ask(category, need, place), loader, go) { s ->
        item {
            Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
                if (s.intro.isNotEmpty()) Text(s.intro, Modifier.padding(horizontal = 16.dp), color = Ink2)
                if (s.byPlace) Row(Modifier.padding(top = 16.dp).horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp).height(IntrinsicSize.Min), Arrangement.spacedBy(8.dp)) {
                    Places.forEach { (id, name) -> Pill(name, place == id, { place = id }) }
                }
                Spacer(Modifier.height(16.dp))
            }
        }
    }
}

@Composable
private fun Found(ask: Ask, loader: Loader<Shelf>, go: Go, top: LazyListScope.(Shelf) -> Unit = { }) {
    var page by rememberSaveable(ask) { mutableIntStateOf(1) }
    load("shelf", ask.copy(page = page)) { shelf(ask.copy(page = page), loader.value) }
    val columns = columns()
    Loaded(loader, waiting = { Shapes(columns) }) { s ->
        Pull(loader) {
            LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(bottom = 32.dp)) {
                top(s)
                item {
                    val say = when { s.found.total > 0 -> count(s.found.total, "plant"); ask.q == null -> "Nothing here yet."; else -> "No plant matches \"${ask.q}\". Try another name." }
                    Text(say, Modifier.fillMaxWidth().padding(16.dp, 0.dp, 16.dp, 8.dp).semantics { liveRegion = LiveRegionMode.Polite }, color = Ink2, style = Type.note)
                }
                grid(s.found.plants, columns, "shelf", go)
                val have = s.found.plants.size
                if (have < s.found.total) item(key = "more$have") {
                    LaunchedEffect(Unit) { page = have / s.found.page_size + 1 }
                    Box(Modifier.fillMaxWidth().padding(24.dp), Alignment.Center) { if (loader.asking) Flower(Orange, 48.dp) }
                }
            }
        }
    }
}

fun LazyListScope.grid(plants: List<Plant>, columns: Int, from: String, go: Go) =
    items(plants.chunked(columns), key = { it.first().id }) { row -> Together(row, columns, Modifier.padding(horizontal = 16.dp).padding(bottom = 32.dp)) { p, m -> PlantCard(p, from, go, m) } }

@Composable
fun SearchPage(go: Go) = Column(Modifier.fillMaxSize().statusBarsPadding().imePadding()) {
    var text by rememberSaveable { mutableStateOf("") }
    var q by rememberSaveable { mutableStateOf("") }
    val keys = LocalFocusManager.current
    val field = remember { FocusRequester() }
    LaunchedEffect(text) { if (text.trim() != q) { delay(300); q = text.trim() } }
    LaunchedEffect(go.typing) { if (go.typing) { field.requestFocus(); go.typing = false } }
    val search = { it: String -> text = it; q = it.trim(); Store.searched(it); keys.clearFocus() }
    Box(Modifier.padding(16.dp, 8.dp)) {
        Field(
            "Search for a plant", text, { text = it.take(60) }, Modifier.focusRequester(field), hint = "Lemon, palm, flowering", showLabel = false,
            options = KeyboardOptions(imeAction = ImeAction.Search), actions = KeyboardActions(onSearch = { search(text) }), end = 48.dp,
        )
        if (text.isNotEmpty()) Press(Icons.close, "Clear", { text = ""; q = ""; field.requestFocus() }, Modifier.align(Alignment.CenterEnd))
    }
    if (text.isNotBlank()) {
        // Pressing a result is what makes a search worth remembering.
        val open = remember(go, q) { Go(go) { Store.searched(q); keys.clearFocus() } }
        if (q.isNotEmpty()) Found(Ask(q = q), viewModel(key = "shelf") { Loader() }, open) else Shapes(columns())
    } else Loaded(load("types", Unit) { Api.get<List<Category>>("/categories") }) { types ->
        LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(16.dp, 8.dp, 16.dp, 32.dp)) {
            if (Store.searches.isNotEmpty()) {
                item {
                    Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) { Title("Your last searches", style = Type.t20, align = TextAlign.Start); Link("Clear all", Store::clearSearches) }
                }
                items(Store.searches) { Line(it, { search(it) }, icon = Icons.again) }
                item { Spacer(Modifier.height(32.dp)) }
            }
            item { Title("Types of plants", Modifier.fillMaxWidth().padding(bottom = 8.dp), Type.t20, TextAlign.Start) }
            items(types) { c -> Line(c.name, { go.category(c.slug) }, photo = c.photo) }
        }
    }
}

/** Plants with a heart. They live on this phone. */
@Composable
fun SavedPage(go: Go) = Column(Modifier.fillMaxSize()) {
    Top("Saved plants", go)
    val saved = Store.saved
    if (saved.isEmpty()) Box(Modifier.fillMaxSize(), Alignment.Center) {
        Narrowed(gap = 24) { Title("No saved plants yet", style = Type.t24); Text("Press the heart on a plant to keep it here."); MainButton("See the plants", go::shop, kind = Kind.Primary) }
    } else {
        // One that is no longer sold is left out.
        val loader = load("saved", saved) { coroutineScope { saved.map { async { try { Api.get<Plant>("/plants/$it") } catch (p: Problem) { if (p.status == 404) null else throw p } } }.awaitAll().filterNotNull() } }
        val columns = columns()
        Loaded(loader, waiting = { Shapes(columns) }) { plants ->
            Pull(loader) { LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(vertical = 8.dp)) { grid(plants.filter { it.slug in saved }, columns, "saved", go) } }
        }
    }
}
