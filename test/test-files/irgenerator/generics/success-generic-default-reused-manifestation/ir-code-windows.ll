; ModuleID = 'source.spice'
source_filename = "source.spice"

%union.Grow = type { i32, [0 x i8], [1 x i8] }
%union.Grow.0 = type { i32, [0 x i8], [1 x i8] }

@anon.string.0 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:11:12: active field mismatch on union field access 'deep'\0A\00", align 4
@printf.str.0 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4
@anon.string.1 = private unnamed_addr constant [94 x i8] c"Program panicked at ./source.spice:72:20: active field mismatch on union field access 'deep'\0A\00", align 4
@printf.str.1 = private unnamed_addr constant [4 x i8] c"%d\0A\00", align 4

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z4readIPPPPPPPPPiEbv() #0 {
  %value = alloca %union.Grow, align 8
  store %union.Grow { i32 1, [0 x i8] zeroinitializer, [1 x i8] zeroinitializer }, ptr %value, align 4
  %1 = load i32, ptr %value, align 4
  %2 = icmp eq i32 %1, 1
  br i1 %2, label %union.tag.ok.L11, label %union.tag.panic.L11, !prof !5

union.tag.panic.L11:                              ; preds = %0
  %3 = call ptr @__acrt_iob_func(i32 2)
  %4 = call i32 (ptr, ptr, ...) @fprintf(ptr %3, ptr @anon.string.0)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L11:                                 ; preds = %0
  %deep.addr = getelementptr inbounds nuw %union.Grow, ptr %value, i32 0, i32 2
  %5 = load i1, ptr %deep.addr, align 1
  ret i1 %5
}

; Function Attrs: nounwind
declare noundef ptr @__acrt_iob_func(i32 noundef) #1

; Function Attrs: nofree
declare noundef i32 @fprintf(ptr noundef captures(none), ptr noundef readonly captures(none), ...) local_unnamed_addr #2

; Function Attrs: cold noreturn nounwind
declare void @exit(i32) #3

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z7relay14IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z4readIPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z7relay13IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z7relay14IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z7relay12IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z7relay13IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z7relay11IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z7relay12IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z7relay10IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z7relay11IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay9IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z7relay10IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay8IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay9IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay7IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay8IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay6IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay7IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay5IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay6IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay4IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay5IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay3IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay4IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay2IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay3IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: noinline nounwind optnone uwtable
define internal noundef zeroext i1 @_Z6relay1IPPPPPPPPPiEbv() #0 {
  %1 = call noundef zeroext i1 @_Z6relay2IPPPPPPPPPiEbv()
  ret i1 %1
}

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #4 {
  %first = alloca %union.Grow.0, align 8
  store %union.Grow.0 { i32 1, [0 x i8] zeroinitializer, [1 x i8] zeroinitializer }, ptr %first, align 4
  %1 = load i32, ptr %first, align 4
  %2 = icmp eq i32 %1, 1
  br i1 %2, label %union.tag.ok.L72, label %union.tag.panic.L72, !prof !5

union.tag.panic.L72:                              ; preds = %0
  %3 = call ptr @__acrt_iob_func(i32 2)
  %4 = call i32 (ptr, ptr, ...) @fprintf(ptr %3, ptr @anon.string.1)
  call void @exit(i32 1)
  unreachable

union.tag.ok.L72:                                 ; preds = %0
  %deep.addr = getelementptr inbounds nuw %union.Grow.0, ptr %first, i32 0, i32 2
  %5 = load i1, ptr %deep.addr, align 1
  %6 = zext i1 %5 to i32
  %7 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %6)
  %8 = call noundef zeroext i1 @_Z6relay1IPPPPPPPPPiEbv()
  %9 = zext i1 %8 to i32
  %10 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.1, i32 noundef %9)
  ret i32 0
}

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #5

attributes #0 = { noinline nounwind optnone uwtable }
attributes #1 = { nounwind }
attributes #2 = { nofree }
attributes #3 = { cold noreturn nounwind }
attributes #4 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #5 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
!5 = !{!"branch_weights", i32 1048575, i32 1}
