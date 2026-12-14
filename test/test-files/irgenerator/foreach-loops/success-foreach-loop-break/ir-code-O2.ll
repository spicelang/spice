; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.NumberIterator.0 = type { %interface.IIterator, i64, i64, i64 }
%interface.IIterator = type { ptr }
%struct.NumberIterator = type { %interface.IIterator, i16, i16, i16 }

@printf.str.0 = private unnamed_addr constant [10 x i8] c"Short %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [9 x i8] c"Long %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [5 x i8] c"End.\00", align 4

; Function Attrs: noinline norecurse nounwind uwtable
define dso_local noundef i32 @main() local_unnamed_addr #0 {
  %1 = alloca %struct.NumberIterator.0, align 8
  %2 = alloca %struct.NumberIterator, align 8
  %shortIterator = alloca %struct.NumberIterator, align 8
  tail call void @llvm.experimental.noalias.scope.decl(metadata !5)
  call void @llvm.lifetime.start.p0(ptr nonnull %2)
  call void @_ZN14NumberIteratorIsE4ctorEss(ptr noundef nonnull align 8 dereferenceable(16) %2, i16 noundef signext 3, i16 noundef signext 8) #4, !noalias !5
  %.fca.0.0.load.i = load ptr, ptr %2, align 8, !noalias !5
  %.fca.1.gep.i = getelementptr inbounds nuw i8, ptr %2, i64 8
  %.fca.3.gep.i = getelementptr inbounds nuw i8, ptr %2, i64 12
  %.fca.3.load.i = load i16, ptr %.fca.3.gep.i, align 4, !noalias !5
  store ptr %.fca.0.0.load.i, ptr %shortIterator, align 8, !alias.scope !5
  %.fca.3.insert.i.fca.1.gep = getelementptr inbounds nuw i8, ptr %shortIterator, i64 8
  %3 = load <2 x i16>, ptr %.fca.1.gep.i, align 8, !noalias !5
  %.fca.1.load.i = load i16, ptr %.fca.1.gep.i, align 8, !noalias !5
  store <2 x i16> %3, ptr %.fca.3.insert.i.fca.1.gep, align 8, !alias.scope !5
  %.fca.3.insert.i.fca.3.gep = getelementptr inbounds nuw i8, ptr %shortIterator, i64 12
  store i16 %.fca.3.load.i, ptr %.fca.3.insert.i.fca.3.gep, align 4, !alias.scope !5
  call void @llvm.lifetime.end.p0(ptr nonnull %2)
  %.not1416 = icmp sgt i16 %.fca.1.load.i, %.fca.3.load.i
  br i1 %.not1416, label %foreach.exit.L5, label %foreach.body.L5.lr.ph

foreach.body.L5.lr.ph:                            ; preds = %0
  %.fca.1.gep.i4 = getelementptr inbounds nuw i8, ptr %1, i64 8
  %.fca.3.gep.i8 = getelementptr inbounds nuw i8, ptr %1, i64 24
  br label %foreach.body.L5

foreach.body.L5:                                  ; preds = %foreach.body.L5.lr.ph, %foreach.tail.L5
  %4 = phi i16 [ %.fca.1.load.i, %foreach.body.L5.lr.ph ], [ %10, %foreach.tail.L5 ]
  %5 = sext i16 %4 to i32
  %6 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.0, i32 noundef %5)
  %7 = and i16 %4, 1
  %.not = icmp eq i16 %7, 0
  br i1 %.not, label %foreach.tail.L5, label %if.then.L7

if.then.L7:                                       ; preds = %foreach.body.L5
  call void @llvm.lifetime.start.p0(ptr nonnull %1)
  call void @_ZN14NumberIteratorIlE4ctorEll(ptr noundef nonnull align 8 dereferenceable(32) %1, i64 noundef 1, i64 noundef 2) #4, !noalias !8
  %.fca.1.load.i5 = load i64, ptr %.fca.1.gep.i4, align 8, !noalias !8
  %.fca.3.load.i9 = load i64, ptr %.fca.3.gep.i8, align 8, !noalias !8
  call void @llvm.lifetime.end.p0(ptr nonnull %1)
  %.not15 = icmp sgt i64 %.fca.1.load.i5, %.fca.3.load.i9
  br i1 %.not15, label %foreach.tail.L5, label %foreach.body.L8

foreach.body.L8:                                  ; preds = %if.then.L7
  %8 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.1, i64 noundef %.fca.1.load.i5)
  br label %foreach.exit.L5

foreach.tail.L5:                                  ; preds = %foreach.body.L5, %if.then.L7
  call void @_ZN14NumberIteratorIsE4nextEv(ptr nonnull %shortIterator) #4
  %9 = load i16, ptr %.fca.3.insert.i.fca.3.gep, align 4
  %10 = load i16, ptr %.fca.3.insert.i.fca.1.gep, align 8
  %.not14 = icmp sgt i16 %10, %9
  br i1 %.not14, label %foreach.exit.L5, label %foreach.body.L5

foreach.exit.L5:                                  ; preds = %foreach.tail.L5, %0, %foreach.body.L8
  %11 = call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

declare void @_ZN14NumberIteratorIsE4nextEv(ptr) local_unnamed_addr

declare void @_ZN14NumberIteratorIsE4ctorEss(ptr, i16, i16) local_unnamed_addr

declare void @_ZN14NumberIteratorIlE4ctorEll(ptr, i64, i64) local_unnamed_addr

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: readwrite)
declare void @llvm.experimental.noalias.scope.decl(metadata) #2

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.start.p0(ptr captures(none)) #3

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.lifetime.end.p0(ptr captures(none)) #3

attributes #0 = { noinline norecurse nounwind uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { nocallback nofree nosync nounwind willreturn memory(inaccessiblemem: readwrite) }
attributes #3 = { nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }
attributes #4 = { nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!6}
!6 = distinct !{!6, !7, !"_Z5rangeIsE14NumberIteratorIsEss: argument 0"}
!7 = distinct !{!7, !"_Z5rangeIsE14NumberIteratorIsEss"}
!8 = !{!9}
!9 = distinct !{!9, !10, !"_Z5rangeIlE14NumberIteratorIlEll: argument 0"}
!10 = distinct !{!10, !"_Z5rangeIlE14NumberIteratorIlEll"}
