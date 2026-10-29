package com.example.ehrnexus.data.api

import kotlinx.coroutines.*
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow

data class CursorWindow<T>(val items:List<T> = emptyList(),val busy:Boolean=false,val started:Boolean=false,
    val hasMore:Boolean=false,val nextCursor:String?=null,val previous:Boolean=false,val number:Long=1,val error:String?=null)

/** One server page at a time, with a bounded cursor-only back stack. No accumulated-row/200-page ceiling. */
class CursorWindowPager<T>(scope:NativeReadScope,private val id:(T)->String?,private val fetch:suspend(NativeReadScope,String?)->PageSlice<T>) {
    private val mutable=MutableStateFlow(CursorWindow<T>());val pages:StateFlow<CursorWindow<T>> = mutable
    private var scope=scope;private var epoch=0L;private var request:Job?=null
    private var cursor:String?=null;private val back=ArrayDeque<String?>()
    private var retryCursor:String?=null;private var retryMove=0
    fun reset(value:NativeReadScope){epoch++;request?.cancel();scope=value;cursor=null;back.clear();retryMove=0;mutable.value=CursorWindow()}
    fun cancel(){epoch++;request?.cancel();request=null;mutable.value=mutable.value.copy(busy=false)}
    fun clear(){cancel();back.clear();mutable.value=CursorWindow()}
    suspend fun first()=read(null,0)
    suspend fun next(){if(mutable.value.hasMore)read(mutable.value.nextCursor,1)}
    suspend fun previous(){if(back.isNotEmpty())read(back.last(),-1)}
    suspend fun retry()=read(retryCursor,retryMove)
    suspend fun reload()=read(cursor,2)
    private suspend fun read(target:String?,move:Int)=supervisorScope {
        if(mutable.value.busy)return@supervisorScope
        val token=epoch;val owner=scope;val before=mutable.value
        retryCursor=target;retryMove=move;mutable.value=before.copy(busy=true,error=null)
        val pending=async {withTimeout(35000){fetch(owner,target)}};request=pending
        try {
            val page=pending.await()
            if(token!=epoch)return@supervisorScope
            val keys=page.items.map(id)
            if(page.items.size>100 || keys.any {it.isNullOrBlank()} || keys.toSet().size!=keys.size || !page.hasMore && page.nextCursor!=null ||
                page.hasMore && (page.nextCursor.isNullOrBlank() || page.nextCursor==target || page.nextCursor in back))throw PageContractException()
            when(move){1->{back.addLast(cursor);if(back.size>32)back.removeFirst()};-1->back.removeLast();0->back.clear()}
            cursor=target
            mutable.value=CursorWindow(page.items,false,true,page.hasMore,page.nextCursor,back.isNotEmpty(),when(move){1->before.number+1;-1->before.number-1;2->before.number;else->1})
        }catch(_:TimeoutCancellationException){if(token==epoch)mutable.value=before.copy(busy=false,error="This page timed out. Retry this page or refresh; no order was submitted.")}
        catch(e:CancellationException){
            if(token==epoch){mutable.value=before.copy(busy=false);throw e}
            // Reset/clear already invalidated this read; do not cancel its caller or the new scope.
        }
        catch(e:Exception){if(token==epoch)mutable.value=before.copy(busy=false,error=safeFailureMessage(e,"This page is unavailable. Previously shown records may be stale. Retry this page or refresh."))}
        finally {if(token==epoch)request=null}
    }
}
