; ModuleID = 'source.spice'
source_filename = "source.spice"

@DEBUG = internal constant i1 false
@FAST = internal constant i1 true
@LIMIT = internal constant i32 5
@NAME = internal constant ptr @anon.string.0
@anon.string.0 = private unnamed_addr constant [6 x i8] c"spice\00", align 4
@COUNTER = internal global i32 1
@printf.str.0 = private unnamed_addr constant [8 x i8] c"ref %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [9 x i8] c"fast %s\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [10 x i8] c"limit %d\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [20 x i8] c"ptr %d, mutable %d\0A\00", align 4
@printf.str.4 = private unnamed_addr constant [12 x i8] c"same %d %d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z4showRKi(ptr noundef nonnull align 4 dereferenceable(4) %0) #0 {
  %value = alloca ptr, align 8
  store ptr %0, ptr %value, align 8
  %2 = load ptr, ptr %value, align 8
  %3 = load i32, ptr %2, align 4
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %3)
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #2 {
  %ptr = alloca ptr, align 8
  %namePtr = alloca ptr, align 8
  %1 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, ptr noundef @anon.string.0)
  br i1 true, label %land.1.L18C8, label %land.exit.L18C8

land.1.L18C8:                                     ; preds = %0
  %2 = load i32, ptr @COUNTER, align 4
  %3 = icmp eq i32 %2, 1
  br label %land.exit.L18C8

land.exit.L18C8:                                  ; preds = %land.1.L18C8, %0
  %land_phi = phi i1 [ true, %0 ], [ %3, %land.1.L18C8 ]
  br i1 %land_phi, label %if.then.L18, label %if.exit.L18

if.then.L18:                                      ; preds = %land.exit.L18C8
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef 10)
  br label %if.exit.L18

if.exit.L18:                                      ; preds = %if.then.L18, %land.exit.L18C8
  store ptr @LIMIT, ptr %ptr, align 8
  call void @_Z4showRKi(ptr noundef nonnull align 4 dereferenceable(4) @LIMIT)
  %5 = load ptr, ptr %ptr, align 8
  %6 = load i32, ptr %5, align 4
  %7 = load i32, ptr @COUNTER, align 4
  %8 = add i32 %7, 5
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.3, i32 noundef %6, i32 noundef %8)
  store ptr @NAME, ptr %namePtr, align 8
  %10 = load ptr, ptr %namePtr, align 8
  %11 = load ptr, ptr %10, align 8
  %12 = icmp eq ptr @anon.string.0, %11
  %13 = zext i1 %12 to i32
  %14 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.4, i32 noundef 1, i32 noundef %13)
  ret i32 0
}

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { mustprogress noinline norecurse nounwind optnone uwtable }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
