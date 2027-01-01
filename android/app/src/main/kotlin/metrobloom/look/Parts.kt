package metrobloom.look

import androidx.compose.animation.AnimatedVisibilityScope
import androidx.compose.animation.SharedTransitionScope
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.interaction.collectIsFocusedAsState
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.layout.wrapContentHeight
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.remember
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.addPathNodes
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.LocalWindowInfo
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.error
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import coil3.compose.AsyncImage
import coil3.request.ImageRequest
import coil3.request.crossfade
import metrobloom.lib.Api
import metrobloom.lib.Store
import metrobloom.lib.qty

enum class Kind { Primary, Quiet, Dark }

@Composable
fun MainButton(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, kind: Kind = Kind.Quiet, enabled: Boolean = true, says: String? = null) {
    val (back, front) = when (kind) { Kind.Primary -> Orange to Paper; Kind.Dark -> Ink to Paper; else -> Paper to Ink }
    Button(
        onClick, modifier.heightIn(min = 48.dp).then(if (says != null) Modifier.semantics { contentDescription = says } else Modifier), enabled, Shape,
        ButtonDefaults.buttonColors(back, front, Ground, Ink3), null,
        when { !enabled -> BorderStroke(1.dp, Rule); kind == Kind.Quiet -> BorderStroke(1.dp, Ink); else -> null },
        PaddingValues(horizontal = 24.dp, vertical = 8.dp),
    ) { Text(text, style = if (kind == Kind.Primary) Type.onOrange else Type.strong, textAlign = TextAlign.Center) }
}

/** An underlined link with a full-size place to press. */
@Composable
fun Link(text: String, onClick: () -> Unit, modifier: Modifier = Modifier) =
    Box(modifier.heightIn(min = 48.dp).clickable(role = Role.Button, onClick = onClick).padding(horizontal = 8.dp), Alignment.Center) { Text(text, textDecoration = TextDecoration.Underline) }

@Composable
fun Title(text: String, modifier: Modifier = Modifier, style: TextStyle = Type.title, align: TextAlign = TextAlign.Center) = Text(text, modifier.semantics { heading() }, style = style, textAlign = align)

@Composable
fun Field(
    label: String, value: String, onChange: (String) -> Unit, modifier: Modifier = Modifier, hint: String = "", error: String? = null,
    style: TextStyle = Type.body.copy(textAlign = TextAlign.Start), options: KeyboardOptions = KeyboardOptions.Default, actions: KeyboardActions = KeyboardActions.Default, showLabel: Boolean = true, end: Dp = 16.dp,
) = Column(modifier, Arrangement.spacedBy(8.dp)) {
    val touch = remember { MutableInteractionSource() }
    val focused by touch.collectIsFocusedAsState()
    if (showLabel) Text(label, style = Type.strong)
    BasicTextField(
        value, onChange, Modifier.fillMaxWidth().semantics { contentDescription = label; if (error != null) error(error) },
        textStyle = style.copy(color = Ink), keyboardOptions = options, keyboardActions = actions, singleLine = true, interactionSource = touch, cursorBrush = SolidColor(Ink),
        decorationBox = { input ->
            Box(Modifier.heightIn(min = 48.dp).background(Paper, Shape).border(if (focused) 2.dp else 1.dp, if (error != null) Alarm else if (focused) Ink else Ink3, Shape).padding(16.dp, 8.dp, end, 8.dp), Alignment.CenterStart) {
                if (value.isEmpty()) Text(hint, Modifier.fillMaxWidth(), color = Ink3, style = style.copy(fontWeight = FontWeight.Normal), textAlign = style.textAlign)
                Box(Modifier.fillMaxWidth(), propagateMinConstraints = true) { input() }
            }
        },
    )
    if (error != null) Text(error, Modifier.fillMaxWidth(), style = Type.strong, color = Alarm, textAlign = style.textAlign)
}

/** A photo from our own server. A large one shows its small copy, if the phone has it, until it arrives. */
@Composable
fun Pic(name: String?, modifier: Modifier = Modifier, large: Boolean = false, says: String? = null) {
    val context = LocalContext.current
    val ask = remember(name, large) {
        name?.let {
            val small = "$it-480"
            ImageRequest.Builder(context).data("${Api.site}/media/${if (large) "$it-1600" else small}.webp").apply { if (large) placeholderMemoryCacheKey(small) else memoryCacheKey(small) }.crossfade(!large).build()
        }
    }
    key(reached) { AsyncImage(ask, says, modifier.background(Ground), contentScale = ContentScale.Crop) }
}

val LocalShared = staticCompositionLocalOf<SharedTransitionScope?> { null }
val LocalPage = staticCompositionLocalOf<AnimatedVisibilityScope?> { null }

