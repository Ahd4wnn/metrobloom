package metrobloom.you

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.ime
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.union
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.em
import metrobloom.R
import metrobloom.look.Narrow
import metrobloom.look.Narrowed
import metrobloom.look.Orange
import metrobloom.look.Paper
import metrobloom.look.Type
import metrobloom.look.wide

/** The first time the app opens: one picture, and signing up with a phone number. */
@Composable
fun Welcome(done: () -> Unit) = Box(Modifier.fillMaxSize().background(Orange)) {
    if (wide()) Row(Modifier.statusBarsPadding()) { Poster(Modifier.weight(1f).fillMaxHeight()); SignUp(done, Modifier.weight(1f).fillMaxHeight().background(Paper)) }
    else Column(Modifier.statusBarsPadding()) { Poster(Modifier.weight(1f).fillMaxWidth()); SignUp(done, Modifier.fillMaxWidth().background(Paper)) }
}

/** The plant stands on the edge of the form below it. Without room, as with the keyboard open, it steps aside. */
@Composable
private fun Poster(modifier: Modifier) = BoxWithConstraints(modifier) {
    val room = maxHeight
    if (room < 56.dp) return@BoxWithConstraints
    val size = minOf(maxWidth * 0.22f, 112.dp)
    val type = with(LocalDensity.current) { size.toSp() }
    val words = size * 1.8f
    Column(Modifier.fillMaxSize().padding(top = 16.dp), Arrangement.SpaceBetween, Alignment.CenterHorizontally) {
        Text("metrobloom", color = Paper, style = Type.logo)
        if (room >= words + 72.dp) Text(
            "Planting\nthe metro", Modifier.padding(top = 16.dp).semantics { heading() }, color = Paper, textAlign = TextAlign.Center,
            style = TextStyle(fontFamily = Narrow, fontWeight = FontWeight.ExtraBold, fontSize = type, lineHeight = type * 0.9f, letterSpacing = (-0.02f).em),
        )
        val plant = room - words - 64.dp
        // Its pot stands left of the middle of the picture, so the picture moves to the right.
        if (plant >= 120.dp) Image(painterResource(R.drawable.height_plant), null, Modifier.height(plant).aspectRatio(0.537f).offset(x = plant * 0.059f))
    }
}

@Composable
private fun SignUp(done: () -> Unit, modifier: Modifier) = Box(modifier.windowInsetsPadding(WindowInsets.navigationBars.union(WindowInsets.ime)), Alignment.Center) {
    Column(Modifier.verticalScroll(rememberScrollState())) { Narrowed(Modifier.padding(top = 32.dp, bottom = 16.dp), gap = 8) { LoginForm(done, skip = done) } }
}
