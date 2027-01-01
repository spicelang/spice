; ModuleID = 'source.spice'
source_filename = "./test-files/irgenerator/instrumentation/success-profile-generate/source.spice"

$__llvm_profile_raw_version = comdat any

$__profc__Z8classifyi = comdat nodeduplicate

$__profc_main = comdat nodeduplicate

$__llvm_profile_filename = comdat any

@printf.str.0 = private unnamed_addr constant [10 x i8] c"rare: %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [16 x i8] c"%d rare values\0A\00", align 4
@__llvm_profile_raw_version = hidden local_unnamed_addr constant i64 72057594037927947, comdat
@__profc__Z8classifyi = private global [2 x i64] zeroinitializer, section "__llvm_prf_cnts", comdat, align 8
@__profd__Z8classifyi = private global { i64, i64, i64, i64, i64, ptr, ptr, i32, [3 x i16], i16, i32 } { i64 4990177876987053734, i64 784007059655560962, i64 sub (i64 ptrtoint (ptr @__profc__Z8classifyi to i64), i64 ptrtoint (ptr @__profd__Z8classifyi to i64)), i64 0, i64 0, ptr @_Z8classifyi.local, ptr null, i32 2, [3 x i16] zeroinitializer, i16 0, i32 0 }, section "__llvm_prf_data", comdat($__profc__Z8classifyi), align 8
@__profc_main = private global [3 x i64] zeroinitializer, section "__llvm_prf_cnts", comdat, align 8
@__profd_main = private global { i64, i64, i64, i64, i64, ptr, ptr, i32, [3 x i16], i16, i32 } { i64 -2624081020897602054, i64 1124680652115249575, i64 sub (i64 ptrtoint (ptr @__profc_main to i64), i64 ptrtoint (ptr @__profd_main to i64)), i64 0, i64 0, ptr @main.local, ptr null, i32 3, [3 x i16] zeroinitializer, i16 0, i32 0 }, section "__llvm_prf_data", comdat($__profc_main), align 8
@__llvm_prf_nm = private constant [27 x i8] c"\11\19x\DA\8B\8F\B2H\CEI,.\CEL\AB\CCd\CCM\CC\CC\03\008\EB\06_", section "__llvm_prf_names", align 1
@__llvm_profile_filename = hidden local_unnamed_addr constant [19 x i8] c"default_%m.profraw\00", comdat
@llvm.used = appending global [1 x ptr] [ptr @__llvm_prf_nm], section "llvm.metadata"
@llvm.compiler.used = appending global [2 x ptr] [ptr @__profd__Z8classifyi, ptr @__profd_main], section "llvm.metadata"

@_Z8classifyi.local = private alias i32 (i32), ptr @_Z8classifyi
@main.local = private alias i32 (), ptr @main

; Function Attrs: nofree nounwind uwtable
define noundef range(i32 0, 2) i32 @_Z8classifyi(i32 noundef %0) local_unnamed_addr #0 {
  %pgocount = load i64, ptr @__profc__Z8classifyi, align 8
  %2 = add i64 %pgocount, 1
  store i64 %2, ptr @__profc__Z8classifyi, align 8
  %3 = srem i32 %0, 100
  %4 = icmp eq i32 %3, 0
  br i1 %4, label %if.then.L4, label %common.ret

common.ret:                                       ; preds = %1, %if.then.L4
  %common.ret.op = phi i32 [ 1, %if.then.L4 ], [ 0, %1 ]
  ret i32 %common.ret.op

if.then.L4:                                       ; preds = %1
  %pgocount2 = load i64, ptr getelementptr inbounds nuw (i8, ptr @__profc__Z8classifyi, i64 8), align 8
  %5 = add i64 %pgocount2, 1
  store i64 %5, ptr getelementptr inbounds nuw (i8, ptr @__profc__Z8classifyi, i64 8), align 8
  %6 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.0, i32 noundef %0)
  br label %common.ret
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: nofree noinline norecurse nounwind uwtable
define noundef i32 @main() local_unnamed_addr #2 {
  %pgocount = load i64, ptr getelementptr inbounds nuw (i8, ptr @__profc_main, i64 16), align 8
  %1 = add i64 %pgocount, 1
  store i64 %1, ptr getelementptr inbounds nuw (i8, ptr @__profc_main, i64 16), align 8
  br label %for.body.L13

for.body.L13:                                     ; preds = %0, %_Z8classifyi.exit
  %i.05 = phi i32 [ 1, %0 ], [ %8, %_Z8classifyi.exit ]
  %rare.04 = phi i32 [ 0, %0 ], [ %7, %_Z8classifyi.exit ]
  %.lhs.trunc = trunc nsw i32 %i.05 to i16
  %2 = urem i16 %.lhs.trunc, 100
  %3 = icmp eq i16 %2, 0
  br i1 %3, label %if.then.L4.i, label %_Z8classifyi.exit

if.then.L4.i:                                     ; preds = %for.body.L13
  %pgocount6 = load i64, ptr getelementptr inbounds nuw (i8, ptr @__profc_main, i64 8), align 8
  %4 = add i64 %pgocount6, 1
  store i64 %4, ptr getelementptr inbounds nuw (i8, ptr @__profc_main, i64 8), align 8
  %5 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.0, i32 noundef %i.05)
  br label %_Z8classifyi.exit

_Z8classifyi.exit:                                ; preds = %for.body.L13, %if.then.L4.i
  %common.ret.op.i = phi i32 [ 1, %if.then.L4.i ], [ 0, %for.body.L13 ]
  %pgocount7 = load i64, ptr @__profc_main, align 8
  %6 = add i64 %pgocount7, 1
  store i64 %6, ptr @__profc_main, align 8
  %7 = add i32 %common.ret.op.i, %rare.04
  %8 = add nuw nsw i32 %i.05, 1
  %exitcond.not = icmp eq i32 %8, 1001
  br i1 %exitcond.not, label %for.exit.L13, label %for.body.L13

for.exit.L13:                                     ; preds = %_Z8classifyi.exit
  %9 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.1, i32 noundef %7)
  ret i32 0
}

attributes #0 = { nofree nounwind uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { nofree noinline norecurse nounwind uwtable }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
