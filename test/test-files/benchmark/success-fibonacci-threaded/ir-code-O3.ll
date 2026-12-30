; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Vector = type { %interface.IIterable, ptr, i64, i64 }
%interface.IIterable = type { ptr }
%struct.Thread = type { %struct.Lambda, i64 }
%struct.Lambda = type { { ptr, ptr, i64 }, ptr, i64 }
%struct.Result = type { i1, %struct.Error }
%struct.Error = type { i32, ptr }

@printf.str.1 = private unnamed_addr constant [33 x i8] c"Thread returned with result: %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [17 x i8] c"Program finished\00", align 4
@str = private unnamed_addr constant [25 x i8] c"Starting all threads ...\00", align 1

; Function Attrs: nofree nosync nounwind memory(none) uwtable
define internal fastcc noundef i32 @_Z3fibi(i32 noundef %0) unnamed_addr #0 {
  %2 = icmp slt i32 %0, 3
  br i1 %2, label %common.ret, label %if.exit.L5

common.ret.loopexit:                              ; preds = %if.exit.L5
  %3 = add i32 %7, 1
  br label %common.ret

common.ret:                                       ; preds = %common.ret.loopexit, %1
  %accumulator.tr.lcssa = phi i32 [ 1, %1 ], [ %3, %common.ret.loopexit ]
  ret i32 %accumulator.tr.lcssa

if.exit.L5:                                       ; preds = %1, %if.exit.L5
  %.tr4 = phi i32 [ %6, %if.exit.L5 ], [ %0, %1 ]
  %accumulator.tr3 = phi i32 [ %7, %if.exit.L5 ], [ 0, %1 ]
  %4 = add nsw i32 %.tr4, -1
  %5 = tail call fastcc noundef i32 @_Z3fibi(i32 noundef %4)
  %6 = add nsw i32 %.tr4, -2
  %7 = add i32 %5, %accumulator.tr3
  %8 = icmp samesign ult i32 %.tr4, 5
  br i1 %8, label %common.ret.loopexit, label %if.exit.L5
}

; Function Attrs: mustprogress noinline norecurse nounwind uwtable
define noundef range(i32 0, 2) i32 @main() local_unnamed_addr #1 {
for.body.L14:
  %threads = alloca %struct.Vector, align 8
  %0 = alloca %struct.Thread, align 8
  %started = alloca %struct.Result, align 8
  %joined = alloca %struct.Result, align 8
  call void @_ZN6VectorI6ThreadE4ctorEm(ptr noundef nonnull align 8 dereferenceable(32) %threads, i64 noundef 8) #4
  %puts = call i32 @puts(ptr nonnull dereferenceable(1) @str)
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %1 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 0) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %1) #4
  %2 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %2, label %if.then.L21, label %if.exit.L21

common.ret:                                       ; preds = %if.exit.L26.7, %if.then.L26, %if.then.L21
  %common.ret.op = phi i32 [ 1, %if.then.L21 ], [ 1, %if.then.L26 ], [ 0, %if.exit.L26.7 ]
  call void @_ZN6VectorI6ThreadE4dtorEv(ptr noundef nonnull align 8 dereferenceable(32) %threads) #4
  ret i32 %common.ret.op

if.then.L21:                                      ; preds = %if.exit.L21.6, %if.exit.L21.5, %if.exit.L21.4, %if.exit.L21.3, %if.exit.L21.2, %if.exit.L21.1, %if.exit.L21, %for.body.L14
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  br label %common.ret

if.exit.L21:                                      ; preds = %for.body.L14
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %3 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 1) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %3) #4
  %4 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %4, label %if.then.L21, label %if.exit.L21.1

if.exit.L21.1:                                    ; preds = %if.exit.L21
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %5 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 2) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %5) #4
  %6 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %6, label %if.then.L21, label %if.exit.L21.2

if.exit.L21.2:                                    ; preds = %if.exit.L21.1
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %7 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 3) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %7) #4
  %8 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %8, label %if.then.L21, label %if.exit.L21.3

if.exit.L21.3:                                    ; preds = %if.exit.L21.2
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %9 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 4) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %9) #4
  %10 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %10, label %if.then.L21, label %if.exit.L21.4

if.exit.L21.4:                                    ; preds = %if.exit.L21.3
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %11 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 5) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %11) #4
  %12 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %12, label %if.then.L21, label %if.exit.L21.5

