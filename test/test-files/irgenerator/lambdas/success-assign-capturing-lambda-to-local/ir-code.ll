; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %base = alloca i32, align 4
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %cb = alloca { ptr, ptr, i64 }, align 8
  %captures1 = alloca { i32 }, align 8
  %fat.ptr2 = alloca { ptr, ptr, i64 }, align 8
  %other = alloca { ptr, ptr, i64 }, align 8
  %captures5 = alloca { i32 }, align 8
  %fat.ptr6 = alloca { ptr, ptr, i64 }, align 8
  store i32 4, ptr %base, align 4
  store ptr @_Z14lambda.L3C19.0v, ptr %fat.ptr, align 8
  %1 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr null, ptr %1, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %2, align 8
  %3 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %3, ptr %cb, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %cb, i32 0, i32 1
  %captures = load ptr, ptr %4, align 8
  %fct = load ptr, ptr %cb, align 8
  %5 = call i32 %fct(ptr %captures)
  %6 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %5)
  %7 = load i32, ptr %base, align 4
  store i32 %7, ptr %captures1, align 4
  store ptr @_Z14lambda.L5C10.0v, ptr %fat.ptr2, align 8
  %8 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr2, i32 0, i32 1
  store ptr %captures1, ptr %8, align 8
  %9 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr2, i32 0, i32 2
  store i64 4, ptr %9, align 8
  %10 = load { ptr, ptr, i64 }, ptr %fat.ptr2, align 8
  store { ptr, ptr, i64 } %10, ptr %cb, align 8
  %11 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %cb, i32 0, i32 1
  %captures3 = load ptr, ptr %11, align 8
  %fct4 = load ptr, ptr %cb, align 8
  %12 = call i32 %fct4(ptr %captures3)
  %13 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %12)
  store { ptr, ptr, i64 } zeroinitializer, ptr %other, align 8
  %14 = load i32, ptr %base, align 4
  store i32 %14, ptr %captures5, align 4
  store ptr @_Z14lambda.L8C13.0v, ptr %fat.ptr6, align 8
  %15 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr6, i32 0, i32 1
  store ptr %captures5, ptr %15, align 8
  %16 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr6, i32 0, i32 2
  store i64 4, ptr %16, align 8
  %17 = load { ptr, ptr, i64 }, ptr %fat.ptr6, align 8
  store { ptr, ptr, i64 } %17, ptr %other, align 8
  %18 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %other, i32 0, i32 1
  %captures7 = load ptr, ptr %18, align 8
  %fct8 = load ptr, ptr %other, align 8
  %19 = call i32 %fct8(ptr %captures7)
  %20 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef %19)
  ret i32 0
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z14lambda.L3C19.0v(ptr %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  ret i32 1
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z14lambda.L5C10.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = load i32, ptr %2, align 4
  ret i32 %3
}

; Function Attrs: noinline nounwind optnone uwtable
define internal i32 @_Z14lambda.L8C13.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  %3 = load i32, ptr %2, align 4
  %4 = add i32 %3, 1
  ret i32 %4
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
