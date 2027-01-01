package metrobloom.shop

import android.graphics.SurfaceTexture
import android.media.MediaPlayer
import android.provider.Settings
import android.view.Surface
import android.view.TextureView
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.requiredWidth
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.compose.LifecycleResumeEffect
import java.io.File
import java.io.IOException
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import metrobloom.Go
import metrobloom.R
import metrobloom.lib.Api
import metrobloom.lib.AppBanner
import metrobloom.lib.Category
import metrobloom.lib.Need
import metrobloom.lib.Plant
import metrobloom.lib.Plants
import metrobloom.lib.Problem
import metrobloom.lib.Shortcut
import metrobloom.lib.Shortcuts
import metrobloom.look.Ground
import metrobloom.look.Icons
import metrobloom.look.Ink2
import metrobloom.look.Loaded
import metrobloom.look.Narrowed
import metrobloom.look.Orange
import metrobloom.look.Paper
import metrobloom.look.Pic
import metrobloom.look.PlantRow
import metrobloom.look.Press
import metrobloom.look.Pull
import metrobloom.look.RowTitle
import metrobloom.look.Shape
import metrobloom.look.Title
import metrobloom.look.Type
import metrobloom.look.load

class Front(val banner: AppBanner, val types: List<Category>, val starters: List<Plant>, val cheap: List<Plant>, val picks: List<Pair<Shortcut, String>>)

private suspend fun front() = coroutineScope {
    // The shop opens with its normal picture when only this part cannot be read.
    val banner = async { try { Api.get<AppBanner>("/app-banner") } catch (_: Problem) { AppBanner() } }
    val types = async { Api.get<List<Category>>("/categories") }
    val starters = async { Api.get<Plants>("/plants", "need" to "first") }
    val cheap = async { Api.get<Plants>("/plants", "need" to "budget") }
    val needs = Api.get<List<Need>>("/needs")
    Front(banner.await(), types.await().filter { it.photo != null }, starters.await().plants.take(8), cheap.await().plants.take(8), Shortcuts.mapNotNull { s -> needs.find { it.id == s.id }?.let { s to it.photo } })
}

@Composable
fun Home(go: Go, ready: () -> Unit) {
    val loader = load("home", Unit) { front() }
    LaunchedEffect(loader.value != null || loader.problem != null) { if (loader.value != null || loader.problem != null) ready() }
    Column(Modifier.fillMaxSize()) {
        Box(Modifier.fillMaxWidth().background(Orange).statusBarsPadding())
        Loaded(loader) { f -> Pull(loader) { Front(f, go) } }
    }
}

@Composable
private fun Front(f: Front, go: Go) {
    val list = rememberLazyListState()
    LaunchedEffect(go.top) { if (go.top > 0) list.animateScrollToItem(0) }
    LazyColumn(Modifier.fillMaxSize(), list, contentPadding = PaddingValues(bottom = 32.dp)) {
        item { Box(Modifier.fillMaxWidth().background(Orange).padding(top = 16.dp), Alignment.Center) { Text("metrobloom", color = Paper, style = Type.logo) } }
        // The search stays in reach while the page moves under it.
        stickyHeader { Box(Modifier.fillMaxWidth().background(Orange).padding(16.dp, 8.dp)) { SearchButton(go::search) } }
        item { Banner(f.banner) }
        item {
            val side = 104.dp * LocalDensity.current.fontScale.coerceIn(1f, 1.5f)
            Row(Modifier.fillMaxWidth().padding(top = 24.dp), Arrangement.Center) {
                Row(Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 16.dp), Arrangement.spacedBy(16.dp)) {
                    f.types.forEach { c ->
                        Column(Modifier.width(side).clip(Shape).clickable(role = Role.Button) { go.category(c.slug) }, Arrangement.spacedBy(8.dp), Alignment.CenterHorizontally) {
                            Pic(c.photo, Modifier.size(side).clip(Shape))
                            Text(c.name, style = Type.note.copy(fontWeight = Type.strong.fontWeight, lineHeight = Type.small.lineHeight))
                        }
                    }
                }
            }
        }
        if (f.starters.isNotEmpty()) {
            item { RowTitle("Good plants to start with", { go.need("first") }, Modifier.padding(top = 32.dp, bottom = 8.dp)) }
            item { PlantRow(f.starters, "starters", go) }
        }
        if (f.picks.isNotEmpty()) {
            item { RowTitle("Not sure what to pick?", modifier = Modifier.padding(top = 32.dp, bottom = 8.dp)) }
            item {
                val side = 168.dp * LocalDensity.current.fontScale.coerceIn(1f, 1.5f)
                Row(Modifier.horizontalScroll(rememberScrollState()).height(IntrinsicSize.Min).padding(horizontal = 16.dp), Arrangement.spacedBy(8.dp)) {
                    f.picks.forEach { (s, photo) ->
                        Column(Modifier.width(side).fillMaxHeight().clip(Shape).background(Ground).clickable(role = Role.Button) { go.need(s.id) }, horizontalAlignment = Alignment.CenterHorizontally) {
                            Box(Modifier.weight(1f).padding(8.dp, 16.dp), Alignment.Center) { Text(s.name, style = Type.strong) }
                            Pic(photo, Modifier.size(side))
                        }
                    }
                }
            }
        }
        if (f.cheap.isNotEmpty()) {
            item { RowTitle("Under ₹500", { go.need("budget") }, Modifier.padding(top = 32.dp, bottom = 8.dp)) }
            item { PlantRow(f.cheap, "cheap", go) }
        }
        item { Narrowed(Modifier.padding(top = 40.dp)) { Text("Check your plants at the door. If one is damaged, you get a new one or your money back.", color = Ink2) } }
    }
}

