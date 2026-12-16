; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [11 x i8] c"number %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [11 x i8] c"number %d\0A\00", align 4
@0 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@anon.string.0 = private unnamed_addr constant [6 x i8] c"inner\00", align 4
@printf.str.2 = private unnamed_addr constant [9 x i8] c"text %s\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %number = alloca i32, align 4
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %assign = alloca { ptr, ptr, i64 }, align 8
  %text = alloca ptr, align 8
  %fat.ptr1 = alloca { ptr, ptr, i64 }, align 8
  %outer = alloca { ptr, ptr, i64 }, align 8
  store i32 0, ptr %number, align 4
  store ptr @_Z14lambda.L4C18.0v, ptr %fat.ptr, align 8
  %1 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %number, ptr %1, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %2, align 8
  %3 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %3, ptr %assign, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %assign, i32 0, i32 1
  %captures = load ptr, ptr %4, align 8
  %fct = load ptr, ptr %assign, align 8
  call void %fct(ptr %captures)
  %5 = load i32, ptr %number, align 4
  %6 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %5)
  %7 = load i32, ptr %number, align 4
  %8 = add i32 %7, 1
  store i32 %8, ptr %number, align 4
  %9 = load i32, ptr %number, align 4
  %10 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %9)
  store ptr @0, ptr %text, align 8
  store ptr @_Z15lambda.L14C17.0v, ptr %fat.ptr1, align 8
  %11 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 1
  store ptr %text, ptr %11, align 8
  %12 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 2
  store i64 0, ptr %12, align 8
  %13 = load { ptr, ptr, i64 }, ptr %fat.ptr1, align 8
  store { ptr, ptr, i64 } %13, ptr %outer, align 8
  %14 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %outer, i32 0, i32 1
  %captures2 = load ptr, ptr %14, align 8
  %fct3 = load ptr, ptr %outer, align 8
  call void %fct3(ptr %captures2)
  %15 = load ptr, ptr %text, align 8
  %16 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, ptr noundef %15)
  ret i32 0
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z14lambda.L4C18.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store i32 5, ptr %2, align 4
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L14C17.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %inner = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L15C21.0v, ptr %fat.ptr, align 8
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
define internal void @_Z15lambda.L15C21.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @anon.string.0, ptr %2, align 8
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
