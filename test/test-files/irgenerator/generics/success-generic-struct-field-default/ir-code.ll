; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Marker = type { i1, i64, i1, i32 }
%struct.Marker.0 = type { i1, i64, i1, double }

@printf.str.0 = private unnamed_addr constant [7 x i8] c"%d %d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [9 x i8] c"%ld %ld\0A\00", align 4
@printf.str.2 = private unnamed_addr constant [7 x i8] c"%d %d\0A\00", align 4

; Function Attrs: mustprogress noinline nounwind optnone uwtable
define void @_ZN6MarkerIiE4ctorEv(ptr noundef nonnull align 8 dereferenceable(24) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  store i1 true, ptr %2, align 1
  %3 = getelementptr inbounds nuw %struct.Marker, ptr %2, i32 0, i32 1
  store i64 4, ptr %3, align 8
  %4 = getelementptr inbounds nuw %struct.Marker, ptr %2, i32 0, i32 2
  br i1 true, label %land.1.L7C22, label %land.exit.L7C22

land.1.L7C22:                                     ; preds = %1
  br label %land.exit.L7C22

land.exit.L7C22:                                  ; preds = %land.1.L7C22, %1
  %land_phi = phi i1 [ true, %1 ], [ true, %land.1.L7C22 ]
  store i1 %land_phi, ptr %4, align 1
  %5 = getelementptr inbounds nuw %struct.Marker, ptr %2, i32 0, i32 3
  store i32 0, ptr %5, align 4
  ret void
}

; Function Attrs: mustprogress noinline nounwind optnone uwtable
define void @_ZN6MarkerIdE4ctorEv(ptr noundef nonnull align 8 dereferenceable(32) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  store i1 false, ptr %2, align 1
  %3 = getelementptr inbounds nuw %struct.Marker.0, ptr %2, i32 0, i32 1
  store i64 8, ptr %3, align 8
  %4 = getelementptr inbounds nuw %struct.Marker.0, ptr %2, i32 0, i32 2
  br i1 false, label %land.1.L7C22, label %land.exit.L7C22

land.1.L7C22:                                     ; preds = %1
  br label %land.exit.L7C22

land.exit.L7C22:                                  ; preds = %land.1.L7C22, %1
  %land_phi = phi i1 [ false, %1 ], [ true, %land.1.L7C22 ]
  store i1 %land_phi, ptr %4, align 1
  %5 = getelementptr inbounds nuw %struct.Marker.0, ptr %2, i32 0, i32 3
  store double 0.000000e+00, ptr %5, align 8
  ret void
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #1 {
  %a = alloca %struct.Marker, align 8
  %b = alloca %struct.Marker.0, align 8
  call void @_ZN6MarkerIiE4ctorEv(ptr noundef nonnull align 8 dereferenceable(24) %a)
  call void @_ZN6MarkerIdE4ctorEv(ptr noundef nonnull align 8 dereferenceable(32) %b)
  %same.addr = getelementptr inbounds %struct.Marker, ptr %a, i64 0, i32 0
  %1 = load i1, ptr %same.addr, align 1
  %2 = zext i1 %1 to i32
  %same.addr1 = getelementptr inbounds %struct.Marker.0, ptr %b, i64 0, i32 0
  %3 = load i1, ptr %same.addr1, align 1
  %4 = zext i1 %3 to i32
  %5 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %2, i32 noundef %4)
  %size.addr = getelementptr inbounds %struct.Marker, ptr %a, i64 0, i32 1
  %6 = load i64, ptr %size.addr, align 8
  %size.addr2 = getelementptr inbounds %struct.Marker.0, ptr %b, i64 0, i32 1
  %7 = load i64, ptr %size.addr2, align 8
  %8 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i64 noundef %6, i64 noundef %7)
  %evaluated.addr = getelementptr inbounds %struct.Marker, ptr %a, i64 0, i32 2
  %9 = load i1, ptr %evaluated.addr, align 1
  %10 = zext i1 %9 to i32
  %evaluated.addr3 = getelementptr inbounds %struct.Marker.0, ptr %b, i64 0, i32 2
  %11 = load i1, ptr %evaluated.addr3, align 1
  %12 = zext i1 %11 to i32
  %13 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.2, i32 noundef %10, i32 noundef %12)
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
