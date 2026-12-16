; ModuleID = 'source.spice'
source_filename = "source.spice"

%struct.Frame = type { ptr, i64 }

@0 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@1 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@2 = private unnamed_addr constant [1 x i8] zeroinitializer, align 4
@printf.str.0 = private unnamed_addr constant [9 x i8] c"Sum: %d\0A\00", align 4

; Function Attrs: mustprogress noinline norecurse nounwind optnone uwtable
define dso_local noundef i32 @main() #0 {
  %frames = alloca [40 x %struct.Frame], align 8
  %names = alloca [20 x ptr], align 8
  %zeros = alloca [50 x i32], align 4
  %few = alloca [3 x ptr], align 8
  %sum = alloca i32, align 4
  %i = alloca i32, align 4
  %i8 = alloca i32, align 4
  %i9 = alloca i32, align 4
  br label %array.init.head

array.init.head:                                  ; preds = %array.init.body, %0
  %array.init.idx = phi i64 [ 0, %0 ], [ %array.init.next, %array.init.body ]
  %array.init.cond = icmp ult i64 %array.init.idx, 40
  br i1 %array.init.cond, label %array.init.body, label %array.init.exit

array.init.body:                                  ; preds = %array.init.head
  %array.init.item = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i64 %array.init.idx
  store %struct.Frame { ptr @0, i64 0 }, ptr %array.init.item, align 8
  %array.init.next = add i64 %array.init.idx, 1
  br label %array.init.head

array.init.exit:                                  ; preds = %array.init.head
  br label %array.init.head1

array.init.head1:                                 ; preds = %array.init.body4, %array.init.exit
  %array.init.idx2 = phi i64 [ 0, %array.init.exit ], [ %array.init.next6, %array.init.body4 ]
  %array.init.cond3 = icmp ult i64 %array.init.idx2, 20
  br i1 %array.init.cond3, label %array.init.body4, label %array.init.exit7

array.init.body4:                                 ; preds = %array.init.head1
  %array.init.item5 = getelementptr inbounds [20 x ptr], ptr %names, i64 0, i64 %array.init.idx2
  store ptr @1, ptr %array.init.item5, align 8
  %array.init.next6 = add i64 %array.init.idx2, 1
  br label %array.init.head1

array.init.exit7:                                 ; preds = %array.init.head1
  store [50 x i32] zeroinitializer, ptr %zeros, align 4
  store [3 x ptr] [ptr @2, ptr @2, ptr @2], ptr %few, align 8
  store i32 0, ptr %sum, align 4
  store i32 0, ptr %i, align 4
  br label %for.head.L16

for.head.L16:                                     ; preds = %for.tail.L16, %array.init.exit7
  %1 = load i32, ptr %i, align 4
  %2 = icmp ult i32 %1, 40
  br i1 %2, label %for.body.L16, label %for.exit.L16

for.body.L16:                                     ; preds = %for.head.L16
  %3 = load i32, ptr %i, align 4
  %4 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %3
  %name.addr = getelementptr inbounds %struct.Frame, ptr %4, i64 0, i32 0
  %5 = load ptr, ptr %name.addr, align 8
  %6 = call i1 @_Z10isRawEqualPKcPKc(ptr %5, ptr null)
  br i1 %6, label %lor.exit.L17C12, label %lor.1.L17C12

lor.1.L17C12:                                     ; preds = %for.body.L16
  %7 = load i32, ptr %i, align 4
  %8 = getelementptr inbounds [40 x %struct.Frame], ptr %frames, i64 0, i32 %7
  %offset.addr = getelementptr inbounds %struct.Frame, ptr %8, i64 0, i32 1
  %9 = load i64, ptr %offset.addr, align 8
  %10 = icmp ne i64 %9, 0
  br label %lor.exit.L17C12

lor.exit.L17C12:                                  ; preds = %lor.1.L17C12, %for.body.L16
  %lor_phi = phi i1 [ %6, %for.body.L16 ], [ %10, %lor.1.L17C12 ]
  br i1 %lor_phi, label %if.then.L17, label %if.exit.L17

