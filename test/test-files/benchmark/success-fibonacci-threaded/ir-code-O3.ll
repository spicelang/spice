; ModuleID = 'source.spice'
source_filename = "source.spice"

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
  br i1 %2, label %common.ret, label %if.exit.L4

common.ret.loopexit:                              ; preds = %if.exit.L4
  %3 = add i32 %7, 1
  br label %common.ret

common.ret:                                       ; preds = %common.ret.loopexit, %1
  %accumulator.tr.lcssa = phi i32 [ 1, %1 ], [ %3, %common.ret.loopexit ]
  ret i32 %accumulator.tr.lcssa

if.exit.L4:                                       ; preds = %1, %if.exit.L4
  %.tr4 = phi i32 [ %6, %if.exit.L4 ], [ %0, %1 ]
  %accumulator.tr3 = phi i32 [ %7, %if.exit.L4 ], [ 0, %1 ]
  %4 = add nsw i32 %.tr4, -1
  %5 = tail call fastcc noundef i32 @_Z3fibi(i32 noundef %4)
  %6 = add nsw i32 %.tr4, -2
  %7 = add i32 %5, %accumulator.tr3
  %8 = icmp samesign ult i32 %.tr4, 5
  br i1 %8, label %common.ret.loopexit, label %if.exit.L4
}

; Function Attrs: mustprogress noinline norecurse nounwind uwtable
define noundef range(i32 0, 2) i32 @main() local_unnamed_addr #1 {
for.body.L13:
  %threads = alloca [8 x %struct.Thread], align 8
  %0 = alloca %struct.Thread, align 8
  %started = alloca %struct.Result, align 8
  %joined = alloca %struct.Result, align 8
  %.fca.1.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 48
  %.fca.2.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 96
  %.fca.3.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 144
  %.fca.4.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 192
  %.fca.5.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 240
  %.fca.6.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 288
  %.fca.7.0.0.0.gep = getelementptr inbounds nuw i8, ptr %threads, i64 336
  %puts = tail call i32 @puts(ptr nonnull dereferenceable(1) @str)
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  %1 = getelementptr inbounds nuw i8, ptr %threads, i64 48
  call void @llvm.memset.p0.i64(ptr noundef nonnull align 8 dereferenceable(336) %1, i8 0, i64 336, i1 false)
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %threads, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %threads) #6
  %2 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %2, label %if.then.L20, label %if.exit.L20

common.ret:                                       ; preds = %if.exit.L25.7, %if.then.L25, %if.then.L20
  %common.ret.op = phi i32 [ 1, %if.then.L20 ], [ 1, %if.then.L25 ], [ 0, %if.exit.L25.7 ]
  ret i32 %common.ret.op

if.then.L20:                                      ; preds = %if.exit.L20.6, %if.exit.L20.5, %if.exit.L20.4, %if.exit.L20.3, %if.exit.L20.2, %if.exit.L20.1, %if.exit.L20, %for.body.L13
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br label %common.ret

if.exit.L20:                                      ; preds = %for.body.L13
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.1.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.1.0.0.0.gep) #6
  %3 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %3, label %if.then.L20, label %if.exit.L20.1

if.exit.L20.1:                                    ; preds = %if.exit.L20
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.2.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.2.0.0.0.gep) #6
  %4 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %4, label %if.then.L20, label %if.exit.L20.2

if.exit.L20.2:                                    ; preds = %if.exit.L20.1
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.3.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.3.0.0.0.gep) #6
  %5 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %5, label %if.then.L20, label %if.exit.L20.3

if.exit.L20.3:                                    ; preds = %if.exit.L20.2
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.4.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.4.0.0.0.gep) #6
  %6 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %6, label %if.then.L20, label %if.exit.L20.4

if.exit.L20.4:                                    ; preds = %if.exit.L20.3
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.5.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.5.0.0.0.gep) #6
  %7 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %7, label %if.then.L20, label %if.exit.L20.5

if.exit.L20.5:                                    ; preds = %if.exit.L20.4
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.6.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.6.0.0.0.gep) #6
  %8 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %8, label %if.then.L20, label %if.exit.L20.6

