package com.example.ehrnexus.data.model

import com.google.gson.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.UUID

/** The server/web form is the storage format. Keep opaque fields and raw signing JSON. */
object WorkspaceDraft {
    val notes=listOf("subjective","objective","assessment","plan","finalDiagnosis")
    val measurements=listOf("bp","hr","temp","weight","height","rr","spo2")
    val vitalKeys=measurements+listOf("temperatureUnit","supplementalOxygen","consciousness","mentalStatus","spo2Scale","scale2Authorized","hypercapnicRespiratoryFailure")
    val clinicalKeys=listOf("allergyDetails","allergyStatus","cardiovascularInputs","sexAtBirth","isPregnant")
    private val known=(notes+vitalKeys+clinicalKeys+listOf("allergies","problems","ordersMeds","ordersLabs","followUpInterval","followUpDate","followUpTime",
        "id","revision","appointmentId","diagnosticInputVersion","diagnosticSupport","mentalStatus","medicationReview","completionCommand","draftSchemaVersion","draftOrigin")).toSet()
    private val medKeys=setOf("name","dosage","frequency","duration","genericName","ingredients","sig","quantity")
    fun fresh(appointment:String?)=JsonObject().apply {
        addProperty("draftSchemaVersion",2);addProperty("draftOrigin","android");addProperty("diagnosticInputVersion",UUID.randomUUID().toString())
        appointment?.takeIf {it.isNotBlank()}?.let {addProperty("appointmentId",it)}
    }
    fun body(value:JsonObject)=value.toString().toRequestBody("application/json; charset=utf-8".toMediaType())
    fun same(left:JsonElement?,right:JsonElement?):Boolean {
        fun sorted(item:JsonElement):String=when {item.isJsonObject->item.asJsonObject.keySet().sorted().joinToString(",","{","}"){JsonPrimitive(it).toString()+":"+sorted(item.asJsonObject[it])};item.isJsonArray->item.asJsonArray.joinToString(",","[","]"){sorted(it)};else->item.toString()}
        return left!=null && right!=null && sorted(left)==sorted(right)
    }
    fun edit(form:JsonObject,key:String,value:JsonElement?):JsonObject {
        require(!form.has("completionCommand"));require(key in known)
        return form.deepCopy().apply {
            if(value==null)remove(key) else add(key,value.deepCopy())
            if(reviewSensitive(key))remove("medicationReview")
            if(key in vitalKeys+clinicalKeys+listOf("subjective","objective","allergies","problems","ordersMeds","ordersLabs")){
                remove("diagnosticSupport");addProperty("diagnosticInputVersion",UUID.randomUUID().toString())
            }
        }
    }
    fun reviewSensitive(key:String)=key in vitalKeys+clinicalKeys+listOf("allergies","problems","ordersMeds")
    fun value(form:JsonObject,key:String)=form[key]?.takeIf {it.isJsonPrimitive}?.asString.orEmpty()
    fun medications(form:JsonObject):JsonArray {
        val raw=form["ordersMeds"]?:return JsonArray()
        require(raw.isJsonArray)
        return JsonArray().apply {raw.asJsonArray.forEach {item->
            require(item.isJsonObject);val med=item.asJsonObject
            require(med.keySet().all {it in medKeys || it=="id"}) {"Unsupported prescription metadata"}
            add(JsonObject().apply {medKeys.forEach {key->if(med.has(key))add(key,med[key].deepCopy())}})
        }}
    }
    fun patientUpdate(form:JsonObject)=JsonObject().apply {
        val vitals=JsonObject()
        vitalKeys.filter {it!="temperatureUnit"}.forEach {key->if(form.has(key) && valueOrEmpty(form[key]))vitals.add(key,form[key].deepCopy())}
        if(vitals.has("temp"))vitals.add("temperatureUnit",form["temperatureUnit"]?.deepCopy()?:JsonPrimitive("C"))
        if(vitals.size()>0)add("vitals",vitals)
        listOf("allergies" to "allergies","problems" to "activeProblems").forEach {(source,target)->
            if(form.has(source)){require(form[source].isJsonPrimitive && form[source].asJsonPrimitive.isString)
                add(target,JsonArray().apply {form[source].asString.split(',').map {it.trim()}.filter {it.isNotEmpty()}.forEach {add(it)}})}
        }
        clinicalKeys.forEach {key->if(form.has(key))add(key,form[key].deepCopy())}
    }
    fun withPatientContext(form:JsonObject,patient:JsonObject?):JsonObject = form.deepCopy().apply {
        if(form["cardiovascularInputs"]?.isJsonObject==true){
            val merged=patient?.get("cardiovascularInputs")?.takeIf {it.isJsonObject}?.asJsonObject?.deepCopy()?:JsonObject()
            form.getAsJsonObject("cardiovascularInputs").entrySet().forEach {(key,value)->merged.add(key,value.deepCopy())}
            add("cardiovascularInputs",merged)
        }
    }
    fun issuesWithContext(form:JsonObject,patient:JsonObject?):List<String> = issues(form).toMutableList().apply {
        if(form.has("cardiovascularInputs") && !form["cardiovascularInputs"].isJsonObject)add("Review cardiovascular context in the patient chart.")
        if(value(form,"allergyStatus")=="none-known"){
            val update=runCatching {patientUpdate(form)}.getOrNull()
            listOf("allergies","allergyDetails").forEach {key->
                val item=if(update?.has(key)==true)update[key] else patient?.get(key)
                if(item?.isJsonArray==true && item.asJsonArray.size()>0)add("No known allergies conflicts with recorded allergy substances or reactions. Review and explicitly resolve both lists.")
            }
        }
    }.distinct()
    private fun valueOrEmpty(value:JsonElement)=!(value.isJsonPrimitive && value.asJsonPrimitive.isString && value.asString.isEmpty())
    private fun measured(item:JsonElement,units:Set<String>,range:ClosedFloatingPointRange<Double>):Double {
        var value=item
        if(item.isJsonObject){require(item.asJsonObject.text("unit") in units);value=item.asJsonObject["value"]?:error("Missing measurement")}
        require(value.isJsonPrimitive && !value.asJsonPrimitive.isBoolean)
        val match=Regex("\\s*([+-]?\\d+(?:\\.\\d+)?)\\s*([^\\d]*)").matchEntire(value.asString)?:error("Invalid measurement")
        require(match.groupValues[2].trim().let {it.isEmpty() || it in units})
        val number=match.groupValues[1].toDouble();require(number.isFinite() && number in range);return number
    }
    private fun measurementValid(key:String,item:JsonElement,form:JsonObject)=runCatching {
        when(key){
            "bp"->{if(item.isJsonPrimitive && item.asJsonPrimitive.isString && '/' in item.asString){val pair=item.asString.split('/');require(pair.size==2);measured(JsonPrimitive(pair[0]),setOf("mmHg"),1.0..350.0);measured(JsonPrimitive(pair[1]),setOf("mmHg"),1.0..250.0)}else measured(item,setOf("mmHg"),1.0..350.0)}
            "temp"->{val raw=measured(item,setOf("C","F","c","f","°C","°F"),1.0..150.0)
                val unit=if(item.isJsonObject)item.asJsonObject.text("unit") else item.asString.trim().takeLast(1).takeIf {it.uppercase() in listOf("C","F")}?:value(form,"temperatureUnit").ifBlank {"C"}
                require(unit?.uppercase() in listOf("C","F","°C","°F"));val celsius=if(unit?.uppercase() in listOf("F","°F"))(raw-32)*5/9 else raw;require(celsius in 25.0..45.0)}
            else->{val units=when(key){"hr"->setOf("bpm","/min","beats/min");"rr"->setOf("bpm","/min","breaths/min");"spo2"->setOf("%");"weight"->setOf("kg");else->setOf("cm")}
                val range=when(key){"hr"->1.0..300.0;"rr","spo2"->1.0..100.0;"weight"->0.1..500.0;else->20.0..250.0};measured(item,units,range)}
        }
    }.isSuccess
    fun unsupported(form:JsonObject):List<String> {
        val problems=form.keySet().filter {it !in known}.toMutableList()
        if(form.has("draftSchemaVersion") && runCatching {form["draftSchemaVersion"].asJsonPrimitive.isNumber && form["draftSchemaVersion"].toString() in listOf("1","2")}.getOrDefault(false)!=true)problems.add("draftSchemaVersion")
        if(form.has("vitals") || form.has("systolic"))problems.add("legacy measurement layout")
        runCatching {medications(form)}.onFailure {problems.add("prescription metadata")}
        form["ordersLabs"]?.takeIf {it.isJsonArray}?.asJsonArray?.forEach {if(it.isJsonObject && it.asJsonObject.keySet().any {key->key !in setOf("id","name","priority")})problems.add("lab request metadata")}
        return problems.distinct()
    }
    fun issues(form:JsonObject):List<String> {
        val result=unsupported(form).map {"Review unsupported draft content in the web workspace: $it"}.toMutableList()
        notes.forEach {key->val item=form[key];val value=value(form,key);if(item?.isJsonPrimitive!=true || !item.asJsonPrimitive.isString || value.replace(Regex("<[^>]*>"),"").trim().isBlank() || value.length>20000)result.add("Enter $key (up to 20,000 characters).")}
        measurements.forEach {key->val item=form[key]
            if(item!=null && !item.isJsonNull && !(item.isJsonPrimitive && item.asJsonPrimitive.isString && item.asString.isBlank()) && !measurementValid(key,item,form))result.add("Review $key and its recorded unit.")
        }
        runCatching {medications(form)}.onSuccess {meds->meds.forEachIndexed {index,item->
            val med=item.asJsonObject
            listOf("name","dosage","frequency","duration").forEach {if(med[it]?.takeIf {it.isJsonPrimitive}?.asJsonPrimitive?.isString!=true || value(med,it).isBlank() || value(med,it).length>20000)result.add("Prescription ${index+1}: enter $it (up to 20,000 characters).")}
            if(med.has("quantity") && !med["quantity"].isJsonNull && runCatching {med["quantity"].asJsonPrimitive.isNumber && med["quantity"].asDouble.let {it.isFinite() && it>0 && it<=9007199254740991.0}}.getOrDefault(false)!=true)result.add("Prescription ${index+1}: quantity must be a positive numeric amount within the supported range.")
            if(med.has("ingredients") && runCatching {med["ingredients"].asJsonArray.let {it.size() in 1..100 && it.all {ingredient->ingredient.isJsonPrimitive && ingredient.asJsonPrimitive.isString && ingredient.asString.isNotBlank() && ingredient.asString.length<=20000}}}.getOrDefault(false)!=true)result.add("Prescription ${index+1}: review ingredient names.")
        }}
        val labs=form["ordersLabs"]
        if(labs!=null && !labs.isJsonArray)result.add("Review the lab request list.")
        labs?.takeIf {it.isJsonArray}?.asJsonArray?.forEach {if(!it.isJsonObject || value(it.asJsonObject,"name").isBlank() || value(it.asJsonObject,"priority").let {it.isNotBlank() && it !in listOf("Routine","Stat")})result.add("Review lab request name and priority.")}
        if((form["ordersMeds"]?.takeIf {it.isJsonArray}?.asJsonArray?.size()?:0)+(labs?.takeIf {it.isJsonArray}?.asJsonArray?.size()?:0)>100)result.add("A visit supports at most 100 proposed orders.")
        return result.distinct()
    }
    fun command(form:JsonObject,patient:String,key:String=UUID.randomUUID().toString()):JsonObject {
        require(issues(form).isEmpty())
        return JsonObject().apply {
            addProperty("idempotencyKey",key);addProperty("patientId",patient)
            listOf("id" to "consultationId","revision" to "expectedRevision","appointmentId" to "appointmentId").forEach {(source,target)->if(form.has(source))add(target,form[source].deepCopy())}
            add("soap",JsonObject().apply {notes.filter {it!="finalDiagnosis"}.forEach {key->addProperty(key,value(form,key))}})
            addProperty("finalDiagnosis",value(form,"finalDiagnosis"));add("patientUpdate",patientUpdate(form));add("medications",medications(form))
            add("labs",JsonArray().apply {form.getAsJsonArray("ordersLabs")?.forEach {item->add(JsonObject().apply {listOf("name","priority").forEach {k->if(item.asJsonObject.has(k))add(k,item.asJsonObject[k].deepCopy())}})}})
            if(medications(form).size()>0){require(form["medicationReview"]?.isJsonObject==true);add("medicationReview",form["medicationReview"].deepCopy())}
            if(value(form,"followUpInterval").isNotBlank()) {
                require(value(form,"followUpInterval")=="custom") {"Select and review an explicit follow-up date"}
                add("followUp",JsonObject().apply {addProperty("date",value(form,"followUpDate"));addProperty("time",value(form,"followUpTime"));addProperty("durationMinutes",30)})
            }
        }
    }
}
