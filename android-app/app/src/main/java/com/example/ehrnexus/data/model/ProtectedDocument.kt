package com.example.ehrnexus.data.model

import java.net.URI

/** Only server-authorized upload references may use the authenticated binary API. */
object ProtectedDocument {
    const val maxBytes=20*1024*1024
    const val lifetimeMs=10*60*1000L
    fun fresh(modified:Long,now:Long=System.currentTimeMillis())=now-modified in 0 until lifetimeMs
    fun filename(base:String,reference:String):String {
        val origin=URI(base);val input=URI(reference)
        require(input.rawQuery==null && input.rawFragment==null && input.rawUserInfo==null)
        if(input.isAbsolute)require(input.scheme==origin.scheme && input.host==origin.host && input.port==origin.port)
        else require(input.rawAuthority==null && reference.startsWith("/api/v1/upload/"))
        val path=input.rawPath
        require(path.startsWith("/api/v1/upload/"))
        val name=path.removePrefix("/api/v1/upload/")
        require(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,220}\\.(pdf|png|jpg|jpeg|jfif|webp|bmp)",RegexOption.IGNORE_CASE).matches(name) && ".." !in name)
        return name
    }
    fun mime(header:ByteArray):String = when {
        header.size>=5 && header.copyOfRange(0,5).contentEquals("%PDF-".toByteArray())->"application/pdf"
        header.size>=8 && header.copyOfRange(0,8).contentEquals(byteArrayOf(-119,80,78,71,13,10,26,10))->"image/png"
        header.size>=3 && header[0]==(-1).toByte() && header[1]==(-40).toByte() && header[2]==(-1).toByte()->"image/jpeg"
        header.size>=12 && String(header,0,4,Charsets.US_ASCII)=="RIFF" && String(header,8,4,Charsets.US_ASCII)=="WEBP"->"image/webp"
        header.size>=2 && header[0]==66.toByte() && header[1]==77.toByte()->"image/bmp"
        else->throw IllegalArgumentException("Unsupported document format")
    }
}
