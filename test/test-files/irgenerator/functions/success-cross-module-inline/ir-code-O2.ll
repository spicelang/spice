; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.2 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: noinline norecurse nounwind uwtable
define dso_local noundef i32 @main() local_unnamed_addr #0 {
  %1 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2, i32 noundef 42)
  %2 = tail call noundef i32 @_Z6scaledi(i32 noundef 2) #2
  %3 = add i32 %2, 1
  %4 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2, i32 noundef %3)
  %5 = tail call noundef i32 @_Z10viaPrivatei(i32 noundef 5) #2
  %6 = tail call noundef i32 (ptr, ...) @printf(ptr noundef nonnull dereferenceable(1) @printf.str.2, i32 noundef %5)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

declare i32 @_Z10viaPrivatei(i32) local_unnamed_addr

declare i32 @_Z6scaledi(i32) local_unnamed_addr

attributes #0 = { noinline norecurse nounwind uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
