package metrobloom.look

import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.LocalContentColor
import androidx.compose.material3.LocalTextStyle
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.LineHeightStyle
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import metrobloom.R

// The same colours, type and spacing as the website.
val Orange = Color(0xFFFF5500)
val Ink = Color(0xFF14110F)
val Ink2 = Color(0xFF4D4845)
val Ink3 = Color(0xFF6B6561)
val Track = Color(0xFF8A8580)
val Rule = Color(0xFFDDDFDF)
val Ground = Color(0xFFF4F5F5)
val Paper = Color(0xFFFFFFFF)
val Alarm = Color(0xFFA3123F)
val Shape = RoundedCornerShape(8.dp)

private val Anek = FontFamily(Font(R.font.anek_regular), Font(R.font.anek_semibold, FontWeight.SemiBold), Font(R.font.anek_bold, FontWeight.Bold))
val Narrow = FontFamily(Font(R.font.anek_narrow, FontWeight.ExtraBold))

private fun type(size: Int, line: Int, weight: FontWeight = FontWeight.Normal, family: FontFamily = Anek) =
    // Every line takes its full height, so one line and two lines keep the same rhythm.
    TextStyle(textAlign = TextAlign.Center, fontFamily = family, fontSize = size.sp, lineHeight = line.sp, fontWeight = weight, lineHeightStyle = LineHeightStyle(LineHeightStyle.Alignment.Center, LineHeightStyle.Trim.None))

object Type {
    val small = type(12, 16, FontWeight.SemiBold)
    val note = type(14, 24)
    val body = type(16, 24)
    val strong = type(16, 24, FontWeight.SemiBold)
    val t20 = type(20, 24, FontWeight.SemiBold)
    val onOrange = type(20, 24, FontWeight.Bold) // white on orange is only allowed at 20 bold or larger
    val t24 = type(24, 32, FontWeight.SemiBold)
    val promise = type(24, 32, FontWeight.Bold)
    val logo = type(24, 32, FontWeight.ExtraBold, Narrow)
    val title = type(32, 40, FontWeight.ExtraBold, Narrow)
}

@Composable
fun Look(content: @Composable () -> Unit) = MaterialTheme(
    lightColorScheme(primary = Ink, onPrimary = Paper, background = Paper, onBackground = Ink, surface = Paper, onSurface = Ink, error = Alarm),
) { CompositionLocalProvider(LocalTextStyle provides Type.body, LocalContentColor provides Ink, content = content) }
