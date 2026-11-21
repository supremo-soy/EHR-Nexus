package com.example.ehrnexus.ui.components

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Tune
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalSoftwareKeyboardController
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/*
 * Compact, phone-first building blocks shared by every screen. They replace web-style
 * oversized cards and two-line search boxes with Android-sized controls.
 */

/** One-line search field, 48dp tall, with a clear button. The placeholder never wraps. */
@Composable
fun CompactSearchField(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    modifier: Modifier = Modifier,
    keyboardActions: KeyboardActions = KeyboardActions.Default,
    enabled: Boolean = true,
    onFilter: (() -> Unit)? = null,
    filterCount: Int = 0,
) {
    val scheme = MaterialTheme.colorScheme
    val keyboard = LocalSoftwareKeyboardController.current
    // The keyboard search key closes the keyboard unless the screen runs its own search.
    val actions = if (keyboardActions === KeyboardActions.Default) KeyboardActions(onSearch = { keyboard?.hide() }) else keyboardActions
    Surface(
        shape = RoundedCornerShape(24.dp),
        color = scheme.surfaceVariant.copy(alpha = 0.65f),
        modifier = modifier.heightIn(min = 48.dp),
    ) {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            modifier = Modifier.padding(start = 14.dp, end = 4.dp).heightIn(min = 48.dp),
        ) {
            Icon(Icons.Default.Search, contentDescription = null, tint = scheme.onSurfaceVariant, modifier = Modifier.size(20.dp))
            Spacer(Modifier.width(10.dp))
            Box(Modifier.weight(1f), contentAlignment = Alignment.CenterStart) {
                if (value.isEmpty()) Text(placeholder, color = scheme.onSurfaceVariant, fontSize = 14.sp, maxLines = 1, overflow = TextOverflow.Ellipsis)
                BasicTextField(
                    value = value,
                    onValueChange = onValueChange,
                    enabled = enabled,
                    singleLine = true,
                    textStyle = TextStyle(color = scheme.onSurface, fontSize = 14.sp),
                    cursorBrush = SolidColor(scheme.primary),
                    keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                    keyboardActions = actions,
                    modifier = Modifier.fillMaxWidth().semantics { contentDescription = placeholder },
                )
            }
            if (value.isNotEmpty()) {
                IconButton(onClick = { onValueChange("") }, modifier = Modifier.size(40.dp)) {
                    Icon(Icons.Default.Close, contentDescription = "Clear search", modifier = Modifier.size(18.dp))
                }
            } else if (onFilter == null) Spacer(Modifier.width(10.dp))
            if (onFilter != null) {
                // Filters live behind the tune icon inside the search bar; a dot shows active filters.
                IconButton(onClick = onFilter, modifier = Modifier.size(44.dp)) {
                    BadgedBox(badge = { if (filterCount > 0) Badge(containerColor = scheme.primary) { Text("$filterCount") } }) {
                        Icon(Icons.Default.Tune, contentDescription = if (filterCount > 0) "Filters, $filterCount active" else "Filters", tint = scheme.primary, modifier = Modifier.size(20.dp))
                    }
                }
            }
        }
    }
}