/** The same photo on two pages moves from one place to the other. */
@Composable
fun Modifier.flies(key: String): Modifier {
    val shared = LocalShared.current ?: return this
    val page = LocalPage.current ?: return this
    return with(shared) { this@flies.sharedElement(rememberSharedContentState(key), page) }
}

/** One of a few choices, such as a size. The chosen one has a thick edge. */
@Composable
fun Choice(title: String, note: String, chosen: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier) =
    Column(
        modifier.fillMaxHeight().heightIn(min = 80.dp).clip(Shape).selectable(chosen, role = Role.RadioButton, onClick = onClick)
            .border(if (chosen) 3.dp else 1.dp, if (chosen) Ink else Track, Shape).padding(8.dp),
        Arrangement.Center, Alignment.CenterHorizontally,
    ) { Text(title, style = Type.strong); Text(note, color = Ink2) }

@Composable
fun Pill(text: String, chosen: Boolean, onClick: () -> Unit, modifier: Modifier = Modifier) =
    Box(
        modifier.fillMaxHeight().heightIn(min = 48.dp).clip(Shape).background(if (chosen) Ink else Paper).selectable(chosen, role = Role.RadioButton, onClick = onClick)
            .border(1.dp, if (chosen) Ink else Track, Shape).padding(12.dp, 4.dp),
        Alignment.Center,
    ) { Text(text, style = if (chosen) Type.strong else Type.body, color = if (chosen) Paper else Ink) }

/** "Delivery ... Free, in 24 to 72 hours" */
@Composable
fun Fact(name: String, text: String, line: Boolean = true, strong: Boolean = false) = Column {
    Row(Modifier.fillMaxWidth().semantics(mergeDescendants = true) { }.padding(vertical = 8.dp), Arrangement.spacedBy(16.dp)) {
        Text(name, style = if (strong) Type.t20 else Type.body, color = if (strong) Ink else Ink2, textAlign = TextAlign.Start)
        Text(text, Modifier.weight(1f), style = if (strong) Type.t20 else Type.body, textAlign = TextAlign.End)
    }
    if (line) HorizontalDivider(color = Rule)
}

/** How many of one size are in the cart. Filled in on cards, where it takes the place of the button. */
@Composable
fun Stepper(sizeId: Int, most: Int, name: String, modifier: Modifier = Modifier, filled: Boolean = true, onChange: (Int) -> Unit = { Store.setQty(sizeId, it) }) {
    val value = Store.cart.qty(sizeId)
    val front = if (filled) Paper else Ink
    val feel = LocalHapticFeedback.current
    Row(modifier.heightIn(min = 48.dp).clip(Shape).background(if (filled) Ink else Paper).border(1.dp, if (filled) Ink else Track, Shape), Arrangement.SpaceBetween, Alignment.CenterVertically) {
        val press = @Composable { sign: String, says: String, on: Boolean, next: Int ->
            Box(Modifier.size(48.dp).clickable(on, role = Role.Button) { feel.performHapticFeedback(HapticFeedbackType.SegmentTick); onChange(next) }.semantics { contentDescription = says }, Alignment.Center) {
                Text(sign, style = Type.t20, color = if (on) front else if (filled) Rule else Ink3)
            }
        }
        press("−", if (value <= 1) "Remove $name" else "One less $name", value > 0, value - 1)
        Text("$value", Modifier.widthIn(min = 32.dp).semantics { contentDescription = "$value of $name"; liveRegion = LiveRegionMode.Polite }, style = Type.strong, color = front)
        press("+", "One more $name", value < most, value + 1)
    }
}

// Things in rows

/** How many cards fit beside each other. One below the other when the text is very large. */
@Composable
fun columns(most: Int = 4): Int {
    val dp = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.width.toDp() }
    return minOf(most, when { dp >= 840.dp -> 4; dp >= 600.dp -> 3; LocalDensity.current.fontScale > 1.5f -> 1; else -> 2 })
}

@Composable
fun wide() = with(LocalDensity.current) { LocalWindowInfo.current.containerSize.width.toDp() } >= 720.dp

/** One row of equal boxes. A short last row stays in the middle. */
@Composable
fun <T> Together(items: List<T>, columns: Int, modifier: Modifier = Modifier, gap: Int = 16, box: @Composable (T, Modifier) -> Unit) =
    Row(modifier.fillMaxWidth().height(IntrinsicSize.Min), Arrangement.spacedBy(gap.dp, Alignment.CenterHorizontally)) {
        val empty = columns - items.size
        if (empty > 0) Spacer(Modifier.weight(empty / 2f))
        items.forEach { box(it, Modifier.weight(1f).fillMaxHeight()) }
        if (empty > 0) Spacer(Modifier.weight(empty / 2f))
    }

