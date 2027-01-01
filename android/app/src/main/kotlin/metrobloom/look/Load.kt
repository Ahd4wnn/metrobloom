package metrobloom.look

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import metrobloom.lib.Api
import metrobloom.lib.Kept
import metrobloom.lib.Problem

/** Goes up when the server answers again after trouble, so photos that are missing are asked for once more. */
var reached by mutableIntStateOf(0); private set

/** Loads one thing, and keeps the last good answer on screen while it asks again or when it cannot. */
class Loader<T : Any> : ViewModel() {
    var value by mutableStateOf<T?>(null); private set
    var problem by mutableStateOf<Problem?>(null); private set
    var asking by mutableStateOf(false); private set
    private var job: Job? = null
    private var about: Any? = Unit
    private var work: (suspend () -> T)? = null

    fun load(about: Any?, work: suspend () -> T) {
        if (this.work != null && this.about == about) return
        this.about = about; this.work = work
        again()
    }

    fun again() {
        val work = work ?: return
        job?.cancel()
        job = viewModelScope.launch {
            val trouble = problem != null; problem = null; asking = true
            // First what the phone still has, then the newest from the server in its place.
            if (value == null) try { value = withContext(Kept) { work() } } catch (_: Problem) { }
            try { value = work(); if (trouble) reached++ } catch (p: Problem) { problem = p }
            asking = false
        }
    }
}

/** Loads again when `about` changes, for example after a filter was pressed. */
@Composable
fun <T : Any> load(key: String, about: Any?, work: suspend () -> T): Loader<T> {
    val loader = viewModel<Loader<T>>(key = key) { Loader() }
    LaunchedEffect(about) { loader.load(about, work) }
    return loader
}

/** Keeps the page true while someone looks at it. It asks again the moment an order changes, and after the phone was away. */
@Composable
fun Live(loader: Loader<*>) {
    val life = LocalLifecycleOwner.current
    LaunchedEffect(loader, life) { life.repeatOnLifecycle(Lifecycle.State.STARTED) { while (true) { Api.live().collect { loader.again() }; delay(5_000) } } }
}

/** Runs one action at a time, and keeps what went wrong for the page to show. */
class Act : ViewModel() {
    var busy by mutableStateOf(false); private set
    var problem by mutableStateOf<Problem?>(null)

    fun run(work: suspend () -> Unit) {
        if (busy) return
        busy = true; problem = null
        viewModelScope.launch {
            try { work() } catch (p: Problem) { problem = p } finally { busy = false }
        }
    }
}

@Composable
fun <T : Any> Loaded(loader: Loader<T>, modifier: Modifier = Modifier, waiting: @Composable () -> Unit = { Waiting() }, page: @Composable (T) -> Unit) {
    val value = loader.value
    val problem = loader.problem
    when {
        value != null -> Column(modifier.fillMaxSize()) {
            Box(Modifier.weight(1f)) { page(value) }
            if (problem != null) Row(Modifier.fillMaxWidth().background(Ink).semantics { liveRegion = LiveRegionMode.Polite }.padding(start = 16.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) {
                Text(if (problem.code == "offline") "You are offline." else problem.message.orEmpty(), Modifier.weight(1f, fill = false).padding(vertical = 8.dp), color = Paper, textAlign = TextAlign.Start)
                Text("Try again", Modifier.clickable(role = Role.Button, onClick = loader::again).heightIn(min = 48.dp).padding(horizontal = 16.dp).wrapContentHeight(), color = Paper, style = Type.strong)
            }
        }
        problem != null -> Box(modifier.fillMaxSize(), Alignment.Center) { Trouble(problem, loader::again, Modifier.padding(24.dp)) }
        else -> waiting()
    }
}

/** Pull down to ask the server again. */
@Composable
fun Pull(loader: Loader<*>, page: @Composable BoxScope.() -> Unit) {
    var pulled by remember { mutableStateOf(false) }
    LaunchedEffect(loader.asking) { if (!loader.asking) pulled = false }
    PullToRefreshBox(pulled && loader.asking, { pulled = true; loader.again() }, Modifier.fillMaxSize(), content = page)
}

/** Grey shapes where the plants will be, so the page does not jump when they arrive. */
@Composable
fun Shapes(columns: Int, rows: Int = 3) = Column(Modifier.fillMaxSize().clipToBounds().padding(16.dp, 8.dp).clearAndSetSemantics { contentDescription = "Loading" }, Arrangement.spacedBy(32.dp)) {
    repeat(rows) {
        Together(List(columns) { it }, columns) { _, m ->
            Column(m, Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
                Box(Modifier.fillMaxWidth().aspectRatio(0.8f).background(Ground, Shape))
                Box(Modifier.fillMaxWidth(0.7f).height(16.dp).background(Ground, Shape))
                Box(Modifier.fillMaxWidth(0.4f).height(16.dp).background(Ground, Shape))
            }
        }
    }
}

/** The flower, but only when an answer takes long enough to notice. */
@Composable
fun Waiting(modifier: Modifier = Modifier) {
    var slow by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { delay(300); slow = true }
    Box(modifier.fillMaxSize(), Alignment.Center) { if (slow) Flower(Orange, 64.dp) }
}

@Composable
fun Trouble(problem: Problem, again: (() -> Unit)?, modifier: Modifier = Modifier) =
    Column(modifier.semantics { liveRegion = LiveRegionMode.Polite }, Arrangement.spacedBy(16.dp), Alignment.CenterHorizontally) {
        Text(problem.message.orEmpty(), style = Type.strong, color = Alarm)
        if (again != null) MainButton("Try again", again)
    }
