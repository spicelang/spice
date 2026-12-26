; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [6 x i8] c"%.1f\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define noundef i32 @main() #0 {
  %dividend = alloca double, align 8
  %divisor = alloca double, align 8
  store double 7.500000e+00, ptr %dividend, align 8
  store double 2.000000e+00, ptr %divisor, align 8
  %1 = load double, ptr %divisor, align 8
  %2 = load double, ptr %dividend, align 8
  %3 = frem double %2, %1
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, double noundef %3)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