if.exit.L21.5:                                    ; preds = %if.exit.L21.4
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %13 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 6) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %13) #4
  %14 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %14, label %if.then.L21, label %if.exit.L21.6

if.exit.L21.6:                                    ; preds = %if.exit.L21.5
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L15C33.0v, ptr null, i64 0 }) #4
  call void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr noundef nonnull align 8 dereferenceable(32) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %15 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 7) #4
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %15) #4
  %16 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  br i1 %16, label %if.then.L21, label %if.exit.L21.7

if.exit.L21.7:                                    ; preds = %if.exit.L21.6
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #4
  call void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48) %0) #4
  %17 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 0) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %17) #4
  %18 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %18, label %if.then.L26, label %if.exit.L26

if.then.L26:                                      ; preds = %if.exit.L26.6, %if.exit.L26.5, %if.exit.L26.4, %if.exit.L26.3, %if.exit.L26.2, %if.exit.L26.1, %if.exit.L26, %if.exit.L21.7
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br label %common.ret

if.exit.L26:                                      ; preds = %if.exit.L21.7
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %19 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 1) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %19) #4
  %20 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %20, label %if.then.L26, label %if.exit.L26.1

if.exit.L26.1:                                    ; preds = %if.exit.L26
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %21 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 2) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %21) #4
  %22 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %22, label %if.then.L26, label %if.exit.L26.2

if.exit.L26.2:                                    ; preds = %if.exit.L26.1
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %23 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 3) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %23) #4
  %24 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %24, label %if.then.L26, label %if.exit.L26.3

if.exit.L26.3:                                    ; preds = %if.exit.L26.2
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %25 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 4) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %25) #4
  %26 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %26, label %if.then.L26, label %if.exit.L26.4

if.exit.L26.4:                                    ; preds = %if.exit.L26.3
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %27 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 5) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %27) #4
  %28 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %28, label %if.then.L26, label %if.exit.L26.5

if.exit.L26.5:                                    ; preds = %if.exit.L26.4
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %29 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 6) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %29) #4
  %30 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %30, label %if.then.L26, label %if.exit.L26.6

if.exit.L26.6:                                    ; preds = %if.exit.L26.5
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %31 = call noundef nonnull ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr noundef nonnull align 8 dereferenceable(32) %threads, i32 noundef 7) #4
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %31) #4
  %32 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  br i1 %32, label %if.then.L26, label %if.exit.L26.7

if.exit.L26.7:                                    ; preds = %if.exit.L26.6
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #4
  %33 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2)
  br label %common.ret
}

declare void @_ZN6VectorI6ThreadE4ctorEm(ptr, i64) local_unnamed_addr

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: nofree nounwind uwtable
define internal void @_Z15lambda.L15C33.0v(ptr nofree readnone captures(none) %0) #3 {
  %2 = tail call fastcc noundef i32 @_Z3fibi(i32 noundef 30)
  %3 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.1, i32 noundef %2)
  ret void
}

declare void @_ZN6Thread4ctorEPFvE(ptr, { ptr, ptr, i64 }) local_unnamed_addr

declare void @_ZN6VectorI6ThreadE8pushBackERK6Thread(ptr, ptr) local_unnamed_addr

declare ptr @_ZN6VectorI6ThreadE3getIj6ThreadEER6Threadj(ptr, i32) local_unnamed_addr

declare void @_ZN6Thread3runEv(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr) local_unnamed_addr

declare i1 @_ZN6ResultIbE5isErrEv(ptr) local_unnamed_addr

declare void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24)) local_unnamed_addr

declare void @_ZN6Thread4dtorEv(ptr noundef nonnull align 8 dereferenceable(48)) local_unnamed_addr

declare void @_ZN6VectorI6ThreadE4dtorEv(ptr noundef nonnull align 8 dereferenceable(32)) local_unnamed_addr

declare void @_ZN6Thread4joinEv(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr) local_unnamed_addr

; Function Attrs: nofree nounwind
declare noundef i32 @puts(ptr noundef readonly captures(none)) local_unnamed_addr #2

attributes #0 = { nofree nosync nounwind memory(none) uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind uwtable }
attributes #2 = { nofree nounwind }
attributes #3 = { nofree nounwind uwtable }
attributes #4 = { nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
