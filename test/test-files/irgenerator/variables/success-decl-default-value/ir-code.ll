; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [18 x i8] c"Double value: %f\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [15 x i8] c"Int value: %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [17 x i8] c"Short value: %d\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [16 x i8] c"Long value: %d\0A\00", align 4
@printf.str.4 = private unnamed_addr constant [19 x i8] c"String is nil: %d\0A\00", align 4
@printf.str.5 = private unnamed_addr constant [16 x i8] c"Byte value: %d\0A\00", align 4
@printf.str.6 = private unnamed_addr constant [16 x i8] c"Char value: %c\0A\00", align 4
@printf.str.7 = private unnamed_addr constant [16 x i8] c"Bool value: %d\0A\00", align 4
@printf.str.8 = private unnamed_addr constant [23 x i8] c"Int pointer value: %p\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %doubleVar = alloca double, align 8
  %intVar = alloca i32, align 4
  %shortVar = alloca i16, align 2
  %longVar = alloca i64, align 8
  %stringVar = alloca ptr, align 8
  %byteVar = alloca i8, align 1
  %charVar = alloca i8, align 1
  %boolVar = alloca i1, align 1
  %intPtrVar = alloca ptr, align 8
  store double 0.000000e+00, ptr %doubleVar, align 8
  %1 = load double, ptr %doubleVar, align 8
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, double noundef %1)
  store i32 0, ptr %intVar, align 4
  %3 = load i32, ptr %intVar, align 4
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %3)
  store i16 0, ptr %shortVar, align 2
  %5 = load i16, ptr %shortVar, align 2
  %6 = sext i16 %5 to i32
  %7 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef %6)
  store i64 0, ptr %longVar, align 8
  %8 = load i64, ptr %longVar, align 8
  %9 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.3, i64 noundef %8)
  store ptr null, ptr %stringVar, align 8
  %10 = load ptr, ptr %stringVar, align 8
  %11 = call i1 @_Z10isRawEqualPKcPKc(ptr %10, ptr null)
  %12 = zext i1 %11 to i32
  %13 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.4, i32 noundef %12)
  store i8 0, ptr %byteVar, align 1
  %14 = load i8, ptr %byteVar, align 1
  %15 = zext i8 %14 to i32
  %16 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.5, i32 noundef %15)
  store i8 0, ptr %charVar, align 1
  %17 = load i8, ptr %charVar, align 1
  %18 = zext i8 %17 to i32
  %19 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.6, i32 noundef %18)
  store i1 false, ptr %boolVar, align 1
  %20 = load i1, ptr %boolVar, align 1
  %21 = zext i1 %20 to i32
  %22 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.7, i32 noundef %21)
  store ptr null, ptr %intPtrVar, align 8
  %23 = load ptr, ptr %intPtrVar, align 8
  %24 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.8, ptr noundef %23)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

declare i1 @_Z10isRawEqualPKcPKc(ptr, ptr)

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
