; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Result = type { ptr, %struct.Error }
%struct.Error = type { i32, ptr }
%struct.StructWithHeapFields = type { ptr }

@printf.str.0 = private unnamed_addr constant [16 x i8] c"Is nullptr: %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [16 x i8] c"Is nullptr: %d\0A\00", align 4

; Function Attrs: mustprogress noinline nounwind optnone uwtable
define void @_ZN20StructWithHeapFields4dtorEv(ptr noundef nonnull align 8 dereferenceable(8) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  call void @_Z8sDeallocRPVh(ptr %2)
  ret void
}

declare void @_Z8sDeallocRPVh(ptr)

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN20StructWithHeapFields4ctorEv(ptr noundef nonnull align 8 dereferenceable(8) %0) #1 {
  %this = alloca ptr, align 8
  %res = alloca %struct.Result, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  store ptr null, ptr %2, align 8
  call void @_Z6sAllocm(ptr dead_on_unwind writable sret(%struct.Result) align 8 %res, i64 noundef 10)
  %3 = load ptr, ptr %this, align 8
  %data.addr = getelementptr inbounds %struct.StructWithHeapFields, ptr %3, i64 0, i32 0
  %4 = call noundef ptr @_ZN6ResultIPVhE13unwrapAndMoveEv(ptr noundef nonnull align 8 dereferenceable(24) %res)
  store ptr %4, ptr %data.addr, align 8
  call void @_ZN6ResultIPVhE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24) %res)
  ret void
}

declare void @_Z6sAllocm(ptr dead_on_unwind noalias writable sret(%struct.Result) align 8, i64)

declare ptr @_ZN6ResultIPVhE13unwrapAndMoveEv(ptr)

declare void @_ZN6ResultIPVhE4dtorEv(ptr noundef nonnull align 8 dereferenceable(24))

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #2 {
  %s = alloca %struct.StructWithHeapFields, align 8
  call void @_ZN20StructWithHeapFields4ctorEv(ptr noundef nonnull align 8 dereferenceable(8) %s)
  %data.addr = getelementptr inbounds %struct.StructWithHeapFields, ptr %s, i64 0, i32 0
  %1 = load ptr, ptr %data.addr, align 8
  %2 = icmp eq ptr %1, null
  %3 = zext i1 %2 to i32
  %4 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %3)
  call void @_Z9sDestructI20StructWithHeapFieldsEvR20StructWithHeapFields(ptr noundef nonnull align 8 dereferenceable(8) %s)
  %data.addr1 = getelementptr inbounds %struct.StructWithHeapFields, ptr %s, i64 0, i32 0
  %5 = load ptr, ptr %data.addr1, align 8
  %6 = icmp eq ptr %5, null
  %7 = zext i1 %6 to i32
  %8 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %7)
  call void @_ZN20StructWithHeapFields4dtorEv(ptr noundef nonnull align 8 dereferenceable(8) %s)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #3

declare void @_Z9sDestructI20StructWithHeapFieldsEvR20StructWithHeapFields(ptr)

attributes #0 = { mustprogress noinline nounwind optnone uwtable }
attributes #1 = { noinline nounwind optnone uwtable }
attributes #2 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #3 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
