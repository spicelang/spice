; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Struct = type { ptr, i1 }

@printf.str.0 = private unnamed_addr constant [20 x i8] c"From procedure: %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [19 x i8] c"From function: %d\0A\00", align 4
@anon.string.0 = private unnamed_addr constant [62 x i8] c"Assertion failed: Condition 'i == -4309' evaluated to false.\0A\00", align 4
@anon.string.1 = private unnamed_addr constant [64 x i8] c"Assertion failed: Condition 'd == -107.64' evaluated to false.\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [24 x i8] c"All assertions passed!\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z4procRiRK6Struct(ptr noundef nonnull align 4 dereferenceable(4) %0, ptr noundef nonnull align 8 dereferenceable(16) %1) #0 {
  %intRef = alloca ptr, align 8
  %structRef = alloca ptr, align 8
  store ptr %0, ptr %intRef, align 8
  store ptr %1, ptr %structRef, align 8
  %3 = load ptr, ptr %intRef, align 8
  %4 = load i32, ptr %3, align 4
  %5 = add i32 %4, 12
  store i32 %5, ptr %3, align 4
  %6 = load ptr, ptr %structRef, align 8
  %ref.addr = getelementptr inbounds %struct.Struct, ptr %6, i64 0, i32 0
  %7 = load ptr, ptr %ref.addr, align 8
  %8 = load i32, ptr %7, align 4
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %8)
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef i32 @_Z4funcRdRK6Struct(ptr noundef nonnull align 8 dereferenceable(8) %0, ptr noundef nonnull align 8 dereferenceable(16) %1) #0 {
  %doubleRef = alloca ptr, align 8
  %structRef = alloca ptr, align 8
  store ptr %0, ptr %doubleRef, align 8
  store ptr %1, ptr %structRef, align 8
  %3 = load ptr, ptr %doubleRef, align 8
  %4 = load double, ptr %3, align 8
  %5 = fmul double %4, -1.560000e+00
  store double %5, ptr %3, align 8
  %6 = load ptr, ptr %structRef, align 8
  %b.addr = getelementptr inbounds %struct.Struct, ptr %6, i64 0, i32 1
  %7 = load i1, ptr %b.addr, align 1
  %8 = zext i1 %7 to i32
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %8)
  ret i32 0
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #2 {
  %result = alloca i32, align 4
  %i = alloca i32, align 4
  %1 = alloca %struct.Struct, align 8
  %d = alloca double, align 8
  %2 = alloca %struct.Struct, align 8
  store i32 -4321, ptr %i, align 4
  store ptr %i, ptr %1, align 8
  %3 = getelementptr inbounds nuw %struct.Struct, ptr %1, i32 0, i32 1
  store i1 true, ptr %3, align 1
  call void @_Z4procRiRK6Struct(ptr noundef nonnull align 4 dereferenceable(4) %i, ptr noundef nonnull align 8 dereferenceable(16) %1)
  %4 = load i32, ptr %i, align 4
  %5 = icmp eq i32 %4, -4309
  br i1 %5, label %assert.exit.L20, label %assert.then.L20, !prof !5

assert.then.L20:                                  ; preds = %0
  %6 = call ptr @__acrt_iob_func(i32 2)
  %7 = call i32 (ptr, ptr, ...) @fprintf(ptr %6, ptr @anon.string.0)
  call void @exit(i32 1)
  unreachable

assert.exit.L20:                                  ; preds = %0
  store double 6.900000e+01, ptr %d, align 8
  store ptr %i, ptr %2, align 8
  %8 = getelementptr inbounds nuw %struct.Struct, ptr %2, i32 0, i32 1
  store i1 false, ptr %8, align 1
  %9 = call noundef i32 @_Z4funcRdRK6Struct(ptr noundef nonnull align 8 dereferenceable(8) %d, ptr noundef nonnull align 8 dereferenceable(16) %2)
  store i32 %9, ptr %result, align 4
  %10 = load double, ptr %d, align 8
  %11 = fcmp oeq double %10, -1.076400e+02
  br i1 %11, label %assert.exit.L24, label %assert.then.L24, !prof !5

assert.then.L24:                                  ; preds = %assert.exit.L20
  %12 = call ptr @__acrt_iob_func(i32 2)
  %13 = call i32 (ptr, ptr, ...) @fprintf(ptr %12, ptr @anon.string.1)
  call void @exit(i32 1)
  unreachable

assert.exit.L24:                                  ; preds = %assert.exit.L20
  %14 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2)
  %15 = load i32, ptr %result, align 4
  ret i32 %15
}

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #3

; Function Attrs: nounwind
declare noundef ptr @__acrt_iob_func(i32 noundef) #4

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #5

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #3 = { nofree }
attributes #4 = { nounwind }
attributes #5 = { cold noreturn nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!"branch_weights", i32 1048575, i32 1}