if.exit.L20.6:                                    ; preds = %if.exit.L20.5
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4ctorEPFvE(ptr noundef nonnull align 8 dereferenceable(48) %0, { ptr, ptr, i64 } noundef { ptr @_Z15lambda.L14C29.0v, ptr null, i64 0 }) #6
  call void @llvm.memcpy.p0.p0.i64(ptr noundef nonnull align 8 dereferenceable(48) %.fca.7.0.0.0.gep, ptr noundef nonnull align 8 dereferenceable(48) %0, i64 48, i1 false)
  call void @_ZN6Thread3runEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %started, ptr noundef nonnull align 8 dereferenceable(48) %.fca.7.0.0.0.gep) #6
  %9 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  br i1 %9, label %if.then.L20, label %if.exit.L20.7

if.exit.L20.7:                                    ; preds = %if.exit.L20.6
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %started) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %threads) #6
  %10 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %10, label %if.then.L25, label %if.exit.L25

if.then.L25:                                      ; preds = %if.exit.L25.6, %if.exit.L25.5, %if.exit.L25.4, %if.exit.L25.3, %if.exit.L25.2, %if.exit.L25.1, %if.exit.L25, %if.exit.L20.7
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br label %common.ret

if.exit.L25:                                      ; preds = %if.exit.L20.7
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.1.0.0.0.gep) #6
  %11 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %11, label %if.then.L25, label %if.exit.L25.1

if.exit.L25.1:                                    ; preds = %if.exit.L25
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.2.0.0.0.gep) #6
  %12 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %12, label %if.then.L25, label %if.exit.L25.2

if.exit.L25.2:                                    ; preds = %if.exit.L25.1
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.3.0.0.0.gep) #6
  %13 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %13, label %if.then.L25, label %if.exit.L25.3

if.exit.L25.3:                                    ; preds = %if.exit.L25.2
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.4.0.0.0.gep) #6
  %14 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %14, label %if.then.L25, label %if.exit.L25.4

if.exit.L25.4:                                    ; preds = %if.exit.L25.3
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.5.0.0.0.gep) #6
  %15 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %15, label %if.then.L25, label %if.exit.L25.5

if.exit.L25.5:                                    ; preds = %if.exit.L25.4
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.6.0.0.0.gep) #6
  %16 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %16, label %if.then.L25, label %if.exit.L25.6

if.exit.L25.6:                                    ; preds = %if.exit.L25.5
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  call void @_ZN6Thread4joinEv(ptr dead_on_unwind nonnull writable sret(%struct.Result) align 8 %joined, ptr noundef nonnull align 8 dereferenceable(48) %.fca.7.0.0.0.gep) #6
  %17 = call noundef zeroext i1 @_ZN6ResultIbE5isErrEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  br i1 %17, label %if.then.L25, label %if.exit.L25.7

if.exit.L25.7:                                    ; preds = %if.exit.L25.6
  call void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %joined) #6
  %18 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2)
  br label %common.ret
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: nofree nounwind uwtable
define internal void @_Z15lambda.L14C29.0v(ptr nofree readnone captures(none) %0) #3 {
  %2 = tail call fastcc noundef i32 @_Z3fibi(i32 noundef 30)
  %3 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.1, i32 noundef %2)
  ret void
}

declare void @_ZN6Thread4ctorEPFvE(ptr, { ptr, ptr, i64 }) local_unnamed_addr

; Function Attrs: mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.memcpy.p0.p0.i64(ptr noalias writeonly captures(none), ptr noalias readonly captures(none), i64, i1 immarg) #4

declare void @_ZN6Thread3runEv(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr) local_unnamed_addr

declare i1 @_ZN6ResultIbE5isErrEv(ptr) local_unnamed_addr

declare void @_ZN6ResultIbE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24)) local_unnamed_addr

declare void @_ZN6Thread4joinEv(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, ptr) local_unnamed_addr

; Function Attrs: nofree nounwind
declare noundef i32 @puts(ptr noundef readonly captures(none)) local_unnamed_addr #2

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: write)
declare void @llvm.memset.p0.i64(ptr writeonly captures(none), i8, i64, i1 immarg) #5

attributes #0 = { nofree nosync nounwind memory(none) uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind uwtable }
attributes #2 = { nofree nounwind }
attributes #3 = { nofree nounwind uwtable }
attributes #4 = { mustprogress nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #5 = { nocallback nofree nosync nounwind willreturn memory(argmem: write) }
attributes #6 = { nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
