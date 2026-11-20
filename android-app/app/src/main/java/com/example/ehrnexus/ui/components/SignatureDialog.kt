package com.example.ehrnexus.ui.components

import com.example.ehrnexus.ui.theme.Tone

import android.graphics.Bitmap
import android.graphics.Paint
import android.util.Base64
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.asAndroidPath
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import com.example.ehrnexus.ui.theme.CardBorder
import com.example.ehrnexus.ui.theme.MedicalBlue
import com.example.ehrnexus.ui.theme.SurfaceLight
import com.example.ehrnexus.ui.theme.TextPrimary
import java.io.ByteArrayOutputStream

@Composable
fun SignatureDialog(
    onDismiss: () -> Unit,
    onSignatureConfirmed: (base64Png: String) -> Unit
) {
    val currentPath = remember { Path() }
    val paths = remember { mutableStateListOf<Path>() }
    var redrawTrigger by remember { mutableStateOf(0) }

    Dialog(onDismissRequest = onDismiss) {
        Card(
            shape = RoundedCornerShape(16.dp),
            colors = CardDefaults.cardColors(containerColor = SurfaceLight),
            modifier = Modifier
                .fillMaxWidth()
                .padding(8.dp)
        ) {
            Column(
                modifier = Modifier.padding(16.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Text(
                    text = "Doctor Digital Signature",
                    fontSize = 17.sp,
                    color = TextPrimary
                )
                Text(
                    text = "Sign below using your finger or stylus",
                    fontSize = 12.sp,
                    color = Color.Gray
                )

                Spacer(modifier = Modifier.height(14.dp))

                // Drawing Canvas
                Box(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(180.dp)
                        .background(Tone.sunken, shape = RoundedCornerShape(8.dp))
                        .border(1.dp, CardBorder, shape = RoundedCornerShape(8.dp))
                ) {
                    Canvas(
                        modifier = Modifier
                            .fillMaxSize()
                            .pointerInput(Unit) {
                                detectDragGestures(
                                    onDragStart = { offset ->
                                        val newPath = Path().apply { moveTo(offset.x, offset.y) }
                                        paths.add(newPath)
                                        redrawTrigger++
                                    },
                                    onDrag = { change, _ ->
                                        paths.lastOrNull()?.lineTo(change.position.x, change.position.y)
                                        redrawTrigger++
                                    }
                                )
                            }
                    ) {
                        // Observe redrawTrigger to force Compose canvas invalidation
                        val trigger = redrawTrigger
                        paths.forEach { path ->
                            drawPath(
                                path = path,
                                color = Color.Black,
                                style = Stroke(width = 4.dp.toPx())
                            )
                        }
                    }
                }

                Spacer(modifier = Modifier.height(16.dp))

                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween
                ) {
                    TextButton(onClick = {
                        paths.clear()
                        redrawTrigger++
                    }) {
                        Text("Clear")
                    }

                    Row {
                        TextButton(onClick = onDismiss) {
                            Text("Cancel")
                        }
                        Spacer(modifier = Modifier.width(8.dp))
                        Button(
                            onClick = {
                                if (paths.isNotEmpty()) {
                                    val bitmap = Bitmap.createBitmap(400, 200, Bitmap.Config.ARGB_8888)
                                    val canvas = android.graphics.Canvas(bitmap)
                                    canvas.drawColor(android.graphics.Color.WHITE)

                                    val paint = Paint().apply {
                                        color = android.graphics.Color.BLACK
                                        strokeWidth = 5f
                                        style = Paint.Style.STROKE
                                        isAntiAlias = true
                                    }

                                    paths.forEach { path ->
                                        canvas.drawPath(path.asAndroidPath(), paint)
                                    }

                                    val stream = ByteArrayOutputStream()
                                    bitmap.compress(Bitmap.CompressFormat.PNG, 90, stream)
                                    val byteArray = stream.toByteArray()
                                    val base64 = "data:image/png;base64," + Base64.encodeToString(byteArray, Base64.NO_WRAP)
                                    onSignatureConfirmed(base64)
                                }
                                onDismiss()
                            },
                            colors = ButtonDefaults.buttonColors(containerColor = MedicalBlue)
                        ) {
                            Text("Confirm")
                        }
                    }
                }
            }
        }
    }
}