/** Looks like the search field, and opens the search page with the keyboard ready. */
@Composable
private fun SearchButton(open: () -> Unit) =
    Row(Modifier.fillMaxWidth().clip(Shape).background(Paper).clickable(role = Role.Button, onClick = open).heightIn(min = 48.dp).padding(horizontal = 16.dp), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
        Icon(Icons.search, null, tint = Ink2)
        Text("Search for a plant", color = Ink2)
    }

@Composable
private fun Banner(b: AppBanner) = BoxWithConstraints(Modifier.fillMaxWidth().background(Orange).clipToBounds()) {
    val width = minOf(maxWidth * 1.08f, 560.dp)
    Column(Modifier.fillMaxWidth(), horizontalAlignment = Alignment.CenterHorizontally) {
        if (b.title.isNotEmpty() || b.line.isNotEmpty()) Column(Modifier.padding(16.dp, 16.dp, 16.dp, if (b.photo == null) 8.dp else 16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            if (b.title.isNotEmpty()) Title(b.title, style = Type.title.copy(color = Paper))
            if (b.line.isNotEmpty()) Text(b.line, color = Paper, style = Type.onOrange)
        }
        if (b.photo == null) Image(painterResource(R.drawable.hero), null, Modifier.padding(bottom = 8.dp).requiredWidth(width).aspectRatio(1.5f), contentScale = ContentScale.Fit)
        else Box(Modifier.widthIn(max = 560.dp).fillMaxWidth().aspectRatio(b.ratio)) {
            Pic(b.photo, Modifier.fillMaxSize(), large = true)
            if (b.video != null) Film(b.video)
        }
    }
}

/** Plays over its own first picture, again and again, while it is on screen. The picture stays if it cannot, or if the phone has animations switched off. */
@Composable
private fun BoxScope.Film(name: String) {
    val context = LocalContext.current
    val still = remember { Settings.Global.getFloat(context.contentResolver, Settings.Global.ANIMATOR_DURATION_SCALE, 1f) == 0f }
    var file by remember(name) { mutableStateOf<File?>(null) }
    LaunchedEffect(name, still) { if (!still) try { file = Api.file("/media/$name.mp4", File(context.cacheDir, "banner")) } catch (_: Problem) { } }
    val path = file?.path ?: return

    var ready by remember(path) { mutableStateOf(false) }
    var paused by rememberSaveable { mutableStateOf(false) }
    val player = remember(path) { MediaPlayer() }
    DisposableEffect(player) {
        player.isLooping = true
        player.setOnPreparedListener { ready = true }
        player.setOnErrorListener { _, _, _ -> ready = false; true }
        try { player.setDataSource(path); player.prepareAsync() } catch (_: IOException) { }
        onDispose { player.release() }
    }
    val plays = ready && !paused
    LifecycleResumeEffect(player, plays) {
        if (plays) player.start()
        onPauseOrDispose { if (plays) runCatching { player.pause() } }
    }
    AndroidView({ TextureView(it).apply { isOpaque = false } }, Modifier.fillMaxSize()) { view ->
        view.surfaceTextureListener = object : TextureView.SurfaceTextureListener {
            override fun onSurfaceTextureAvailable(s: SurfaceTexture, w: Int, h: Int) = player.setSurface(Surface(s))
            override fun onSurfaceTextureSizeChanged(s: SurfaceTexture, w: Int, h: Int) = Unit
            override fun onSurfaceTextureUpdated(s: SurfaceTexture) = Unit
            override fun onSurfaceTextureDestroyed(s: SurfaceTexture): Boolean { runCatching { player.setSurface(null) }; return true }
        }
    }
    if (ready) Press(if (paused) Icons.play else Icons.pause, if (paused) "Play the video" else "Pause the video", { paused = !paused }, Modifier.align(Alignment.BottomEnd).padding(8.dp), back = Paper)
}
