; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Entry = type { i1, %union.Payload }
%union.Payload = type { i32, [0 x ptr], [24 x i8] }

@ENTRIES = internal constant <{ <{ i1, [7 x i8], <{ i32, [4 x i8], [0 x ptr], i32, [20 x i8] }> }>, <{ i1, [7 x i8], <{ i32, [4 x i8], [0 x ptr], ptr, [16 x i8] }> }>, <{ i1, [7 x i8], <{ i32, [4 x i8], [0 x ptr], [3 x i64] }> }> }> <{ <{ i1, [7 x i8], <{ i32, [4 x i8], [0 x ptr], i32, [20 x i8] }> }> <{ i1 true, [7 x i8] zeroinitializer, <{ i32, [4 x i8], [0 x ptr], i32, [20 x i8] }> <{ i32 1, [4 x i8] zeroinitializer, [0 x ptr] zeroinitializer, i32 7, [20 x i8] zeroinitializer }> }>, <{ i1, [7 x i8], <{ i32, [4 x i8], [0 x ptr], ptr, [16 x i8] }> }> <{ i1 true, [7 x i8] zeroinitializer, <{ i32, [4 x i8], [0 x ptr], ptr, [16 x i8] }> <{ i32 2, [4 x i8] zeroinitializer, [0 x ptr] zeroinitializer, ptr @ENTRIES.blob0, [16 x i8] zeroinitializer }> }>, <{ i1, [7 x i8], <{ i32, [4 x i8], [0 x ptr], [3 x i64] }> }> <{ i1 false, [7 x i8] zeroinitializer, <{ i32, [4 x i8], [0 x ptr], [3 x i64] }> <{ i32 3, [4 x i8] zeroinitializer, [0 x ptr] zeroinitializer, [3 x i64] [i64 1, i64 2, i64 3] }> }> }>, align 8
@ENTRIES.blob0 = private constant [5 x i8] c"text\00"
@anon.string.0 = private unnamed_addr constant [5 x i8] c"text\00", align 4
@anon.array.0 = private unnamed_addr constant [3 x i64] [i64 1, i64 2, i64 3]
@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z11makeEntriesv(ptr dead_on_unwind noalias writable sret([3 x %struct.Entry]) align 8 %0) #0 {
  %entries = alloca [3 x %struct.Entry], align 8
  store [3 x %struct.Entry] zeroinitializer, ptr %entries, align 8
  %2 = getelementptr inbounds [3 x %struct.Entry], ptr %entries, i64 0, i32 0
  %used.addr = getelementptr inbounds %struct.Entry, ptr %2, i64 0, i32 0
  store i1 true, ptr %used.addr, align 1
  %3 = getelementptr inbounds [3 x %struct.Entry], ptr %entries, i64 0, i32 0
  %payload.addr = getelementptr inbounds %struct.Entry, ptr %3, i64 0, i32 1
  store i32 1, ptr %payload.addr, align 4
  %number.addr = getelementptr inbounds nuw %union.Payload, ptr %payload.addr, i32 0, i32 2
  store i32 7, ptr %number.addr, align 4
  %4 = getelementptr inbounds [3 x %struct.Entry], ptr %entries, i64 0, i32 1
  %used.addr1 = getelementptr inbounds %struct.Entry, ptr %4, i64 0, i32 0
  store i1 true, ptr %used.addr1, align 1
  %5 = getelementptr inbounds [3 x %struct.Entry], ptr %entries, i64 0, i32 1
  %payload.addr2 = getelementptr inbounds %struct.Entry, ptr %5, i64 0, i32 1
  store i32 2, ptr %payload.addr2, align 4
  %text.addr = getelementptr inbounds nuw %union.Payload, ptr %payload.addr2, i32 0, i32 2
  store ptr @anon.string.0, ptr %text.addr, align 8
  %6 = getelementptr inbounds [3 x %struct.Entry], ptr %entries, i64 0, i32 2
  %used.addr3 = getelementptr inbounds %struct.Entry, ptr %6, i64 0, i32 0
  store i1 false, ptr %used.addr3, align 1
  %7 = getelementptr inbounds [3 x %struct.Entry], ptr %entries, i64 0, i32 2
  %payload.addr4 = getelementptr inbounds %struct.Entry, ptr %7, i64 0, i32 1
  store i32 3, ptr %payload.addr4, align 4
  %triple.addr = getelementptr inbounds nuw %union.Payload, ptr %payload.addr4, i32 0, i32 2
  store [3 x i64] [i64 1, i64 2, i64 3], ptr %triple.addr, align 8
  %8 = load [3 x %struct.Entry], ptr %entries, align 8
  store [3 x %struct.Entry] %8, ptr %0, align 8
  ret void
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define noundef i32 @main() #1 {
  %1 = load i1, ptr getelementptr inbounds ([3 x %struct.Entry], ptr @ENTRIES, i64 0, i32 1), align 1
  %2 = zext i1 %1 to i32
  %3 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %2)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #2 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
