; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [9 x i8] c"show %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [7 x i8] c"first\0A\00", align 4
@printf.str.3 = private unnamed_addr constant [8 x i8] c"second\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %twice = alloca { ptr, ptr, i64 }, align 8
  %captures = alloca { { ptr, ptr, i64 } }, align 8
  %fat.ptr1 = alloca { ptr, ptr, i64 }, align 8
  %useTwice = alloca { ptr, ptr, i64 }, align 8
  %base = alloca i32, align 4
  %captures3 = alloca { i32 }, align 8
  %fat.ptr4 = alloca { ptr, ptr, i64 }, align 8
  %show = alloca { ptr, ptr, i64 }, align 8
  %captures5 = alloca { { ptr, ptr, i64 } }, align 8
  %fat.ptr6 = alloca { ptr, ptr, i64 }, align 8
  %outer = alloca { ptr, ptr, i64 }, align 8
  %captures9 = alloca { { ptr, ptr, i64 } }, align 8
  %fat.ptr10 = alloca { ptr, ptr, i64 }, align 8
  %deep = alloca { ptr, ptr, i64 }, align 8
  %fat.ptr13 = alloca { ptr, ptr, i64 }, align 8
  %apply = alloca { ptr, ptr, i64 }, align 8
  %captures14 = alloca { { ptr, ptr, i64 }, { ptr, ptr, i64 } }, align 8
  %fat.ptr15 = alloca { ptr, ptr, i64 }, align 8
  %viaArg = alloca { ptr, ptr, i64 }, align 8
  %fat.ptr18 = alloca { ptr, ptr, i64 }, align 8
  %cur = alloca { ptr, ptr, i64 }, align 8
  %fat.ptr19 = alloca { ptr, ptr, i64 }, align 8
  %swap = alloca { ptr, ptr, i64 }, align 8
  store ptr @_Z14lambda.L3C25.0i, ptr %fat.ptr, align 8
  %1 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr null, ptr %1, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %2, align 8
  %3 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %3, ptr %twice, align 8
  %4 = load { ptr, ptr, i64 }, ptr %twice, align 8
  store { ptr, ptr, i64 } %4, ptr %captures, align 8
  store ptr @_Z14lambda.L4C25.0v, ptr %fat.ptr1, align 8
  %5 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 1
  store ptr %captures, ptr %5, align 8
  %6 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 2
  store i64 24, ptr %6, align 8
  %7 = load { ptr, ptr, i64 }, ptr %fat.ptr1, align 8
  store { ptr, ptr, i64 } %7, ptr %useTwice, align 8
  %8 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %useTwice, i32 0, i32 1
  %captures2 = load ptr, ptr %8, align 8
  %fct = load ptr, ptr %useTwice, align 8
  %9 = call i32 %fct(ptr %captures2)
  %10 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %9)
  store i32 10, ptr %base, align 4
  %11 = load i32, ptr %base, align 4
  store i32 %11, ptr %captures3, align 4
  store ptr @_Z14lambda.L9C19.0i, ptr %fat.ptr4, align 8
  %12 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr4, i32 0, i32 1
  store ptr %captures3, ptr %12, align 8
  %13 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr4, i32 0, i32 2
  store i64 4, ptr %13, align 8
  %14 = load { ptr, ptr, i64 }, ptr %fat.ptr4, align 8
  store { ptr, ptr, i64 } %14, ptr %show, align 8
  %15 = load { ptr, ptr, i64 }, ptr %show, align 8
  store { ptr, ptr, i64 } %15, ptr %captures5, align 8
  store ptr @_Z15lambda.L10C17.0v, ptr %fat.ptr6, align 8
  %16 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr6, i32 0, i32 1
  store ptr %captures5, ptr %16, align 8
  %17 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr6, i32 0, i32 2
  store i64 24, ptr %17, align 8
  %18 = load { ptr, ptr, i64 }, ptr %fat.ptr6, align 8
  store { ptr, ptr, i64 } %18, ptr %outer, align 8
  %19 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %outer, i32 0, i32 1
  %captures7 = load ptr, ptr %19, align 8
  %fct8 = load ptr, ptr %outer, align 8
  call void %fct8(ptr %captures7)
  %20 = load { ptr, ptr, i64 }, ptr %show, align 8
  store { ptr, ptr, i64 } %20, ptr %captures9, align 8
  store ptr @_Z15lambda.L14C16.0v, ptr %fat.ptr10, align 8
  %21 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr10, i32 0, i32 1
  store ptr %captures9, ptr %21, align 8
  %22 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr10, i32 0, i32 2
  store i64 24, ptr %22, align 8
  %23 = load { ptr, ptr, i64 }, ptr %fat.ptr10, align 8
  store { ptr, ptr, i64 } %23, ptr %deep, align 8
  %24 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %deep, i32 0, i32 1
  %captures11 = load ptr, ptr %24, align 8
  %fct12 = load ptr, ptr %deep, align 8
  call void %fct12(ptr %captures11)
  store ptr @_Z15lambda.L21C23.0PFviE, ptr %fat.ptr13, align 8
  %25 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr13, i32 0, i32 1
  store ptr null, ptr %25, align 8
  %26 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr13, i32 0, i32 2
  store i64 0, ptr %26, align 8
  %27 = load { ptr, ptr, i64 }, ptr %fat.ptr13, align 8
  store { ptr, ptr, i64 } %27, ptr %apply, align 8
  %28 = load { ptr, ptr, i64 }, ptr %apply, align 8
  store { ptr, ptr, i64 } %28, ptr %captures14, align 8
  %29 = load { ptr, ptr, i64 }, ptr %show, align 8
  %30 = getelementptr inbounds nuw { { ptr, ptr, i64 }, { ptr, ptr, i64 } }, ptr %captures14, i32 0, i32 1
  store { ptr, ptr, i64 } %29, ptr %30, align 8
  store ptr @_Z15lambda.L22C18.0v, ptr %fat.ptr15, align 8
  %31 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr15, i32 0, i32 1
  store ptr %captures14, ptr %31, align 8
  %32 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr15, i32 0, i32 2
  store i64 48, ptr %32, align 8
  %33 = load { ptr, ptr, i64 }, ptr %fat.ptr15, align 8
  store { ptr, ptr, i64 } %33, ptr %viaArg, align 8
  %34 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %viaArg, i32 0, i32 1
  %captures16 = load ptr, ptr %34, align 8
  %fct17 = load ptr, ptr %viaArg, align 8
  call void %fct17(ptr %captures16)
  store ptr @_Z15lambda.L26C15.0v, ptr %fat.ptr18, align 8
  %35 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr18, i32 0, i32 1
  store ptr null, ptr %35, align 8
  %36 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr18, i32 0, i32 2
  store i64 0, ptr %36, align 8
  %37 = load { ptr, ptr, i64 }, ptr %fat.ptr18, align 8
  store { ptr, ptr, i64 } %37, ptr %cur, align 8
  store ptr @_Z15lambda.L27C16.0v, ptr %fat.ptr19, align 8
  %38 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr19, i32 0, i32 1
  store ptr %cur, ptr %38, align 8
  %39 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr19, i32 0, i32 2
  store i64 0, ptr %39, align 8
  %40 = load { ptr, ptr, i64 }, ptr %fat.ptr19, align 8
  store { ptr, ptr, i64 } %40, ptr %swap, align 8
  %41 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %swap, i32 0, i32 1
  %captures20 = load ptr, ptr %41, align 8
  %fct21 = load ptr, ptr %swap, align 8
  call void %fct21(ptr %captures20)
  %42 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %cur, i32 0, i32 1
  %captures22 = load ptr, ptr %42, align 8
  %fct23 = load ptr, ptr %cur, align 8
  call void %fct23(ptr %captures22)
  ret i32 0
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z14lambda.L3C25.0i(i32 %0, ptr %1) #1 {
  %x = alloca i32, align 4
  %captures = alloca ptr, align 8
  store i32 %0, ptr %x, align 4
  store ptr %1, ptr %captures, align 8
  %3 = load i32, ptr %x, align 4
  %4 = mul i32 %3, 2
  ret i32 %4
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z14lambda.L4C25.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %2, i32 0, i32 1
  %captures1 = load ptr, ptr %3, align 8
  %fct = load ptr, ptr %2, align 8
  %4 = call i32 %fct(i32 21, ptr %captures1)
  ret i32 %4
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z14lambda.L9C19.0i(i32 %0, ptr noundef nonnull dereferenceable(8) %1) #1 {
  %x = alloca i32, align 4
  %captures = alloca ptr, align 8
  store i32 %0, ptr %x, align 4
  store ptr %1, ptr %captures, align 8
  %3 = load ptr, ptr %captures, align 8
  %4 = load i32, ptr %x, align 4
  %5 = load i32, ptr %3, align 4
  %6 = add i32 %5, %4
  %7 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %6)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L10C17.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %2, i32 0, i32 1
  %captures1 = load ptr, ptr %3, align 8
  %fct = load ptr, ptr %2, align 8
  call void %fct(i32 5, ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L14C16.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %captures1 = alloca { { ptr, ptr, i64 } }, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %deeper = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = load { ptr, ptr, i64 }, ptr %2, align 8
  store { ptr, ptr, i64 } %3, ptr %captures1, align 8
  store ptr @_Z15lambda.L15C22.0v, ptr %fat.ptr, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %captures1, ptr %4, align 8
  %5 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 24, ptr %5, align 8
  %6 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %6, ptr %deeper, align 8
  %7 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %deeper, i32 0, i32 1
  %captures2 = load ptr, ptr %7, align 8
  %fct = load ptr, ptr %deeper, align 8
  call void %fct(ptr %captures2)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L15C22.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %2, i32 0, i32 1
  %captures1 = load ptr, ptr %3, align 8
  %fct = load ptr, ptr %2, align 8
  call void %fct(i32 1, ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L21C23.0PFviE({ ptr, ptr, i64 } %0, ptr %1) #1 {
  %cb = alloca { ptr, ptr, i64 }, align 8
  %captures = alloca ptr, align 8
  store { ptr, ptr, i64 } %0, ptr %cb, align 8
  store ptr %1, ptr %captures, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %cb, i32 0, i32 1
  %captures1 = load ptr, ptr %3, align 8
  %fct = load ptr, ptr %cb, align 8
  call void %fct(i32 7, ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L22C18.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %show = getelementptr inbounds nuw { { ptr, ptr, i64 }, { ptr, ptr, i64 } }, ptr %2, i32 0, i32 1
  %3 = load { ptr, ptr, i64 }, ptr %show, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %2, i32 0, i32 1
  %captures1 = load ptr, ptr %4, align 8
  %fct = load ptr, ptr %2, align 8
  call void %fct({ ptr, ptr, i64 } %3, ptr %captures1)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L26C15.0v(ptr %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2)
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L27C16.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L27C28.0v, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr null, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %2, align 8
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L27C28.0v(ptr %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.3)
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
