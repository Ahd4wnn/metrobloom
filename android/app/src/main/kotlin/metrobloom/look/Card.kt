package metrobloom.look

import androidx.activity.compose.LocalActivity
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.IntrinsicSize
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.ModalBottomSheetProperties
import androidx.compose.material3.Text
import androidx.compose.material3.rememberModalBottomSheetState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import androidx.core.view.WindowCompat
import metrobloom.Go
import metrobloom.lib.Plant
import metrobloom.lib.Size
import metrobloom.lib.Store
import metrobloom.lib.pick
import metrobloom.lib.qty
import metrobloom.lib.rupees

/** One plant for sale: what it is, one useful fact, its height, its price. `from` names the row it stands in, so its photo knows where to fly back to. */
@Composable
fun PlantCard(p: Plant, from: String, go: Go, modifier: Modifier) {
    val size = pick(p.sizes) ?: return
    Column(modifier, Arrangement.SpaceBetween) {
        Column(Modifier.fillMaxWidth().clip(Shape).clickable(role = Role.Button) { go.plant(p, from) }, horizontalAlignment = Alignment.CenterHorizontally) {
            Box {
                Pic(p.photos.firstOrNull(), Modifier.flies("$from/${p.slug}").fillMaxWidth().aspectRatio(0.8f).clip(Shape))
                Heart(p, Modifier.align(Alignment.TopEnd), onPhoto = true)
            }
            Text(p.name, Modifier.padding(top = 8.dp), style = Type.strong)
            if (p.fact.isNotEmpty()) Text(p.fact, color = Ink2, style = Type.note)
            Text("${size.height_cm} cm tall", style = Type.note, color = Ink2)
            Text(rupees(size.price_paise), Modifier.padding(top = 4.dp), style = Type.t20)
        }
        Add(p, Modifier.padding(top = 8.dp).fillMaxWidth())
    }
}

/** A row of plants to swipe through. All cards are as tall as the tallest, so the buttons stand in one line. */
@Composable
fun PlantRow(plants: List<Plant>, from: String, go: Go) {
    val card = 168.dp * LocalDensity.current.fontScale.coerceIn(1f, 1.5f)
    Row(Modifier.horizontalScroll(rememberScrollState()).height(IntrinsicSize.Min).padding(horizontal = 16.dp), Arrangement.spacedBy(16.dp)) {
        plants.forEach { PlantCard(it, from, go, Modifier.width(card).fillMaxHeight()) }
    }
}

@Composable
fun Heart(p: Plant, modifier: Modifier = Modifier, onPhoto: Boolean = false) {
    val on = p.slug in Store.saved
    val feel = LocalHapticFeedback.current
    Press(if (on) Icons.hearted else Icons.heart, if (on) "Saved, ${p.name}" else "Save ${p.name}", { feel.performHapticFeedback(if (on) HapticFeedbackType.ToggleOff else HapticFeedbackType.ToggleOn); Store.save(p.slug, !on) }, modifier, tint = if (on) Orange else Ink, back = if (onPhoto) Paper else Color.Transparent)
}

fun most(s: Size) = minOf(20, s.available ?: 20)

/** One size goes straight into the cart. With more sizes a sheet asks which one. */
@Composable
private fun Add(p: Plant, modifier: Modifier) {
    val only = p.sizes.singleOrNull()
    if (p.sizes.all { it.available == 0 }) { MainButton("Sold out", { }, modifier, enabled = false, says = "Sold out, ${p.name}"); return }
    if (only != null) { AddOne(only, p.name, modifier); return }
    var open by remember { mutableStateOf(false) }
    val inside = p.sizes.sumOf { Store.cart.qty(it.id) }
    if (inside > 0) MainButton("$inside in cart", { open = true }, modifier, Kind.Dark, says = "$inside in your cart, ${p.name}. Change") else MainButton("Add", { open = true }, modifier, says = "Add ${p.name}, choose a size")
    if (open) Sizes(p) { open = false }
}

/** "Add" turns into minus, number, plus, in the same place. */
@Composable
private fun AddOne(s: Size, name: String, modifier: Modifier) {
    val feel = LocalHapticFeedback.current
    if (s.available == 0) MainButton("Sold out", { }, modifier, enabled = false, says = "Sold out, $name, ${s.label}")
    else if (Store.cart.qty(s.id) > 0) Stepper(s.id, most(s), name, modifier)
    else MainButton("Add", { feel.performHapticFeedback(HapticFeedbackType.Confirm); Store.add(s.id) }, modifier, says = "Add $name, ${s.label}, ${s.height_cm} cm")
}

@Composable
private fun Sizes(p: Plant, close: () -> Unit) {
    val sheet = rememberModalBottomSheetState(skipPartiallyExpanded = true)
    val scope = rememberCoroutineScope()
    // The clock and battery keep the colour they have on the page behind.
    val window = LocalActivity.current?.window
    val dark = remember { window?.let { WindowCompat.getInsetsController(it, it.decorView).isAppearanceLightStatusBars } ?: true }
    ModalBottomSheet(close, sheetState = sheet, properties = ModalBottomSheetProperties(isAppearanceLightStatusBars = dark, isAppearanceLightNavigationBars = true), shape = RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp), containerColor = Paper, contentColor = Ink) {
        Column(Modifier.verticalScroll(rememberScrollState()).padding(horizontal = 16.dp).navigationBarsPadding().padding(bottom = 16.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Title(p.name, style = Type.t24)
            Text("Choose a size", Modifier.padding(bottom = 16.dp), color = Ink2)
            HorizontalDivider(color = Rule)
            p.sizes.forEach { s ->
                Row(Modifier.fillMaxWidth().padding(vertical = 16.dp), Arrangement.spacedBy(16.dp), Alignment.CenterVertically) {
                    Column(Modifier.weight(1f)) {
                        Text("${s.label}, ${s.height_cm} cm", style = Type.strong, textAlign = TextAlign.Start)
                        Text(rupees(s.price_paise), textAlign = TextAlign.Start)
                    }
                    AddOne(s, p.name, Modifier.width(144.dp))
                }
                HorizontalDivider(color = Rule)
            }
            MainButton("Done", { scope.launch { sheet.hide() }.invokeOnCompletion { close() } }, Modifier.padding(top = 16.dp).fillMaxWidth(), Kind.Primary)
        }
    }
}
