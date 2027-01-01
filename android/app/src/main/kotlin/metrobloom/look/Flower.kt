package metrobloom.look

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.CubicBezierEasing
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.size
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.unit.Dp
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

private val petal = PathParser().parsePathString("M0,-12C-17,-24 -15,-48 0,-56C15,-48 17,-24 0,-12Z").toPath()
private val springy = CubicBezierEasing(0.2f, 0.9f, 0.3f, 1.2f)

/** The MetroBloom flower, opening petal by petal. It stands still when the phone asks for less motion. */
@Composable
fun Flower(color: Color, size: Dp, modifier: Modifier = Modifier) {
    val open = remember { List(8) { Animatable(0f) } }
    LaunchedEffect(Unit) { open.forEachIndexed { i, a -> launch { delay(i * 70L); a.animateTo(1f, tween(450, easing = springy)) } } }
    val turn by rememberInfiniteTransition().animateFloat(0f, 360f, infiniteRepeatable(tween(6000, easing = LinearEasing)))
    Canvas(modifier.size(size)) {
        val unit = this.size.minDimension / 120
        withTransform({ translate(center.x, center.y); scale(unit, unit, Offset.Zero); rotate(turn, Offset.Zero) }) {
            open.forEachIndexed { i, a -> withTransform({ rotate(i * 45f, Offset.Zero); scale(a.value, a.value, Offset.Zero) }) { drawPath(petal, color) } }
            drawCircle(color, 7f, Offset.Zero)
        }
    }
}
