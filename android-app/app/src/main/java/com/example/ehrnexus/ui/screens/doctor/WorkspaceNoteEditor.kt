package com.example.ehrnexus.ui.screens.doctor

import android.graphics.Typeface
import android.text.Editable
import android.text.Html
import android.text.Spanned
import android.text.TextWatcher
import android.text.style.StyleSpan
import android.widget.EditText
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.toArgb
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView

/** Native styled editor; text formatting in a clean dropdown menu; IME dictation available through the system keyboard. */
@Composable
internal fun WorkspaceNoteEditor(
    label: String,
    value: String,
    enabled: Boolean,
    macros: List<String> = emptyList(),
    onChange: (String) -> Unit
) {
    var editor by remember { mutableStateOf<EditText?>(null) }
    var updating by remember { mutableStateOf(false) }
    var lastEmitted by remember { mutableStateOf<String?>(null) }
    val changed by rememberUpdatedState(onChange)
    val foreground = MaterialTheme.colorScheme.onSurface.toArgb()
    val background = MaterialTheme.colorScheme.surface.toArgb()

    var formatMenuOpen by remember { mutableStateOf(false) }

    fun emit(view: EditText) {
        val html = Html.toHtml(view.text, Html.TO_HTML_PARAGRAPH_LINES_CONSECUTIVE)
        lastEmitted = html
        changed(html)
    }

    Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
        Text(label, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)

        if (macros.isNotEmpty()) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp)
            ) {
                macros.forEach { macro ->
                    OutlinedButton(
                        enabled = enabled,
                        shape = RoundedCornerShape(8.dp),
                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                        onClick = {
                            editor?.let { view ->
                                view.text.insert(
                                    view.selectionStart.coerceAtLeast(0),
                                    Html.fromHtml(workspaceMacros[macro].orEmpty(), Html.FROM_HTML_MODE_LEGACY)
                                )
                            }
                        }
                    ) {
                        Text(macro, fontSize = 12.sp, fontWeight = FontWeight.Bold)
                    }
                }
            }
        }

        // Formatting Dropdown Menu
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween
        ) {
            Box {
                OutlinedButton(
                    onClick = { formatMenuOpen = true },
                    enabled = enabled,
                    shape = RoundedCornerShape(10.dp),
                    contentPadding = PaddingValues(horizontal = 12.dp, vertical = 6.dp)
                ) {
                    Icon(Icons.Default.FormatSize, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(6.dp))
                    Text("Format text", style = MaterialTheme.typography.labelMedium, fontWeight = FontWeight.SemiBold)
                    Spacer(Modifier.width(4.dp))
                    Icon(Icons.Default.ArrowDropDown, contentDescription = null, modifier = Modifier.size(18.dp))
                }

                DropdownMenu(
                    expanded = formatMenuOpen,
                    onDismissRequest = { formatMenuOpen = false }
                ) {
                    DropdownMenuItem(
                        text = { Text("Bold", fontWeight = FontWeight.Bold) },
                        leadingIcon = { Icon(Icons.Default.FormatBold, null, modifier = Modifier.size(18.dp)) },
                        onClick = {
                            formatMenuOpen = false
                            editor?.let { view ->
                                val start = view.selectionStart.coerceAtLeast(0)
                                val end = view.selectionEnd.coerceAtLeast(start)
                                if (end > start) {
                                    view.text.setSpan(StyleSpan(Typeface.BOLD), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                                    emit(view)
                                }
                            }
                        }
                    )
                    DropdownMenuItem(
                        text = { Text("Italic", fontStyle = androidx.compose.ui.text.font.FontStyle.Italic) },
                        leadingIcon = { Icon(Icons.Default.FormatItalic, null, modifier = Modifier.size(18.dp)) },
                        onClick = {
                            formatMenuOpen = false
                            editor?.let { view ->
                                val start = view.selectionStart.coerceAtLeast(0)
                                val end = view.selectionEnd.coerceAtLeast(start)
                                if (end > start) {
                                    view.text.setSpan(StyleSpan(Typeface.ITALIC), start, end, Spanned.SPAN_EXCLUSIVE_EXCLUSIVE)
                                    emit(view)
                                }
                            }
                        }
                    )
                    HorizontalDivider()
                    DropdownMenuItem(
                        text = { Text("Bullet list (• )") },
                        leadingIcon = { Icon(Icons.Default.FormatListBulleted, null, modifier = Modifier.size(18.dp)) },
                        onClick = {
                            formatMenuOpen = false
                            editor?.let { view ->
                                val start = view.selectionStart.coerceAtLeast(0)
                                view.text.insert(start, "\n• ")
                                emit(view)
                            }
                        }
                    )
                    DropdownMenuItem(
                        text = { Text("Numbered list (1. )") },
                        leadingIcon = { Icon(Icons.Default.FormatListNumbered, null, modifier = Modifier.size(18.dp)) },
                        onClick = {
                            formatMenuOpen = false
                            editor?.let { view ->
                                val start = view.selectionStart.coerceAtLeast(0)
                                view.text.insert(start, "\n1. ")
                                emit(view)
                            }
                        }
                    )
                }
            }

            Text(
                "Select text to format",
                style = MaterialTheme.typography.bodySmall,
                color = MaterialTheme.colorScheme.onSurfaceVariant
            )
        }

        OutlinedCard(
            modifier = Modifier.fillMaxWidth(),
            shape = RoundedCornerShape(12.dp)
        ) {
            AndroidView(
                modifier = Modifier
                    .fillMaxWidth()
                    .heightIn(min = 180.dp)
                    .padding(12.dp),
                factory = { context ->
                    EditText(context).apply {
                        minLines = 6
                        gravity = android.view.Gravity.TOP
                        textSize = 15f
                        contentDescription = label
                        backgroundTintList = android.content.res.ColorStateList.valueOf(background)
                        addTextChangedListener(object : TextWatcher {
                            override fun beforeTextChanged(s: CharSequence?, start: Int, count: Int, after: Int) {}
                            override fun onTextChanged(s: CharSequence?, start: Int, before: Int, count: Int) {}
                            override fun afterTextChanged(s: Editable?) {
                                if (!updating) emit(this@apply)
                            }
                        })
                        editor = this
                    }
                },
                update = { view ->
                    view.isEnabled = enabled
                    view.setTextColor(foreground)
                    val current = Html.toHtml(view.text, Html.TO_HTML_PARAGRAPH_LINES_CONSECUTIVE)
                    if (current != value && (value != lastEmitted || !view.hasFocus())) {
                        updating = true
                        if (Regex("<[^>]*>").containsMatchIn(value)) {
                            view.setText(Html.fromHtml(value, Html.FROM_HTML_MODE_LEGACY))
                        } else {
                            view.setText(value)
                        }
                        view.setSelection(view.text.length)
                        updating = false
                    }
                }
            )
        }

        Text("${value.length} / 20,000", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        if (value.length > 20000) {
            Text("This note exceeds 20,000 characters. Shorten it before signing.", color = MaterialTheme.colorScheme.error)
        }
    }
}