if.then.L17:                                      ; preds = %lor.exit.L17C12
  ret i32 1

if.exit.L17:                                      ; preds = %lor.exit.L17C12
  br label %for.tail.L16

for.tail.L16:                                     ; preds = %if.exit.L17
  %11 = load i32, ptr %i, align 4
  %12 = add i32 %11, 1
  store i32 %12, ptr %i, align 4
  br label %for.head.L16

for.exit.L16:                                     ; preds = %for.head.L16
  store i32 0, ptr %i8, align 4
  br label %for.head.L21

for.head.L21:                                     ; preds = %for.tail.L21, %for.exit.L16
  %13 = load i32, ptr %i8, align 4
  %14 = icmp ult i32 %13, 20
  br i1 %14, label %for.body.L21, label %for.exit.L21

for.body.L21:                                     ; preds = %for.head.L21
  %15 = load i32, ptr %i8, align 4
  %16 = getelementptr inbounds [20 x ptr], ptr %names, i64 0, i32 %15
  %17 = load ptr, ptr %16, align 8
  %18 = call i1 @_Z10isRawEqualPKcPKc(ptr %17, ptr null)
  br i1 %18, label %if.then.L22, label %if.exit.L22

if.then.L22:                                      ; preds = %for.body.L21
  ret i32 2

if.exit.L22:                                      ; preds = %for.body.L21
  br label %for.tail.L21

for.tail.L21:                                     ; preds = %if.exit.L22
  %19 = load i32, ptr %i8, align 4
  %20 = add i32 %19, 1
  store i32 %20, ptr %i8, align 4
  br label %for.head.L21

for.exit.L21:                                     ; preds = %for.head.L21
  store i32 0, ptr %i9, align 4
  br label %for.head.L26

for.head.L26:                                     ; preds = %for.tail.L26, %for.exit.L21
  %21 = load i32, ptr %i9, align 4
  %22 = icmp ult i32 %21, 50
  br i1 %22, label %for.body.L26, label %for.exit.L26

for.body.L26:                                     ; preds = %for.head.L26
  %23 = load i32, ptr %i9, align 4
  %24 = getelementptr inbounds [50 x i32], ptr %zeros, i64 0, i32 %23
  %25 = load i32, ptr %24, align 4
  %26 = load i32, ptr %sum, align 4
  %27 = add i32 %26, %25
  store i32 %27, ptr %sum, align 4
  br label %for.tail.L26

for.tail.L26:                                     ; preds = %for.body.L26
  %28 = load i32, ptr %i9, align 4
  %29 = add i32 %28, 1
  store i32 %29, ptr %i9, align 4
  br label %for.head.L26

for.exit.L26:                                     ; preds = %for.head.L26
  %30 = getelementptr inbounds [3 x ptr], ptr %few, i64 0, i32 2
  %31 = load ptr, ptr %30, align 8
  %32 = call i1 @_Z10isRawEqualPKcPKc(ptr %31, ptr null)
  br i1 %32, label %if.then.L29, label %if.exit.L29

if.then.L29:                                      ; preds = %for.exit.L26
  ret i32 3

if.exit.L29:                                      ; preds = %for.exit.L26
  %33 = load i32, ptr %sum, align 4
  %34 = call noundef i32 (ptr, ...) @printf(ptr noundef @printf.str.0, i32 noundef %33)
  ret i32 0
}

declare i1 @_Z10isRawEqualPKcPKc(ptr, ptr)

; Function Attrs: nofree nounwind
declare noundef i32 @printf(ptr noundef readonly captures(none), ...) local_unnamed_addr #1

attributes #0 = { mustprogress noinline norecurse nounwind optnone uwtable }
attributes #1 = { nofree nounwind }

!llvm.module.flags = !{!0, !1, !2, !3}
!llvm.ident = !{!4}

!0 = !{i32 8, !"PIC Level", i32 2}
!1 = !{i32 7, !"PIE Level", i32 2}
!2 = !{i32 7, !"uwtable", i32 2}
!3 = !{i32 7, !"frame-pointer", i32 0}
!4 = !{!"spice version dev (https://github.com/spicelang/spice)"}
