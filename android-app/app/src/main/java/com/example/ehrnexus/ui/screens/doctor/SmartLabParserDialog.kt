package com.example.ehrnexus.ui.screens.doctor

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.pdf.PdfRenderer
import android.net.Uri
import android.os.ParcelFileDescriptor
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.example.ehrnexus.data.api.RetrofitClient
import com.example.ehrnexus.data.model.Patient
import com.google.gson.*
import com.google.mlkit.vision.common.InputImage
import com.google.mlkit.vision.text.Text
import com.google.mlkit.vision.text.TextRecognition
import com.google.mlkit.vision.text.latin.TextRecognizerOptions
import kotlinx.coroutines.launch
import kotlinx.coroutines.tasks.await
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody
import java.io.File
import java.io.IOException
import java.text.SimpleDateFormat
import java.util.*

const val SAMPLE_LAB_TEXT = "SYNTHETIC LAB REPORT — for software testing only\n" +
        "WBC 8.2 K/uL ref 4.0–11.0\n" +
        "Hemoglobin 13.5 g/dL ref 12.0–17.5\n" +
        "Platelets 280 K/uL ref 150–450\n" +
        "MCV 88 fL ref 80–100\n" +
        "Glucose 95 mg/dL ref 70–100"

private data class UploadedLabSource(val filename: String, val url: String) {
    companion object {
        fun fromResponse(response: JsonObject): UploadedLabSource? {
            val filename = response.get("filename")?.takeIf { it.isJsonPrimitive }?.asString
            val url = response.get("url")?.takeIf { it.isJsonPrimitive }?.asString
            if (filename.isNullOrBlank() || url.isNullOrBlank()) return null
            return UploadedLabSource(filename, url)
        }
    }
}

data class EditableBiomarker(
    val id: String = UUID.randomUUID().toString(),
    var name: String = "",
    var value: String = "",
    var unit: String = "",
    var referenceRange: String = "",
    var status: String = "uninterpreted",
    var reviewed: Boolean = false,
    var sourceText: String? = null,
    var sourcePage: Int? = null,
    var sourceLine: String? = null,
    var reviewIssues: List<String> = emptyList()
) {
    val needsReview: Boolean get() = name.isBlank() || value.isBlank() || reviewIssues.isNotEmpty()
}

/**
 * Table-aware layout reconstruction (parity with web's imageTextRows in ocrTextLayout.js):
 * OCR emits text in column/block order. Reconstruct rows by grouping lines that share the
 * same vertical band (y-axis) so test names, result numbers, units, and reference intervals
 * stay together on the same line.
 */
