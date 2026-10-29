package com.example.ehrnexus.data.local

import android.net.Uri
import android.os.ParcelFileDescriptor
import androidx.core.content.FileProvider
import com.example.ehrnexus.data.model.ProtectedDocument
import java.io.File
import java.io.FileNotFoundException

/** Recheck on every external open, including after the application process was stopped. */
class ClinicalDocumentProvider:FileProvider() {
    override fun openFile(uri:Uri,mode:String):ParcelFileDescriptor {
        val app=context?:throw FileNotFoundException("Document unavailable")
        val name=uri.lastPathSegment.orEmpty()
        if(mode!="r" || !Regex("[a-f0-9-]{36}\\.bin").matches(name))throw FileNotFoundException("Document unavailable")
        val file=File(app.cacheDir,"native_documents/$name")
        val store=SessionManager(app)
        if(!file.isFile || !ProtectedDocument.fresh(file.lastModified()) || !store.isLoggedIn() || store.getUserRole() !in listOf("Doctor","Patient")){
            file.delete();throw FileNotFoundException("Document access expired")
        }
        return super.openFile(uri,mode)?:throw FileNotFoundException("Document unavailable")
    }
}
