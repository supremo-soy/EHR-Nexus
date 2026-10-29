package com.example.ehrnexus.data.model

import com.google.gson.*
import java.io.IOException

object DiagnosticWorkflow {
    val observationKeys=setOf("name","value","unit","units","ref","referenceRange","status","method","source","sourceText")
    val interpretations=linkedMapOf("assertion" to listOf("affirmed","negated","uncertain"),"temporality" to listOf("current","historical"),"experiencer" to listOf("patient","family"))
    fun sourceVersion(row:JsonObject)=JsonObject().apply {
        listOf("id","revision","processingGeneration","observationRevision","filename","fileUrl","sourceChecksum","sourceIdentityReview","state","documentReviewState","replacedBy").forEach {key->if(row.has(key))add(key,row[key].deepCopy())}
    }
    fun source(row:JsonObject,id:String):JsonObject {
        if(row.recordId()!=id || runCatching {row["revision"].asJsonPrimitive.isNumber && row["revision"].toString().matches(Regex("[0-9]+"))}.getOrDefault(false)!=true || row["biomarkers"]?.isJsonArray!=true)throw IOException()
        return row
    }
    fun issues(rows:JsonArray):List<String> = buildList {
        if(rows.size()>300)add("A report supports at most 300 observations.")
        rows.forEachIndexed {index,item->
            if(!item.isJsonObject){add("Observation ${index+1} has an unsupported structure.");return@forEachIndexed}
            val row=item.asJsonObject
            if(row.keySet().any {it !in observationKeys})add("Observation ${index+1} has unsupported metadata. Retain it and review in the web portal.")
            if(row.text("name").isNullOrBlank())add("Observation ${index+1} needs a test name.")
            val value=row["value"]
            if(value?.isJsonPrimitive!=true || value.asJsonPrimitive.isBoolean || value.asString.isBlank() || value.asString.length>20000 || value.asJsonPrimitive.isNumber && runCatching {value.asDouble.isFinite()}.getOrDefault(false)!=true)add("Observation ${index+1} needs the source result as text or a finite number.")
            listOf("unit","units").forEach {key->if(row.has(key) && !row[key].isJsonNull && row.text(key)==null)add("Observation ${index+1} has an unsupported $key field.")}
            listOf("units" to "unit","ref" to "referenceRange").forEach {(old,new)->if(row.has(old) && row.has(new) && !WorkspaceDraft.same(row[old],row[new]))add("Observation ${index+1} has conflicting $old/$new fields.")}
        }
    }.distinct()
    fun analysisCurrent(form:JsonObject,patient:JsonObject?):JsonObject {
        val normalized=WorkspaceDraft.withPatientContext(form,patient)
        return JsonObject().apply {
            (listOf("subjective","objective","assessment","plan","sexAtBirth","isPregnant","cardiovascularInputs")+WorkspaceDraft.vitalKeys).distinct().forEach {key->if(normalized.has(key))add(key,normalized[key].deepCopy())}
        }
    }
    fun task(row:JsonObject,owner:String,patient:String):JsonObject {
        if(row.text("ownerId")!=owner || row.text("patientId")!=patient || row.text("status") !in listOf("PENDING","RUNNING","SUCCESS","FAILED"))throw IOException()
        if(row.text("status")=="SUCCESS" && row["result"]?.isJsonArray!=true)throw IOException()
        return row
    }
    fun reviewable(prediction:JsonObject)=!prediction.text("predictionId").isNullOrBlank() && !prediction.text("contextHash").isNullOrBlank() && prediction["provenance"]?.isJsonObject==true
}
