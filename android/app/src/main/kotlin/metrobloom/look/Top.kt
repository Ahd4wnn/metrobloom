package metrobloom.look

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import metrobloom.Go

/** The name of the page in the middle, back on the left, what you can do on the right. */
@Composable
fun Top(title: String, back: Go? = null, actions: @Composable RowScope.() -> Unit = { }) = Box(Modifier.fillMaxWidth().statusBarsPadding().heightIn(min = 56.dp).padding(horizontal = 4.dp), Alignment.Center) {
    if (back != null) Press(Icons.back, "Back", back::back, Modifier.align(Alignment.CenterStart))
    if (title.isNotEmpty()) Text(title, Modifier.padding(horizontal = 56.dp).semantics { heading() }, style = Type.t20)
    Row(Modifier.align(Alignment.CenterEnd), content = actions)
}
