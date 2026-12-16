; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Grow = type { i1, i32 }

@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: mustprogress noinline nounwind optnone uwtable
define void @_ZN4GrowIiE4ctorEv(ptr noundef nonnull align 4 dereferenceable(8) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  store i1 false, ptr %2, align 1
  %3 = getelementptr inbounds nuw %struct.Grow, ptr %2, i32 0, i32 1
  store i32 0, ptr %3, align 4
  ret void
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #1 {
  %value = alloca %struct.Grow, align 8
  call void @_ZN4GrowIiE4ctorEv(ptr noundef nonnull align 4 dereferenceable(8) %value)
  %flag.addr = getelementptr inbounds %struct.Grow, ptr %value, i64 0, i32 0
  %1 = load i1, ptr %flag.addr, align 1
  %2 = zext i1 %1 to i32
  %3 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %2)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

attributes #0 = { mustprogress noinline nounwind optnone uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #2 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