/** Small stat chip: label above a number. Selectable when onClick is given. */
@Composable
fun CompactStat(
    label: String,
    value: String,
    modifier: Modifier = Modifier,
    icon: ImageVector? = null,
    tint: Color = MaterialTheme.colorScheme.primary,
    selected: Boolean = false,
    onClick: (() -> Unit)? = null,
) {
    val scheme = MaterialTheme.colorScheme
    val shape = RoundedCornerShape(14.dp)
    val content: @Composable () -> Unit = {
        Column(Modifier.padding(horizontal = 12.dp, vertical = 9.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (icon != null) {
                    Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(14.dp))
                    Spacer(Modifier.width(5.dp))
                }
                Text(label, fontSize = 11.sp, color = scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Text(value, fontSize = 18.sp, fontWeight = FontWeight.Bold, color = scheme.onSurface, maxLines = 1)
        }
    }
    val border = BorderStroke(1.dp, if (selected) tint else scheme.outlineVariant.copy(alpha = 0.7f))
    val color = if (selected) tint.copy(alpha = 0.10f) else scheme.surface
    if (onClick != null) Surface(onClick = onClick, shape = shape, color = color, border = border, modifier = modifier) { content() }
    else Surface(shape = shape, color = color, border = border, modifier = modifier) { content() }
}

/** Compact page header: small eyebrow, one title line and an optional one-line note. */
@Composable
fun CompactHeader(title: String, note: String? = null, eyebrow: String? = null, modifier: Modifier = Modifier) {
    val scheme = MaterialTheme.colorScheme
    Column(modifier, verticalArrangement = Arrangement.spacedBy(2.dp)) {
        if (!eyebrow.isNullOrBlank()) Text(eyebrow.uppercase(), fontSize = 11.sp, fontWeight = FontWeight.SemiBold, letterSpacing = 0.8.sp, color = scheme.primary)
        Text(title, fontSize = 20.sp, fontWeight = FontWeight.Bold, color = scheme.onSurface, maxLines = 2, overflow = TextOverflow.Ellipsis)
        if (!note.isNullOrBlank()) Text(note, fontSize = 13.sp, color = scheme.onSurfaceVariant, maxLines = 2, overflow = TextOverflow.Ellipsis)
    }
}

/**
 * Compact dropdown anchor for ExposedDropdownMenuBox: a 48dp outlined pill with a small label
 * above the chosen value. Pass the box's menuAnchor() modifier; the box opens the menu on tap.
 */
@Composable
fun CompactSelectAnchor(label: String, value: String, expanded: Boolean, modifier: Modifier = Modifier, enabled: Boolean = true) {
    val scheme = MaterialTheme.colorScheme
    Surface(
        shape = RoundedCornerShape(12.dp),
        color = scheme.surface,
        border = BorderStroke(1.dp, if (expanded) scheme.primary else scheme.outlineVariant),
        modifier = modifier.heightIn(min = 48.dp).semantics(mergeDescendants = true) { contentDescription = "$label: $value" },
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.padding(start = 12.dp, end = 6.dp, top = 5.dp, bottom = 5.dp)) {
            Column(Modifier.weight(1f)) {
                Text(label, fontSize = 11.sp, color = scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
                Text(value, fontSize = 14.sp, fontWeight = FontWeight.Medium, color = if (enabled) scheme.onSurface else scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
            Icon(Icons.Default.ArrowDropDown, contentDescription = null, tint = scheme.onSurfaceVariant, modifier = Modifier.rotate(if (expanded) 180f else 0f))
        }
    }
}

/**
 * Filter chip for list filters (Android style, like Gmail or Photos): a small pill showing the
 * chosen value with a drop arrow. Visual height 36dp, touch target 48dp. Pass menuAnchor().
 */
@Composable
fun CompactFilterChip(label: String, value: String, expanded: Boolean, modifier: Modifier = Modifier, enabled: Boolean = true) {
    val scheme = MaterialTheme.colorScheme
    Surface(
        shape = RoundedCornerShape(50),
        color = if (expanded) scheme.secondaryContainer else scheme.surface,
        border = BorderStroke(1.dp, if (expanded) scheme.primary else scheme.outlineVariant),
        modifier = modifier.minimumInteractiveComponentSize().semantics(mergeDescendants = true) { contentDescription = "$label: $value" },
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, modifier = Modifier.heightIn(min = 36.dp).padding(start = 14.dp, end = 8.dp)) {
            Text(value, fontSize = 13.sp, fontWeight = FontWeight.Medium, color = if (enabled) scheme.onSurface else scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis)
            Icon(Icons.Default.ArrowDropDown, contentDescription = null, tint = scheme.onSurfaceVariant, modifier = Modifier.size(20.dp).rotate(if (expanded) 180f else 0f))
        }
    }
}

/**
 * Vertical bar chart: rounded bars on dashed grid lines, value above each bar, label below.
 * Values are whole counts; the whole chart is announced as one summary for screen readers.
 */
@Composable
fun CompactBarChart(points: List<Pair<String, Int>>, modifier: Modifier = Modifier, barColor: Color = MaterialTheme.colorScheme.primary, height: androidx.compose.ui.unit.Dp = 150.dp) {
    val scheme = MaterialTheme.colorScheme
    val max = (points.maxOfOrNull { it.second } ?: 0).coerceAtLeast(1)
    val top = when { max <= 4 -> 4; max <= 10 -> ((max + 1) / 2) * 2; else -> ((max + 4) / 5) * 5 }
    val grid = scheme.outlineVariant
    val summary = points.joinToString("; ") { "${it.first}: ${it.second}" }
    Column(modifier.semantics(mergeDescendants = true) { contentDescription = "Chart. $summary" }) {
        Row(Modifier.fillMaxWidth().height(height)) {
            Column(Modifier.fillMaxHeight().padding(end = 6.dp), verticalArrangement = Arrangement.SpaceBetween, horizontalAlignment = Alignment.End) {
                listOf(top, top * 3 / 4, top / 2, top / 4, 0).forEach { Text("$it", fontSize = 10.sp, color = scheme.onSurfaceVariant, lineHeight = 10.sp) }
            }
            Box(Modifier.weight(1f).fillMaxHeight()) {
                androidx.compose.foundation.Canvas(Modifier.matchParentSize()) {
                    val dash = androidx.compose.ui.graphics.PathEffect.dashPathEffect(floatArrayOf(8f, 8f))
                    for (i in 0..4) {
                        val y = 6.dp.toPx() + (size.height - 12.dp.toPx()) * i / 4f
                        drawLine(grid, androidx.compose.ui.geometry.Offset(0f, y), androidx.compose.ui.geometry.Offset(size.width, y), strokeWidth = 1.dp.toPx(), pathEffect = dash)
                    }
                }
                Row(Modifier.matchParentSize().padding(vertical = 6.dp), horizontalArrangement = Arrangement.SpaceEvenly, verticalAlignment = Alignment.Bottom) {
                    points.forEach { (_, value) ->
                        val fraction = (value.toFloat() / top).coerceIn(0f, 1f)
                        Column(Modifier.fillMaxHeight(), verticalArrangement = Arrangement.Bottom, horizontalAlignment = Alignment.CenterHorizontally) {
                            if (value > 0) Text("$value", fontSize = 10.sp, fontWeight = FontWeight.SemiBold, color = scheme.onSurface)
                            Box(Modifier.width(16.dp).fillMaxHeight(fraction.coerceAtLeast(0.02f)).background(if (value > 0) barColor else grid, RoundedCornerShape(topStart = 8.dp, topEnd = 8.dp, bottomStart = 3.dp, bottomEnd = 3.dp)))
                        }
                    }
                }
            }
        }
        Row(Modifier.fillMaxWidth().padding(start = 22.dp, top = 6.dp), horizontalArrangement = Arrangement.SpaceEvenly) {
            points.forEach { (label, _) -> Text(label, fontSize = 10.sp, color = scheme.onSurfaceVariant, maxLines = 1, overflow = TextOverflow.Ellipsis, textAlign = androidx.compose.ui.text.style.TextAlign.Center, modifier = Modifier.weight(1f)) }
        }
    }
}
