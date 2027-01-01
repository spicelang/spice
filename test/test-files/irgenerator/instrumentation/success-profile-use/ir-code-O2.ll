; ModuleID = 'source.spice'
source_filename = "./test-files/irgenerator/instrumentation/success-profile-use/source.spice"

@printf.str.0 = private unnamed_addr constant [10 x i8] c"rare: %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [16 x i8] c"%d rare values\0A\00", align 4

; Function Attrs: inlinehint nofree nounwind uwtable
define noundef range(i32 0, 2) i32 @_Z8classifyi(i32 noundef %0) local_unnamed_addr #0 !prof !37 {
  %2 = srem i32 %0, 100
  %3 = icmp eq i32 %2, 0
  br i1 %3, label %if.then.L8, label %common.ret, !prof !38

common.ret:                                       ; preds = %1, %if.then.L8
  %common.ret.op = phi i32 [ 1, %if.then.L8 ], [ 0, %1 ]
  ret i32 %common.ret.op

if.then.L8:                                       ; preds = %1
  %4 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.0, i32 noundef %0)
  br label %common.ret
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: nofree noinline norecurse nounwind uwtable
define noundef i32 @main() local_unnamed_addr #2 !prof !39 {
  br label %for.body.L17

for.body.L17:                                     ; preds = %0, %_Z8classifyi.exit
  %i.05 = phi i32 [ 1, %0 ], [ %5, %_Z8classifyi.exit ]
  %rare.04 = phi i32 [ 0, %0 ], [ %4, %_Z8classifyi.exit ]
  %.lhs.trunc = trunc nuw nsw i32 %i.05 to i16
  %1 = urem i16 %.lhs.trunc, 100
  %2 = icmp eq i16 %1, 0
  br i1 %2, label %if.then.L8.i, label %_Z8classifyi.exit, !prof !38

if.then.L8.i:                                     ; preds = %for.body.L17
  %3 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.0, i32 noundef %i.05)
  br label %_Z8classifyi.exit

_Z8classifyi.exit:                                ; preds = %for.body.L17, %if.then.L8.i
  %common.ret.op.i = phi i32 [ 1, %if.then.L8.i ], [ 0, %for.body.L17 ]
  %4 = add i32 %common.ret.op.i, %rare.04
  %5 = add nuw nsw i32 %i.05, 1
  %exitcond.not = icmp eq i32 %5, 1001
  br i1 %exitcond.not, label %for.exit.L17, label %for.body.L17, !prof !40

for.exit.L17:                                     ; preds = %_Z8classifyi.exit
  %6 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.1, i32 noundef %4)
  ret i32 0
}

attributes #0 = { inlinehint nofree nounwind uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { nofree noinline norecurse nounwind uwtable }

!llvm.module.flags = !{!0, !1, !2, !3, !4, !33}
!llvm.ident = !{!36}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{i32 1, !"ProfileSummary", !5}
!5 = !{!6, !7, !8, !9, !10, !11, !12, !13, !14, !15}
!6 = !{!"ProfileFormat", !"InstrProf"}
!7 = !{!"TotalCount", i64 2001}
!8 = !{!"MaxCount", i64 1000}
!9 = !{!"MaxInternalCount", i64 10}
!10 = !{!"MaxFunctionCount", i64 1000}
!11 = !{!"NumCounts", i64 4}
!12 = !{!"NumFunctions", i64 2}
!13 = !{!"IsPartialProfile", i64 0}
!14 = !{!"PartialProfileRatio", double 0.000000e+00}
!15 = !{!"DetailedSummary", !16}
!16 = !{!17, !18, !19, !20, !21, !22, !23, !24, !25, !26, !27, !28, !29, !30, !31, !32}
!17 = !{i32 10000, i64 1000, i32 1}
!18 = !{i32 100000, i64 1000, i32 1}
!19 = !{i32 200000, i64 1000, i32 1}
!20 = !{i32 300000, i64 1000, i32 1}
!21 = !{i32 400000, i64 1000, i32 1}
!22 = !{i32 500000, i64 1000, i32 1}
!23 = !{i32 600000, i64 990, i32 2}
!24 = !{i32 700000, i64 990, i32 2}
!25 = !{i32 800000, i64 990, i32 2}
!26 = !{i32 900000, i64 990, i32 2}
!27 = !{i32 950000, i64 990, i32 2}
!28 = !{i32 990000, i64 990, i32 2}
!29 = !{i32 999000, i64 10, i32 3}
!30 = !{i32 999900, i64 10, i32 3}
!31 = !{i32 999990, i64 10, i32 3}
!32 = !{i32 999999, i64 10, i32 3}
!33 = !{i32 5, !"CG Profile", !34}
!34 = distinct !{!35}
!35 = !{ptr @main, ptr @printf, i64 11}
!36 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!37 = !{!"function_entry_count", i64 0}
!38 = !{!"branch_weights", i32 10, i32 990}
!39 = !{!"function_entry_count", i64 1}
!40 = !{!"branch_weights", i32 1, i32 999}
