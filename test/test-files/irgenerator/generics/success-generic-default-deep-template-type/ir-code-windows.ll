; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Marker = type { i1, ptr }
%union.Flag = type { i32, [0 x i8], [1 x i8] }
%union.Flag.0 = type { i32, [0 x i8], [1 x i8] }

@printf.str.0 = private unnamed_addr constant [7 x i8] c"%d %d\0A\00", align 4
@anon.string.0 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:16:23: active field mismatch on union field access 'same'\0A\00", align 4
@anon.string.1 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:16:37: active field mismatch on union field access 'same'\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: mustprogress noinline nounwind optnone uwtable
define void @_ZN6MarkerIPPPPPPPPPiE4ctorEv(ptr noundef nonnull align 8 dereferenceable(16) %0) #0 {
  %this = alloca ptr, align 8
  store ptr %0, ptr %this, align 8
  %2 = load ptr, ptr %this, align 8
  store i1 true, ptr %2, align 1
  %3 = getelementptr inbounds nuw %struct.Marker, ptr %2, i32 0, i32 1
  store ptr null, ptr %3, align 8
  ret void
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #1 {
  %shallow = alloca %union.Flag, align 8
  %deep = alloca %union.Flag.0, align 8
  %marker = alloca %struct.Marker, align 8
  store %union.Flag { i32 1, [0 x i8] zeroinitializer, [1 x i8] c"\01" }, ptr %shallow, align 4
  store %union.Flag.0 { i32 1, [0 x i8] zeroinitializer, [1 x i8] zeroinitializer }, ptr %deep, align 4
  %1 = load i32, ptr %shallow, align 4
  %2 = icmp eq i32 %1, 1
  br i1 %2, label %union.tag.ok.L16, label %union.tag.panic.L16, !prof !5

union.tag.panic.L16:                              ; preds = %0
  %3 = call ptr @__acrt_iob_func(i32 2)
  %4 = call i32 (ptr, ptr, ...) @fprintf(ptr %3, ptr @anon.string.0)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L16:                                 ; preds = %0
  %same.addr = getelementptr inbounds nuw %union.Flag, ptr %shallow, i32 0, i32 2
  %5 = load i1, ptr %same.addr, align 1
  %6 = zext i1 %5 to i32
  %7 = load i32, ptr %deep, align 4
  %8 = icmp eq i32 %7, 1
  br i1 %8, label %union.tag.ok.L162, label %union.tag.panic.L161, !prof !5

union.tag.panic.L161:                             ; preds = %union.tag.ok.L16
  %9 = call ptr @__acrt_iob_func(i32 2)
  %10 = call i32 (ptr, ptr, ...) @fprintf(ptr %9, ptr @anon.string.1)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L162:                                ; preds = %union.tag.ok.L16
  %same.addr3 = getelementptr inbounds nuw %union.Flag.0, ptr %deep, i32 0, i32 2
  %11 = load i1, ptr %same.addr3, align 1
  %12 = zext i1 %11 to i32
  %13 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %6, i32 noundef %12)
  call void @_ZN6MarkerIPPPPPPPPPiE4ctorEv(ptr noundef nonnull align 8 dereferenceable(16) %marker)
  %same.addr4 = getelementptr inbounds %struct.Marker, ptr %marker, i64 0, i32 0
  %14 = load i1, ptr %same.addr4, align 1
  %15 = zext i1 %14 to i32
  %16 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %15)
  ret i32 0
}

; Function Attrs: nounwind
declare noundef ptr @__acrt_iob_func(i32 noundef) #2

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #3

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #4

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #5

attributes #0 = { mustprogress noinline nounwind optnone uwtable }
attributes #1 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #2 = { nounwind }
attributes #3 = { nofree }
attributes #4 = { cold noreturn nounwind }
attributes #5 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!"branch_weights", i32 1048575, i32 1}
