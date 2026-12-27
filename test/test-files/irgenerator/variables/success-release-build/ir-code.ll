; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Pair = type { i32, i1 }
%struct.Holder = type { ptr }

@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [16 x i8] c"%d %d %d %d %d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal void @_ZN6Holder4ctorEv(ptr noundef nonnull align 8 dereferenceable(8) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  ret void
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define noundef i32 @main() #1 {
  %declared = alloca i32, align 4
  %number = alloca i32, align 4
  %numbers = alloca [3 x i32], align 4
  %pair = alloca %struct.Pair, align 8
  %holder = alloca %struct.Holder, align 8
  store i32 0, ptr %declared, align 4
  store i32 1, ptr %declared, align 4
  %1 = load i32, ptr %declared, align 4
  %2 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %1)
  store i32 0, ptr %number, align 4
  store [3 x i32] zeroinitializer, ptr %numbers, align 4
  store %struct.Pair zeroinitializer, ptr %pair, align 4
  call void @_ZN6Holder4ctorEv(ptr noundef nonnull align 8 dereferenceable(8) %holder)
  %3 = load i32, ptr %number, align 4
  %4 = getelementptr inbounds [3 x i32], ptr %numbers, i64 0, i32 2
  %5 = load i32, ptr %4, align 4
  %first.addr = getelementptr inbounds %struct.Pair, ptr %pair, i64 0, i32 0
  %6 = load i32, ptr %first.addr, align 4
  %second.addr = getelementptr inbounds %struct.Pair, ptr %pair, i64 0, i32 1
  %7 = load i1, ptr %second.addr, align 1
  %8 = zext i1 %7 to i32
  %pointer.addr = getelementptr inbounds %struct.Holder, ptr %holder, i64 0, i32 0
  %9 = load ptr, ptr %pointer.addr, align 8
  %10 = icmp eq ptr %9, null
  %11 = zext i1 %10 to i32
  %12 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %3, i32 noundef %5, i32 noundef %6, i32 noundef %8, i32 noundef %11)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #2

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #2 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
