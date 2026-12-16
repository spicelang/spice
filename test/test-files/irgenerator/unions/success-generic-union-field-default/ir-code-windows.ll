; ModuleID = 'source.spice'
source_filename = "source.spice"

%union.Flag = type { i32, [0 x i64], [8 x i8] }
%union.Flag.0 = type { i32, [0 x i64], [8 x i8] }
%union.Wide = type { i32, [0 x i32], [4 x i8] }
%union.Wide.1 = type { i32, [0 x i32], [4 x i8] }

@printf.str.0 = private unnamed_addr constant [7 x i8] c"%d %d\0A\00", align 4
@anon.string.0 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:17:23: active field mismatch on union field access 'same'\0A\00", align 4
@anon.string.1 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:17:31: active field mismatch on union field access 'same'\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [7 x i8] c"%d %d\0A\00", align 4
@anon.string.2 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:20:23: active field mismatch on union field access 'wide'\0A\00", align 4
@anon.string.3 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:20:31: active field mismatch on union field access 'wide'\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %a = alloca %union.Flag, align 8
  %b = alloca %union.Flag.0, align 8
  %c = alloca %union.Wide, align 8
  %d = alloca %union.Wide.1, align 8
  store %union.Flag { i32 1, [0 x i64] zeroinitializer, [8 x i8] c"\01\00\00\00\00\00\00\00" }, ptr %a, align 8
  store %union.Flag.0 { i32 1, [0 x i64] zeroinitializer, [8 x i8] zeroinitializer }, ptr %b, align 8
  %1 = load i32, ptr %a, align 4
  %2 = icmp eq i32 %1, 1
  br i1 %2, label %union.tag.ok.L17, label %union.tag.panic.L17, !prof !5

union.tag.panic.L17:                              ; preds = %0
  %3 = call ptr @__acrt_iob_func(i32 2)
  %4 = call i32 (ptr, ptr, ...) @fprintf(ptr %3, ptr @anon.string.0)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L17:                                 ; preds = %0
  %same.addr = getelementptr inbounds nuw %union.Flag, ptr %a, i32 0, i32 2
  %5 = load i1, ptr %same.addr, align 1
  %6 = zext i1 %5 to i32
  %7 = load i32, ptr %b, align 4
  %8 = icmp eq i32 %7, 1
  br i1 %8, label %union.tag.ok.L172, label %union.tag.panic.L171, !prof !5

union.tag.panic.L171:                             ; preds = %union.tag.ok.L17
  %9 = call ptr @__acrt_iob_func(i32 2)
  %10 = call i32 (ptr, ptr, ...) @fprintf(ptr %9, ptr @anon.string.1)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L172:                                ; preds = %union.tag.ok.L17
  %same.addr3 = getelementptr inbounds nuw %union.Flag.0, ptr %b, i32 0, i32 2
  %11 = load i1, ptr %same.addr3, align 1
  %12 = zext i1 %11 to i32
  %13 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %6, i32 noundef %12)
  store %union.Wide { i32 1, [0 x i32] zeroinitializer, [4 x i8] zeroinitializer }, ptr %c, align 4
  store %union.Wide.1 { i32 1, [0 x i32] zeroinitializer, [4 x i8] c"\01\00\00\00" }, ptr %d, align 4
  %14 = load i32, ptr %c, align 4
  %15 = icmp eq i32 %14, 1
  br i1 %15, label %union.tag.ok.L20, label %union.tag.panic.L20, !prof !5

union.tag.panic.L20:                              ; preds = %union.tag.ok.L172
  %16 = call ptr @__acrt_iob_func(i32 2)
  %17 = call i32 (ptr, ptr, ...) @fprintf(ptr %16, ptr @anon.string.2)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L20:                                 ; preds = %union.tag.ok.L172
  %wide.addr = getelementptr inbounds nuw %union.Wide, ptr %c, i32 0, i32 2
  %18 = load i1, ptr %wide.addr, align 1
  %19 = zext i1 %18 to i32
  %20 = load i32, ptr %d, align 4
  %21 = icmp eq i32 %20, 1
  br i1 %21, label %union.tag.ok.L205, label %union.tag.panic.L204, !prof !5

union.tag.panic.L204:                             ; preds = %union.tag.ok.L20
  %22 = call ptr @__acrt_iob_func(i32 2)
  %23 = call i32 (ptr, ptr, ...) @fprintf(ptr %22, ptr @anon.string.3)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L205:                                ; preds = %union.tag.ok.L20
  %wide.addr6 = getelementptr inbounds nuw %union.Wide.1, ptr %d, i32 0, i32 2
  %24 = load i1, ptr %wide.addr6, align 1
  %25 = zext i1 %24 to i32
  %26 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %19, i32 noundef %25)
  ret i32 0
}

; Function Attrs: nounwind
declare noundef ptr @__acrt_iob_func(i32 noundef) #1

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #3

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #4

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nounwind }
attributes #2 = { nofree }
attributes #3 = { cold noreturn nounwind }
attributes #4 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!"branch_weights", i32 1048575, i32 1}
