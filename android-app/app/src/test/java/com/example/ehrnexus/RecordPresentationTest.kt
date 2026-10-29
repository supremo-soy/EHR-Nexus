package com.example.ehrnexus

import com.example.ehrnexus.data.model.*
import com.google.gson.JsonParser
import org.junit.Assert.*
import org.junit.Test

class RecordPresentationTest {
    @Test fun nestedIdentifiersNeverEnterDisplayAndSourceRemainsIntact() {
        val row=JsonParser.parseString("""{"id":"AbCdEfGhIjKlMnOp1234","name":"Clinic record","details":{"patientId":"hidden-patient","note":"Retain the exact clinical note","history":[{"taskId":"hidden-task","status":"reviewed"}]}}""")
        val before=row.toString();val display=recordDisplayText(row)
        assertFalse(display.contains("AbCdEfGhIjKlMnOp1234"));assertFalse(display.contains("hidden-patient"));assertFalse(display.contains("hidden-task"))
        assertTrue(display.contains("Retain the exact clinical note"));assertTrue(display.contains("reviewed"));assertEquals(before,row.toString())
    }
    @Test fun medicalValuesAndFriendlyNumbersAreNotMistakenForIdentifiers() {
        val row=JsonParser.parseString("""{"mrn":"MRN-123","prescriptionId":"RX-2026-123","lipids":{"value":120,"unit":"mg/dL"},"icdCode":"I10","referenceRange":"80-120"}""")
        val shown=recordDisplayText(row)
        listOf("MRN-123","RX-2026-123","lipids","120","mg/dL","I10","80-120").forEach {assertTrue(it,shown.contains(it))}
        assertFalse(RecordPresentation.hiddenKey("lipids"))
    }
    @Test fun camelAndSnakeCaseIdentityCollectionsAreHidden() {
        listOf("id","uid","patientId","patient_id","orderIds","processingTaskId","firebaseUid","source_order_id").forEach {assertTrue(it,RecordPresentation.hiddenKey(it))}
        val row=JsonParser.parseString("""{"orderIds":["hidden-order"],"patient":{"id":"hidden-id","name":"Synthetic Patient"},"status":"awaiting_payment"}""")
        val shown=recordDisplayText(row);assertFalse(shown.contains("hidden-"));assertTrue(shown.contains("Synthetic Patient"));assertTrue(shown.contains("awaiting_payment"))
    }
    @Test fun rawActorIdsAndDatabasePrescriptionIdsAreSuppressedButNamesStay() {
        val row=JsonParser.parseString("""{"reviewedBy":"AbCdEfGhIjKlMnOp1234","doctorName":"Synthetic Doctor","prescriptionId":"internal-prescription-token","instructions":"Use the saved instructions"}""")
        val shown=recordDisplayText(row);assertFalse(shown.contains("AbCdEfGhIjKlMnOp1234"));assertFalse(shown.contains("internal-prescription-token"));assertTrue(shown.contains("Synthetic Doctor"));assertTrue(shown.contains("Use the saved instructions"))
    }
}
