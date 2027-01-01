package metrobloom.look

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.PathFillType
import androidx.compose.ui.graphics.drawscope.scale
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.unit.dp
import metrobloom.R

/** Something everybody knows the size of, drawn 1 unit to 1 cm. */
private class Familiar(val upTo: Int, val name: String, val cm: Int, val wide: Int, path: String) {
    val path = PathParser().parsePathString(path).toPath().apply { fillType = PathFillType.EvenOdd }
}

private val familiar = listOf(
    Familiar(60, "a dining table", 75, 120, "M0 0h120v6H0zM8 6h6v69H8zM106 6h6v69h-6z"),
    Familiar(150, "a person", 165, 48, "M24 0a12 12 0 1 0 0 24a12 12 0 1 0 0-24zM12 28h24a12 12 0 0 1 12 12v48a5 5 0 0 1-10 0V50h-1v110a5 5 0 0 1-10 0V100h-6v60a5 5 0 0 1-10 0V50h-1v38a5 5 0 0 1-10 0V40a12 12 0 0 1 12-12z"),
    Familiar(Int.MAX_VALUE, "a door", 210, 92, "M0 0h92v210H0zM6 6v204h80V6zM12 12h68v198H12zM68 106a4 4 0 1 0 8 0 4 4 0 0 0-8 0z"),
)
private const val PLANT = 0.537f

/** One common plant, drawn as tall as the shop typed, on the same floor and scale as something familiar. */
@Composable
fun HeightPicture(cm: Int, modifier: Modifier = Modifier) {
    val other = familiar.first { cm <= it.upTo }
    Column(modifier.background(Ground).clearAndSetSemantics { contentDescription = "Drawn to scale: a plant of $cm cm next to ${other.name} of ${other.cm} cm." }) {
        BoxWithConstraints(Modifier.fillMaxWidth().weight(1f).padding(top = 24.dp)) {
            val unit = minOf(maxHeight / maxOf(cm, other.cm), maxWidth * 0.44f / maxOf(cm * PLANT, other.wide.toFloat()))
            val tall by animateFloatAsState(unit.value * cm, tween(250))
            Row(Modifier.fillMaxSize()) {
                Box(Modifier.weight(1f).fillMaxHeight(), Alignment.BottomCenter) { Image(painterResource(R.drawable.height_plant), null, Modifier.size((tall * PLANT).dp, tall.dp)) }
                Box(Modifier.weight(1f).fillMaxHeight(), Alignment.BottomCenter) {
                    Canvas(Modifier.size(unit * other.wide, unit * other.cm)) { scale(size.height / other.cm, Offset.Zero) { drawPath(other.path, Track) } }
                }
            }
        }
        HorizontalDivider(thickness = 2.dp, color = Ink)
        Row(Modifier.fillMaxWidth().padding(top = 8.dp)) {
            listOf("Plant with pot" to cm, other.name.replaceFirstChar(Char::uppercase) to other.cm).forEach { (name, height) ->
                Column(Modifier.weight(1f), horizontalAlignment = Alignment.CenterHorizontally) { Text(name, style = Type.strong); Text("$height cm") }
            }
        }
        Text("An example plant, to show the height", Modifier.fillMaxWidth().padding(8.dp), color = Ink2)
    }
}
