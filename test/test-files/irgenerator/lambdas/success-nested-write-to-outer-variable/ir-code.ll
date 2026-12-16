; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [8 x i8] c"x = %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [14 x i8] c"counter = %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [11 x i8] c"base = %d\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [13 x i8] c"target = %d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %x = alloca i32, align 4
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %outer = alloca { ptr, ptr, i64 }, align 8
  %counter = alloca i32, align 4
  %fat.ptr1 = alloca { ptr, ptr, i64 }, align 8
  %first = alloca { ptr, ptr, i64 }, align 8
  %base = alloca i32, align 4
  %captures4 = alloca { i32 }, align 8
  %fat.ptr5 = alloca { ptr, ptr, i64 }, align 8
  %reader = alloca { ptr, ptr, i64 }, align 8
  %target = alloca i32, align 4
  %ptr = alloca ptr, align 8
  %fat.ptr8 = alloca { ptr, ptr, i64 }, align 8
  %through = alloca { ptr, ptr, i64 }, align 8
  store i32 0, ptr %x, align 4
  store ptr @_Z14lambda.L4C17.0v, ptr %fat.ptr, align 8
  %1 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %x, ptr %1, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %2, align 8
  %3 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %3, ptr %outer, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %outer, i32 0, i32 1
  %captures = load ptr, ptr %4, align 8
  %fct = load ptr, ptr %outer, align 8
  call void %fct(ptr %captures)
  %5 = load i32, ptr %x, align 4
  %6 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %5)
  store i32 1, ptr %counter, align 4
  store ptr @_Z15lambda.L13C17.0v, ptr %fat.ptr1, align 8
  %7 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 1
  store ptr %counter, ptr %7, align 8
  %8 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 2
  store i64 0, ptr %8, align 8
  %9 = load { ptr, ptr, i64 }, ptr %fat.ptr1, align 8
  store { ptr, ptr, i64 } %9, ptr %first, align 8
  %10 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %first, i32 0, i32 1
  %captures2 = load ptr, ptr %10, align 8
  %fct3 = load ptr, ptr %first, align 8
  call void %fct3(ptr %captures2)
  %11 = load i32, ptr %counter, align 4
  %12 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %11)
  store i32 7, ptr %base, align 4
  %13 = load i32, ptr %base, align 4
  store i32 %13, ptr %captures4, align 4
  store ptr @_Z15lambda.L28C18.0v, ptr %fat.ptr5, align 8
  %14 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr5, i32 0, i32 1
  store ptr %captures4, ptr %14, align 8
  %15 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr5, i32 0, i32 2
  store i64 4, ptr %15, align 8
  %16 = load { ptr, ptr, i64 }, ptr %fat.ptr5, align 8
  store { ptr, ptr, i64 } %16, ptr %reader, align 8
  store i32 8, ptr %base, align 4
  %17 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %reader, i32 0, i32 1
  %captures6 = load ptr, ptr %17, align 8
  %fct7 = load ptr, ptr %reader, align 8
  call void %fct7(ptr %captures6)
  store i32 1, ptr %target, align 4
  store ptr %target, ptr %ptr, align 8
  %18 = load ptr, ptr %ptr, align 8
  store ptr @_Z15lambda.L38C19.0v, ptr %fat.ptr8, align 8
  %19 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr8, i32 0, i32 1
  store ptr %18, ptr %19, align 8
  %20 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr8, i32 0, i32 2
  store i64 0, ptr %20, align 8
  %21 = load { ptr, ptr, i64 }, ptr %fat.ptr8, align 8
  store { ptr, ptr, i64 } %21, ptr %through, align 8
  %22 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %through, i32 0, i32 1
  %captures9 = load ptr, ptr %22, align 8
  %fct10 = load ptr, ptr %through, align 8
  call void %fct10(ptr %captures9)
  %23 = load i32, ptr %target, align 4
  %24 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.3, i32 noundef %23)
  ret i32 0
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z14lambda.L4C17.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %inner = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z14lambda.L5C21.0v, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %2, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %inner, align 8
  %6 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %inner, i32 0, i32 1
  %captures1 = load ptr, ptr %6, align 8
  %fct = load ptr, ptr %inner, align 8
  call void %fct(ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z14lambda.L5C21.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store i32 5, ptr %2, align 4
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L13C17.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %second = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L14C22.0v, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %2, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %second, align 8
  %6 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %second, i32 0, i32 1
  %captures1 = load ptr, ptr %6, align 8
  %fct = load ptr, ptr %second, align 8
  call void %fct(ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L14C22.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %third = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L15C25.0v, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %2, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %third, align 8
  %6 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %third, i32 0, i32 1
  %captures1 = load ptr, ptr %6, align 8
  %fct = load ptr, ptr %third, align 8
  call void %fct(ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L15C25.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = load i32, ptr %2, align 4
  %4 = add i32 %3, 10
  store i32 %4, ptr %2, align 4
  %5 = load ptr, ptr %captures, align 8
  %6 = load i32, ptr %5, align 4
  %7 = add i32 %6, 1
  store i32 %7, ptr %5, align 4
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L28C18.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %captures1 = alloca { i32 }, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %nested = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = load i32, ptr %2, align 4
  store i32 %3, ptr %captures1, align 4
  store ptr @_Z15lambda.L29C22.0v, ptr %fat.ptr, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %captures1, ptr %4, align 8
  %5 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 4, ptr %5, align 8
  %6 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %6, ptr %nested, align 8
  %7 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %nested, i32 0, i32 1
  %captures2 = load ptr, ptr %7, align 8
  %fct = load ptr, ptr %nested, align 8
  call void %fct(ptr %captures2)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L29C22.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = load i32, ptr %2, align 4
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef %3)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L38C19.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %nested = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L39C22.0v, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %2, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %nested, align 8
  %6 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %nested, i32 0, i32 1
  %captures1 = load ptr, ptr %6, align 8
  %fct = load ptr, ptr %nested, align 8
  call void %fct(ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L39C22.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store i32 9, ptr %2, align 4
  ret void
}

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { noinline nounwind optnone uwtable }
attributes #2 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
