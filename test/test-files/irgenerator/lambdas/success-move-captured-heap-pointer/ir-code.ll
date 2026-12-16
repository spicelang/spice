; ModuleID = 'source.spice'
source_filename = "source.spice"

@printf.str.0 = private unnamed_addr constant [11 x i8] c"target %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [11 x i8] c"target %d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %source = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %take = alloca { ptr, ptr, i64 }, align 8
  %other = alloca ptr, align 8
  %fat.ptr1 = alloca { ptr, ptr, i64 }, align 8
  %outer = alloca { ptr, ptr, i64 }, align 8
  %1 = call ptr @_Z12sAllocUnsafem(i64 4)
  store i32 42, ptr %1, align 4
  store ptr %1, ptr %source, align 8
  %2 = load ptr, ptr %source, align 8
  store ptr @_Z14lambda.L4C16.0v, ptr %fat.ptr, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %2, ptr %3, align 8
  %4 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %4, align 8
  %5 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %5, ptr %take, align 8
  %6 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %take, i32 0, i32 1
  %captures = load ptr, ptr %6, align 8
  %fct = load ptr, ptr %take, align 8
  call void %fct(ptr %captures)
  %7 = call ptr @_Z12sAllocUnsafem(i64 4)
  store i32 7, ptr %7, align 4
  store ptr %7, ptr %other, align 8
  %8 = load ptr, ptr %other, align 8
  store ptr @_Z15lambda.L12C17.0v, ptr %fat.ptr1, align 8
  %9 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 1
  store ptr %8, ptr %9, align 8
  %10 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr1, i32 0, i32 2
  store i64 0, ptr %10, align 8
  %11 = load { ptr, ptr, i64 }, ptr %fat.ptr1, align 8
  store { ptr, ptr, i64 } %11, ptr %outer, align 8
  %12 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %outer, i32 0, i32 1
  %captures2 = load ptr, ptr %12, align 8
  %fct3 = load ptr, ptr %outer, align 8
  call void %fct3(ptr %captures2)
  ret i32 0
}

declare ptr @_Z12sAllocUnsafem(i64)

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z14lambda.L4C16.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %target = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr %2, ptr %target, align 8
  %3 = load ptr, ptr %target, align 8
  %4 = load i32, ptr %3, align 4
  %5 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %4)
  call void @_Z8sDeallocRPVh(ptr %target)
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

declare void @_Z8sDeallocRPVh(ptr)

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L12C17.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %inner = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L13C21.0v, ptr %fat.ptr, align 8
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
define internal void @_Z15lambda.L13C21.0v(ptr noundef nonnull dereferenceable(8) %0) #1 {
  %captures = alloca ptr, align 8
  %target = alloca ptr, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr %2, ptr %target, align 8
  %3 = load ptr, ptr %target, align 8
  %4 = load i32, ptr %3, align 4
  %5 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %4)
  call void @_Z8sDeallocRPVh(ptr %target)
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
