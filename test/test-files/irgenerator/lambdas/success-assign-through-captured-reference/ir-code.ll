; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Box = type { i32 }

@printf.str.0 = private unnamed_addr constant [13 x i8] c"destruct %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [10 x i8] c"value %d\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [10 x i8] c"value %d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN3Box4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %0, i32 noundef %1) #0 {
  %this = alloca ptr, align 8
  %value = alloca i32, align 4
  store ptr %0, ptr %this, align 8
  store i32 %1, ptr %value, align 4
  %3 = load ptr, ptr %this, align 8
  store i32 0, ptr %3, align 4
  %4 = load ptr, ptr %this, align 8
  %value.addr = getelementptr inbounds %struct.Box, ptr %4, i64 0, i32 0
  %5 = load i32, ptr %value, align 4
  store i32 %5, ptr %value.addr, align 4
  ret void
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN3Box4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  %value.addr = getelementptr inbounds %struct.Box, ptr %2, i64 0, i32 0
  %3 = load i32, ptr %value.addr, align 4
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %3)
  ret void
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #2 {
  %box = alloca %struct.Box, align 8
  %ref = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %assign = alloca { ptr, ptr, i64 }, align 8
  %other = alloca %struct.Box, align 8
  %otherRef = alloca ptr, align 8
  %fat.ptr1 = alloca { ptr, ptr, i64 }, align 8
  %outer = alloca { ptr, ptr, i64 }, align 8
  call void @_ZN3Box4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %box, i32 noundef 1)
  store ptr %box, ptr %ref, align 8
  %1 = load ptr, ptr %ref, align 8
  store ptr @_Z15lambda.L17C18.0v, ptr %fat.ptr, align 8
  %2 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 1
  store ptr %1, ptr %2, align 8
  %3 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %fat.ptr, i32 0, i32 2
  store i64 0, ptr %3, align 8
  %4 = load { ptr, ptr, i64 }, ptr %fat.ptr, align 8
  store { ptr, ptr, i64 } %4, ptr %assign, align 8
  %5 = getelementptr inbounds nuw { ptr, ptr, i64 }, ptr %assign, i32 0, i32 1
  %captures = load ptr, ptr %5, align 8
  %fct = load ptr, ptr %assign, align 8
  call void %fct(ptr %captures)
  %value.addr = getelementptr inbounds %struct.Box, ptr %box, i64 0, i32 0
  %6 = load i32, ptr %value.addr, align 4
  %7 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %6)
  call void @_ZN3Box4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %other, i32 noundef 10)
  store ptr %other, ptr %otherRef, align 8
  %8 = load ptr, ptr %otherRef, align 8
  store ptr @_Z15lambda.L26C17.0v, ptr %fat.ptr1, align 8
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
  %value.addr4 = getelementptr inbounds %struct.Box, ptr %other, i64 0, i32 0
  %13 = load i32, ptr %value.addr4, align 4
  %14 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef %13)
  call void @_ZN3Box4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %other)
  call void @_ZN3Box4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %box)
  ret i32 0
}

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L17C18.0v(ptr noundef nonnull dereferenceable(8) %0) #0 {
  %captures = alloca ptr, align 8
  %2 = alloca %struct.Box, align 8
  store ptr %0, ptr %captures, align 8
  %3 = load ptr, ptr %captures, align 8
  call void @_ZN3Box4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %2, i32 noundef 2)
  call void @_ZN3Box4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %3)
  call void @llvm.memcpy.p0.p0.i64(ptr %3, ptr %2, i64 4, i1 false)
  ret void
}

; Function Attrs: nocallback nofree nosync nounwind willreturn memory(argmem: readwrite)
declare void @llvm.memcpy.p0.p0.i64(ptr noalias writeonly captures(none), ptr noalias readonly captures(none), i64, i1 immarg) #3

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_Z15lambda.L26C17.0v(ptr noundef nonnull dereferenceable(8) %0) #0 {
  %captures = alloca ptr, align 8
  %fat.ptr = alloca { ptr, ptr, i64 }, align 8
  %inner = alloca { ptr, ptr, i64 }, align 8
  store ptr %0, ptr %captures, align 8
  %2 = load ptr, ptr %captures, align 8
  store ptr @_Z15lambda.L27C21.0v, ptr %fat.ptr, align 8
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
define internal void @_Z15lambda.L27C21.0v(ptr noundef nonnull dereferenceable(8) %0) #0 {
  %captures = alloca ptr, align 8
  %2 = alloca %struct.Box, align 8
  store ptr %0, ptr %captures, align 8
  %3 = load ptr, ptr %captures, align 8
  call void @_ZN3Box4ctorEi(ptr noundef nonnull align 4 dereferenceable(4) %2, i32 noundef 20)
  call void @_ZN3Box4dtorEv(ptr noundef nonnull align 4 dereferenceable(4) %3)
  call void @llvm.memcpy.p0.p0.i64(ptr %3, ptr %2, i64 4, i1 false)
  ret void
}

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { nofree nounwind }
attributes #2 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #3 = { nocallback nofree nosync nounwind willreturn memory(argmem: readwrite) }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
