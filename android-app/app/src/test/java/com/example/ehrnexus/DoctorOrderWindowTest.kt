package com.example.ehrnexus

import com.example.ehrnexus.data.api.*
import com.example.ehrnexus.data.model.*
import kotlinx.coroutines.*
import org.junit.Assert.*
import org.junit.Test
import java.io.IOException
import java.security.MessageDigest

class DoctorOrderWindowTest {
    private val owner=NativeReadScope("doctor-a","Doctor","https://clinic.test/api/v1/",1,"pending")
    @Test fun moreThan10000RowsAnd200PagesRemainReachableWithoutAccumulatingRows()=runBlocking {
        var calls=0;val pager=CursorWindowPager(owner,{row:String->row}) {_,cursor->calls++;val start=cursor?.toInt()?:0
            PageSlice((start until minOf(start+50,10501)).map {"row-$it"},start+50<10501,if(start+50<10501)(start+50).toString() else null)}
        pager.first();while(pager.pages.value.hasMore){assertTrue(pager.pages.value.items.size<=50);pager.next()}
        assertEquals(211,calls);assertEquals(listOf("row-10500"),pager.pages.value.items);assertEquals(211L,pager.pages.value.number)
        repeat(32){pager.previous()};assertFalse(pager.pages.value.previous);assertEquals(179L,pager.pages.value.number)
    }
    @Test fun previousAndNextLoadExactPositionsWithoutMergingIdenticalPatientNames()=runBlocking {
        val positions=mutableListOf<String?>();val pager=CursorWindowPager(owner,{row:String->row}) {_,cursor->positions.add(cursor);PageSlice(listOf(cursor?:"first"),true,((cursor?.toInt()?:0)+1).toString())}
        pager.first();pager.next();pager.previous();pager.next()
        assertEquals(listOf(null,"1",null,"1"),positions);assertEquals(listOf("1"),pager.pages.value.items)
        pager.reload();assertEquals(2L,pager.pages.value.number);assertTrue(pager.pages.value.previous);assertEquals("1",positions.last())
    }
    @Test fun failedNextPreservesCurrentPageAndRetryUsesTheFailedCursor()=runBlocking {
        var fails=true;val positions=mutableListOf<String?>()
        val pager=CursorWindowPager(owner,{row:String->row}) {_,cursor->positions.add(cursor);if(cursor!=null && fails)throw IOException("PRIVATE") else PageSlice(listOf(cursor?:"first"),cursor==null,if(cursor==null)"next" else null)}
        pager.first();pager.next();assertEquals(listOf("first"),pager.pages.value.items);assertNotNull(pager.pages.value.error)
        fails=false;pager.retry();assertEquals(listOf(null,"next","next"),positions);assertEquals(2L,pager.pages.value.number)
    }
    @Test fun emptyFilteredPageDoesNotBecomeEndOfList()=runBlocking {
        val pager=CursorWindowPager(owner,{row:String->row}) {_,cursor->if(cursor==null)PageSlice(emptyList(),true,"next") else PageSlice(listOf("match"),false,null)}
        pager.first();assertTrue(pager.pages.value.items.isEmpty());assertTrue(pager.pages.value.hasMore);pager.next();assertEquals(listOf("match"),pager.pages.value.items)
    }
    @Test fun oldDoctorResponseCannotReplaceNewAccountPageEvenWhenCancellationIsDelayed()=runBlocking {
        val started=CompletableDeferred<Unit>();val finish=CompletableDeferred<Unit>()
        val pager=CursorWindowPager(owner,{row:String->row}) {scope,_->if(scope.ownerId=="doctor-a")withContext(NonCancellable){started.complete(Unit);finish.await()};PageSlice(listOf(scope.ownerId),false,null)}
        val old=async {pager.first()};started.await();pager.reset(owner.copy(ownerId="doctor-b",generation=2));pager.first();finish.complete(Unit);old.await()
        assertEquals(listOf("doctor-b"),pager.pages.value.items)
    }
    @Test fun queryChangeStartsAtFirstPageAndDuplicateIdsOrCursorLoopsFail()=runBlocking {
        val positions=mutableListOf<String?>();var duplicate=false
        val pager=CursorWindowPager(owner,{row:String->row}) {scope,cursor->positions.add(cursor);PageSlice(if(duplicate)listOf("same","same") else listOf(scope.filter),true,"next")}
        pager.first();pager.next();assertNotNull(pager.pages.value.error)
        pager.reset(owner.copy(filter="completed"));pager.first();assertEquals(listOf("completed"),pager.pages.value.items)
        duplicate=true;pager.reset(owner);pager.first();assertNotNull(pager.pages.value.error);assertFalse(pager.pages.value.started)
    }
    @Test fun concurrentPageTapsMakeOnlyOneRead()=runBlocking {
        var calls=0;val started=CompletableDeferred<Unit>();val finish=CompletableDeferred<Unit>()
        val pager=CursorWindowPager(owner,{row:String->row}) {_,_->calls++;started.complete(Unit);finish.await();PageSlice(listOf("row"),false,null)}
        val first=async {pager.first()};started.await();pager.first();finish.complete(Unit);first.await();assertEquals(1,calls)
    }
    @Test fun exactRecoveryReadsOneExpectedIdAndDoesNotNeedAnyOrderPages()=runBlocking {
        val command=CreateOrderRequest("patient-a","Synthetic Patient",type="Imaging",details="Recorded request",idempotencyKey="retained-key")
        val id=MessageDigest.getInstance("SHA-256").digest("doctor-a:retained-key".toByteArray()).joinToString(""){"%02x".format(it)}
        val submission=OrderSubmission(command);val queried=mutableListOf<String>()
        val result=submission.reconcileExact("doctor-a"){exact->queried.add(exact);ClinicalOrder(id=exact,patientId=command.patientId,type=command.type,details=command.details,priority=command.priority)}
        assertTrue(result is OrderSubmissionResult.Confirmed);assertEquals(listOf(id),queried)
    }
    @Test fun absentWrongOrChangedExactReceiptRemainsUnconfirmedWithoutAReplacementPost()=runBlocking {
        val command=CreateOrderRequest("patient-a","Synthetic Patient",type="Imaging",details="Recorded request",idempotencyKey="retained-key")
        val submission=OrderSubmission(command)
        assertTrue(submission.reconcileExact("doctor-a"){null} is OrderSubmissionResult.Unconfirmed)
        assertTrue(submission.reconcileExact("doctor-a"){ClinicalOrder(id="similar-but-wrong",patientId=command.patientId,type=command.type,details=command.details,priority=command.priority)} is OrderSubmissionResult.Unconfirmed)
        assertTrue(submission.uncertain);assertEquals(command,submission.pending)
    }
}