/** The name of a row of plants, with a way to see all of them. */
@Composable
fun RowTitle(text: String, all: (() -> Unit)? = null, modifier: Modifier = Modifier) =
    Row(modifier.fillMaxWidth().padding(start = 16.dp, end = 8.dp).heightIn(min = 48.dp), Arrangement.SpaceBetween, Alignment.CenterVertically) {
        Title(text, Modifier.weight(1f, fill = false), Type.t24, TextAlign.Start)
        if (all != null) Text("See all", Modifier.clip(Shape).clickable(role = Role.Button, onClickLabel = "See all, $text", onClick = all).heightIn(min = 48.dp).padding(horizontal = 8.dp).wrapContentHeight(), style = Type.strong)
    }

/** A line in a list that opens something. */
@Composable
fun Line(text: String, onClick: () -> Unit, modifier: Modifier = Modifier, photo: String? = null, icon: ImageVector? = null, note: String? = null) = Column(modifier) {
    Row(Modifier.fillMaxWidth().clickable(role = Role.Button, onClick = onClick).heightIn(min = 56.dp).padding(vertical = 8.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
        if (photo != null) Pic(photo, Modifier.size(56.dp).clip(Shape))
        if (icon != null) Icon(icon, null, tint = Ink2)
        Text(text, Modifier.weight(1f), style = if (photo != null) Type.strong else Type.body, textAlign = TextAlign.Start)
        if (note != null) Text(note, color = Ink2)
        Icon(Icons.next, null, tint = Ink3)
    }
    HorizontalDivider(color = Rule)
}

// Icons, drawn as plain lines like on the dashboard

private fun icon(path: String, filled: Boolean = false) = ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
    .addPath(addPathNodes(path), fill = if (filled) SolidColor(Color.Black) else null, stroke = SolidColor(Color.Black), strokeLineWidth = 2f, strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round).build()

object Icons {
    val shop = icon("M4 11l8-7 8 7v9h-5v-6H9v6H4z")
    val search = icon("M10.5 4a6.5 6.5 0 1 0 0 13 6.5 6.500 0 1 0 0-13M15.5 15.5L20 20")
    val cart = icon("M5 9h14l-1.500 11h-11zM8.500 9V7.500a3.500 3.500 0 0 1 7 0V9")
    val you = icon("M12 4a4 4 0 1 0 0 8 4 4 0 1 0 0-8M4 21c0-4 3.500-6 8-6s8 2 8 6")
    val back = icon("M14 6l-6 6 6 6")
    val next = icon("M10 6l6 6-6 6")
    val heart = icon("M12 20C5 15.500 3 12 3 8.800A4.800 4.800 0 0 1 12 6.500A4.800 4.800 0 0 1 21 8.800C21 12 19 15.500 12 20z")
    val hearted = icon("M12 20C5 15.500 3 12 3 8.800A4.800 4.800 0 0 1 12 6.500A4.800 4.800 0 0 1 21 8.800C21 12 19 15.500 12 20z", filled = true)
    val box = icon("M4 8l8-4 8 4v8.500l-8 4-8-4zM4 8l8 4 8-4M12 12v8.500")
    val pin = icon("M12 21c-4-5-6-8-6-11a6 6 0 0 1 12 0c0 3-2 6-6 11zM12 8a2 2 0 1 0 0 4 2 2 0 1 0 0-4")
    val bell = icon("M6 17V11a6 6 0 0 1 12 0v6l1.500 1.500h-15zM10 21h4")
    val share = icon("M12 15V4M8 7.500L12 3.500l4 4M6 11H5v9.500h14V11h-1")
    val again = icon("M4.500 12a7.500 7.500 0 1 0 2.500-5.600M4.500 4v4h4")
    val pause = icon("M9 6v12M15 6v12")
    val play = icon("M8 5.500l10 6.500-10 6.500z")
    val close = icon("M6 6l12 12M18 6L6 18")
}

@Composable
fun Press(icon: ImageVector, says: String, onClick: () -> Unit, modifier: Modifier = Modifier, tint: Color = Ink, back: Color = Color.Transparent) =
    Box(modifier.size(48.dp).clip(Shape).clickable(role = Role.Button, onClick = onClick).padding(4.dp).background(back, Shape), Alignment.Center) { Icon(icon, says, tint = tint) }

/** Keeps words and forms in a narrow column in the middle, also on a tablet. */
@Composable
fun Narrowed(modifier: Modifier = Modifier, gap: Int = 16, content: @Composable ColumnScope.() -> Unit) =
    Box(modifier.fillMaxWidth(), Alignment.TopCenter) { Column(Modifier.widthIn(max = 560.dp).fillMaxWidth().padding(horizontal = 16.dp), Arrangement.spacedBy(gap.dp), Alignment.CenterHorizontally, content) }