private fun reconstructTextRows(visionText: Text): String {
    val allLines = mutableListOf<Text.Line>()
    for (block in visionText.textBlocks) {
        for (line in block.lines) {
            if (line.text.isNotBlank() && line.boundingBox != null) {
                allLines.add(line)
            }
        }
    }

    if (allLines.isEmpty()) {
        return visionText.text.trim()
    }

    val heights = allLines.map { (it.boundingBox!!.bottom - it.boundingBox!!.top).coerceAtLeast(1) }.sorted()
    val medianHeight = heights[heights.size / 2].toDouble()
    val rowTolerance = (medianHeight * 0.65).coerceAtLeast(6.0)

    class RowGroup(var centerY: Double, val lines: MutableList<Text.Line>)

    val rowGroups = mutableListOf<RowGroup>()
    val sortedByY = allLines.sortedBy { (it.boundingBox!!.top + it.boundingBox!!.bottom) / 2.0 }

    for (line in sortedByY) {
        val centerY = (line.boundingBox!!.top + line.boundingBox!!.bottom) / 2.0
        val matchingRow = rowGroups.find { Math.abs(it.centerY - centerY) <= rowTolerance }
        if (matchingRow != null) {
            matchingRow.lines.add(line)
            matchingRow.centerY = matchingRow.lines.map { (it.boundingBox!!.top + it.boundingBox!!.bottom) / 2.0 }.average()
        } else {
            rowGroups.add(RowGroup(centerY, mutableListOf(line)))
        }
    }

    rowGroups.sortBy { it.centerY }

    val sb = StringBuilder()
    for (row in rowGroups) {
        row.lines.sortBy { it.boundingBox!!.left }
        var previousRight = -1
        val rowBuilder = StringBuilder()
        for (line in row.lines) {
            val left = line.boundingBox!!.left
            if (previousRight >= 0) {
                val gap = left - previousRight
                if (gap > medianHeight * 1.2) {
                    rowBuilder.append("\t")
                } else {
                    rowBuilder.append(" ")
                }
            }
            rowBuilder.append(line.text.trim())
            previousRight = line.boundingBox!!.right
        }
        val rowText = rowBuilder.toString().trim()
        if (rowText.isNotBlank()) {
            sb.append(rowText).append("\n")
        }
    }

    val result = sb.toString().trim()
    return if (result.isNotBlank()) result else visionText.text.trim()
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun SmartLabParserDialog(
    isOpen: Boolean,
    onClose: () -> Unit,
    patients: List<Patient>,
    initialPatientId: String = "",
    onSaved: () -> Unit
) {
    if (!isOpen) return

    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val api = remember { RetrofitClient.getInstance(context).getApiService() }

    var selectedPatientId by remember { mutableStateOf(initialPatientId) }
    var text by remember { mutableStateOf("") }
    var parsedText by remember { mutableStateOf<String?>(null) }
    var parserVersion by remember { mutableStateOf<String?>(null) }
    var warnings by remember { mutableStateOf<List<String>>(emptyList()) }

    var chosenFileName by remember { mutableStateOf<String?>(null) }
    var uploadedSource by remember { mutableStateOf<UploadedLabSource?>(null) }

    var rows by remember { mutableStateOf<List<EditableBiomarker>>(emptyList()) }
    var busy by remember { mutableStateOf("") } // "extracting", "saving", "uploading", ""
    var error by remember { mutableStateOf<String?>(null) }
    var confirmed by remember { mutableStateOf(false) }

    var viewFilter by remember { mutableStateOf("all") } // "all", "attention", "pending", "compared"
    var searchFilter by remember { mutableStateOf("") }
    var expandedRowIds by remember { mutableStateOf<Set<String>>(emptySet()) }

    val stale = parsedText != null && parsedText != text
    val selectedPatient = remember(patients, selectedPatientId) {
        patients.firstOrNull { it.id == selectedPatientId }
    }

    val comparedCount = rows.count { it.reviewed }
    val attentionCount = rows.count { !it.reviewed && it.needsReview }

    val canSave = selectedPatient != null &&
            rows.isNotEmpty() &&
            rows.all { it.reviewed && it.name.trim().isNotBlank() && it.value.trim().isNotBlank() } &&
            confirmed &&
            !stale &&
            (chosenFileName == null || uploadedSource != null) &&
            busy.isEmpty()

    fun extractObservations(targetText: String = text) {
        val cleanText = targetText.trim()
        if (cleanText.isBlank() || busy.isNotEmpty()) return
        scope.launch {
            busy = "extracting"
            error = null
            confirmed = false
            try {
                val body = JsonObject().apply { addProperty("text", cleanText) }
                    .toString()
                    .toRequestBody("application/json".toMediaType())
                val response = api.extractLabs(body)
                if (response.isSuccessful && response.body() != null) {
                    val root = response.body()!!
                    val status = root.get("status")?.asString
                    val extracted = root.getAsJsonObject("extracted")
                    if (status == "success" && extracted != null) {
                        parserVersion = extracted.get("parserVersion")?.asString
                        warnings = extracted.getAsJsonArray("warnings")?.map { it.asString } ?: emptyList()
                        val biomarkersArray = extracted.getAsJsonArray("biomarkers") ?: JsonArray()
                        val newRows = mutableListOf<EditableBiomarker>()
                        for (item in biomarkersArray) {
                            if (item.isJsonObject) {
                                val obj = item.asJsonObject
                                newRows.add(
                                    EditableBiomarker(
                                        name = obj.get("name")?.asString ?: "",
                                        value = obj.get("value")?.asString ?: "",
                                        unit = obj.get("unit")?.takeIf { !it.isJsonNull }?.asString ?: "",
                                        referenceRange = obj.get("referenceRange")?.takeIf { !it.isJsonNull }?.asString
                                            ?: obj.get("ref")?.takeIf { !it.isJsonNull }?.asString ?: "",
                                        status = obj.get("status")?.asString ?: "uninterpreted",
                                        reviewed = false,
                                        sourceText = obj.get("sourceText")?.takeIf { !it.isJsonNull }?.asString,
                                        sourcePage = obj.get("sourcePage")?.takeIf { !it.isJsonNull }?.asInt,
                                        sourceLine = obj.get("sourceLine")?.takeIf { !it.isJsonNull }?.asString
                                    )
                                )
                            }
                        }
                        rows = newRows
                        parsedText = cleanText
                        // Expand invalid rows by default
                        expandedRowIds = newRows.filter { it.needsReview }.map { it.id }.toSet()
                    } else {
                        error = "Extraction could not complete. Your source text is retained; try again."
                    }
                } else {
                    error = response.errorBody()?.string()?.takeIf { it.isNotBlank() }
                        ?: "Extraction failed. Server returned error code ${response.code()}."
                }
            } catch (e: Exception) {
                error = e.localizedMessage ?: "Network error during extraction. Make sure server is reachable."
            } finally {
                busy = ""
            }
        }
    }

    val documentPickerLauncher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri: Uri? ->
        if (uri != null) {
            scope.launch {
                busy = "reading"
                error = null
                chosenFileName = "Selected document"
                uploadedSource = null
                text = ""
                parsedText = null
                parserVersion = null
                warnings = emptyList()
                rows = emptyList()
                expandedRowIds = emptySet()
                confirmed = false
                try {
                    var displayName = "document"
                    context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
                        if (cursor.moveToFirst()) {
                            displayName = cursor.getString(0) ?: "document"
                        }
                    }
                    chosenFileName = displayName

                    val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() }
                        ?: throw IOException("Could not read file from device storage.")

                    if (bytes.size > 15 * 1024 * 1024) {
                        throw IOException("Document exceeds the 15 MB limit.")
                    }

                    val ext = displayName.substringAfterLast('.', "").lowercase()
                    var readText = ""

                    if (ext in listOf("txt", "csv", "log")) {
                        readText = String(bytes, Charsets.UTF_8)
                    } else if (ext in listOf("jpg", "jpeg", "png", "webp", "bmp", "jfif")) {
                        // On-device OCR via Google ML Kit (Bundled model)
                        try {
                            val inputImage = try {
                                InputImage.fromFilePath(context, uri)
                            } catch (_: Exception) {
                                val bitmap = BitmapFactory.decodeByteArray(bytes, 0, bytes.size)
                                if (bitmap != null) InputImage.fromBitmap(bitmap, 0) else null
                            }
                            if (inputImage != null) {
                                val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
                                val visionText = recognizer.process(inputImage).await()
                                readText = reconstructTextRows(visionText)
                            }
                        } catch (ocrEx: Exception) {
                            android.util.Log.e("SmartLabOCR", "OCR failed for $displayName", ocrEx)
                        }
                    } else if (ext == "pdf") {
                        // PDF text extraction using built-in PdfRenderer + ML Kit OCR
                        try {
                            val tempFile = File.createTempFile("lab_doc_", ".pdf", context.cacheDir)
                            tempFile.writeBytes(bytes)
                            val pfd = ParcelFileDescriptor.open(tempFile, ParcelFileDescriptor.MODE_READ_ONLY)
                            val renderer = PdfRenderer(pfd)
                            val recognizer = TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
                            val sb = StringBuilder()
                            val pageCount = minOf(renderer.pageCount, 20)
                            for (pageIndex in 0 until pageCount) {
                                val page = renderer.openPage(pageIndex)
                                val width = (page.width * 2).coerceAtLeast(1)
                                val height = (page.height * 2).coerceAtLeast(1)
                                val pageBitmap = Bitmap.createBitmap(width, height, Bitmap.Config.ARGB_8888)
                                page.render(pageBitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY)
                                page.close()

                                val inputImage = InputImage.fromBitmap(pageBitmap, 0)
                                val visionText = recognizer.process(inputImage).await()
                                val pageText = reconstructTextRows(visionText)
                                if (pageText.isNotBlank()) {
                                    if (pageCount > 1) {
                                        sb.append("--- Page ${pageIndex + 1} ---\n")
                                    }
                                    sb.append(pageText).append("\n\n")
                                }
                                pageBitmap.recycle()
                            }
                            renderer.close()
                            pfd.close()
                            tempFile.delete()
                            readText = sb.toString().trim()
                        } catch (pdfEx: Exception) {
                            // Non-fatal
                        }
                    }

                    if (readText.isNotBlank()) {
                        text = readText
                        confirmed = false
                    }

                    // Upload document binary to /upload/ for long-term clinical audit retention
                    busy = "uploading"
                    val mime = context.contentResolver.getType(uri) ?: when (ext) {
                        "pdf" -> "application/pdf"
                        "png" -> "image/png"
                        "jpg", "jpeg", "jfif" -> "image/jpeg"
                        "webp" -> "image/webp"
                        "bmp" -> "image/bmp"
                        "txt", "csv" -> "text/plain"
                        else -> "application/octet-stream"
                    }
                    val reqBody = bytes.toRequestBody(mime.toMediaType())
                    val part = MultipartBody.Part.createFormData("file", displayName, reqBody)
                    val uploadRes = api.uploadFile(part)
                    uploadedSource = if (uploadRes.isSuccessful) {
                        uploadRes.body()?.let { UploadedLabSource.fromResponse(it) }
                    } else {
                        null
                    }
                    if (uploadedSource == null) {
                        error = "The source upload could not be confirmed. Choose the document again, or remove it to continue with text only."
                        return@launch
                    }

                    // Auto-trigger extraction if document text was recognized (parity with Web)
                    if (readText.isNotBlank()) {
                        busy = ""
                        extractObservations(readText)
                    } else if (text.isBlank()) {
                        error = "No readable text found in $displayName. Ensure the image is clear or paste the report text."
                    }
                } catch (e: Exception) {
                    error = e.localizedMessage ?: "Failed to read or upload document."
                } finally {
                    if (busy != "extracting") {
                        busy = ""
                    }
                }
            }
        }
    }

    fun saveReport() {
        if (!canSave || busy.isNotEmpty()) return
        scope.launch {
            busy = "saving"
            error = null
            try {
                val nowIso = SimpleDateFormat("yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", Locale.US).apply {
                    timeZone = TimeZone.getTimeZone("UTC")
                }.format(Date())

                val biomarkersJson = JsonArray().apply {
                    rows.forEach { row ->
                        add(JsonObject().apply {
                            addProperty("name", row.name.trim())
                            addProperty("value", row.value.trim())
                            if (row.unit.trim().isNotBlank()) addProperty("unit", row.unit.trim()) else add("unit", JsonNull.INSTANCE)
                            if (row.referenceRange.trim().isNotBlank()) addProperty("referenceRange", row.referenceRange.trim()) else add("referenceRange", JsonNull.INSTANCE)
                            addProperty("status", row.status)
                            addProperty("source", row.sourceText ?: "Manually transcribed")
                        })
                    }
                }

                val ocrProvenanceJson = JsonObject().apply {
                    addProperty("engine", "ehr-nexus-parser")
                    addProperty("parserVersion", parserVersion ?: "ehr-nexus-parser")
                    addProperty("extractedAt", nowIso)
                    addProperty("input", "manual-text")
                    addProperty("reviewedInEditor", true)
                    addProperty("verification", "pending-clinical-verification")
                }

                val payload = JsonObject().apply {
                    addProperty("patientId", selectedPatientId)
                    addProperty("test", "Reviewed OCR Lab Panel")
                    addProperty("type", "ocr_extracted")
                    uploadedSource?.let { source ->
                        addProperty("fileUrl", source.url)
                        addProperty("filename", source.filename)
                    }
                    add("biomarkers", biomarkersJson)
                    add("ocrProvenance", ocrProvenanceJson)
                }

                val body = payload.toString().toRequestBody("application/json".toMediaType())
                val response = api.submitLaboratoryResult(body)
                if (response.isSuccessful && response.body() != null) {
                    val root = response.body()!!
                    if (root.get("status")?.asString == "success" || root.has("lab")) {
                        onSaved()
                        onClose()
                    } else {
                        error = root.get("message")?.asString ?: "Save could not be confirmed."
                    }
                } else {
                    error = response.errorBody()?.string()?.takeIf { it.isNotBlank() }
                        ?: "Save failed. Code: ${response.code()}."
                }
            } catch (e: Exception) {
                error = e.localizedMessage ?: "Could not save. Your edits are retained."
            } finally {
                busy = ""
            }
        }
    }

    fun clearAll() {
        text = ""
        parsedText = null
        rows = emptyList()
        confirmed = false
        error = null
        searchFilter = ""
        viewFilter = "all"
        expandedRowIds = emptySet()
        chosenFileName = null
        uploadedSource = null
    }

    val visibleRows = remember(rows, viewFilter, searchFilter) {
        rows.filter { row ->
            val matchesSearch = searchFilter.isBlank() || row.name.contains(searchFilter, ignoreCase = true)
            val matchesView = when (viewFilter) {
                "all" -> true
                "attention" -> !row.reviewed && row.needsReview
                "pending" -> !row.reviewed
                "compared" -> row.reviewed
                else -> true
            }
            matchesSearch && matchesView
        }
    }

    Dialog(
        onDismissRequest = { if (busy != "saving") onClose() },
        properties = DialogProperties(usePlatformDefaultWidth = false)
    ) {
        Surface(
            modifier = Modifier
                .fillMaxSize()
                .padding(8.dp),
            shape = RoundedCornerShape(16.dp),
            color = MaterialTheme.colorScheme.surface
        ) {
            Column(modifier = Modifier.fillMaxSize()) {
                // Header Bar
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
                    shape = RoundedCornerShape(topStart = 16.dp, topEnd = 16.dp),
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            Text(
                                "Smart lab document reader",
                                fontSize = 16.sp,
                                fontWeight = FontWeight.Bold,
                                color = MaterialTheme.colorScheme.onSurface
                            )
                            IconButton(onClick = onClose, enabled = busy != "saving", modifier = Modifier.size(28.dp)) {
                                Icon(Icons.Default.Close, contentDescription = "Close", modifier = Modifier.size(20.dp))
                            }
                        }

                        // Patient dropdown + Step indicator
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            verticalAlignment = Alignment.CenterVertically,
                            horizontalArrangement = Arrangement.SpaceBetween
                        ) {
                            var patientDropdownExpanded by remember { mutableStateOf(false) }
                            Box(modifier = Modifier.weight(1f, fill = false)) {
                                Surface(
                                    shape = RoundedCornerShape(8.dp),
                                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant),
                                    color = MaterialTheme.colorScheme.surface,
                                    modifier = Modifier.clickable(enabled = busy.isEmpty()) { patientDropdownExpanded = true }
                                ) {
                                    Row(
                                        modifier = Modifier.padding(horizontal = 10.dp, vertical = 6.dp),
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        Text(
                                            selectedPatient?.displayName ?: "Choose a patient",
                                            fontSize = 12.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                        Icon(Icons.Default.ArrowDropDown, contentDescription = null, modifier = Modifier.size(16.dp))
                                    }
                                }
                                DropdownMenu(
                                    expanded = patientDropdownExpanded,
                                    onDismissRequest = { patientDropdownExpanded = false },
                                    modifier = Modifier
                                        .widthIn(min = 220.dp, max = 320.dp)
                                        .heightIn(max = 240.dp)
                                ) {
                                    DropdownMenuItem(
                                        text = { Text("Choose a patient", fontSize = 12.sp) },
                                        onClick = {
                                            selectedPatientId = ""
                                            confirmed = false
                                            patientDropdownExpanded = false
                                        }
                                    )
                                    patients.forEach { p ->
                                        DropdownMenuItem(
                                            text = { Text(p.displayName + (p.mrn?.let { " / MRN: $it" } ?: ""), fontSize = 12.sp) },
                                            onClick = {
                                                selectedPatientId = p.id
                                                confirmed = false
                                                patientDropdownExpanded = false
                                            }
                                        )
                                    }
                                }
                            }

                            // Steps: Read / Compare / Save
                            Row(
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(4.dp)
                            ) {
                                val isRead = text.isNotBlank() || rows.isNotEmpty()
                                val isCompare = rows.isNotEmpty()
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Icon(
                                        Icons.Default.DocumentScanner,
                                        contentDescription = null,
                                        modifier = Modifier.size(13.dp),
                                        tint = if (isRead) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                    Spacer(Modifier.width(2.dp))
                                    Text(
                                        "Read",
                                        fontSize = 11.sp,
                                        fontWeight = if (isRead) FontWeight.Bold else FontWeight.Normal,
                                        color = if (isRead) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                Text("/", fontSize = 11.sp, color = MaterialTheme.colorScheme.outlineVariant)
                                Row(verticalAlignment = Alignment.CenterVertically) {
                                    Icon(
                                        Icons.Default.CheckCircle,
                                        contentDescription = null,
                                        modifier = Modifier.size(13.dp),
                                        tint = if (isCompare) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                    Spacer(Modifier.width(2.dp))
                                    Text(
                                        "Compare",
                                        fontSize = 11.sp,
                                        fontWeight = if (isCompare) FontWeight.Bold else FontWeight.Normal,
                                        color = if (isCompare) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }
                                Text("/", fontSize = 11.sp, color = MaterialTheme.colorScheme.outlineVariant)
                                Text(
                                    "Save",
                                    fontSize = 11.sp,
                                    color = if (canSave) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }
                    }
                }

                // Error and Stale Banners
                if (error != null) {
                    Surface(
                        color = MaterialTheme.colorScheme.errorContainer,
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 12.dp, vertical = 6.dp),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text(
                            error!!,
                            color = MaterialTheme.colorScheme.onErrorContainer,
                            fontSize = 12.sp,
                            modifier = Modifier.padding(10.dp)
                        )
                    }
                }
                if (stale) {
                    Surface(
                        color = Color(0xFFFEF3C7),
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 12.dp, vertical = 4.dp),
                        shape = RoundedCornerShape(8.dp)
                    ) {
                        Text(
                            "Source text changed. Extract again before saving these observations.",
                            color = Color(0xFF92400E),
                            fontSize = 12.sp,
                            modifier = Modifier.padding(10.dp)
                        )
                    }
                }

                // Busy Status
                if (busy.isNotEmpty() && busy != "saving") {
                    val statusText = when (busy) {
                        "reading" -> "Reading document (OCR)..."
                        "uploading" -> "Uploading document..."
                        "extracting" -> "Extracting observations..."
                        else -> "Processing..."
                    }
                    LinearProgressIndicator(modifier = Modifier.fillMaxWidth())
                    Row(
                        modifier = Modifier
                            .fillMaxWidth()
                            .padding(horizontal = 14.dp, vertical = 4.dp),
                        verticalAlignment = Alignment.CenterVertically,
                        horizontalArrangement = Arrangement.spacedBy(8.dp)
                    ) {
                        CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp)
                        Text(statusText, fontSize = 12.sp, color = MaterialTheme.colorScheme.primary)
                    }
                }

                // Body content: LazyColumn containing Source Document Card + Extracted Results Card
                LazyColumn(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth()
                        .padding(horizontal = 12.dp),
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                    contentPadding = PaddingValues(vertical = 12.dp)
                ) {
                    // SECTION 1: SOURCE DOCUMENT CARD
                    item {
                        Surface(
                            shape = RoundedCornerShape(12.dp),
                            color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.25f),
                            border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    Row(
                                        verticalAlignment = Alignment.CenterVertically,
                                        horizontalArrangement = Arrangement.spacedBy(6.dp)
                                    ) {
                                        Icon(Icons.Default.Description, contentDescription = null, tint = MaterialTheme.colorScheme.primary, modifier = Modifier.size(16.dp))
                                        Text("Source document", fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                    }
                                    Surface(
                                        shape = RoundedCornerShape(6.dp),
                                        color = MaterialTheme.colorScheme.surface,
                                        border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant)
                                    ) {
                                        Text("Text", fontSize = 11.sp, fontWeight = FontWeight.Bold, modifier = Modifier.padding(horizontal = 8.dp, vertical = 3.dp))
                                    }
                                }

                                // "Choose a document" button placed below source document text
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(vertical = 2.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    OutlinedButton(
                                        onClick = { documentPickerLauncher.launch(arrayOf("*/*", "application/pdf", "image/*", "text/*")) },
                                        enabled = busy.isEmpty(),
                                        shape = RoundedCornerShape(8.dp),
                                        contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp)
                                    ) {
                                        Icon(Icons.Default.UploadFile, contentDescription = null, modifier = Modifier.size(15.dp))
                                        Spacer(Modifier.width(6.dp))
                                        Text(
                                            if (chosenFileName != null) chosenFileName!! else "Choose a document",
                                            fontSize = 11.sp,
                                            fontWeight = FontWeight.SemiBold,
                                            maxLines = 1,
                                            overflow = TextOverflow.Ellipsis
                                        )
                                    }
                                    if (chosenFileName != null) {
                                        IconButton(
                                            onClick = {
                                                chosenFileName = null
                                                uploadedSource = null
                                                confirmed = false
                                                error = null
                                            },
                                            enabled = busy.isEmpty(),
                                            modifier = Modifier.size(28.dp)
                                        ) {
                                            Icon(Icons.Default.Close, contentDescription = "Remove chosen file", modifier = Modifier.size(16.dp))
                                        }
                                    }
                                }

                                OutlinedTextField(
                                    value = text,
                                    onValueChange = {
                                        text = it
                                        confirmed = false
                                    },
                                    placeholder = {
                                        Text(
                                            "Drop a report here to read it automatically, or paste its text.\n\nPDF and images, up to 15 MB. PDF reports can contain up to 20 pages.",
                                            fontSize = 11.sp,
                                            fontFamily = FontFamily.Monospace,
                                            lineHeight = 16.sp
                                        )
                                    },
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .heightIn(min = 120.dp, max = 180.dp),
                                    textStyle = androidx.compose.ui.text.TextStyle(
                                        fontSize = 11.sp,
                                        fontFamily = FontFamily.Monospace,
                                        color = MaterialTheme.colorScheme.onSurface
                                    ),
                                    shape = RoundedCornerShape(8.dp),
                                    enabled = busy.isEmpty()
                                )

                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.SpaceBetween
                                ) {
                                    if (chosenFileName == null && text.isBlank() && rows.isEmpty()) {
                                        OutlinedButton(
                                            onClick = {
                                                text = SAMPLE_LAB_TEXT
                                                extractObservations(SAMPLE_LAB_TEXT)
                                            },
                                            enabled = busy.isEmpty(),
                                            contentPadding = PaddingValues(horizontal = 10.dp, vertical = 4.dp),
                                            shape = RoundedCornerShape(8.dp)
                                        ) {
                                            Text("Try synthetic sample", fontSize = 11.sp)
                                        }
                                    } else {
                                        Text("PDF, image or text", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                    }

                                    Button(
                                        onClick = { extractObservations() },
                                        enabled = text.isNotBlank() && busy.isEmpty(),
                                        shape = RoundedCornerShape(8.dp),
                                        contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)
                                    ) {
                                        Icon(Icons.Default.Refresh, contentDescription = null, modifier = Modifier.size(14.dp))
                                        Spacer(Modifier.width(6.dp))
                                        Text("Extract observations", fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                                    }
                                }
                            }
                        }
                    }

                    // SECTION 2: EXTRACTED RESULTS HEADER & CONTROLS
                    item {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                                Text("Extracted results", fontSize = 14.sp, fontWeight = FontWeight.Bold)
                                Surface(
                                    shape = CircleShape,
                                    color = MaterialTheme.colorScheme.surfaceVariant
                                ) {
                                    Text(
                                        "${rows.size}",
                                        fontSize = 11.sp,
                                        fontWeight = FontWeight.Bold,
                                        modifier = Modifier.padding(horizontal = 7.dp, vertical = 2.dp)
                                    )
                                }
                            }
                            Text("Compare with the original. Expand a result to correct it.", fontSize = 11.sp, color = MaterialTheme.colorScheme.onSurfaceVariant)

                            // Add row button placed below the text
                            OutlinedButton(
                                onClick = {
                                    val newRow = EditableBiomarker()
                                    rows = rows + newRow
                                    expandedRowIds = expandedRowIds + newRow.id
                                    viewFilter = "all"
                                    searchFilter = ""
                                    if (parsedText == null) parsedText = text
                                    confirmed = false
                                },
                                enabled = busy.isEmpty(),
                                shape = RoundedCornerShape(8.dp),
                                contentPadding = PaddingValues(horizontal = 12.dp, vertical = 4.dp)
                            ) {
                                Icon(Icons.Default.Add, contentDescription = null, modifier = Modifier.size(15.dp))
                                Spacer(Modifier.width(4.dp))
                                Text("Add row", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                            }

                            // Compared progress card
                            if (rows.isNotEmpty()) {
                                Surface(
                                    shape = RoundedCornerShape(10.dp),
                                    color = MaterialTheme.colorScheme.surface,
                                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)),
                                    modifier = Modifier.fillMaxWidth()
                                ) {
                                    Column(modifier = Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.SpaceBetween
                                        ) {
                                            Text("$comparedCount of ${rows.size} compared", fontSize = 11.sp, fontWeight = FontWeight.Bold)
                                            TextButton(
                                                onClick = {
                                                    rows = rows.map { it.copy(reviewed = true) }
                                                    confirmed = false
                                                },
                                                enabled = busy.isEmpty() && !stale && rows.none { it.name.isBlank() || it.value.isBlank() },
                                                contentPadding = PaddingValues(horizontal = 6.dp, vertical = 2.dp)
                                            ) {
                                                Text("Mark all compared", fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                                            }
                                        }
                                        LinearProgressIndicator(
                                            progress = { if (rows.isNotEmpty()) comparedCount.toFloat() / rows.size else 0f },
                                            modifier = Modifier
                                                .fillMaxWidth()
                                                .height(6.dp)
                                                .clip(RoundedCornerShape(3.dp))
                                        )
                                        Text(
                                            if (attentionCount > 0) "$attentionCount results have source fields to check."
                                            else "Save after comparing all results with the source.",
                                            fontSize = 10.sp,
                                            color = if (attentionCount > 0) Color(0xFFB45309) else MaterialTheme.colorScheme.onSurfaceVariant
                                        )
                                    }
                                }

                                // Filter chips & search row
                                Row(
                                    modifier = Modifier.fillMaxWidth(),
                                    horizontalArrangement = Arrangement.spacedBy(4.dp)
                                ) {
                                    listOf(
                                        "all" to "All",
                                        "attention" to "Needs attention",
                                        "pending" to "Not compared",
                                        "compared" to "Compared"
                                    ).forEach { (key, label) ->
                                        val isSel = viewFilter == key
                                        Surface(
                                            shape = RoundedCornerShape(6.dp),
                                            color = if (isSel) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.5f),
                                            modifier = Modifier.clickable { viewFilter = key }
                                        ) {
                                            Text(
                                                label,
                                                fontSize = 10.sp,
                                                fontWeight = if (isSel) FontWeight.Bold else FontWeight.Medium,
                                                color = if (isSel) MaterialTheme.colorScheme.onPrimary else MaterialTheme.colorScheme.onSurfaceVariant,
                                                modifier = Modifier.padding(horizontal = 8.dp, vertical = 5.dp)
                                            )
                                        }
                                    }
                                }

                                OutlinedTextField(
                                    value = searchFilter,
                                    onValueChange = { searchFilter = it },
                                    placeholder = { Text("Find a test...", fontSize = 11.sp) },
                                    leadingIcon = { Icon(Icons.Default.Search, contentDescription = null, modifier = Modifier.size(16.dp)) },
                                    trailingIcon = {
                                        if (searchFilter.isNotBlank()) {
                                            IconButton(onClick = { searchFilter = "" }, modifier = Modifier.size(16.dp)) {
                                                Icon(Icons.Default.Close, contentDescription = "Clear", modifier = Modifier.size(14.dp))
                                            }
                                        }
                                    },
                                    singleLine = true,
                                    shape = RoundedCornerShape(8.dp),
                                    modifier = Modifier.fillMaxWidth()
                                )
                            }
                        }
                    }

                    // Empty state
                    if (rows.isEmpty()) {
                        item {
                            Surface(
                                shape = RoundedCornerShape(12.dp),
                                color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.2f),
                                border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
                                modifier = Modifier
                                    .fillMaxWidth()
                                    .padding(vertical = 12.dp)
                            ) {
                                Column(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .padding(24.dp),
                                    horizontalAlignment = Alignment.CenterHorizontally,
                                    verticalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    Icon(
                                        Icons.Default.DocumentScanner,
                                        contentDescription = null,
                                        tint = MaterialTheme.colorScheme.primary,
                                        modifier = Modifier.size(36.dp)
                                    )
                                    Text(
                                        "Ready to read your report",
                                        fontSize = 14.sp,
                                        fontWeight = FontWeight.SemiBold,
                                        color = MaterialTheme.colorScheme.onSurface
                                    )
                                    Text(
                                        "Choose a document on the left. Its test names, results and reference intervals will appear here.",
                                        fontSize = 11.sp,
                                        color = MaterialTheme.colorScheme.onSurfaceVariant,
                                        textAlign = androidx.compose.ui.text.style.TextAlign.Center
                                    )
                                }
                            }
                        }
                    }

                    // SECTION 3: EXTRACTED OBSERVATION ROWS
                    items(visibleRows, key = { it.id }) { row ->
                        val isExpanded = expandedRowIds.contains(row.id)
                        val rowIndex = rows.indexOfFirst { it.id == row.id }

                        Surface(
                            shape = RoundedCornerShape(10.dp),
                            color = MaterialTheme.colorScheme.surface,
                            border = BorderStroke(
                                1.dp,
                                if (row.needsReview && !row.reviewed) Color(0xFFF59E0B)
                                else MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.6f)
                            ),
                            modifier = Modifier.fillMaxWidth()
                        ) {
                            Column(modifier = Modifier.fillMaxWidth()) {
                                // Row Summary
                                Row(
                                    modifier = Modifier
                                        .fillMaxWidth()
                                        .clickable {
                                            expandedRowIds = if (isExpanded) expandedRowIds - row.id else expandedRowIds + row.id
                                        }
                                        .padding(12.dp),
                                    verticalAlignment = Alignment.CenterVertically,
                                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                                ) {
                                    // Number or CheckCircle
                                    Surface(
                                        shape = CircleShape,
                                        color = if (row.reviewed) Color(0xFFECFDF5) else MaterialTheme.colorScheme.surfaceVariant,
                                        modifier = Modifier.size(24.dp)
                                    ) {
                                        Box(contentAlignment = Alignment.Center) {
                                            if (row.reviewed) {
                                                Icon(Icons.Default.CheckCircle, contentDescription = "Reviewed", tint = Color(0xFF059669), modifier = Modifier.size(16.dp))
                                            } else {
                                                Text("${rowIndex + 1}", fontSize = 10.sp, fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.onSurfaceVariant)
                                            }
                                        }
                                    }

                                    Column(modifier = Modifier.weight(1f)) {
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text(
                                                row.name.ifBlank { "Unnamed observation" },
                                                fontSize = 12.sp,
                                                fontWeight = FontWeight.Bold,
                                                color = if (row.name.isBlank()) Color(0xFFDC2626) else MaterialTheme.colorScheme.onSurface
                                            )
                                            Text(
                                                "${row.value.ifBlank { "Result missing" }} ${row.unit.ifBlank { "" }}",
                                                fontSize = 12.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = if (row.value.isBlank()) Color(0xFFDC2626) else MaterialTheme.colorScheme.onSurface
                                            )
                                        }
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.SpaceBetween,
                                            verticalAlignment = Alignment.CenterVertically
                                        ) {
                                            Text(
                                                "Reference ${row.referenceRange.ifBlank { "not stated" }}${if (row.status != "uninterpreted") " / ${row.status}" else ""}",
                                                fontSize = 10.sp,
                                                color = MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                            Text(
                                                if (row.reviewed) "Compared" else if (row.needsReview) "Check source" else "Not compared",
                                                fontSize = 10.sp,
                                                fontWeight = FontWeight.SemiBold,
                                                color = if (row.reviewed) Color(0xFF059669) else if (row.needsReview) Color(0xFFB45309) else MaterialTheme.colorScheme.onSurfaceVariant
                                            )
                                        }
                                    }

                                    Icon(
                                        if (isExpanded) Icons.Default.KeyboardArrowUp else Icons.Default.KeyboardArrowDown,
                                        contentDescription = null,
                                        modifier = Modifier.size(18.dp),
                                        tint = MaterialTheme.colorScheme.onSurfaceVariant
                                    )
                                }

                                // Expanded Row Editor
                                AnimatedVisibility(visible = isExpanded) {
                                    Column(
                                        modifier = Modifier
                                            .fillMaxWidth()
                                            .background(MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.15f))
                                            .padding(12.dp),
                                        verticalArrangement = Arrangement.spacedBy(8.dp)
                                    ) {
                                        // Test Name + Trash Button
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            verticalAlignment = Alignment.CenterVertically,
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            OutlinedTextField(
                                                value = row.name,
                                                onValueChange = { newVal ->
                                                    rows = rows.map { if (it.id == row.id) it.copy(name = newVal, reviewed = false) else it }
                                                    confirmed = false
                                                },
                                                label = { Text("Test name", fontSize = 10.sp) },
                                                singleLine = true,
                                                shape = RoundedCornerShape(8.dp),
                                                modifier = Modifier.weight(1f)
                                            )
                                            IconButton(
                                                onClick = {
                                                    rows = rows.filter { it.id != row.id }
                                                    confirmed = false
                                                },
                                                modifier = Modifier.size(36.dp)
                                            ) {
                                                Icon(Icons.Default.Delete, contentDescription = "Delete observation", tint = Color(0xFFDC2626), modifier = Modifier.size(18.dp))
                                            }
                                        }

                                        // Result & Unit
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            OutlinedTextField(
                                                value = row.value,
                                                onValueChange = { newVal ->
                                                    rows = rows.map { if (it.id == row.id) it.copy(value = newVal, reviewed = false) else it }
                                                    confirmed = false
                                                },
                                                label = { Text("Result", fontSize = 10.sp) },
                                                singleLine = true,
                                                shape = RoundedCornerShape(8.dp),
                                                modifier = Modifier.weight(1f)
                                            )
                                            OutlinedTextField(
                                                value = row.unit,
                                                onValueChange = { newVal ->
                                                    rows = rows.map { if (it.id == row.id) it.copy(unit = newVal, reviewed = false) else it }
                                                    confirmed = false
                                                },
                                                label = { Text("Unit", fontSize = 10.sp) },
                                                placeholder = { Text("Not stated", fontSize = 10.sp) },
                                                singleLine = true,
                                                shape = RoundedCornerShape(8.dp),
                                                modifier = Modifier.weight(1f)
                                            )
                                        }

                                        // Source reference & Flag status
                                        Row(
                                            modifier = Modifier.fillMaxWidth(),
                                            horizontalArrangement = Arrangement.spacedBy(8.dp)
                                        ) {
                                            OutlinedTextField(
                                                value = row.referenceRange,
                                                onValueChange = { newVal ->
                                                    rows = rows.map { if (it.id == row.id) it.copy(referenceRange = newVal, reviewed = false) else it }
                                                    confirmed = false
                                                },
                                                label = { Text("Reference interval", fontSize = 10.sp) },
                                                placeholder = { Text("Not stated", fontSize = 10.sp) },
                                                singleLine = true,
                                                shape = RoundedCornerShape(8.dp),
                                                modifier = Modifier.weight(1f)
                                            )

                                            var statusExpanded by remember { mutableStateOf(false) }
                                            Box(modifier = Modifier.weight(1f)) {
                                                OutlinedTextField(
                                                    value = if (row.status == "uninterpreted") "Not stated" else row.status,
                                                    onValueChange = {},
                                                    readOnly = true,
                                                    label = { Text("Flag", fontSize = 10.sp) },
                                                    trailingIcon = { Icon(Icons.Default.ArrowDropDown, contentDescription = null) },
                                                    shape = RoundedCornerShape(8.dp),
                                                    modifier = Modifier
                                                        .fillMaxWidth()
                                                        .clickable { statusExpanded = true }
                                                )
                                                DropdownMenu(
                                                    expanded = statusExpanded,
                                                    onDismissRequest = { statusExpanded = false }
                                                ) {
                                                    listOf("uninterpreted", "high", "low", "normal", "abnormal").forEach { fl ->
                                                        DropdownMenuItem(
                                                            text = { Text(if (fl == "uninterpreted") "Not stated" else fl, fontSize = 11.sp) },
                                                            onClick = {
                                                                rows = rows.map { if (it.id == row.id) it.copy(status = fl, reviewed = false) else it }
                                                                confirmed = false
                                                                statusExpanded = false
                                                            }
                                                        )
                                                    }
                                                }
                                            }
                                        }

                                        // Compared with source checkbox
                                        Row(
                                            verticalAlignment = Alignment.CenterVertically,
                                            modifier = Modifier.clickable(enabled = row.name.isNotBlank() && row.value.isNotBlank()) {
                                                val nextReviewed = !row.reviewed
                                                rows = rows.map { if (it.id == row.id) it.copy(reviewed = nextReviewed) else it }
                                                confirmed = false
                                            }
                                        ) {
                                            Checkbox(
                                                checked = row.reviewed,
                                                onCheckedChange = { checked ->
                                                    rows = rows.map { if (it.id == row.id) it.copy(reviewed = checked) else it }
                                                    confirmed = false
                                                },
                                                enabled = row.name.isNotBlank() && row.value.isNotBlank()
                                            )
                                            Text("Compared with source", fontSize = 11.sp, fontWeight = FontWeight.Medium)
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                // FOOTER BAR
                Surface(
                    color = MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.35f),
                    border = BorderStroke(1.dp, MaterialTheme.colorScheme.outlineVariant.copy(alpha = 0.5f)),
                    shape = RoundedCornerShape(bottomStart = 16.dp, bottomEnd = 16.dp),
                    modifier = Modifier
                        .fillMaxWidth()
                        .navigationBarsPadding()
                ) {
                    Column(modifier = Modifier.padding(14.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        // Confirmation Checkbox
                        Row(
                            verticalAlignment = Alignment.Top,
                            modifier = Modifier
                                .fillMaxWidth()
                                .clickable(enabled = busy.isEmpty() && selectedPatient != null && rows.isNotEmpty() && rows.all { it.reviewed } && !stale) {
                                    confirmed = !confirmed
                                }
                        ) {
                            Checkbox(
                                checked = confirmed,
                                onCheckedChange = { confirmed = it },
                                enabled = busy.isEmpty() && selectedPatient != null && rows.isNotEmpty() && rows.all { it.reviewed } && !stale
                            )
                            Column {
                                Text(
                                    "Patient and results compared with the source.",
                                    fontSize = 11.sp,
                                    fontWeight = FontWeight.SemiBold,
                                    color = MaterialTheme.colorScheme.onSurface
                                )
                                Text(
                                    "Saved results await clinical verification.",
                                    fontSize = 10.sp,
                                    color = MaterialTheme.colorScheme.onSurfaceVariant
                                )
                            }
                        }

                        // Action Buttons: Clear and Save
                        Row(
                            modifier = Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically
                        ) {
                            OutlinedButton(
                                onClick = { clearAll() },
                                enabled = busy.isEmpty(),
                                shape = RoundedCornerShape(8.dp),
                                contentPadding = PaddingValues(horizontal = 14.dp, vertical = 6.dp)
                            ) {
                                Text("Clear", fontSize = 12.sp)
                            }

                            Button(
                                onClick = { saveReport() },
                                enabled = canSave,
                                shape = RoundedCornerShape(8.dp),
                                colors = ButtonDefaults.buttonColors(containerColor = MaterialTheme.colorScheme.primary),
                                contentPadding = PaddingValues(horizontal = 16.dp, vertical = 8.dp)
                            ) {
                                if (busy == "saving") {
                                    CircularProgressIndicator(
                                        modifier = Modifier.size(14.dp),
                                        color = MaterialTheme.colorScheme.onPrimary,
                                        strokeWidth = 2.dp
                                    )
                                    Spacer(Modifier.width(6.dp))
                                    Text("Saving...", fontSize = 12.sp)
                                } else {
                                    Icon(Icons.Default.Check, contentDescription = null, modifier = Modifier.size(16.dp))
                                    Spacer(Modifier.width(6.dp))
                                    Text("Save for clinical verification", fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

