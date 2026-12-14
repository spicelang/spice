; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.4 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.5 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %1 = call noundef i32 @_Z5twicei(i32 noundef 21)
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %1)
  %3 = call noundef i32 @_Z9viaPublici(i32 noundef 2)
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %3)
  %5 = call noundef i32 @_Z10viaPrivatei(i32 noundef 5)
  %6 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef %5)
  %7 = call noundef i32 @_Z15viaPrivateArrayv()
  %8 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.3, i32 noundef %7)
  %9 = call noundef i32 @_Z16viaPrivateStructv()
  %10 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.4, i32 noundef %9)
  %11 = call noundef i32 @_Z21viaPrivateVtableArrayv()
  %12 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.5, i32 noundef %11)
  ret i32 0
}

declare i32 @_Z5twicei(i32)

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

declare i32 @_Z9viaPublici(i32)

declare i32 @_Z10viaPrivatei(i32)

declare i32 @_Z15viaPrivateArrayv()

declare i32 @_Z16viaPrivateStructv()

declare i32 @_Z21viaPrivateVtableArrayv()

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
